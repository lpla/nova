#!/usr/bin/env python3
"""Build a GX80 lab component for comparison. See docs/gx80/build-13.md."""
import argparse
import difflib
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from urllib.request import urlopen
import zipfile

DEV = Path(__file__).resolve().parents[2]
ROOT = DEV.parent
OUT = DEV / "out/gx80-fw13"
PORT = Path("tools/port13")
# Include every camera module plus the upstream SDK, emulator and test references.
# The separate desktop and Unicorn programs in host/ are never linked here.
SOURCES = ("src", "sdk", "test", "emu.py", "tools", "build.sh", "nova.ld", "nova_payload.ld", "fwdisp.ld")
SEIRY = "seiry/nova-zh-cn/c80cdba19bc047068d5206d3cdfab1420ef7e454"
PR45 = "zsavajji/nova/6efae4729cf05d0ece42b8ecdf13c0a59dd1e936"
# Local name: (pinned source, original name, SHA-256).
INPUTS = {
    "answers.py": (SEIRY, "answers.py", "9172f5a77c87c4fba7780288c728b3efb4b027f45a2731f8c8377e94c497d932"),
    "v13_answers.tsv": (SEIRY, "v13_answers.tsv", "3a607a6b0bc009baf84b9b1a389ca10d1723b355c088f15a799c66fb3a162279"),
    "extract_addrs.py": (SEIRY, "extract_addrs.py", "e19d0b6766d3b70f7210a5afbd3a4536af7c26f46dd8c8b5fb5b04b55c6777bc"),
    "fwreloc.py": (SEIRY, "fwreloc.py", "25500f2392e9f897b869f7427b8b5769fa6f0c0574febbb4a80f81d2afc03f08"),
    "mkv13.py": (SEIRY, "mkv13.py", "780cc4ef8cea84e0ae63d0b664c792cf3c6400b14ec4e4d0749e995ed7c4832d"),
    "pr45.py": (PR45, "extract_addrs.py", "1be1cab5a76d3d5ccd3f16284690d4459597d384ec23a25ed96691235c6eeb75"),
}
BASE = {
    PORT / "manual_v13.tsv": "b78169ff40f6386fcb876890d49c6e5148d1b06aaeb1b0d8f7064afdf3788229",
    PORT / "addrmap_v12_v13.tsv": "3ca6813b5a2bc7f1f5657906aef010f82dd549f111c45be8658a0c78c8eb1855",
    PORT / "extract_addrs.py": "f36fa4ede103d1d8ad111d87d72050d705d9b1dada91f53bfc50d7678244a3a4",
    # s3rcc/nova@faaebeeffaaf10e20524cb4e6ab16aa5bb259d4a (PR 51).
    # All prior 68 entries are checked independently by test_gx80_lab.py.
    Path("src/unhook_tab.inc"): "8881ffc2b7464721ee468e56804156a6cdc6599a28875a3a20509f448c9ee6bd",
}
CLASSIFIER = "9cb245883b361f3f8aa3b46fb23f8ec57775e65b4c8fd84fd61c1f08f1731844"
REWRITES = "f28234c37e868f0542c70d0aa48ed8f815b15a76fbdfae89aa656498676f4216"
RESTORE = Path("src/unhook_tab.inc")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def inputs(fetch=False):
    """Check all six byte strings before any of the downloaded Python runs."""
    files = {}
    for name, (source, original, expected) in INPUTS.items():
        path = OUT / "inputs" / name
        if fetch:
            url = f"https://raw.githubusercontent.com/{source}/developer/tools/port13/{original}"
            with urlopen(url, timeout=30) as response:
                data = response.read(1024 * 1024)
        else:
            require(path.is_file(), f"Missing {path}. Run the fetch command first.")
            data = path.read_bytes()
        require(digest(data) == expected, f"Unexpected SHA-256 for {name}. Check the pinned source.")
        files[name] = data
    if fetch:
        cache = OUT / "inputs"
        cache.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            with tempfile.NamedTemporaryFile(dir=cache, delete=False) as tmp:
                tmp.write(data)
            Path(tmp.name).replace(cache / name)
        print(f"Verified {len(files)} public inputs in {cache}")
    return files


def prepare(work, rev, files):
    paths = ["developer/" + name for name in SOURCES]
    archive = subprocess.check_output(["git", "archive", "--format=zip", rev, *paths], cwd=ROOT)
    with zipfile.ZipFile(io.BytesIO(archive)) as source:
        source.extractall(work)
    dev = work / "developer"
    for name, expected in BASE.items():
        require(digest((dev / name).read_bytes()) == expected, f"Review changed reference input: {name}")

    # Keep seiry's replay interface. Apply only the classifier delta from PR 45.
    name = PORT / "extract_addrs.py"
    delta = "".join(difflib.unified_diff(
        (dev / name).read_text().splitlines(True), files["pr45.py"].decode().splitlines(True),
        "a/developer/" + str(name), "b/developer/" + str(name),
    ))
    for local, data in files.items():
        if local != "pr45.py":
            (dev / PORT / local).write_bytes(data)
    subprocess.run(["git", "apply", "--no-index", "-"], cwd=work, input=delta, text=True, check=True)
    require(digest((dev / name).read_bytes()) == CLASSIFIER, "Unexpected combined classifier")
    return dev


def check_rewrites(tree):
    # Ignore line movement and explanatory text. Keep multiplicity and every
    # (file, old value, new value, kind) in the reviewed conversion inventory.
    rows = (tree / "V13_REWRITE.tsv").read_text().splitlines()[1:]
    changes = []
    for line in rows:
        fields = line.split("\t")
        require(len(fields) >= 5 and fields[0] != "UNRESOLVED", "Invalid rewrite log")
        changes.append("\t".join([fields[0], *fields[2:5]]))
    fingerprint = digest("\n".join(sorted(changes)).encode())
    require(len(changes) == 703 and fingerprint == REWRITES, "Review changed firmware rewrite inventory")
    require(digest((tree / RESTORE).read_bytes()) == BASE[RESTORE], "Restoration table changed during rewrite")


def order_objects(script):
    """Keep the upstream flags and link recipes, but avoid locale-dependent globs."""
    text = script.read_text()
    groups = re.findall(r'LIST="(?:\$LIST )?([^"]+)"', text)
    require(len(groups) == 2 and text.count("$T/*.o") == 2 and text.count(" & done") == 1,
            "Review changed build.sh before adapting its object order")
    modules = " ".join(groups).split() + ["tramp"]
    require(len(set(modules)) == len(modules), "Duplicate module")
    order = sorted(modules, key=lambda name: name.replace("_", ""))
    objects = " ".join(f"$T/{name}.o" for name in order)
    script.write_text(text.replace("$T/*.o", objects).replace(" & done", "; done"))
    return order


def check_link(build):
    for elf in ("nova.elf", "novap.elf"):
        missing = subprocess.check_output(["llvm-nm", "-u", elf], cwd=build, text=True)
        require(not missing.strip(), f"Unresolved symbols in {elf}: {missing}")
    payload = (build / "GX80LDR_nova.BIN").read_bytes()
    require(len(payload) >= 8 and struct.unpack_from("<4sI", payload) == (b"GXLD", len(payload)),
            "Incorrect component size or header")
    require(len(payload) <= 1024 * 1024, "Component exceeds the size limit")
    symbols = (build / "nova_payload.sym").read_text()
    for symbol in ("library_save", "library_read", "library_toggle", "roll_save", "roll_load", "roll_poll"):
        require(f" {symbol}\n" in symbols, f"Missing lab symbol: {symbol}")
    margins = {}
    for symbol, limit in (("_end", 0x90A800), ("__far_end", 0x800000)):
        line = re.search(rf"^([0-9a-fA-F]+) . {symbol}$", symbols, re.M)
        require(line is not None, f"Missing linker symbol: {symbol}")
        margins[symbol] = limit - int(line[1], 16)
        require(margins[symbol] >= 0, f"Memory limit exceeded at {symbol}")
    # The PC-loaded ELF links at a different address. The language
    # allocator is bounded by the same journal in both builds.
    standalone = (build / "nova.sym").read_text()
    end = re.search(r"^([0-9a-fA-F]+) . _end$", standalone, re.M)
    require(end is not None, "Missing _end for NOVA.BIN")
    margins["nova_bin_end"] = 0x90A800 - int(end[1], 16)
    require(margins["nova_bin_end"] >= 0, "NOVA.BIN exceeds the restart journal")
    return payload, margins


def build(name, *, ram=False):
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", name) and name != "inputs", "Invalid output name")
    dest = OUT / name
    require(not dest.exists(), f"{dest} already exists. Choose a new build name.")
    files = inputs()
    tools = {}
    for tool in ("git", "clang", "ld.lld", "llvm-nm", "llvm-objcopy"):
        require(shutil.which(tool), f"{tool} missing from PATH")
        version = subprocess.check_output([tool, "--version"], text=True).splitlines()
        tools[tool] = next((line.strip() for line in version if "version" in line.lower()), version[0])
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    print(f"Building committed sources at {rev}", flush=True)
    if subprocess.check_output(["git", "status", "--porcelain", "--", *SOURCES], cwd=DEV):
        print("Warning: uncommitted changes are excluded from this build.", file=sys.stderr)
    with tempfile.TemporaryDirectory(prefix="nova-gx80-") as tmp:
        work = Path(tmp)
        dev = prepare(work, rev, files)
        tree = work / "generated"
        # Use only the pinned replay, irrespective of any local research workspace.
        env = dict(PATH=os.environ["PATH"], LC_ALL="C", GX80_ROOT=str(work / "empty"))
        subprocess.run([sys.executable, "-I", "-B", str(PORT / "mkv13.py"), str(dev), str(tree)],
                       cwd=dev, env=env, check=True)
        check_rewrites(tree)
        order = order_objects(tree / "build.sh")
        env.update(FW="13", NOVA_GEN13="1", SDK="sdk13", FLAVOUR="release", KEEP="1", S9="1")
        if ram:
            env["RAM_DIAG"] = "1"
        subprocess.run(["/bin/sh", "build.sh"], cwd=tree, env=env, check=True)
        payload, margins = check_link(tree / "out")
        for table in ("nova.sym", "nova_payload.sym"):
            symbols = (tree / "out" / table).read_text()
            require((" ram_poll\n" in symbols) == ram, "Unexpected RAM monitor profile")
        # A diagnostic SD must leave space for the measured Spanish block in
        # both link layouts, including the tighter NOVA.BIN layout.
        if ram:
            require(min(margins["_end"], margins["nova_bin_end"]) >= 26100,
                    "RAM profile crowds out the Spanish language block")
        report = dict(commit=rev, ram_diagnostics=ram, tools=tools, python=sys.version.split()[0], firmware="1.3",
                      bytes=len(payload), sha256=digest(payload), headroom_bytes=margins,
                      inputs_sha256={k: digest(v) for k, v in files.items()},
                      classifier_sha256=CLASSIFIER, restoration_sha256=BASE[RESTORE],
                      rewrite_sha256=REWRITES, object_order=order, hardware_tested=False)
        dest.mkdir()
        (dest / "payload.arm").write_bytes(payload)
        # Local test data only. Both profiles run the same restoration checks.
        shutil.copyfile(tree / "out/nova_payload.sym", dest / "payload.sym")
        shutil.copyfile(tree / "V13_REWRITE.tsv", dest / "V13_REWRITE.tsv")
        (dest / "report.json").write_text(json.dumps(report, indent=2) + "\n")
        print(f"{len(payload)} bytes  SHA-256 {digest(payload)}")
        print(f"Headroom: {margins['_end']} bytes, {margins['__far_end']} bytes in FAR")
        print(f"NOVA.BIN journal headroom: {margins['nova_bin_end']} bytes")
        print(f"Build check only. No card created. See {dest / 'report.json'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("fetch", help="Download and check the six pinned public inputs")
    offline = commands.add_parser("build", help="Build committed camera sources offline")
    offline.add_argument("name", help="New directory name under developer/out/gx80-fw13/")
    offline.add_argument("--ram", action="store_true", help="Build the optional GX80 pool monitor profile")
    args = parser.parse_args()
    if args.action == "fetch":
        inputs(fetch=True)
    else:
        build(args.name, ram=args.ram)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"GX80 lab: {error}")

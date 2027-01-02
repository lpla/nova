"""Check the lab guides without running commands copied from Markdown."""
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit


ROOT = Path(__file__).resolve().parents[2]


def commands(name):
    source = ROOT / name
    content = source.read_text(encoding="utf-8")
    for link in re.findall(r"\]\(([^)]+)\)", content):
        url = urlsplit(link)
        if url.scheme or url.netloc:
            continue
        path = (source.parent / unquote(url.path)).resolve() if url.path else source
        if not path.is_relative_to(ROOT) or not path.exists():
            raise SystemExit(f"{name}: broken link to {link}")
        if url.fragment:
            headings = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
            anchors = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
            if unquote(url.fragment) not in anchors:
                raise SystemExit(f"{name}: missing heading for {link}")
    blocks = re.findall(r"```sh\n(.*?)^```$", content, re.M | re.S)
    if not blocks:
        raise SystemExit(f"{name}: no shell examples found")
    for block in blocks:
        subprocess.run(["/bin/sh", "-n"], input=block, text=True, check=True)
    return blocks


if __name__ == "__main__":
    commands("docs/gx80/photo.es.md")
    if commands("docs/gx80/restart.md") != commands("docs/gx80/restart.es.md"):
        raise SystemExit("Keep warm restart checks in sync across languages")
    if commands("docs/gx80/finder.md") != commands("docs/gx80/finder.es.md"):
        raise SystemExit("Keep finder checks in sync across languages")
    commands("docs/gx80/ram.md")
    commands("docs/gx80/ram.es.md")
    if commands("docs/gx80/restoration.md") != commands("docs/gx80/restoration.es.md"):
        raise SystemExit("Keep display and webcam checks in sync across languages")
    if commands("docs/gx80/shooting.md") != commands("docs/gx80/shooting.es.md"):
        raise SystemExit("Keep shooting checks in sync across languages")
    if commands("docs/gx80/grain-timing.md") != commands("docs/gx80/grain-timing.es.md"):
        raise SystemExit("Keep grain timing checks in sync across languages")
    if commands("docs/gx80/lens.md") != commands("docs/gx80/lens.es.md"):
        raise SystemExit("Keep lens checks in sync across languages")
    build = commands("docs/gx80/build-13.md")
    spanish = commands("docs/gx80/README.es.md")
    if spanish[:len(build)] != build:
        raise SystemExit("Keep the English and Spanish 1.3 build examples in sync")
    translated = set("".join(spanish).splitlines())
    for block in commands("GX80-LAB.md"):
        for line in block.splitlines():
            if line not in translated:
                raise SystemExit(f"Simulator command missing from Spanish guide: {line}")
    print("GX80 guide links, shell syntax and translated commands agree")

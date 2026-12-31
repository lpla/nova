#!/usr/bin/env python3
"""Check or run the upstream v1.2 Unicorn suite, entirely in a throwaway build tree.
No connection, upload, download, external writes to camera or removable media.
"""
import argparse
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
import pack

ROOT=pack.ROOT
LOCAL_DATA=("NOVALUTS.BIN","THEME2UI.BIN","THEMEDCW.BIN")
# Files actually opened by the stock v1.2 scenario suite, not a firmware installer.
REQUIRED=("decrypted_v12loader/program.plaintext.bin",
          "decrypted_v12/postboot1.plaintext.bin","decrypted_v12/postboot2.plaintext.bin",
          "decrypted_v12/osdover.plaintext.bin","dumps/live_data_1d00000.bin",
          "dumps/live_heap_2100000.bin","dumps/live_3a00000.bin","dumps/gx80_mem_22m.bin",
          "tmp/dayVLOG/out/VLOGL_LIFT.GX3","tmp/dayVLOG/out/VLOGL_VGO.GX3",
          "tmp/eveMENU/natmenu_index.json")

def valid(p):
    return p.is_file() and p.stat().st_size>0

def check(build_only=False):
    missing=[]
    for tool in ["clang","ld.lld","llvm-objcopy","llvm-nm","sh"]:
        if not shutil.which(tool): missing.append(tool)
    if shutil.which("clang"):
        v=subprocess.run(["clang","--version"],capture_output=True,text=True)
        if "Apple clang" in v.stdout:
            print("Se recomienda situar primero en PATH la distribución completa de LLVM con LLD.")
        else:
            match=re.search(r"clang version (\d+)",v.stdout)
            if match and int(match.group(1))<15: missing.append("Clang 15 o posterior")
    if build_only: return missing
    if not shutil.which("gcc"): missing.append("gcc")
    for mod in ("unicorn","capstone","numpy","PIL"):
        if not importlib.util.find_spec(mod): missing.append("Python · "+("Pillow" if mod=="PIL" else mod))
    if importlib.util.find_spec("unicorn"):
        import unicorn
        if not unicorn.__version__.startswith("2."): missing.append("Unicorn 2.x")
    path=os.environ.get("GX80_ROOT","")
    if not path:
        missing.append("GX80_ROOT con el entorno privado de pruebas 1.2 del proyecto")
    else:
        for name in REQUIRED:
            if not valid(Path(path)/name): missing.append("Entorno privado · "+name)
    for name in LOCAL_DATA:
        if not valid(pack.data_file(name)): missing.append("Datos locales de NOVA · "+name)
    if valid(pack.data_file("NOVALUTS.BIN")):
        try:
            pack.read(pack.data_file("NOVALUTS.BIN"))
            if valid(ROOT/"out/fixture.bin") and pack.data_file("NOVALUTS.BIN").read_bytes()==(ROOT/"out/fixture.bin").read_bytes():
                missing.append("El escenario oficial requiere tablas reales")
        except (ValueError,OSError) as exc: missing.append(str(exc))
    return missing

def stage(work):
    for directory in ("src","sdk","tools"):
        shutil.copytree(ROOT/directory,work/directory,ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("build.sh","nova.ld","nova_payload.ld","emu.py"):
        shutil.copyfile(ROOT/name,work/name)
    # The upstream v1.2-only package already includes its generated headers.
    (work/"out").mkdir()

def run(build_only=False):
    with tempfile.TemporaryDirectory(prefix="nova-test-") as tmp:
        work=Path(tmp)/"developer"
        work.mkdir()
        stage(work)
        buildenv={k:os.environ[k] for k in ("PATH","HOME","TMPDIR","LANG","LC_ALL","LD_LIBRARY_PATH","DYLD_LIBRARY_PATH") if k in os.environ}
        buildenv.update(FLAVOUR="test",FW="12",S9="1")
        subprocess.run(["sh","build.sh"],cwd=work,env=buildenv,check=True)
        for name in ("NOVA.BIN","nova.sym","GX80LDR_nova.BIN","nova_payload.sym"):
            if not valid(work/"out/test"/name):
                raise RuntimeError("Compilación incompleta. Falta "+name)
        # Report the strictest linker boundary, which precedes the PC tools area.
        for symbol_file in ("nova.sym", "nova_payload.sym"):
            symbols={s[2]:int(s[0],16) for line in (work/"out/test"/symbol_file).read_text().splitlines()
                     if len(s:=line.split())==3 and s[2] in ("_end","__far_end")}
            print(f"{symbol_file} · margen hasta el registro de reinicio {0x90a800-symbols['_end']} bytes"
                  f" · margen de la sección FAR {0x800000-symbols['__far_end']} bytes")
        if build_only:
            print("Compilación de ensayo terminada. Los binarios temporales se eliminan al salir.")
            return 0
        for name in LOCAL_DATA:
            shutil.copyfile(pack.data_file(name),work/"out"/name)
        results=ROOT/"out"/datetime.now().strftime("unicorn-%Y%m%d-%H%M%S-%f")
        results.mkdir()
        print("Resultados locales en",results,flush=True)
        env=dict(os.environ,GX80_ROOT=str(Path(os.environ["GX80_ROOT"]).resolve()),
                 NOVA_OUT=str(work/"out/test"),PYTHONUNBUFFERED="1")
        passed=False
        with (results/"scenarios.log").open("x",encoding="utf-8") as log:
            with subprocess.Popen([sys.executable,"emu.py",str(results),"--payload"],
                     cwd=work,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                     text=True,errors="replace") as proc:
                for line in proc.stdout:
                    print(line,end="")
                    log.write(line)
                    if line.strip() in ("ALL PASS","SOME FAILED"):
                        passed=line.strip()=="ALL PASS"
                code=proc.wait()
        return 0 if code==0 and passed else 1

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--run",action="store_true",help="compilar y ejecutar Unicorn con los datos locales")
    group.add_argument("--build-only",action="store_true",help="comprobar la compilación ARM en una carpeta temporal")
    args=parser.parse_args()
    missing=check(args.build_only)
    if missing:
        print("Faltan requisitos para esta prueba")
        for item in missing: print("  ·",item)
        print("El simulador de escritorio funciona de forma independiente.")
        return 2
    if not args.run and not args.build_only:
        print("Comprobación de requisitos completa. Todavía no se ha ejecutado Unicorn.")
        return 0
    return run(args.build_only)

if __name__=="__main__":
    sys.exit(main())

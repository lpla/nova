#!/usr/bin/env python3
"""Import only the three data files used by emu.py from an authentic NOVA 1.0.0 ZIP."""
import argparse
import hashlib
import io
from pathlib import Path
import urllib.request
from zipfile import ZipFile
from arm_check import ROOT,LOCAL_DATA
import pack

URL="https://github.com/frxncyyy/nova/releases/download/v1.0.0/NOVA-1.0.0.zip"
SHA256="844a89cff973cfb0728ef96784239b20aaf9ec9bffdf9740c5217d0f8461cc8c"
SIZE=1267168

def import_data(stream):
    raw=stream.read(SIZE+1)
    if len(raw)!=SIZE or hashlib.sha256(raw).hexdigest()!=SHA256:
        raise ValueError("El archivo no coincide con la versión oficial 1.0.0.")
    data={}
    with ZipFile(io.BytesIO(raw)) as z:
        for name in LOCAL_DATA:
            entry,=[e for e in z.infolist() if Path(e.filename).name.upper()==name]
            if not 0<entry.file_size<16*1024*1024: raise ValueError(name)
            data[name]=z.read(entry)
    pack.check(data["NOVALUTS.BIN"])
    out=ROOT/"out"
    out.mkdir(exist_ok=True)
    for name,body in data.items():
        dest=out/name
        if dest.exists() and dest.read_bytes()!=body: raise ValueError("Ya existe otra copia de "+name)
    for name,body in data.items():
        if not (out/name).exists():
            with (out/name).open("xb") as f: f.write(body)
    print("Datos de NOVA importados. No se ha extraído ningún componente de arranque.")

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    arg=ap.add_mutually_exclusive_group(required=True)
    arg.add_argument("--zip",type=Path)
    arg.add_argument("--download",action="store_true",help="descargar el ZIP de la versión oficial de GitHub")
    opt=ap.parse_args()
    try:
        with (urllib.request.urlopen(URL,timeout=30) if opt.download else opt.zip.open("rb")) as source:
            import_data(source)
    except (OSError,ValueError) as exc: ap.error(str(exc))

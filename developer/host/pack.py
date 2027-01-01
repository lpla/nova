"""Read only local LUT data. Import exactly one validated NLUT file, no firmware."""
import argparse
from pathlib import Path
import struct
import zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"out/NOVALUTS.BIN"
def data_file(name):
    candidate=ROOT/"out"/name
    return candidate if candidate.is_file() else ROOT/"host/data"/name

def simulator_luts():
    """Only the simulator may fall back to generated data on a fresh checkout."""
    local = data_file("NOVALUTS.BIN")
    return local if local.is_file() else ROOT / "out/fixture.bin"

N,ROW=326,2212
SIZE=8+N*ROW

def check(data):
    if len(data)!=SIZE or struct.unpack_from("<4sHH",data)!=(b"NLUT",N,ROW):
        raise ValueError("Se necesita el paquete de 326 tablas de NOVA 1.0.0.")
    names=[]
    for i in range(N):
        start=8+ROW*i
        names.append(data[start:start+19].split(b"\0")[0])
        if max(data[start+24:start+24+2187])>63:
            raise ValueError("La tabla %d no es de 6 bits."%i)
    for name in (b"X-T3 Cl. Chrome",b"Kodak Portra 400"):
        if names.count(name)!=1:
            raise ValueError("Tabla ausente o ambigua: "+name.decode())
    return True

def read(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            files=[m for m in z.infolist() if Path(m.filename).name.upper()=="NOVALUTS.BIN"]
            if len(files)!=1 or files[0].file_size!=SIZE:
                raise ValueError("El ZIP debe contener un solo NOVALUTS.BIN de NOVA 1.0.0.")
            with z.open(files[0]) as src:
                data=src.read(SIZE+1)
    else:
        with path.open("rb") as src:
            data=src.read(SIZE+1)
    check(data)
    return data

if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archivo",type=Path)
    opt=cli.parse_args()
    try:
        data=read(opt.archivo)
        OUT.parent.mkdir(exist_ok=True)
        if OUT.exists():
            if OUT.read_bytes()!=data:
                raise ValueError("Ya existe otro paquete local. Muévelo antes de sustituirlo.")
        else:
            with OUT.open("xb") as target:
                target.write(data)
        print("Paquete validado. Vuelve a abrir el simulador para utilizarlo.")
    except (OSError,ValueError,RuntimeError,zipfile.BadZipFile) as exc:
        cli.error(str(exc))

#!/usr/bin/env python3
"""Regenerate the simulator-only Spanish extension with existing NOVA font sources."""
import argparse
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"gen"))
import mklang as m

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("noto",type=Path,help="NotoSans-Regular.ttf")
    cli.add_argument("symbols",type=Path,help="NotoSansSymbols2-Regular.ttf")
    args=cli.parse_args()
    for path in (args.noto,args.symbols):
        if not path.is_file(): cli.error(str(path))
    m.LANGS=["es"]
    m.fontlib.NOTO=m.fontlib.NOTO_SB=str(args.noto.resolve())
    m.fontlib.S9L=("F_S9L",m.fontlib.NOTO,30,1.,16)
    m.fontlib.SYM2=str(args.symbols.resolve())
    dest=ROOT/"host/data/NOVALANG.BIN"
    dest.parent.mkdir(exist_ok=True)
    sys.argv=["mklang",str(dest)]
    m.main()

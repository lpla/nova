#!/usr/bin/env python3
"""Run the ARM build of NOVA's PC simulator on Unicorn 2.x without Panasonic firmware.
The camera platform is mocked, like the native simulator. This is separate from emu.py.
"""
from pathlib import Path
import json
import os
import struct
import sys
import tempfile
from unicorn import Uc,UC_ARCH_ARM,UC_MODE_THUMB
from unicorn.arm_const import (UC_ARM_REG_R0,UC_ARM_REG_R1,UC_ARM_REG_R2,UC_ARM_REG_SP,
                              UC_ARM_REG_LR,UC_ARM_REG_PC,UC_CPU_ARM_CORTEX_A7)
import pack

OUT=pack.ROOT/"out"
# The Lab 2.1 bundled image has an older ABI. Only run this build.
IMAGE, SYMBOLS = OUT/"arm-lab.bin",OUT/"arm-lab.sym"
ABI="time look film wide tele mm lens name bound status active low open screen sel writes errors loaded rec table lut strength grain awb warm tint variant manual count".split()
KEYS={"K80000":0x80000,"H":1,"L":64,"R":32,"S":4096,"D":16,"U":8,"K100":256,"K400":0x400,"B":128,"P":2048}
SIMPLE={":tearA":(20,3),":tearB":(20,4),":text":(24,),":tearCFG":(20,1),":tearNEW":(20,2),":intact":(20,0),
        ":half":(25,1),":full":(25,3),":up":(25,0),"r1":(26,1),"r0":(26,0),
        ":grain_mismatch":(27,1),":lumix_mismatch":(27,2),
        ":modeP":(18,1),":modeA":(18,2),":modeC":(18,3),":close":(4,),":home":(5,),"M1":(7,1),"M0":(7,0),"low":(8,0),"normal":(8,1),
        ":on":(9,1),":off":(9,0),":video":(11,0),":still":(11,1),":busy":(12,0),":free":(12,1),":night":(13,),":s9lut":(13,1),":s9film":(13,2)}

class Simulator:
    def __init__(self,card,lut,low=False, *, ram=False):
        self.card=Path(card)/"NOVA.CFG"
        self.vm=Uc(UC_ARCH_ARM,UC_MODE_THUMB)
        self.vm.ctl_set_cpu_model(UC_CPU_ARM_CORTEX_A7)
        self.vm.mem_map(0x10000,0xff0000)
        image, symbols = (OUT/"ram-arm.bin", OUT/"ram-arm.sym") if ram else (IMAGE, SYMBOLS)
        self.vm.mem_write(0x10000,image.read_bytes())
        self.symbols={}
        for line in symbols.read_text().splitlines():
            fields=line.split()
            if len(fields)==3 and fields[2].startswith("lab_"):
                self.symbols[fields[2]]=int(fields[0],16)
        self.vm.mem_write(self.symbols["lab_pack"],pack.read(Path(lut)))
        language = pack.ROOT / "host/data/NOVALANG.BIN"
        self.copy("lab_lang", language.read_bytes() if language.is_file() else b"", 65536)
        self.files={"lab_cfg":self.card,"lab_new":self.card.with_suffix(".NEW"),
                    "lab_sa":self.card.with_name("NVA80A.SAV"), "lab_sb":self.card.with_name("NVA80B.SAV")}
        self.prev={}
        for name,path in self.files.items():
            raw=path.read_bytes()[:6144] if path.exists() else b""
            self.prev[name]=(path.exists(),raw)
            self.vm.mem_write(self.symbols[name+"_exists"],struct.pack("<I",path.exists()))
            self.copy(name,raw,6144)
        if os.getenv("LAB_GX3"):
            self.vm.mem_write(self.symbols["lab_gx3_mask"], struct.pack("<I", int(os.environ["LAB_GX3"])))
        self.call("lab_start",int(low))

    def copy(self,name,payload,cap):
        if len(payload)>cap: raise ValueError("Buffer too long: "+name)
        if payload: self.vm.mem_write(self.symbols[name],payload)
        self.vm.mem_write(self.symbols[name+"_size"],struct.pack("<I",len(payload)))

    def call(self,name,a=0,b=0,c=0):
        m=self.vm
        for r,v in ((UC_ARM_REG_R0,a),(UC_ARM_REG_R1,b),(UC_ARM_REG_R2,c),
                    (UC_ARM_REG_SP,0xfff000),(UC_ARM_REG_LR,0xff0001)):
            m.reg_write(r,v)
        m.emu_start(self.symbols[name]|1,0xff0000,timeout=15_000_000)
        if m.reg_read(UC_ARM_REG_PC)!=0xff0000: raise RuntimeError("ARM timeout: "+name)
        return m.reg_read(UC_ARM_REG_R0)
    def text(self,address):
        return bytes(self.vm.mem_read(address,96)).split(b"\0",1)[0].decode("utf-8","replace")
    def input(self,*args):
        if self.call("lab_input",*args)==0xffffffff: raise ValueError(str(args))
    def mount_sample(self,name,lo,hi):
        raw=name.encode("ascii")
        if not raw.strip() or len(raw)>31 or any(c<32 or c>126 for c in raw):
            raise ValueError("Invalid fixture name")
        if type(lo)!=int or type(hi)!=int or not 1<=lo<=hi<=2000:
            raise ValueError("Invalid fixture range")
        self.input(1,1 if lo!=hi else 2)
        self.vm.mem_write(self.symbols["lab_selector"],raw.ljust(32,b"\0"))
        self.input(21,lo,hi)
    def advance(self,script):
        for token in script.split():
            if token in SIMPLE: self.input(*SIMPLE[token])
            elif token in KEYS: self.input(2,KEYS[token]); self.input(0,6)
            elif token.startswith(":lens"): self.input(1,int(token[5:]))
            elif token.startswith(":dcf"): self.input(29,int(token[4:]))
            elif token.startswith(":hold"):
                bit, scans=token[5:].split(",")
                self.input(28,int(bit,16),int(scans))
            elif token.startswith("K"): self.input(2,int(token[1:],16)); self.input(0,6)
            elif token.startswith(":browse"):
                kind,index=map(int,token[7:].split(","))
                self.input(22,kind,index)
            elif token.startswith(":gx3"): self.input(23, int(token[4:]))
            elif token.startswith(":cap"): self.input(19,int(token[4:]))
            elif token.startswith(":zoom"): self.input(10,int(token[5:]))
            elif token.startswith("b"): self.input(0,int(token[1:]))
            elif token.startswith("d"):
                x,y,x1,y1,ms=map(int,token[1:].split(","))
                if not (0<=x<720 and 0<=x1<720 and 0<=y<480 and 0<=y1<480 and 80<=ms<=900):
                    raise ValueError(token)
                self.call("lab_render")
                self.input(14,x,y)
                steps=ms//16+1
                for i in range(1,steps+1):
                    self.input(15 if i%2 else 16,x+int((x1-x)*i/steps),y+int((y1-y)*i/steps))
                self.input(17,x1,y1)
                self.input(0,3)
            elif token.startswith("t"):
                x,y=map(int,token[1:].split(","))
                self.call("lab_render")  # draw the current touch targets before hit testing
                self.input(3,x,y)
                self.input(0,6)
            elif token.startswith("="):
                name=token[1:].replace("_"," ").encode("ascii")+b"\0"
                if len(name)>64: raise ValueError(token)
                self.vm.mem_write(self.symbols["lab_selector"],name)
                self.input(6)
            else: raise ValueError(token)
        self.call("lab_report")
        layout = struct.Struct("<64i")
        fields=layout.unpack(self.vm.mem_read(self.symbols["lab_state"],layout.size))
        data=dict(zip(ABI,fields))
        data.update(zip("contrast texture bound_strength differs slots save_issue".split(),fields[46:52]))
        data["preview"],data["table_sum"]=fields[44:46]
        data["original"],data["opens"]=fields[52:54]
        data["grain_type"],data["video_texture"]=data["texture"],fields[54]
        data["grain_stage"],data["lumix_stage"]=fields[55:57]
        data["effect_status"]=self.text(fields[57])
        data["paused"]=fields[58]
        data["pulses"],data["action"]=fields[59:61]
        data["chip_kind"]=fields[61]
        data["chip"]=self.text(fields[62]).replace("\n"," ")
        data["hq"]=fields[63]
        data["opacity"],data["overlay"],data["night"],data["live"]=fields[40:44]
        data["busy"],data["pending"],data["animating"]=fields[37:40]
        for k in ("film","name","bound","status"): data[k]=self.text(data[k])
        data["recent"]=[self.text(fields[29+i]) for i in range(data.pop("count"))]
        (focus, live, data["starred"], data["list"], data["lut_screen"], data["recent_hidden"],
         data["groups"], data["group_pos"]) = struct.unpack("<8i", self.vm.mem_read(self.symbols["lab_focus"], 32))
        data["focus"],data["live_name"]=self.text(focus),self.text(live)
        for i,key in enumerate(("films","luts","lut_recent")):
            row=struct.unpack("<50I",self.vm.mem_read(self.symbols["lab_lists"]+200*i,200))
            count,data[key+"_hidden"]=row[:2]
            if count>48: raise ValueError("Invalid collection length")
            data[key]=[self.text(address) for address in row[2:2+count]]
        for name,path in self.files.items():
            n=struct.unpack("<I",self.vm.mem_read(self.symbols[name+"_size"],4))[0]
            if n>6144: raise RuntimeError("Invalid config length")
            raw=bytes(self.vm.mem_read(self.symbols[name],n)) if n else b""
            present=bool(struct.unpack("<I",self.vm.mem_read(self.symbols[name+"_exists"],4))[0])
            if (present,raw)!=self.prev[name]:
                if present:
                    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as t:
                        t.write(raw)
                    os.replace(t.name,path)
                elif path.exists(): path.unlink()
                self.prev[name]=(present,raw)
        return data
    def picture(self):
        self.call("lab_render")
        return b"P6 720 480 255\n"+bytes(self.vm.mem_read(self.symbols["lab_rgb"],720*480*3))

def tests():
    with tempfile.TemporaryDirectory() as d:
        lut=pack.simulator_luts()
        sim=Simulator(d,lut)
        a=sim.advance("b3 :close :video :lens2 b45")
        assert a["look"]==0,a
        b=sim.advance(":still :lens1 b10")
        assert b["look"]==0,b
        c=sim.advance("b40 :zoom25 b34")
        assert c["mm"]==25 and c["film"]=="Classic Chrome" and c["table"]==1,c
        x=sim.advance(":lens2 b140")
        assert x["film"]=="Portra 400" and x["lut"]==48 and x["table"]==1,x
        print("ARM · vídeo excluido, detección estable, zoom a 25 mm, fijo y selección de LUT correctos")
        del sim
        sim=Simulator(d,lut,True)
        y=sim.advance("b3")
        assert y["loaded"]==1 and y["recent"]==["Portra 400","Classic Chrome"],y
        z=sim.advance(":close :lens2 b48 :home b18 M1 S b28 M1 b2")
        assert z["low"] and z["bound"]=="Portra 400",z
        px=sim.picture().split(b"\n",1)[1]
        for col in (360,552):
            values=[px[(y*720+u)*3] for y in range(149,229) for u in range(col-12,col+12)]
            assert max(values)-min(values)>32 and len(set(values))>8,col
        print("ARM · reinicio, lectura de tarjeta y carretes central y lateral correctos")
        v=sim.advance("R b18 S b40 :close b145")
        assert v["film"]=="Classic Chrome" and v["status"]=="Manual",v
        print("ARM · selección manual conservada")

if __name__=="__main__":
    if sys.argv[1:]==["--test"]:
        if not __debug__: raise RuntimeError("Las pruebas requieren Python sin optimización.")
        tests()
    elif len(sys.argv)==3 and sys.argv[1]=="--pipe":
        vm=Simulator(os.environ["LAB_CARD"],os.environ["LAB_LUT"],bool(os.getenv("LAB_LOW")))
        for line in sys.stdin:
            state=vm.advance(line)
            (Path(sys.argv[2])/"current.ppm").write_bytes(vm.picture())
            print("STATE "+json.dumps(state),flush=True)
    else: raise SystemExit("Use make unicorn or make run-arm.")

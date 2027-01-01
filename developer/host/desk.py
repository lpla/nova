#!/usr/bin/env python3
"""Local web controls. All image pixels and camera-side state originate in host/sim.c."""
from argparse import ArgumentParser
import base64
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import sys
import struct
import subprocess
import tempfile
import webbrowser
import zlib

import pack
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"out"
HOME=":home b18 M1"
SHELF=HOME+" S b28 M1 b2"
LUTS = HOME + " =Live_LUT S b26 M1 b2"
COLLECTIONS = ("films", "luts", "recent", "lut_recent")
TUNE=HOME+" t95,384 b20 =Film_by_lens b14 M1"
ACTIONS={"shelf":SHELF,"luts":LUTS,"star":"K80000 b30 M1 b3","home":HOME,"tune":TUNE,"close":":close b138",
         "left":"L b18","right":"R b18","down":"D b18","up":"U b18",
         "set":"S b40","back":"B b20","detail":"K100 b20","disp":"P b20",
         "more":"b45","zoom25":":zoom25 b15","zoom18":":zoom18 b15",
         "low":"low b12","normal":"normal b12",
         "on":":on :close b140 "+SHELF,"off":":off :close b140 "+SHELF,
         "link":TUNE+" =Link_current_film S b12",
         "unlink":TUNE+" =Unlink_lens S b12",
         "busy":":busy b3","free":":free b3",
         "save":":close b145 "+SHELF}
# Follow the exact menu path, including its normal limits and callbacks.
CONTROLS={"power":"Strength","amber":"WB_warmth","green":"WB_tint",
          "scan":"Film_variant","curve":"Tone_tuner S b21 =Contrast"}
for action,selector in CONTROLS.items():
    for suffix,key in (("down","L"),("up","R")):
        ACTIONS[action+suffix]=f"{TUNE} ={selector} {key} b18"
ACTIONS["wb"]=TUNE+" =Film_WB R b18"
for i in range(6):
    ACTIONS["lens"+str(i)]=f":close :lens{i} b140 "+SHELF

def png(frame):
    header,rgb=frame.split(b"\n",1)
    if header!=b"P6 720 480 255" or len(rgb)!=720*480*3:
        raise RuntimeError("Fotograma incompleto.")
    def chunk(tag,body):
        return struct.pack(">I",len(body))+tag+body+struct.pack(">I",zlib.crc32(tag+body))
    lines=b"".join(b"\0"+rgb[i:i+2160] for i in range(0,len(rgb),2160))
    return (b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",720,480,8,2,0,0,0))
            +chunk(b"IDAT",zlib.compress(lines,1))+chunk(b"IEND",b""))

class Desktop:
    def __init__(self,card,arm=False):
        self.arm=arm
        self.temp=tempfile.TemporaryDirectory(prefix="nova-screen-")
        self.card=Path(card).resolve()
        self.card.mkdir(exist_ok=True,parents=True)
        for f in ("NOVA.CFG","NOVA.NEW","NVA80A.SAV","NVA80B.SAV"):
            if (self.card/f).is_symlink():
                raise RuntimeError("Se necesita una tarjeta virtual sin enlaces.")
        self.pack=pack.simulator_luts()
        pack.read(self.pack)
        self.proc=None
        self.boots=0
        self.start(1)
    def start(self,lens,low=False,mm=18):
        env={k:v for k,v in os.environ.items() if not k.startswith("LAB_")}
        env.update(LAB_CARD=str(self.card),LAB_LUT=str(self.pack),LAB_DEMO="1",
                   NOVALANG=str(ROOT/"host/data/NOVALANG.BIN"))
        if low: env["LAB_LOW"]="1"
        command=([sys.executable,str(ROOT/"host/unicorn_lab.py"),"--pipe",self.temp.name]
                 if self.arm else [str(OUT/"sim"),self.temp.name,"--pipe"])
        self.proc=subprocess.Popen(command,
                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding="utf-8",
                     errors="replace",env=env,cwd=ROOT,start_new_session=True)
        self.boots+=1
        self.send("b3")
        self.restored=self.state["recent"]
        # On the first run show how both films enter Recents, through the real poll function.
        seed=":lens2 b45 " if self.state["loaded"]==0 and lens==1 else ""
        self.send(f":close :zoom{mm} "+seed+f":lens{lens} b140 "+SHELF)
    def stop(self,flush=True):
        if self.proc is None: return
        if self.proc.poll() is None:
            if flush:
                try: self.send(":close b150")
                except (OSError,RuntimeError): pass
            self.proc.stdin.close()
            try: self.proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
                self.proc.wait()
        if not self.proc.stdin.closed: self.proc.stdin.close()
        self.proc.stdout.close()
        self.proc=None
    def close(self):
        self.stop()
        self.temp.cleanup()
    def send(self,tokens):
        print(tokens,file=self.proc.stdin,flush=True)
        for line in self.proc.stdout:
            if line.startswith("STATE "):
                self.state=json.loads(line[6:])
                return
        raise RuntimeError("El proceso del simulador se ha detenido. Reinícialo.")
    def event(self,data):
        if not isinstance(data,dict) or not isinstance(data.get("action"),str): raise ValueError()
        a=data["action"]
        if a in ("recipe","forget","recall"):
            s=self.state
            if (s["busy"] or s["preview"] or s["save_issue"] or s["name"]=="-" or
                not s["active"] or (a=="recipe" and (s["live"] or not s["look"]))):
                return
            if a == "recall":
                if not s["live"] and s["bound"] != "-":
                    self.send(TUNE + " =Recall_lens_recipe S b12 :close b145 " + SHELF)
                return
            self.send(ACTIONS["link" if a=="recipe" else "unlink"])
            if ((a=="recipe" and self.state["status"]=="Linked" and not self.state["differs"])
                or (a=="forget" and self.state["bound"]=="-")):
                self.send(ACTIONS["save"])
        elif a in ("restart","cut"):
            lens,low,mm=(self.state[k] for k in ("lens","low","mm"))
            if a=="restart":
                if self.state["busy"]: return
                self.send(":close b150")
                if self.state["pending"]: return
            # EOF without another tick. This never removes or truncates the saved file.
            self.stop(flush=False)
            self.start(lens,low,mm if lens==1 else 18)
        elif a == "compare":
            if self.state["preview"]:
                self.send("K400 b16")
        elif a == "groups":
            # AF/AE has a different meaning on the film shelf.
            if self.state["lut_screen"] and not self.state["preview"] and not self.state["groups"]:
                self.send("K400 b24")
        elif a == "browse":
            kind, index = data.get("list"), data.get("index")
            if type(kind) is not int or not 0 <= kind < len(COLLECTIONS):
                raise ValueError()
            key = COLLECTIONS[kind]
            if type(index) is not int or not 0 <= index < len(self.state[key]):
                raise ValueError()
            if self.state["preview"] or self.state["groups"]:
                return
            screen = LUTS if key in ("luts", "lut_recent") else SHELF
            self.send(f"{screen} :browse{kind},{index} b24 M1 b2")
        elif a=="touch":
            x,y=data.get("x"),data.get("y")
            if type(x)!=int or type(y)!=int or not (0<=x<720 and 0<=y<480): raise ValueError()
            self.send(f"M1 t{x},{y} b32")
        elif a=="drag":
            x,y,x1,y1,ms=(data.get(k) for k in ("x","y","x1","y1","ms"))
            if not all(type(v) is int for v in (x,y,x1,y1,ms)): raise ValueError()
            if not (0<=x<720 and 0<=x1<720 and 0<=y<480 and 0<=y1<480 and 80<=ms<=900):
                raise ValueError()
            self.send(f"M1 d{x},{y},{x1},{y1},{ms} b32")
        elif a in ACTIONS:
            self.send(ACTIONS[a])
        else: raise ValueError()
    def response(self):
        picture=png((Path(self.temp.name)/"current.ppm").read_bytes())
        return json.dumps(dict(self.state, arm=self.arm, boots=self.boots, restored=self.restored,
                         fixture=self.pack.name=="fixture.bin", image=base64.b64encode(picture).decode())).encode()

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def authorized(self):
        host="127.0.0.1:%s"%self.server.server_port
        return (self.headers.get("Host")==host and
                self.headers.get("Origin","http://"+host)=="http://"+host)
    def send_data(self,mime,data):
        self.send_response(200)
        self.send_header("Content-Type",mime)
        self.send_header("Content-Length",str(len(data)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy","default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if not self.authorized(): return self.send_error(403)
        if self.path=="/": return self.send_data("text/html; charset=utf-8",Path(__file__).with_name("desk.html").read_bytes())
        if self.path=="/state": return self.send_data("application/json",self.server.app.response())
        self.send_error(404)
    def do_POST(self):
        if not self.authorized(): return self.send_error(403)
        if self.path!="/event": return self.send_error(404)
        if self.headers.get_content_type()!="application/json": return self.send_error(415)
        try:
            n=int(self.headers.get("Content-Length",0))
            if not 0<n<=200: raise ValueError()
            self.server.app.event(json.loads(self.rfile.read(n)))
            self.send_data("application/json",self.server.app.response())
        except (ValueError,TypeError):
            self.send_error(400)
        except (OSError,RuntimeError):
            self.send_error(503)
    def setup(self):
        super().setup()
        self.connection.settimeout(1)

def main():
    parser=ArgumentParser()
    parser.add_argument("--arm",action="store_true",help="ejecutar el simulador ARM con Unicorn")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--port",default=0,type=int)
    parser.add_argument("--temporary",action="store_true",help="tarjeta efímera e independiente")
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="nova-test-") as tmp, HTTPServer(("127.0.0.1",args.port),Handler) as server:
        app=server.app=Desktop(Path(tmp) if args.temporary else OUT/("card-arm" if args.arm else "card-mac"),arm=args.arm)
        try:
            url="http://127.0.0.1:%s/"%server.server_port
            print(url,flush=True)
            print("Ctrl+C guarda la sesión y cierra el laboratorio.",flush=True)
            if not args.no_browser: webbrowser.open(url)
            server.serve_forever()
        except KeyboardInterrupt: pass
        finally: app.close()

if __name__=="__main__":
    main()

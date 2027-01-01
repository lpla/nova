"""Same UI paths and framebuffer assertions in the native build and Unicorn.
No camera, firmware, network access, third-party image reader or personal config.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from pack import simulator_luts

ROOT=Path(__file__).resolve().parents[1]
PACK=simulator_luts()
LANG=ROOT/"host/data/NOVALANG.BIN"
ARM=bool(os.getenv("NOVA_TEST_ARM"))
BIN=(ROOT/os.environ.get("LAB_BIN","out/sim")).resolve()
PORTRA="Portra 400"
CHROME="Classic Chrome"

class Regression(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="nova regression ")
        self.addCleanup(tmp.cleanup)
        self.card=Path(tmp.name)
        env={k:v for k,v in os.environ.items() if not k.startswith("LAB_")}
        env.update(LAB_CARD=tmp.name,LAB_LUT=str(PACK),NOVALANG=str(LANG),LAB_DEMO="1")
        cmd=([sys.executable,"host/unicorn_lab.py","--pipe",tmp.name] if ARM
             else [str(BIN),tmp.name,"--pipe"])
        self.cmd,self.env=cmd,env
        self.proc=subprocess.Popen(cmd,cwd=ROOT,env=env,text=True,stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE,encoding="utf-8")
        self.addCleanup(self.finish)

    def finish(self):
        self.proc.stdin.close()
        self.proc.stdout.close()
        try:
            self.assertEqual(self.proc.wait(timeout=8),0)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            self.fail("Simulator did not exit")

    def step(self,script):
        print(script,file=self.proc.stdin,flush=True)
        for line in self.proc.stdout:
            if line.startswith("STATE "):
                raw=(self.card/"current.ppm").read_bytes()
                h,self.pixels=raw.split(b"\n",1)
                self.assertEqual(h,b"P6 720 480 255")
                self.assertEqual(len(self.pixels),720*480*3)
                return json.loads(line[6:])
        self.fail("Missing simulator state")

    def crop(self,x,y,w,h):
        return b"".join(self.pixels[2160*j+x*3:2160*j+(x+w)*3] for j in range(y,y+h))

    def test_override_while_identifying_lens(self):
        # The new lens has been sampled but has not reached the debounce interval.
        a=self.step("b3 :close :lens1 b45 :lens2 b9")
        b=self.step(":home b15 S b23 =Gold_200 S b40 :close b110")
        self.assertEqual((b["film"],b["status"],b["name"],b["bound"]),
                         ("Gold 200","Manual","SIM PRIME",PORTRA))
        self.assertEqual(b["recent"],["Gold 200",CHROME])
        self.assertEqual((a["name"],a["bound"],a["status"]),("-","-","Waiting"))
        self.assertEqual(self.step(":lens1 b46")["film"],CHROME)
        self.assertEqual(self.step(":lens2 b46")["film"],PORTRA)

    def test_same_lens_returns_after_gap(self):
        initial=self.step("b3 :close :lens1 b145")
        missing=self.step(":lens0 b16")
        waiting=self.step(":lens1 b9")
        restored=self.step("b140")
        self.assertEqual((missing["name"],missing["status"]),("-","No lens"))
        self.assertEqual((restored["name"],restored["status"]),("SIM ZOOM","Applied"))
        self.assertEqual((waiting["name"],waiting["status"]),("-","Waiting"))
        for k in ("film","recent","manual","table_sum","writes"):
            self.assertEqual(initial[k],restored[k],k)

    def test_manual_survives_gap_and_false_candidate(self):
        manual=self.step("b3 :close :lens1 b48 :home b15 S b23 =Gold_200 S b40 :close b150")
        self.assertEqual((manual["film"],manual["status"]),("Gold 200","Manual"))
        for cmd in (":lens0 b15 :lens1 b60",":lens2 b9 :lens1 b60"):
            again=self.step(cmd)
            self.assertEqual((again["status"],again["name"],again["bound"]),
                             ("Manual","SIM ZOOM",CHROME))
            for k in ("film","recent","manual","table_sum","writes"):
                self.assertEqual(manual[k],again[k],k)
        self.assertEqual(self.step(":lens2 b60")["film"],PORTRA)

    def test_same_unassigned_lens_returns_after_gap(self):
        s=self.step("b3 :close :lens3 b45 :lens0 b15 :lens3 b60")
        self.assertEqual((s["status"],s["name"],s["look"],s["recent"]),
                         ("Unassigned","SIM OTHER",0,[]))

    def test_camera_style_no_fake_loading(self):
        s=self.step("b5 S b20 =Camera_style b16 S b2 R b22")
        self.assertEqual((s["screen"],s["sel"],s["look"],s["recent"]),(258,1,0,[]))
        s=self.step("=Portra_400 S b44 =Camera_style S b2 R b22")
        self.assertEqual((s["sel"],s["look"],s["recent"]),(1,0,[PORTRA]))

    def test_detail_strength_round_trip(self):
        def sample(script,expected):
            s=self.step(script)
            self.assertEqual((s["screen"],s["strength"],s["film"]),(515,expected,PORTRA))
            return self.crop(512,244,173,94),self.crop(40,340,220,86)
        hi=sample("b5 S b20 =Portra_400 S b44 K100 b34",80)
        lo=sample("D S b20 =Strength "+"L "*8+"b14 B b34",0)
        self.assertNotEqual(hi[0],lo[0],"stale colour chart")
        self.assertNotEqual(hi[1],lo[1],"stale tone curve")
        # Each pair of rows in the chart is identical with the LUT mixed to zero.
        for j in range(24):
            x,y=512+(j%6)*29,244+(j//6)*24
            self.assertTrue(self.crop(x,y,27,11)==self.crop(x,y+11,27,11),f"cell {j}")
        back=sample("D S b20 =Strength "+"R "*8+"b14 B b34",80)
        self.assertTrue(back==hi,"did not restore the original chart and curve")

    def test_idle_then_live_and_detail(self):
        for cmd in ["b55","S b55","=Portra_400 S b55","K100 b55"]:
            self.assertFalse(self.step(cmd)["animating"],cmd)
        self.assertTrue(self.step(":home b25 =Live_LUT S")["animating"])
        self.assertFalse(self.step("b55")["animating"])
        self.assertFalse(self.step("B b55")["animating"])

    def test_tab_edges_and_navigation(self):
        s=self.step(":close :lens2 b45 :home b20 S b25 M1 b12 t212,52 b28")
        self.assertEqual((s["screen"],s["sel"]),(258,7))
        s=self.step("t108,52 b28")
        self.assertEqual((s["screen"],s["sel"]),(258,0))
        self.assertEqual(self.step("S b40")["look"],0)  # RECENT held Portra
        self.assertEqual(self.step("M1 b12 t622,52 b28")["screen"],258)
        self.assertEqual(self.step("t48,24 b28")["screen"],0)
        self.assertEqual(self.step("S b25 M1 b12 t681,24 b28")["open"],0)

    def test_full_hint_strip(self):
        self.step(":close :lens2 b45 :home b20 S b25 M0 b12")
        # The final hint ends at x=691 in Spanish and x=664 in stock English.
        # Keep the right margin clear and check the last word in both layouts.
        def bright(x,w): return max(self.crop(x,449,w,23))
        self.assertLess(bright(700,20),80)
        self.assertGreater(bright(670 if LANG.is_file() else 643,22),80)

    def test_lut_failure_preserves_film_and_recent(self):
        s=self.step("b5 S b25 =Classic_Chrome S b42")
        self.assertEqual((s["film"],s["recent"],s["table"]),(CHROME,[CHROME],1))
        s=self.step(":busy =Portra_400 S b42")
        self.assertEqual((s["film"],s["recent"],s["table"]),(CHROME,[CHROME],1))
        s=self.step(":free S b46")
        self.assertEqual((s["film"],s["recent"],s["table"]),(PORTRA,[PORTRA,CHROME],1))

    def test_lut_failure_from_detail(self):
        s=self.step("b5 S b25 =Classic_Chrome S b42 =Portra_400 K100 b28 :busy S b30")
        self.assertEqual((s["film"],s["recent"],s["table"]),(CHROME,[CHROME],1))
        s=self.step(":free S b30")
        self.assertEqual((s["film"],s["table"]),(PORTRA,1))

    def test_issue31_opacity_after_restart(self):
        s=self.step("b10 =Live_LUT S b20 D L L L b20 D D D D S b30 :close b145")
        self.assertEqual((s["opacity"],s["strength"],s["live"],s["table"]),(70,80,3,1))
        saved=self.card/"NOVA.CFG"
        raw=saved.read_bytes()
        self.assertIn(b"\nlut_strength=70\n",raw)
        # Each read is a new process. Also test legacy, invalid and endpoint values.
        sums={}
        for value,want in [(b"70",70),(b"0",0),(b"100",100),(b"101",100),(b"-9",100),(b"12x",100),(None,100)]:
            data=raw.replace(b"lut_strength=70\n",b"lut_strength="+value+b"\n" if value else b"")
            saved.write_bytes(data)
            r=subprocess.run(self.cmd,cwd=ROOT,env=self.env,text=True,input="b55\n",
                             capture_output=True,check=True,timeout=30)
            x=next(json.loads(l[6:]) for l in r.stdout.splitlines() if l.startswith("STATE "))
            self.assertEqual((x["opacity"],x["strength"],x["live"],x["loaded"]),(want,80,3,1),value)
            self.assertEqual(saved.read_bytes(),data)
            self.assertEqual(x["table"],1)
            if want in sums: self.assertEqual(sums[want],x["table_sum"])
            sums[want]=x["table_sum"]
        self.assertEqual(s["table_sum"],sums[70])
        self.assertEqual(len(set(sums.values())),3)
        saved.write_bytes(raw)

    def test_issue32_strength_line_inside_card(self):
        for name in ("Portra_400","Classic_Chrome","Gold_200"):
            self.step(":home b20 S b22 ="+name+" S b45 :home b35")
            # Grey, antialiased letters are counted independently of the yellow frame.
            def lines():
                rows=[]
                for y in range(310,346):
                    strip=self.crop(38,y,160,1)
                    if sum(min(strip[i:i+3])>72 for i in range(0,len(strip),3))>5: rows.append(y)
                return rows
            focused=lines()
            self.assertTrue(len(focused)>=9 and max(focused)<334,(name,focused))
            self.step("R b32")
            self.assertEqual(lines(),focused)

    def test_pr44_long_list_wrap(self):
        self.step("b10 =Live_LUT S b32")
        for _ in range(2):
            end=self.step("U b92")
            self.assertGreater(end["sel"],320)
            self.assertFalse(end["animating"])
            home=self.step("D b92")
            self.assertEqual((home["sel"],home["animating"]),(0,0))

    def test_pr67_s9_night_subpage(self):
        self.assertEqual(self.step("b5 :night b12 S b20")["overlay"],6)
        for expected in [1,0,1,0]:
            self.assertEqual(self.step("S b20")["overlay"],1)
            s=self.step(("U" if expected else "D")+" S b20")
            self.assertEqual((s["night"],s["overlay"]),(expected,6))

    def test_preview_cancel_restores_variant_even_if_card_unavailable(self):
        before=self.step("b5 S b20 =Portra_400 S b44 K100 b22 D S b20 =Film_variant R R b20 B B b30")
        self.assertEqual((before["variant"],before["film"]),(2,PORTRA))
        trial=self.step("=Classic_Chrome P b15")
        self.assertEqual((trial["film"],trial["preview"],trial["recent"]),(CHROME,1,[PORTRA]))
        self.assertNotEqual(before["table_sum"],trial["table_sum"])
        self.assertEqual(self.step("R b14")["recent"],[PORTRA])
        after=self.step(":busy B b34")
        for key in ["variant","look","recent","table_sum","table","status","manual","grain","live","preview"]:
            self.assertEqual(after[key],before[key],key)

    def test_preview_only_commit_last(self):
        self.step("b5 S b22 =Portra_400 S b44 =Classic_Chrome P b12")
        s=self.step("R R b22")
        self.assertTrue(s["preview"])
        self.assertEqual(s["recent"],[PORTRA])
        end=self.step("S b42")
        self.assertEqual((end["film"],end["table_sum"],end["preview"]),(s["film"],s["table_sum"],0))
        self.assertEqual(end["recent"],[s["film"],PORTRA])
        self.assertEqual(end["status"],"Manual")

    def test_preview_touch_and_failure(self):
        s=self.step("b5 S b22 =Portra_400 S b44 =Classic_Chrome M1 b22 :busy t630,447 b18")
        self.assertEqual((s["film"],s["preview"]),(PORTRA,0))
        s=self.step(":free t630,447 b24")
        self.assertEqual((s["film"],s["preview"]),(CHROME,1))
        s=self.step(":busy t660,426 b12")
        self.assertEqual((s["film"],s["sel"]),(CHROME,9))
        s=self.step("t300,200 b20")
        self.assertEqual((s["film"],s["recent"],s["preview"]),(PORTRA,[PORTRA],0))
        s=self.step(":free t630,447 b24 t360,426 b24")
        self.assertEqual((s["film"],s["recent"],s["preview"]),(CHROME,[CHROME,PORTRA],0))

    def test_preview_menu_close_does_not_override_lens(self):
        old=self.step(":close :lens2 b145 :home b20 S b25")
        saved=(self.card/"NOVA.CFG").read_bytes()
        s=self.step("=Classic_Chrome P b30 :close b140")
        for k in ("recent","bound","look","table_sum","manual","status","preview"):
            self.assertEqual(s[k],old[k],k)
        self.assertEqual(saved,(self.card/"NOVA.CFG").read_bytes())
        self.assertEqual(self.step(":lens1 b75")["film"],CHROME)

    def test_preview_buffers_are_reloaded(self):
        self.step("b8 S b20 =Portra_400 S b44 K100 b40")
        chart=self.crop(512,244,173,94)
        self.step("B b25 =Classic_Chrome P b15 B b24 =Portra_400 K100 b40")
        self.assertTrue(chart==self.crop(512,244,173,94))
        self.step("B b25 =Classic_Chrome K100 b40")
        other=self.crop(512,244,173,94)
        self.step("B b25 =Portra_400 :busy K100 b40")
        self.assertNotEqual(chart,self.crop(512,244,173,94))
        self.step("B b25 :free K100 b40")
        self.assertTrue(chart==self.crop(512,244,173,94) and chart!=other)

    def test_swipe_does_not_load_or_save(self):
        before=self.step(":close :lens2 b45 :lens1 b145 :home b20 S b25 M1 b12")
        self.assertEqual((before["sel"],before["recent"]),(0,[CHROME,PORTRA]))
        for gesture,index in (("d470,180,255,180,240",1),("d250,180,475,180,240",0)):
            after=self.step(gesture+" b32")
            self.assertEqual((after["screen"],after["sel"]),(258,index))
            for k in ("table_sum","film","recent","writes"):
                self.assertEqual(before[k],after[k],k)

    def test_preview_keeps_composed_lut(self):
        before=self.step("b10 =Live_LUT S b20 D L L L D D D D S b35 :home b22 S b25 =Portra_400 S b42")
        self.assertEqual((before["live"],before["opacity"],before["table"]),(3,70,1))
        trial=self.step("=Classic_Chrome P b22")
        self.assertNotEqual(before["table_sum"],trial["table_sum"])
        after=self.step(":busy P b30")
        for k in ("film","live","opacity","recent","table_sum","table","preview"):
            self.assertEqual(before[k],after[k],k)

if __name__=="__main__":
    unittest.main(verbosity=2)

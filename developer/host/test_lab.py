"""Black-box regressions against the real C menu, renderer, mixer and config path."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from pack import data_file

ROOT = Path(__file__).resolve().parents[1]
BIN = (ROOT / os.environ.get("LAB_BIN","out/sim")).resolve()
PACK = ROOT / "out/fixture.bin"
NOVA_100_LUT_SHA256 = "bd14acf9eec5be24b6e6ba1f49c0d7b253ea66fe0b229aa640fe01d9875343a8"
LANG = ROOT / "host/data/NOVALANG.BIN"
CHROME, PORTRA = "Classic Chrome", "Portra 400"

class Lab(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="nova test ")
        self.addCleanup(tmp.cleanup)
        self.card = Path(tmp.name)
        self.cfg = self.card / "NOVA.CFG"
        self.pack = PACK

    def play(self, script, demo=True, **extra):
        env = {k:v for k,v in os.environ.items() if not k.startswith("LAB_")}
        env.update(LAB_CARD=str(self.card), LAB_LUT=str(self.pack), NOVALANG=str(LANG))
        if demo:
            env["LAB_DEMO"]="1"
        env.update(extra)
        p=subprocess.run([str(BIN),str(self.card), "b3 "+script+" :state"],
                         cwd=ROOT,env=env,capture_output=True,timeout=45)
        self.assertEqual(p.returncode,0,p.stderr.decode(errors="replace")[-2600:])
        return [json.loads(l[6:]) for l in p.stdout.splitlines() if l.startswith(b"STATE ")]

    def test_zoom_prime_and_mixer(self):
        z, z25, p = self.play(":close :lens1 b42 :state :zoom25 b50 :state :lens2 b50")
        self.assertEqual([(s["film"],s["lut"],s["mm"]) for s in (z,z25,p)],
                         [(CHROME,276,18),(CHROME,276,25),(PORTRA,48,25)])
        for s in (z,z25,p):
            self.assertEqual([s[k] for k in ("strength","awb","warm","tint","variant","grain","table","manual")],
                             [80,1,0,0,0,1,1,0])
        self.assertEqual(p["recent"],[PORTRA,CHROME])

    def test_original_lut_pack(self):
        # Follow the simulator's lookup order, including host/pack.py imports.
        self.pack = data_file("NOVALUTS.BIN")
        if not self.pack.is_file():
            self.skipTest("Optional original data not installed")
        if hashlib.sha256(self.pack.read_bytes()).hexdigest() != NOVA_100_LUT_SHA256:
            self.skipTest("Selected pack differs from the original NOVA 1.0.0 LUTs")
        z,p=self.play(":close :lens1 b50 :state :lens2 b50")
        self.assertEqual([(v["film"],v["lut"],v["table"]) for v in (z,p)],
                         [(CHROME,276,1),(PORTRA,48,1)])

    def test_dwell_and_no_lens(self):
        a,b,c=self.play(":close :lens2 b12 :lens1 b12 :lens0 b38 :state :lens2 b12 :state b26")
        self.assertEqual([a["look"],b["look"],c["look"]],[0,0,4])
        self.assertEqual(c["recent"],[PORTRA])

    def test_model_and_range_required(self):
        a,b=self.play(":close :lens3 b45 :state :lens4 b50")
        self.assertEqual([a["status"], b["status"]],["Unassigned"]*2)
        self.assertEqual(a["recent"]+b["recent"],[])

    def test_menu_shutter_busy_record_video(self):
        states=self.play(":lens2 b55 :state :close :video b56 :state :still r1 b45 :state "
                         "r0 :busy b42 :state :free :half b55 :state :up b45 :state b150")
        self.assertEqual([s["look"] for s in states],[0]*6+[4])

    def test_mode_change_and_custom_dial_do_not_apply(self):
        c,changing,a=self.play(":close :modeC :lens1 b46 :state :switch b46 :state :modeA :lens2 b46")
        self.assertEqual([x["look"] for x in (c,changing,a)],[0,0,4])

    def test_manual_real_shelf_beats_auto(self):
        m,a = self.play(":close :lens1 b45 :home b15 S b23 =Portra_400 S b40 :close b110 :state :lens2 b40 :lens1 b115")
        self.assertEqual((m["film"],m["status"],m["manual"]),(PORTRA,"Manual",4))
        self.assertEqual((a["film"],a["manual"]),(CHROME,4))
        self.assertEqual(self.play(":lens0 :close b45")[0]["film"],PORTRA)

    def test_disable_and_rearm(self):
        off,re=self.play(":off :close :lens2 b44 :state :on b44")
        self.assertEqual([off["look"],re["look"]],[0,4])

    def test_unknown_stays_manual(self):
        a=self.play(":close :lens1 b45 :manual2 :lens3 b45")[0]
        self.assertEqual((a["look"],a["status"]),(2,"Unassigned"))

    def test_bind_unlink_from_real_menu(self):
        a=self.play(":close :lens3 b45 :home b16 S b24 =Portra_400 S b42 :home b16 "
                    "M1 t95,384 b20 =Link_current_film S b12 :close b125")[0]
        self.assertEqual(a["bound"],PORTRA)
        b,c=self.play(":close :lens1 b50 :lens3 b48 :state :home b20 M1 t95,384 b22 "
                      "=Unlink_lens S b12 :close b130")
        self.assertEqual((b["film"],b["status"]),(PORTRA,"Applied"))
        self.assertEqual(c["bound"],"-")
        self.assertEqual(self.play(":close :lens3 b50")[0]["bound"],"-")

    def test_process_restart_and_deferred_writes(self):
        a,b,c=self.play(":lens2 b40 :state :close :lens1 b40 :lens2 b140 :state b150")
        self.assertEqual(a["writes"],0)
        self.assertEqual((b["writes"],c["writes"],c["errors"]),(1,1,0))
        cold,zoom=self.play(":state :close :lens1 b55",demo=False)
        self.assertEqual((cold["loaded"],cold["recent"],cold["look"]),(1,[PORTRA,CHROME],0))
        self.assertEqual((zoom["bound"],zoom["film"],zoom["recent"]),(CHROME,CHROME,[CHROME,PORTRA]))

    def test_manual_recents_eight_unique(self):
        a,b=self.play(" ".join(":manual%d" % i for i in range(1,11))+
                      " :state :manual4 :manual4 :close b125",demo=False)
        self.assertEqual(len(set(a["recent"])),8)
        self.assertEqual(b["recent"],[PORTRA]+[r for r in a["recent"] if r!=PORTRA])
        self.assertEqual(self.play("b5",demo=False)[0]["recent"],b["recent"])

    def test_live_lut_exclusion(self):
        s=self.play(":close :live :lens2 b75")[0]
        self.assertEqual((s["look"],s["status"]),(0,"Live LUT active"))

    def test_readonly_does_not_destroy_last_good_file(self):
        self.play(":close :lens2 b145")
        old=self.cfg.read_bytes()
        s=self.play(":close :lens1 b148",LAB_READONLY="1")[0]
        self.assertGreater(s["errors"],0)
        self.assertEqual(self.cfg.read_bytes(),old)

    def test_damaged_and_recovery(self):
        self.play(":close :lens2 b140")
        backup=self.cfg.with_suffix(".NEW")
        self.cfg.replace(backup)
        self.cfg.write_bytes(backup.read_bytes()[:-10])
        a=self.play("b2",False)[0]
        self.assertEqual((a["loaded"],a["recent"]),(2,[PORTRA]))
        backup.unlink()
        b=self.play("b2",False)[0]
        self.assertEqual([b["loaded"],b["active"],b["recent"]],[-1,0,[]])

    def test_invalid_key_duplicates_and_old_cfg(self):
        self.cfg.write_text("look=4\nlook_strength=75\n")
        a=self.play("b2",False)[0]
        self.assertEqual([a["recent"],a["active"],a["strength"]],[[PORTRA],0,75])
        self.cfg.write_text("look=0\nrecent4=99999999999999999999999\nrecent7=9\nlens_auto=1\n"
                  "lens0=v1,174653391,25,25,53494D205052494D45\nlens1=v1,197831194,25,25,53494D205052494D45\n"
                  "lens2=v1,197831194,12,32,53494D205A4F4F4\nlens3=v1,197831194,12,32,"+"41"*65+"\n")
        b,c=self.play(":close :lens2 b55 :state :lens1 b55",False)
        self.assertEqual([b["recent"],c["recent"]],[[],[]])

    def test_damaged_table_keeps_previous_colour(self):
        self.pack=self.card/"bad-node.bin"
        data=bytearray(PACK.read_bytes())
        data[8+48*2212+24+2186]=127
        self.pack.write_bytes(data)
        a,b=self.play(":close :lens1 b50 :state :lens2 b50")
        self.assertEqual((b["film"],b["status"],b["table"],b["recent"]),
                         (a["film"],"Film unavailable",1,[CHROME]))

    def test_missing_file(self):
        self.pack=self.card/"missing.bin"
        s=self.play(":close :lens2 b45")[0]
        self.assertEqual((s["status"],s["look"]),("Film unavailable",0))

    def test_lookup_reordered_and_ambiguous_pack(self):
        self.pack=self.card/"altered.bin"
        data=bytearray(PACK.read_bytes())
        a,b=8+48*2212,8+276*2212
        data[a:a+2212],data[b:b+2212]=data[b:b+2212],data[a:a+2212]
        self.pack.write_bytes(data)
        s=self.play(":close :lens2 b47")[0]
        self.assertEqual((s["film"],s["lut"]), (PORTRA,276))
        data[a:a+20]=data[b:b+20]
        self.pack.write_bytes(data)
        s=self.play(":close :lens2 b47")[0]
        self.assertEqual((s["look"],s["status"]),(0,"Film unavailable"))

    def test_five_visible_even_on_lease_failure(self):
        recipe=":manual1 :manual2 :manual3 :manual4 :manual5 :manual6 b10 S b26 R R R b20 "
        a,b,c=self.play(recipe+"!full :state low !small :state normal !again")
        d=self.play(recipe+"!fail",LAB_NO_LEASE="1")[0]
        self.assertEqual([s["low"] for s in (a,b,c,d)],[0,1,0,1])
        for name in ("full","small","again","fail"):
            hdr,px=(self.card/(name+".ppm")).read_bytes().split(b"\n",1)
            self.assertEqual(hdr,b"P6 720 480 255")
            # Sample the label on each cylinder, avoiding shelf titles and blank ground.
            for x in (45,168,360,552,674):
                values=[px[(y*720+u)*3] for y in range(149,229) for u in range(x-12,x+12)]
                self.assertGreater(max(values)-min(values),32,(name,x))
                self.assertGreater(len(set(values)),8,(name,x))

    def test_disabled_default_and_reset(self):
        s=self.play(":close :lens1 b50",False)[0]
        self.assertEqual([s["active"],s["look"]],[0,0])
        self.play(":demo :close :lens2 b135")
        a=self.play(":reset b2",False)[0]
        self.assertEqual([a["active"],a["recent"]],[0,[]])
        self.assertFalse(self.cfg.exists())

if __name__=="__main__":
    unittest.main(verbosity=2)

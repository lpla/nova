"""Fresh virtual cards. Same UI commands on the Mac and inside Unicorn."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from desk import TUNE
from pack import simulator_luts

ROOT=Path(__file__).resolve().parents[1]
PACK=simulator_luts()
ARM=bool(os.getenv("NOVA_TEST_ARM"))
BIN=(ROOT/os.environ.get("LAB_BIN","out/sim")).resolve()
PORTRA,CHROME="Portra 400","Classic Chrome"
LINK=" =Link_current_film S b12 :close b145"
RECALL = TUNE + " =Recall_lens_recipe S b12"
Z=":close :modeP :lens1 b145"
P=":close :modeA :lens2 b145"
MANUAL=":home b15 S b23 =Portra_400 S b44 K100 b34 D S b20 =Strength L L b14 B b34 :close b155"
FIELDS="film strength variant awb warm tint contrast grain texture".split()
DETAIL="name film strength variant awb warm tint contrast grain texture status bound bound_strength differs loaded errors table_sum recent manual slots".split()

def boot(card,*commands,pack=PACK,gx3=0):
    env={k:v for k,v in os.environ.items() if not k.startswith("LAB_")}
    env.update(LAB_CARD=str(card),LAB_LUT=str(pack),NOVALANG=str(ROOT/"host/data/NOVALANG.BIN"),LAB_DEMO="1")
    if gx3: env["LAB_GX3"] = str(gx3)
    cmd=([sys.executable,"host/unicorn_lab.py","--pipe",str(card)] if ARM else [str(BIN),str(card),"--pipe"])
    result=subprocess.run(cmd,cwd=ROOT,env=env,input="b3 "+"\n".join(commands)+"\n",
                          capture_output=True,text=True,timeout=60)
    if result.returncode:
        raise RuntimeError(result.stderr[-1200:] or result.stdout[-500:])
    states=[json.loads(row[6:]) for row in result.stdout.splitlines() if row.startswith("STATE ")]
    if len(states)!=len(commands): raise AssertionError((commands,states))
    return states

def replay(card):
    seq=boot(card,":close :modeP :lens1 b46",MANUAL,":modeA :lens2 b155",":modeP :lens1 b155")
    seq+=boot(card,":close :modeA :lens2 b155")
    return [{k:s[k] for k in DETAIL} for s in seq]

def example(card):
    seq=boot(card,Z,":zoom25 b25",P,TUNE+" =Strength L =WB_warmth R b16",
             "=Link_current_film S b12 :close b145",Z,P)
    seq+=boot(card,P,Z)
    return [{k:s[k] for k in DETAIL} for s in seq]

def change(raw,fn):
    # Recompute the section sum independently to exercise semantic checks.
    i=raw.index(b"lens_auto=")
    j=raw.index(b"recipe_check=",i)
    body=fn(raw[i:j])
    h=37
    for ch in body: h=(h*33+ch)&0xfffffff
    return raw[:i]+body+b"recipe_check="+str(h).encode()+raw[raw.index(b"\n",j):]

def read(s):
    return tuple(s[k] for k in FIELDS)

class Recipes(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="nova recipe ")
        self.addCleanup(tmp.cleanup)
        self.card=Path(tmp.name)
        self.cfg=self.card/"NOVA.CFG"
        self.new=self.card/"NOVA.NEW"

    def run_card(self,*args,**kw):
        return boot(self.card,*args,**kw)

    def test_exact_five_state_regression(self):
        seq=replay(self.card)
        self.assertEqual([(s["film"],s["strength"]) for s in seq],
                         [(CHROME,80),(PORTRA,60),(PORTRA,80),(CHROME,80),(PORTRA,80)])
        self.assertEqual(seq[-1]["loaded"],1)
        self.assertEqual(seq[0]["table_sum"],seq[3]["table_sum"])
        self.assertEqual(seq[2]["table_sum"],seq[4]["table_sum"])
        self.assertNotEqual(seq[1]["table_sum"],seq[2]["table_sum"])
        self.assertEqual([s["errors"] for s in seq],[0]*5)

    def test_explicit_update_and_zoom_at_25(self):
        seq=example(self.card)
        self.assertEqual([s["strength"] for s in seq],[80,80,80,70,70,80,70,70,80])
        self.assertEqual([s["warm"] for s in seq],[0,0,0,1,1,0,1,1,0])
        self.assertEqual([s["differs"] for s in seq],[0,0,0,1,0,0,0,0,0])
        self.assertEqual([s["bound_strength"] for s in seq],[80,80,80,80,70,80,70,70,80])
        self.assertEqual(seq[0]["table_sum"],seq[1]["table_sum"])
        self.assertEqual(seq[4]["table_sum"],seq[7]["table_sum"])

    @unittest.skipUnless(ARM, "Exact model strings use the ARM simulator's mount_sample")
    def test_gx80_models_at_25_mm_after_restart(self):
        from lens_samples import PRIME_25, ZOOM_12_32
        from unicorn_lab import Simulator

        # No demo bindings. Link each model through the menu on a temporary card.
        self.cfg.write_text("look=0\nlook_strength=80\ngrain=1\nlang=5\nlens_auto=1\n")
        sim = Simulator(self.card, PACK)
        sim.advance("b3 :close")
        tables = {}
        for lens, film in ((ZOOM_12_32, CHROME), (PRIME_25, PORTRA)):
            sim.mount_sample(*lens)
            self.assertEqual(sim.advance(":modeP b55")["status"], "Unassigned")
            select = ":home b15 S b23 =" + film.replace(" ", "_") + " S b44 "
            state = sim.advance(select + TUNE + LINK)
            self.assertEqual((state["status"], state["bound"]), ("Linked", film))
            tables[lens] = state["table_sum"]
        self.assertNotEqual(tables[ZOOM_12_32], tables[PRIME_25])

        for lens, film in ((ZOOM_12_32, CHROME), (PRIME_25, PORTRA), (ZOOM_12_32, CHROME)):
            sim = Simulator(self.card, PACK)
            sim.advance("b3 :close")
            sim.mount_sample(*lens)
            state = sim.advance(":modeP :zoom25 b145")
            self.assertEqual((state["name"], state["wide"], state["tele"]), lens)
            self.assertEqual((state["film"], state["table_sum"], state["status"]),
                             (film, tables[lens], "Applied"))
            self.assertEqual((state["slots"], state["grain"], state["errors"]), (2, 1, 0))

        # The two spaces survive saving. A partial match must leave the colour alone.
        name, wide, tele = ZOOM_12_32
        for partial in ((name.rstrip(), wide, tele), (name, 25, 25)):
            sim.mount_sample(*partial)
            state = sim.advance("b145")
            self.assertEqual((state["status"], state["bound"], state["table_sum"]),
                             ("Unassigned", "-", tables[ZOOM_12_32]))

    def test_confirmed_lut_preserves_visible_recipe_and_manual_film(self):
        manual = ":home b18 S b26 =Gold_200 S b40 :close b145"
        tune = TUNE + " =Strength L L =WB_warmth R :close b145"
        lut = ":home b18 =Live_LUT S b26 =Sepia S b32 =Opacity L L :close b145"
        gold, prime, before = self.run_card(Z + " " + manual, P + " " + tune, lut)
        self.assertEqual((gold["film"], prime["film"], before["opacity"]), ("Gold 200", PORTRA, 80))
        saved = self.cfg.read_bytes()
        self.assertIn(b"lens_colour=v1,", saved)
        self.assertIn(f"\nlook={gold['look']}\n".encode(), saved)
        same, other, off, recalled = self.run_card(
            P, Z, ":home b18 =Live_LUT S b26 =Off S b22 :close b145", RECALL + " :close b145")
        for state in (same, other):
            self.assertEqual(read(state), read(prime))
            self.assertEqual((state["table_sum"], state["opacity"], state["live_name"]),
                             (before["table_sum"], 80, "Sepia"))
            self.assertEqual((state["manual"], state["writes"]), (gold["look"], 0))
        self.assertEqual((read(off), off["live_name"]), (read(prime), "-"))
        self.assertEqual((recalled["film"], recalled["manual"]), (CHROME, gold["look"]))
        self.assertNotIn(b"lens_colour=", self.cfg.read_bytes())
        manual_only, original = self.run_card(":close :lens0 b145", P)
        self.assertEqual((read(manual_only), read(original)), (read(gold), (PORTRA,80,0,1,0,0,0,1,0)))

    def test_only_commit_b_persists_the_combination(self):
        enter = ":home b18 =Live_LUT S b26 =Sepia M1 P b30 "
        for action in ("H", "B", "t618,52 b21 S", "S"):
            with self.subTest(action=action):
                self.cfg.unlink(missing_ok=True)
                done, = self.run_card(P + " " + enter + action + " b22 :close b145")
                self.assertEqual(b"lens_colour=" in self.cfg.read_bytes(), action == "S")
                after, = self.run_card(Z)
                if action == "S":
                    self.assertEqual((after["film"], after["live_name"], after["table_sum"]),
                                     (PORTRA, "Sepia", done["table_sum"]))
                else:
                    self.assertEqual((after["film"], after["live_name"]), (CHROME, "-"))

    def test_active_colour_damage_falls_back_without_partial_restore(self):
        initial, = self.run_card(P + " :home b18 =Live_LUT S b26 =Sepia S b35 :close b145")
        good = self.cfg.read_bytes()
        mix = next(line for line in good.splitlines(keepends=True) if line.startswith(b"lens_colour="))
        for invalid in (mix + mix, mix[:-4]+b",\n", mix.replace(b"v1,", b"v2,"), mix[:-1]+b"broken\n"):
            with self.subTest(invalid=invalid):
                self.cfg.write_bytes(good.replace(mix,invalid))
                self.new.write_bytes(good)
                state, = self.run_card(":close :lens0 b15")
                self.assertEqual((state["loaded"], state["film"], state["table_sum"]),
                                 (2, PORTRA, initial["table_sum"]))

    def test_confirmed_colour_survives_redundant_save_and_export(self):
        dual = ":home b18 =Tools S b22 =Redundant_saves S b20 :close b145"
        _, before = self.run_card(P + " " + dual, ":home b18 =Live_LUT S b26 =Sepia S b35 :close b145")
        restored, _ = self.run_card(Z, dual)
        exported, = self.run_card(":close :lens0 b145")
        self.assertIn(restored["loaded"], (3, 4))
        self.assertEqual(exported["loaded"], 1)
        for state in (restored, exported):
            self.assertEqual((state["film"], state["live_name"], state["table_sum"]),
                             (PORTRA, "Sepia", before["table_sum"]))

    def test_inconsistent_colour_and_lut_never_mix(self):
        self.run_card(P + " :home b18 =Live_LUT S b26 =Sepia S b35 :close b145")
        saved = self.cfg.read_bytes()
        self.run_card(":home b18 =Live_LUT S b26 =Bleach_bypass S b35 :close b145")
        changed = self.cfg.read_bytes()
        def library(text):
            return next(row for row in text.splitlines() if row.startswith(b"library="))
        self.assertNotEqual(library(saved), library(changed))
        self.cfg.write_bytes(saved.replace(library(saved), library(changed)))
        state, = self.run_card(":close :lens0 b145")
        self.assertEqual((state["look"], state["live_name"]), (0, "-"))

    def test_same_film_independent_settings(self):
        a,b,c=self.run_card(Z+" :home b18 S b26 =Portra_400 S b44 "+TUNE+
                            " =Strength L =WB_warmth R"+LINK,P,Z)
        cold,prime=self.run_card(Z,P)
        for s in a,c,cold:
            self.assertEqual(read(s),(PORTRA,70,0,1,1,0,0,1,0))
            self.assertEqual(s["table_sum"],a["table_sum"])
        for s in b,prime:
            self.assertEqual(read(s),(PORTRA,80,0,1,0,0,0,1,0))
            self.assertNotEqual(s["table_sum"],a["table_sum"])
            self.assertEqual(s["recent"].count(PORTRA),1)

    def test_all_controls_variant_and_cold_start(self):
        select=TUNE+" =Strength L L =Film_WB R =WB_warmth R =WB_tint L =Film_variant R R b14"
        tone="=Grain_type R =Grain_(photos) R b18 =Tone_tuner S b21 =Contrast L L b23"
        a,z,p=self.run_card(P+" "+select+" "+tone+" "+TUNE+LINK,Z,P)
        cold,=self.run_card(P)
        self.assertEqual(read(z),(CHROME,80,0,1,0,0,0,1,0))
        for s in a,p,cold:
            self.assertEqual(read(s),(PORTRA,60,2,0,1,-1,-10,2,1))
            self.assertEqual(s["table_sum"],a["table_sum"])
            self.assertEqual(s["lut"],51)

    def test_automatic_overlay_preserves_manual_fields(self):
        # The stored manual film and all of its settings must survive both automatic choices.
        a,z,p=self.run_card(Z+" "+MANUAL+" "+TUNE+" =WB_warmth L =WB_tint R =Film_WB R "
                          "=Tone_tuner S b20 =Contrast R b18 :close b145",P,Z)
        cold,=self.run_card("b5")
        self.assertEqual(read(a),(PORTRA,60,0,0,-1,1,5,1,0))
        self.assertEqual(read(cold),read(a))
        self.assertEqual([z["strength"],p["strength"]],[80,80])
        self.assertEqual(cold["table_sum"],a["table_sum"])

    def test_unsaved_tuning_is_never_an_assignment(self):
        a,b,c,d,e=self.run_card(Z+" "+TUNE+" =Strength L L =WB_tint L :close b145",
                                ":lens0 b20 :lens1 b60 :zoom25 b60",":modeC :lens2 b100",P,Z)
        for s in a,b,c:
            self.assertEqual((s["strength"],s["tint"],s["bound_strength"],s["differs"]),(60,-1,80,1))
        for s in d,e,*self.run_card(Z):
            self.assertEqual((s["strength"],s["tint"],s["differs"]),(80,0,0))

    def test_legacy_migration_only_on_explicit_link(self):
        self.cfg.write_bytes(b"look_strength=75\nwb_ab=-2\ngrain=1\nlens_auto=1\n"
                             b"lens0=v1,197831194,12,32,53494D205A4F4F4D\n"
                             b"lens1=v1,174653391,25,25,53494D205052494D45\n")
        a,b=self.run_card(Z,P)
        self.assertEqual([(s["film"],s["strength"],s["warm"],s["bound_strength"]) for s in (a,b)],
                         [(CHROME,75,-2,-1),(PORTRA,75,-2,-1)])
        self.assertEqual(self.cfg.read_bytes().count(b"=v1,"),2)
        self.run_card(P+" "+TUNE+" =Strength L =WB_warmth R"+LINK)
        self.assertIn(b"lens0=v1,",self.cfg.read_bytes())
        self.assertIn(b"lens1=v2,",self.cfg.read_bytes())
        p,z=self.run_card(P,Z)
        self.assertEqual((p["strength"],z["strength"],p["warm"],z["warm"]),(65,75,-1,-2))

    def test_four_slots_no_eviction_then_reuse(self):
        def link(i):
            return f":close :lens{i} b60 "+TUNE+LINK
        third,fourth,fifth=self.run_card(Z+" "+link(3),link(4),link(5))
        self.assertEqual([s["slots"] for s in (third,fourth,fifth)],[3,4,4])
        self.assertEqual(fifth["bound"],"-")
        self.assertEqual(self.cfg.read_bytes().count(b"=v2,"),4)
        again,reused=self.run_card(":close :lens3 b60",TUNE+" =Unlink_lens S b12 "+link(5))
        self.assertEqual(again["bound"],CHROME)
        self.assertEqual((reused["slots"],reused["bound"]),(4,CHROME))
        self.assertEqual(self.run_card(":close :lens3 b60")[0]["bound"],"-")

    def test_short_buffer_never_writes_a_prefix(self):
        self.run_card(Z)
        raw=self.cfg.read_bytes()
        s,=self.run_card(Z+" :cap120 "+TUNE+" =Strength L"+LINK)
        self.assertEqual((s["pending"],s["writes"],s["save_issue"]),(1,0,1))
        self.assertEqual(self.cfg.read_bytes(),raw)
        self.assertFalse(self.new.exists())
        self.assertEqual(self.run_card(Z)[0]["strength"],80)

    def test_torn_new_preserves_primary(self):
        self.run_card(Z)
        raw=self.cfg.read_bytes()
        fail,=self.run_card(Z+" :tearNEW "+TUNE+" =Strength L"+LINK)
        self.assertTrue(fail["errors"])
        self.assertEqual(raw,self.cfg.read_bytes())
        self.assertFalse(self.new.read_bytes().endswith(b"end\n"))
        cold,=self.run_card(Z)
        self.assertEqual((cold["loaded"],cold["strength"]),(1,80))

    def test_torn_primary_and_second_failure_keep_good_new(self):
        self.run_card(Z)
        fail,=self.run_card(Z+" :tearCFG "+TUNE+" =Strength L"+LINK)
        self.assertTrue(fail["errors"])
        good=self.new.read_bytes()
        self.assertTrue(good.endswith(b"end\n"))
        self.assertFalse(self.cfg.read_bytes().endswith(b"end\n"))
        cold,fail2=self.run_card(":tearCFG "+Z,TUNE+" =Strength L"+LINK)
        self.assertEqual((cold["loaded"],cold["strength"]),(2,70))
        self.assertTrue(fail2["errors"])
        self.assertEqual(good,self.new.read_bytes())
        ok,=self.run_card(Z+" "+TUNE+" =Strength R"+LINK)
        self.assertEqual((ok["loaded"],ok["pending"],ok["strength"]),(2,0,80))
        self.assertFalse(self.new.exists())
        self.assertEqual(self.run_card(Z)[0]["loaded"],1)

    def test_same_process_retries_leave_new_alone(self):
        # If CFG has just failed we must retry only CFG. A new fault affecting
        # NEW would otherwise damage the only good file.
        fail,retry=self.run_card(Z+" :tearCFG "+TUNE+" =Strength L"+LINK,":tearNEW b145")
        self.assertTrue(fail["errors"])
        self.assertEqual((retry["writes"],retry["pending"]),(fail["writes"]+1,0))
        self.assertFalse(self.new.exists())
        cold,=self.run_card(Z)
        self.assertEqual((cold["loaded"],cold["strength"]),(1,70))

    def test_reject_stale_lens_during_link(self):
        # A physical change while the menu is open invalidates the previous stable reading.
        a,b=self.run_card(Z+" "+TUNE+" =Strength L :lens2"+LINK,Z)
        self.assertEqual((a["bound"],a["strength"],b["bound"],b["strength"]),(PORTRA,80,CHROME,80))
        self.assertEqual([s["bound_strength"] for s in self.run_card(P,Z)],[80,80])

    def test_recall_waits_for_stable_read_and_preserves_manual_default(self):
        manual = ":home b18 S b26 =Gold_200 S b40 :close b145"
        original, gold, queued, early, recalled, idle = self.run_card(
            Z, manual, RECALL, ":close b9", "b145", "b145")
        for state in (gold, queued, early):
            self.assertEqual((state["film"], state["table_sum"]), ("Gold 200", gold["table_sum"]))
            self.assertEqual(state["recent"], gold["recent"])
        self.assertEqual(queued["status"], "Waiting")
        for state in (recalled, idle):
            self.assertEqual((read(state), state["table_sum"]), (read(original), original["table_sum"]))
            self.assertEqual(state["recent"], [CHROME, "Gold 200"])
            self.assertEqual(state["manual"], gold["look"])
        self.assertEqual(idle["writes"], recalled["writes"])
        cold, prime = self.run_card(":close :lens0 b45", P)
        self.assertEqual((cold["film"], prime["film"]), ("Gold 200", PORTRA))

    def test_recall_rechecks_lens_and_respects_new_decisions(self):
        tune = TUNE + " =Strength L L :close b145"
        gold = ":home b18 S b26 =Gold_200 S b40 :close b145"
        edited, busy, live, prime, manual = self.run_card(
            Z + " " + tune,
            ":busy " + RECALL + " :free :close b145",
            ":home b18 =Live_LUT S b26 =Sepia S b22 " + RECALL + " :close b145",
            ":home b18 =Live_LUT S b26 =Off S b22 " + RECALL + " :lens2 :close b145",
            RECALL + " " + gold)
        self.assertEqual((edited["strength"], busy["strength"], live["strength"]), (60, 60, 60))
        self.assertEqual(live["live_name"], "Sepia")
        self.assertEqual((prime["film"], prime["strength"]), (PORTRA, 80))
        self.assertEqual((manual["film"], manual["status"]), ("Gold 200", "Manual"))

    def test_manual_choice_after_swap_in_open_menu(self):
        # No lens poll runs between mounting the prime and selecting Gold.
        shelf = Z + " :home b15 S b23 :lens2 b45 =Gold_200"
        manual, settled, zoom, prime = self.run_card(shelf + " S b40", ":close b145", Z, P)
        self.assertEqual((settled["name"], settled["bound"]), ("SIM PRIME", PORTRA))
        self.assertEqual((settled["film"], settled["status"]), ("Gold 200", "Manual"))
        for key in ("table_sum", "recent", "manual"):
            self.assertEqual(manual[key], settled[key], key)
        self.assertEqual((zoom["film"], prime["film"]), (CHROME, PORTRA))

    def test_change_lens_after_manual_selection_in_menu(self):
        manual, prime = self.run_card(Z + " :home b15 S b23 =Gold_200 S b40", ":lens2 :close b145")
        self.assertEqual((manual["film"], prime["film"]), ("Gold 200", PORTRA))

    def test_swap_during_preview_only_committed_choice_wins(self):
        preview = Z + " :home b15 S b23 =Gold_200 P b32 :lens2 b20 "
        cancel, commit = self.run_card(preview + "B :close b145", preview + "S :close b145")
        self.assertEqual((cancel["film"], cancel["status"]), (PORTRA, "Applied"))
        self.assertEqual((commit["film"], commit["status"]), ("Gold 200", "Manual"))
        self.assertEqual(commit["bound"], PORTRA)

    def test_corrupt_primary_no_partial_parse(self):
        self.run_card(Z)
        good=self.cfg.read_bytes()
        self.new.write_bytes(good)
        self.cfg.write_bytes(good.replace(b"wb_ab=0",b"wb_ab=3").replace(b",80,0,1,",b",70,0,1,",1))
        cold,prime=self.run_card("b3",P)
        self.assertEqual((cold["loaded"],cold["warm"],prime["strength"]),(2,0,80))

    def test_malformed_and_empty_files_are_preserved(self):
        self.run_card(Z)
        good=self.cfg.read_bytes()
        invalid=[b"",b"random bytes",b"x"*6500,good[:-3],good+b"\x00end\n",good.replace(b",80,0,1,",b",20,0,1,",1),
                 change(good,lambda b:b.replace(b",80,0,1,",b",101,0,1,")),
                 change(good,lambda b:b.replace(b",80,0,1,",b",80,0,1,13,")),
                 change(good,lambda b:b.replace(b"lens1=",b"lens0=")),
                 change(good,lambda b:b.replace(b"25,25,53494D205052494D45",b"12,32,53494D205A4F4F4D")),
                 change(good,lambda b:b.replace(b"=v2,",b"=v7,")),
                 change(good,lambda b:b.replace(b"53494D205A4F4F4D",b"41"*32)),
                 change(good,lambda b:b.replace(b"53494D205A4F4F4D",b"53494"))]
        for i,raw in enumerate(invalid):
            with self.subTest(case=i):
                self.cfg.write_bytes(raw)
                self.new.write_bytes(b"# damaged\n")
                s,=self.run_card(Z+" :on :lens2 b145")
                self.assertEqual((s["loaded"],s["save_issue"],s["slots"],s["writes"]),(-1,2,0,0))
                self.assertEqual(self.cfg.read_bytes(),raw)
                self.assertEqual(self.new.read_bytes(),b"# damaged\n")

    def test_variant_pack_changed_never_falls_back_silently(self):
        self.run_card(P+" "+TUNE+" =Film_variant R =Strength L"+LINK)
        altered=self.card/"alternate.bin"
        data=bytearray(PACK.read_bytes())
        offset=8+49*2212
        data[offset:offset+4]=b"TEST"
        altered.write_bytes(data)
        a,b=self.run_card(Z,P,pack=altered)
        self.assertEqual(b["status"],"Film unavailable")
        self.assertEqual(read(a),read(b))
        self.assertEqual(a["table_sum"],b["table_sum"])
        self.assertEqual(a["recent"],b["recent"])
        ok,=self.run_card(P)
        self.assertEqual((ok["variant"],ok["strength"]),(1,70))

if __name__=="__main__":
    if sys.argv[1:]==["--trace"]:
        with tempfile.TemporaryDirectory() as a,tempfile.TemporaryDirectory() as b:
            print(json.dumps({"original":replay(Path(a)),"explicit":example(Path(b))},indent=2))
    else:
        unittest.main(verbosity=2)

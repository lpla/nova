"""Desktop integration tests. Only rolls.c uses the camera selector, with a
synthetic state API. Every other module runs on the simulator. No device I/O.
"""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from pack import simulator_luts

ROOT = Path(__file__).resolve().parents[1]
CHROME, PORTRA = "Classic Chrome", "Portra 400"


def run_sim(exe, card, commands, fault="", demo=False):
    env = {k:v for k,v in os.environ.items() if not k.startswith("LAB_")}
    env.update(LAB_CARD=str(card), LAB_LUT=str(simulator_luts()),
               NOVALANG=str(ROOT/"host/data/NOVALANG.BIN"), LAB_READER_FAULT=fault)
    if demo:
        env["LAB_DEMO"] = "1"
    result = subprocess.run([str(ROOT/"out"/exe),str(card),"b3 :state :close "+commands+" :state"],
                            cwd=ROOT,env=env,capture_output=True,timeout=45)
    if result.returncode:
        raise RuntimeError(f"{exe} {result.returncode} " + result.stderr.decode(errors="replace")[-2000:])
    states = [json.loads(s[6:]) for s in result.stdout.splitlines() if s.startswith(b"STATE ")]
    if len(states) != commands.split().count(":state")+2:
        raise RuntimeError("Unexpected state count")
    return states


class Reader(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Only the standard simulator creates the initial association file.
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            _, seed = run_sim("sim",root,":modeP :lens1 b155",demo=True)
            if (seed["film"],seed["writes"],seed["errors"]) != (CHROME,1,0):
                raise RuntimeError("Seed card was not committed")
            cls.seed = (root/"NOVA.CFG").read_bytes()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="nova reader ")
        self.addCleanup(tmp.cleanup)
        self.card = Path(tmp.name)
        self.cfg = self.card/"NOVA.CFG"
        self.cfg.write_bytes(self.seed)

    def boot(self,commands,fault="",version=12):
        states = run_sim(f"reader-{version}", self.card, commands, fault)
        for s in states:
            self.assertEqual((s["loaded"],s["active"],s["errors"]),(1,1,0))
        return states

    def test_cold_starts_same_focal_length(self):
        history = [CHROME]
        results = []
        for dial,lens in (("P",1),("A",2),("A",1),("P",2),("P",1)):
            label,film,lut = ("SIM ZOOM",CHROME,276) if lens == 1 else ("SIM PRIME",PORTRA,48)
            with self.subTest(dial=dial,lens=lens):
                cold,early,settled = self.boot(f":mode{dial} :lens{lens} :zoom25 b9 :state b150")
                self.assertEqual(cold["recent"],history)
                self.assertEqual((cold["look"],early["look"],early["status"]),(0,0,"Waiting"))
                self.assertEqual((settled["mm"],settled["name"],settled["bound"]),(25,label,film))
                self.assertEqual((settled["film"],settled["lut"],settled["table"]),(film,lut,1))
                self.assertEqual((settled["manual"],settled["pending"]),(0,0))
                history = [film] + [item for item in history if item != film]
                self.assertEqual(settled["recent"],history)
                results.append(settled["table_sum"])
        self.assertEqual(len(set(results)),2)

    def test_v13_excludes_reader_despite_saved_associations(self):
        before,zoom,prime = self.boot(":modeP :lens1 b140 :state :modeA :lens2 b140",version=13)
        for s in (before,zoom,prime):
            self.assertEqual((s["status"],s["name"],s["bound"]),("Waiting","-","-"))
            self.assertEqual((s["look"],s["table"],s["recent"],s["writes"]),(0,0,[CHROME],0))
        self.assertEqual(self.cfg.read_bytes(),self.seed)

    def test_blocked_camera_states(self):
        for fault in ("no-card","busy-card","recording","not-photo","drive-13"):
            with self.subTest(fault=fault):
                _,s = self.boot(":modeA :lens2 b140",fault)
                self.assertEqual((s["status"],s["name"],s["look"],s["recent"]),
                                 ("Waiting","-",0,[CHROME]))
                self.assertEqual(self.cfg.read_bytes(),self.seed)

    def test_reject_invalid_or_torn_lens_samples(self):
        for fault in ("null","empty","spaces","control","long","zero","reversed",
                      "out-of-range","different-buffer","detach"):
            with self.subTest(fault=fault):
                _,s = self.boot(":modeA :lens2 b140",fault)
                self.assertEqual((s["status"],s["name"],s["look"],s["recent"]),
                                 ("No lens","-",0,[CHROME]))
                self.assertEqual(self.cfg.read_bytes(),self.seed)

    def test_dial_settling_and_unknown_models(self):
        _,custom,moving,other,different,prime = self.boot(
            ":modeC :lens2 b50 :state :switch b50 :state :modeA :lens3 b50 :state "
            ":lens4 b50 :state :lens2 b50")
        self.assertEqual([s["look"] for s in (custom,moving,other,different)],[0]*4)
        self.assertEqual([s["status"] for s in (custom,moving,other,different)],
                         ["Waiting","Waiting","Unassigned","Unassigned"])
        self.assertEqual((prime["film"],prime["recent"]),(PORTRA,[PORTRA,CHROME]))

    def test_manual_selection_inside_identification_and_reboot(self):
        _,manual,gap,recovered = self.boot(
            ":modeP :lens1 b45 :modeA :lens2 b9 :home b15 S b23 =Gold_200 S b40 :close "
            "b140 :state :lens0 b20 :state :lens2 b145")
        self.assertEqual(gap["status"],"No lens")
        for s in (manual,recovered):
            self.assertEqual((s["status"],s["film"],s["bound"],s["recent"]),
                             ("Manual","Gold 200",PORTRA,["Gold 200",CHROME]))
        self.assertEqual(manual["writes"],recovered["writes"])
        cold,prime = self.boot(":modeA :lens2 b145")
        self.assertEqual((cold["film"],prime["film"],prime["bound"]),("Gold 200",PORTRA,PORTRA))
        self.assertEqual(prime["recent"],[PORTRA,"Gold 200",CHROME])

if __name__ == "__main__":
    unittest.main(verbosity=2)

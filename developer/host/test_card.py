"""Private virtual cards only. Run the same menu scripts on desktop and ARM."""
from pathlib import Path
import tempfile
import unittest

from test_library import LUT, SAVE, STAR, boot


class CardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.card = Path(tmp.name)

    def test_text_rendering_and_readability_settings(self):
        page = ":home b18 =Interface S b24 "
        cfg = self.card / "NOVA.CFG"
        boot(self.card, ":text " + page + "=Larger_text S b15 =High_contrast S b15" + SAVE)
        self.assertIn(b"large_text=1", cfg.read_bytes())
        self.assertIn(b"contrast_ui=1", cfg.read_bytes())
        boot(self.card, page + "=Larger_text S b15 =High_contrast S b15" + SAVE)
        self.assertIn(b"large_text=0", cfg.read_bytes())
        self.assertIn(b"contrast_ui=0", cfg.read_bytes())

    def test_same_path_replacement_requires_explicit_selection(self):
        a, same, replaced, b = boot(
            self.card, LUT + " =Twin" + STAR + " S b22" + SAVE,
            ":gx31 b48", ":gx35 b48", LUT + " =Twin S b22", gx3=1)
        self.assertEqual((a["live_name"], a["table_sum"]), ("Twin", same["table_sum"]))
        self.assertEqual((replaced["live"], replaced["luts"]), (0, ["Twin"]))
        self.assertEqual(a["lut_recent"], replaced["lut_recent"])
        self.assertNotEqual(a["table_sum"], b["table_sum"])
        self.assertEqual(b["live_name"], "Twin")

    def test_same_path_changed_while_off(self):
        original, = boot(self.card, LUT + " =Twin S b15" + SAVE, gx3=1)
        same, = boot(self.card, "b8", gx3=1)
        changed, = boot(self.card, "b8", gx3=5)
        self.assertEqual(same["table_sum"], original["table_sum"])
        self.assertEqual(same["live_name"], "Twin")
        self.assertEqual(changed["live"], 0)

    def test_invalid_gx3_never_replaces_the_active_lut(self):
        a, invalid = boot(self.card, LUT + " =Sepia S b18", "=Twin S b22", gx3=17)
        self.assertEqual(invalid["live_name"], "Sepia")
        self.assertEqual(invalid["table_sum"], a["table_sum"])

    def test_invalid_version_and_changed_vlog_restore_film(self):
        start, vlog, failed, new = boot(
            self.card, ":close :lens1 b145", LUT + " =Twin S b15 =Input_base R b20" + SAVE,
            ":gx35 b45", ":gx39 b45", gx3=1)
        self.assertEqual((vlog["film"], vlog["live_name"]), ("-", "Twin"))
        self.assertEqual((failed["film"], failed["live"]), (start["film"], 0))
        self.assertEqual(new["live"], 0)
        self.assertEqual(new["lut_recent"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)

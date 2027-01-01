"""Private virtual cards only. Run the same menu scripts on desktop and ARM."""
from pathlib import Path
import tempfile
import unittest

from pack import ROW
from test_library import LUT, PACK, SAVE, STAR, boot


def groups_with_sample_card():
    # The generated and original NLUT packs have different nonempty groups.
    # The V-Log pair belongs to group 0. The virtual card adds root, ALPHA, ZULU.
    pack_groups = set(PACK.read_bytes()[8 + 20::ROW])
    return len(pack_groups | {0}) + 3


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

    def test_s9_opens_the_shared_film_shelf(self):
        shelf, picked = boot(self.card, ":s9film b12 S b25 =Portra_400 b16", "S b32")
        self.assertEqual((shelf["focus"], picked["film"]), ("Portra 400", "Portra 400"))

    def test_s9_delegates_to_the_shared_lut_browser(self):
        opened, groups, picked = boot(self.card, ":s9lut b12 S b25 =AB b12",
                                       "K400 b22", "D S b22 S b24", gx3=32)
        self.assertEqual((opened["lut_screen"], opened["focus"]), (1, "AB"))
        self.assertEqual((groups["groups"], groups["group_pos"]), (groups_with_sample_card(), 0))
        self.assertEqual(picked["live_name"], "Blue")

    def test_group_order_callback_and_array(self):
        for card in (33, 33 | 128):
            with self.subTest(array=card & 128):
                states = boot(self.card, ":close b46 " + LUT + " =AB b8",
                              *["D b12"] * 5, "K400 b22", "U S b22", gx3=card)
                self.assertEqual([s["focus"] for s in states[:6]],
                                 ["AB", "Twin", "ZOO", "Blue", "GREEN", "Blue"])
                self.assertEqual((states[6]["groups"], states[6]["group_pos"]), (groups_with_sample_card(), 2))
                self.assertEqual((states[7]["focus"], states[7]["sel"]), ("Blue", states[3]["sel"]))
                self.assertFalse(any(s["live"] for s in states))

    def test_duplicate_names_keep_separate_bases_and_bookmarks(self):
        alpha, zulu = boot(self.card,
            ":close b48 " + LUT + " =Blue" + STAR + " S b22 =Input_base R b22",
            "=GREEN D b12" + STAR + " S b22" + SAVE, gx3=32)
        self.assertIn(b"lutbase.ALPHA\\Blue.cub=1", (self.card / "NOVA.CFG").read_bytes())
        self.assertNotEqual(alpha["table_sum"], zulu["table_sum"])
        self.assertEqual(zulu["luts"], ["Blue", "Blue"])
        reboot, moved, changed = boot(self.card, ":close b45", ":gx396 b48", ":gx3544 b48", gx3=32)
        for state in (reboot, moved):
            self.assertEqual((state["live_name"], state["table_sum"]), ("Blue", zulu["table_sum"]))
        self.assertEqual((moved["luts"], moved["luts_hidden"]), (["Blue"], 1))
        self.assertEqual(changed["live"], 0)

    def test_renamed_card_file_cannot_select_an_unrelated_twin(self):
        start, lost, chosen = boot(self.card, ":close b48 " + LUT + " =GREEN D b12 S b20" + SAVE,
                                   ":gx3288 b48", LUT + " =NEW S b18", gx3=32)
        self.assertEqual((start["live_name"], lost["live"], chosen["live_name"]), ("Blue", 0, "NEW"))
        self.assertEqual(start["table_sum"], chosen["table_sum"])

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

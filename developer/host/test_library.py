"""Favorites, history and reversible previews through the native and ARM menus."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

from test_recipes import ARM, boot, CHROME, P, PACK, PORTRA, ROOT, TUNE

SHELF = ":close :lens2 b45 :lens1 b145 :home b18 S b26"
LUT = ":home b18 =Live_LUT S b26"
STAR = " K80000 b18"
SAVE = " :close b145"
SEPIA = LUT + " =Sepia" + STAR + " S b22"
TRACE = (
    SHELF + STAR, "R" + STAR, "U b26", "K80000 b15",
    LUT + " =Sepia" + STAR, "S b24", "=Bleach_bypass P b28", "R b22",
    ":busy B b22", ":free P b25 S b18", "K100 b20", SAVE,
)
DETAILS = ("focus film live_name starred list films luts recent lut_recent "
           "preview table_sum pending errors loaded lut_screen films_hidden luts_hidden recent_hidden lut_recent_hidden").split()


def replay(card):
    seq = boot(card, *TRACE) + boot(card, "b5")
    return [{k: s[k] for k in DETAILS} for s in seq]


class Library(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="nova favorites ")
        self.addCleanup(tmp.cleanup)
        self.card = Path(tmp.name)
        self.cfg = self.card / "NOVA.CFG"
        self.new = self.card / "NOVA.NEW"

    def test_select_preview_abort_without_card_commit_and_restart(self):
        states = replay(self.card)
        a, b, stars, removed, marked, sepia, bleach, cool, cancel, commit, filtered, saved, cold = states
        self.assertEqual(a["films"], [CHROME])
        self.assertEqual(b["films"], [CHROME, PORTRA])
        self.assertEqual((stars["list"], stars["focus"]), (0, CHROME))
        self.assertEqual((removed["films"], removed["focus"]), ([PORTRA], PORTRA))
        self.assertEqual((marked["luts"], marked["live_name"], marked["lut_recent"]), (["Sepia"], "-", []))
        self.assertEqual((bleach["live_name"], cool["live_name"]), ("Bleach bypass", "Cool matte"))
        self.assertEqual(len({s["table_sum"] for s in (marked, sepia, bleach, cool)}), 4)
        self.assertEqual([s["preview"] for s in (sepia, bleach, cool, cancel, commit)], [0, 1, 1, 0, 0])
        self.assertEqual(cancel["table_sum"], sepia["table_sum"])
        self.assertEqual(commit["table_sum"], cool["table_sum"])
        for s in (sepia, bleach, cool, cancel):
            self.assertEqual(s["lut_recent"], ["Sepia"])
        self.assertEqual((filtered["list"], filtered["focus"]), (1, "Sepia"))
        self.assertFalse(saved["pending"])
        self.assertEqual(cold["loaded"], 1)
        for s in (commit, saved, cold):
            self.assertEqual((s["films"], s["luts"]), ([PORTRA], ["Sepia"]))
            self.assertEqual((s["recent"], s["lut_recent"]), ([CHROME, PORTRA], ["Cool matte", "Sepia"]))
            self.assertEqual(s["live_name"], "Cool matte")
        self.assertFalse(any(s["errors"] for s in states))

    def test_touch_controls(self):
        a, b, c, d, e, f, g = boot(
            self.card, SHELF + " M1 t56,416 b38", "R b18 M1 t56,416 b35", "U b42 M1 b4",
            LUT + " =Sepia M1 b16 t565,343 b42", "t546,387 b28", "t647,348 b28", "t370,439 b38")
        self.assertEqual(a["films"], [CHROME])
        self.assertEqual(b["films"], [CHROME, PORTRA])
        self.assertEqual(c["list"], 0)
        self.assertEqual(d["luts"], ["Sepia"])
        self.assertEqual(e["list"], 1)
        self.assertEqual((f["preview"], f["lut_recent"]), (1, []))
        self.assertEqual((g["preview"], g["lut_recent"]), (0, ["Sepia"]))

    def test_failed_select_failed_preview_half_press_and_off(self):
        a, fail, peek, trial, closed, off = boot(
            self.card, SEPIA, ":busy =Bleach_bypass S b18", "P b28",
            ":free P b22", "H b18", LUT + " =Off S b22")
        for s in (fail, peek, closed):
            self.assertEqual((s["live_name"], s["preview"], s["table_sum"]), ("Sepia", 0, a["table_sum"]))
        self.assertEqual(trial["preview"], 1)
        self.assertEqual(off["live_name"], "-")
        self.assertEqual(off["lut_recent"], ["Sepia"])
        self.assertEqual(off["luts"], ["Sepia"])

    def test_recent_lut_capacity_dedup_filter_and_off(self):
        a, b, c, d = boot(self.card, SEPIA + " D S b6" * 9, "K100 b20 K100 b20",
                          ":browse3,5 S b18", "S b18")
        recent = a["lut_recent"]
        self.assertEqual(len(set(recent)), 8)
        self.assertNotIn("Sepia", recent)
        self.assertEqual((b["list"], b["focus"]), (3, recent[0]))
        self.assertEqual(c["lut_recent"], [recent[5]] + recent[:5] + recent[6:])
        self.assertEqual((d["live_name"], d["lut_recent"]), ("-", c["lut_recent"]))

    def test_group_jumps_skip_headings_without_activating_a_lut(self):
        states = boot(self.card, ":close :gx33 b45 " + LUT + " =Sepia S b24",
                      "R b22", "R b22", "L b22", "L b22", "L b22", "R b22")
        self.assertEqual([s["focus"] for s in states],
                         ["Sepia", "False colour", "Agfa Ultra 100", "False colour",
                          "Identity (test)", "Twin", "Identity (test)"])
        for s in states:
            self.assertEqual((s["live_name"], s["lut_recent"]), ("Sepia", ["Sepia"]))
            self.assertEqual(s["table_sum"], states[0]["table_sum"])

    def test_swipe_across_a_lut_row_browses_packs_without_tapping(self):
        start, short, forward, back = boot(
            self.card, SEPIA + " M1 b12", "d320,400,280,400,160 b24",
            "d320,400,110,400,240 b24", "d110,400,320,400,240 b24")
        self.assertEqual([s["focus"] for s in (start, short, forward, back)],
                         ["Sepia", "Sepia", "False colour", "Identity (test)"])
        for s in (short, forward, back):
            for key in ("table_sum", "live", "lut_recent", "luts", "opacity", "writes"):
                self.assertEqual(s[key], start[key], key)

    def test_film_history_focus_and_favorite_removal(self):
        a, b, c, d = boot(self.card, SHELF + STAR, ":browse2,1 S b42", ":browse0,0" + STAR, SAVE)
        self.assertEqual(a["recent"], [CHROME, PORTRA])
        self.assertEqual((b["focus"], b["film"], b["recent"]), (PORTRA, PORTRA, [PORTRA, CHROME]))
        self.assertEqual((c["films"], c["list"]), ([], 2))
        self.assertEqual((c["recent"], d["lut_recent"]), ([PORTRA, CHROME], []))

    def test_preview_vertical_drag_never_confirms_or_cancels(self):
        trial, short, colour, recent, cancel = boot(
            self.card, SHELF + " R b15 P b24",
            "d360,438,360,411,160 b18", "d360,438,360,382,160 b18",
            "d320,146,320,253,180 b18", "B b24")
        for s in (trial, short, colour, recent):
            self.assertEqual((s["preview"], s["film"], s["recent"]), (1, PORTRA, [CHROME, PORTRA]))
            self.assertEqual(s["writes"], trial["writes"])
        self.assertEqual([s["list"] for s in (trial, short, colour, recent)], [2, 2, -1, 2])
        self.assertEqual((recent["sel"], cancel["film"], cancel["preview"]), (1, CHROME, 0))

    def test_preview_categories_keep_composed_variant_on_cancel(self):
        previous, slide, blocked, colour, back, cancel = boot(
            self.card,
            SHELF + " =Portra_400 S b44 K100 b22 D S b20 =Film_variant R R b20 B B b30 " + SEPIA,
            ":home b18 S b26 =Classic_Chrome P b15",
            ":busy U b22", ":free U b22", "D b22", ":busy B b22")
        self.assertEqual((previous["variant"], previous["live_name"]), (2, "Sepia"))
        self.assertEqual(slide["film"], CHROME)
        self.assertEqual(colour["film"], "Ektar 100")
        for s in (blocked, back):
            for key in ("film", "focus", "sel", "table_sum", "preview"):
                self.assertEqual(s[key], slide[key], key)
        for s in (slide, blocked, colour, back, cancel):
            for key in ("recent", "lut_recent", "live", "opacity", "writes"):
                self.assertEqual(s[key], previous[key], key)
        for key in ("variant", "film", "table_sum", "strength", "manual", "status", "preview"):
            self.assertEqual(cancel[key], previous[key], key)

    def test_preview_categories_remember_position_and_only_commit_final_film(self):
        initial, first, second, other, returned, confirmed = boot(
            self.card, SHELF + " P b16", "D b15", "R b15", "D b15", "U b15", "S b16")
        self.assertEqual(first["film"], "Ektar 100")
        self.assertNotEqual(first["film"], second["film"])
        self.assertNotEqual(second["film"], other["film"])
        self.assertEqual((returned["film"], returned["sel"]), (second["film"], second["sel"]))
        for s in (first, second, other, returned):
            self.assertEqual((s["recent"], s["preview"]), (initial["recent"], 1))
        self.assertEqual(confirmed["recent"], [second["film"], CHROME, PORTRA])
        self.assertEqual((confirmed["preview"], confirmed["table_sum"]), (0, second["table_sum"]))

    def test_preview_lut_group_steps_and_filtered_list_boundaries(self):
        start, trial, failed, second, third, done, filtered, still = boot(
            self.card, SEPIA, "P b18", ":busy D b20", ":free D b20",
            "d300,310,300,160,230 b24", "S b22", "K100 b20 P b22", "D b18 U b18")
        self.assertEqual([s["focus"] for s in (trial, failed, second, third)],
                         ["Sepia", "Sepia", "False colour", "Agfa Ultra 100"])
        self.assertEqual(failed["table_sum"], start["table_sum"])
        for s in (trial, failed, second, third):
            self.assertEqual((s["lut_recent"], s["preview"]), (["Sepia"], 1))
        self.assertEqual(done["lut_recent"], ["Agfa Ultra 100", "Sepia"])
        for s in (filtered, still):
            self.assertEqual((s["list"], s["live_name"], s["preview"]), (1, "Sepia", 1))

    def test_group_index_cancel_and_jump_from_favorites(self):
        start, opened, moved, cancel, jump, same_group, apply = boot(
            self.card, SEPIA + " K100 b22",
            "K400 b22", "R R b22", "B b24", "K400 R R S b22",
            "=Sepia K400 S b22", "S b22")
        self.assertGreaterEqual(opened["groups"], 3)
        self.assertEqual((opened["group_pos"], moved["group_pos"]), (0, 2))
        self.assertEqual((cancel["list"], cancel["focus"]), (1, "Sepia"))
        self.assertEqual((jump["list"], jump["focus"]), (-1, "Agfa Ultra 100"))
        self.assertEqual(same_group["focus"], "Identity (test)")
        for s in (opened, moved, cancel, jump, same_group):
            for key in ("table_sum", "live", "lut_recent", "luts", "opacity", "writes"):
                self.assertEqual(s[key], start[key], key)
        self.assertEqual(apply["lut_recent"], ["Identity (test)", "Sepia"])

    def test_group_index_touch_from_recents_and_last_tile(self):
        start, opened, cancel, go, last, jump = boot(
            self.card, SEPIA + " K100 K100 M1 b22", "t590,301 b26", "t620,111 b24",
            "t590,301 b26 t589,189 b24", "K400 L L L b24", "S b24")
        self.assertEqual((opened["list"], cancel["list"], cancel["focus"]), (3, 3, "Sepia"))
        self.assertEqual((go["focus"], go["list"]), ("Agfa Ultra 100", -1))
        self.assertEqual(last["group_pos"], last["groups"] - 1)
        self.assertNotEqual(jump["focus"], go["focus"])
        self.assertEqual((jump["groups"], jump["live_name"], jump["lut_recent"]), (0, "Sepia", ["Sepia"]))
        self.assertEqual(jump["table_sum"], start["table_sum"])

    def test_group_index_card_first_and_only_nonempty_groups(self):
        # A sparse catalog has a gap between NOVA (0) and Black & white (9).
        raw = bytearray(PACK.read_bytes())
        for offset in range(8, len(raw), 2212):
            raw[offset + 20] = 9 if offset == 8 + 4 * 2212 else 0
        pack = self.card / "sparse.bin"
        pack.write_bytes(raw)
        first, card, sparse, no_card, exited = boot(
            self.card, ":close :gx33 b45 " + LUT + " =Sepia K400 b22",
            "L S b22", "K400 L S b22", ":close :gx30 b45 " + LUT + " K400 b22",
            "H b20", pack=pack)
        self.assertEqual((first["groups"], first["group_pos"]), (3, 1))
        self.assertEqual((card["focus"], sparse["focus"]), ("Twin", "Bleach bypass"))
        self.assertEqual((no_card["groups"], no_card["group_pos"]), (2, 0))
        self.assertEqual((exited["open"], exited["groups"]), (0, 0))
        self.assertTrue(all(not s["live"] and not s["lut_recent"] for s in (card, sparse, exited)))

    def test_group_index_stays_out_of_preview_and_unavailable_card(self):
        start, ignored, nav, end = boot(
            self.card, SEPIA + " P b16", "K400 b16", "B :busy K400 R S b22", "S b22")
        self.assertEqual((ignored["groups"], ignored["preview"]), (0, 1))
        self.assertEqual((nav["focus"], nav["groups"]), ("False colour", 0))
        for s in (nav, end):
            self.assertEqual((s["table_sum"], s["lut_recent"]), (start["table_sum"], ["Sepia"]))

    def test_base_change_requires_a_readable_table_in_both_directions(self):
        start, failed, vlog, blocked, back, saved = boot(
            self.card, ":close :gx31 :lens1 b145 " + LUT + " =Twin S b22 =Input_base",
            ":busy R b20", ":free R b22", ":busy L b20", ":free L b22", SAVE)
        self.assertEqual((start["film"], vlog["film"], back["film"]), (CHROME, "-", CHROME))
        for before, after in ((start, failed), (vlog, blocked), (start, back)):
            for key in ("film", "variant", "live", "live_name", "table", "table_sum",
                        "manual", "status", "recent", "lut_recent", "writes"):
                self.assertEqual(after[key], before[key], key)
        self.assertTrue(all(s["table"] and s["live_name"] == "Twin" for s in (start, vlog, saved)))
        self.assertFalse(saved["pending"])
        self.assertIn(b"lutbase.LUT01.GX3=0\n", self.cfg.read_bytes())

    def test_base_failure_never_persists_a_new_override(self):
        start, saved = boot(
            self.card, ":close :gx31 :lens1 b145 " + LUT + " =Twin S b22 =Input_base",
            ":busy R b20 :free" + SAVE)
        self.assertFalse(saved["pending"])
        self.assertNotIn(b"lutbase.", self.cfg.read_bytes())
        self.assertEqual((saved["film"], saved["table_sum"]), (CHROME, start["table_sum"]))

    def test_variant_failure_preserves_auto_recipe_and_manual_selection(self):
        auto, fail, first, blocked, second, saved = boot(
            self.card, P + " " + TUNE + " =Film_variant", ":busy R b20",
            ":free R b22", ":busy S b20", ":free S b22", SAVE)
        self.assertEqual((auto["film"], auto["manual"], auto["pending"]), (PORTRA, 0, 0))
        for before, after in ((auto, fail), (first, blocked)):
            for key in ("film", "variant", "strength", "table", "table_sum", "manual",
                        "status", "recent", "writes", "pending"):
                self.assertEqual(after[key], before[key], key)
        self.assertEqual((first["variant"], second["variant"], second["status"]), (1, 2, "Manual"))
        self.assertTrue(all(s["table"] for s in (auto, first, second)))
        self.assertEqual(len({s["table_sum"] for s in (auto, first, second)}), 3)
        self.assertFalse(saved["pending"])
        self.assertIn(b"film_var=2\n", self.cfg.read_bytes())

    def test_variant_rejects_moved_canonical_or_bad_samples(self):
        for fault in ("moved", "bad_sample"):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as td:
                data = bytearray(PACK.read_bytes())
                # Portra 400 occupies slot 48. Its first alternate is in slot 49.
                size = int.from_bytes(data[6:8], "little")
                a, b = 8 + 48 * size, 8 + 49 * size
                if fault == "moved":
                    data[a:a+size], data[b:b+size] = data[b:b+size], data[a:a+size]
                else:
                    data[b + 24 + 2186] = 64
                pack = self.card / fault
                pack.write_bytes(data)
                if ARM and fault == "bad_sample":
                    # Unicorn validates the file before mapping it into simulated RAM.
                    with self.assertRaisesRegex(RuntimeError, "La tabla 49 no es de 6 bits"):
                        boot(Path(td), P, pack=pack)
                    continue
                start, failed, saved = boot(
                    Path(td), P + " " + TUNE + " =Film_variant", "R b22", SAVE, pack=pack)
                self.assertEqual((start["film"], start["variant"], start["table"]), (PORTRA, 0, 1))
                for s in (failed, saved):
                    self.assertEqual((s["variant"], s["table_sum"], s["manual"]), (0, start["table_sum"], 0))
                self.assertIn(b"film_var=0\n", (Path(td) / "NOVA.CFG").read_bytes())

    def test_compare_film_swaps_composed_tables_without_io(self):
        start, trial, original, back, again, done = boot(
            self.card, SHELF + " =Portra_400 S b44 " + TUNE +
            " =Film_variant R R =Strength L b20 B B b30 " + SEPIA,
            ":home b18 S b26 =Classic_Chrome P b15", ":busy K400 b16", "K400 b16",
            "K400 b16 K400 b16", "S b16")
        self.assertEqual((start["variant"], start["strength"], start["live_name"]), (2, 70, "Sepia"))
        self.assertEqual((original["original"], original["focus"], original["preview"]), (1, CHROME, 1))
        self.assertNotEqual(start["table_sum"], trial["table_sum"])
        for observed, expected in ((original, start), (back, trial), (again, trial), (done, trial)):
            # With a manually chosen film, roll_saved follows the visible side.
            for key in ("table_sum", "film", "strength", "variant", "live", "opacity", "manual"):
                self.assertEqual(observed[key], expected[key], key)
        for s in (trial, original, back, again):
            for key in ("opens", "writes", "recent", "lut_recent", "status"):
                self.assertEqual(s[key], trial[key], key)
        self.assertEqual((done["original"], done["preview"], done["recent"]), (0, 0, [CHROME, PORTRA]))

    def test_compare_original_set_back_and_half_never_commit_candidate(self):
        for action in ("S", "B", "P", "H"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as td:
                start, trial, original, end = boot(
                    Path(td), SHELF, "R b15 P b24", "K400 b16", action + " b18")
                self.assertEqual((trial["film"], original["film"], original["original"]), (PORTRA, CHROME, 1))
                self.assertEqual((end["preview"], end["original"], end["open"]), (0, 0, int(action != "H")))
                for key in ("film", "variant", "table_sum", "recent", "manual", "status", "writes"):
                    self.assertEqual(end[key], start[key], key)

    def test_compare_touch_keeps_reference_when_next_read_fails(self):
        start, trial, original, blocked, next_lut, undo, cancel = boot(
            self.card, SEPIA, "=Bleach_bypass M1 P b25", "t618,52 b21",
            ":busy R b20", ":free R b20", "t618,52 b22", "t360,434 b20")
        self.assertEqual((trial["live_name"], next_lut["live_name"]), ("Bleach bypass", "Cool matte"))
        self.assertEqual((original["focus"], blocked["focus"]), ("Bleach bypass", "Bleach bypass"))
        for s in (original, blocked, undo):
            self.assertEqual((s["table_sum"], s["original"], s["preview"]), (start["table_sum"], 1, 1))
        self.assertGreater(blocked["opens"], original["opens"])
        self.assertEqual((cancel["preview"], cancel["original"], cancel["live_name"]), (0, 0, "Sepia"))
        for s in (trial, original, blocked, next_lut, undo, cancel):
            self.assertEqual((s["lut_recent"], s["writes"]), (start["lut_recent"], start["writes"]))

    def test_compare_vlog_stash_and_lut_off(self):
        start, off, original, trial, done, restored = boot(
            self.card, ":close :gx31 :lens1 b145 " + LUT + " =Twin S b20 =Input_base R b20",
            "=Off P b22", ":busy K400 b22", "K400 b22", "B b24", ":free =Input_base L b20")
        self.assertEqual([(s["film"], s["live_name"]) for s in (start, off, original, trial, done, restored)],
                         [("-", "Twin"), (CHROME, "-"), ("-", "Twin"), (CHROME, "-"), ("-", "Twin"), (CHROME, "Twin")])
        self.assertEqual((original["opens"], trial["opens"]), (off["opens"], off["opens"]))
        self.assertEqual((original["table_sum"], done["table_sum"]), (start["table_sum"], start["table_sum"]))
        self.assertEqual(off["table_sum"], trial["table_sum"])

    def test_active_lut_chart_reuses_table_while_adjusting_opacity(self):
        start, ninety, eighty, other, back, up, reloaded = boot(
            self.card, SEPIA, "=Opacity L b22", "L b22", "=Bleach_bypass b24",
            "=Sepia b24", ":busy =Opacity R b22", ":free R b22")
        self.assertEqual([s["opacity"] for s in (start, ninety, eighty, up, reloaded)], [100, 90, 80, 90, 100])
        self.assertEqual(start["opens"], eighty["opens"])
        self.assertGreater(other["opens"], eighty["opens"])
        self.assertEqual([s["opens"] for s in (back, up, reloaded)], [other["opens"]] * 3)
        self.assertEqual(len({s["table_sum"] for s in (start, ninety, eighty)}), 3)
        self.assertEqual((ninety["table_sum"], start["table_sum"]), (up["table_sum"], reloaded["table_sum"]))
        self.assertEqual(reloaded["lut_recent"], ["Sepia"])

    def test_full_lists_no_eviction_then_reuse(self):
        names = re.findall(r'^\s*\{"([^"]+)"', (ROOT / "src/looks.c").read_text(), re.M)
        picks = ["=" + name.replace(" ", "_") + " K80000" for name in names[:49]]
        f, full, l, both, saved = boot(self.card, SHELF + " " + " ".join(picks[:48]), picks[48],
                                      LUT + " =Sepia K80000" + " D K80000" * 47, "D K80000", SAVE)
        for key, before, after in (("films", f, full), ("luts", l, both)):
            self.assertEqual(len(before[key]), 48)
            self.assertEqual(before[key], after[key])
            self.assertFalse(after["starred"])
        self.assertFalse(saved["pending"])
        cold, reuse = boot(self.card, "b4", LUT + " =Sepia" + STAR + " D" * 48 + STAR)
        self.assertEqual((cold["films"], cold["luts"]), (f["films"], l["luts"]))
        self.assertEqual(reuse["luts"], l["luts"][1:] + [both["focus"]])

    def changed_pack(self, change):
        data = bytearray(PACK.read_bytes())
        rec = int.from_bytes(data[6:8], "little")
        a, b = 8 + 7 * rec, 8 + 5 * rec
        self.assertEqual(data[a:a+5], b"Sepia")
        if change == "swap":
            data[a:a+rec], data[b:b+rec] = data[b:b+rec], data[a:a+rec]
        elif change == "missing":
            data[a:a+5] = b"Other"
        elif change == "duplicate":
            data[b:b+20] = data[a:a+20]
        path = self.card / change
        path.write_bytes(data)
        return path

    def test_catalog_reordering(self):
        original, = boot(self.card, SEPIA + SAVE)
        moved, = boot(self.card, "b5", pack=self.changed_pack("swap"))
        self.assertEqual((original["live"], moved["live"]), (8, 6))
        self.assertEqual((moved["live_name"], moved["luts"], moved["lut_recent"]), ("Sepia", ["Sepia"], ["Sepia"]))
        self.assertEqual(original["table_sum"], moved["table_sum"])

    def test_missing_and_duplicate_names_never_match_another_slot(self):
        boot(self.card, SEPIA + SAVE)
        for change in ("missing", "duplicate"):
            s, = boot(self.card, "b5", pack=self.changed_pack(change))
            self.assertEqual((s["live"], s["luts"], s["lut_recent"]), (0, [], []))
            self.assertEqual((s["luts_hidden"], s["lut_recent_hidden"]), (1, 1))
        boot(self.card, SHELF + STAR + SAVE, pack=self.changed_pack("missing"))
        cold, = boot(self.card, "b5")
        self.assertEqual((cold["films"], cold["luts"], cold["lut_recent"]), ([CHROME], ["Sepia"], ["Sepia"]))
        self.assertEqual(cold["live"], 0)

    def test_card_rescan_uses_file_identity_and_invalidates_slot_cache(self):
        # LUT02.GX3 begins alone. Insert LUT01.GX3 ahead of it. Both say "Twin".
        a, b, c, d, e, f = boot(
            self.card, ":close :gx32 b45 " + LUT + " =Twin" + STAR + " S b22" + SAVE,
            ":gx33 b45", ":gx31 b45", LUT + " =Twin S b20" + SAVE,
            ":gx33 b45", LUT + " :browse1,0 S b20")
        self.assertEqual((a["live_name"], a["luts"]), ("Twin", ["Twin"]))
        self.assertEqual((b["live"], b["table_sum"]), (a["live"] + 1, a["table_sum"]))
        self.assertEqual((c["live"], c["luts"], c["luts_hidden"]), (0, [], 1))
        self.assertNotEqual(d["table_sum"], a["table_sum"])
        self.assertEqual((e["luts"], e["lut_recent_hidden"]), (["Twin"], 0))
        self.assertEqual((f["starred"], f["table_sum"]), (1, a["table_sum"]))

    def test_card_loss_restores_film_hidden_by_vlog_base(self):
        film, live, vlog, restored = boot(self.card, ":close :gx32 :lens1 b145",
                                          LUT + " =Twin S b26", "=Input_base S b21", ":close :gx30 b60")
        self.assertEqual((film["film"], live["film"], vlog["film"]), (CHROME, CHROME, "-"))
        self.assertEqual((restored["live"], restored["film"], restored["table_sum"]),
                         (0, CHROME, film["table_sum"]))
        self.assertEqual(restored["lut_recent_hidden"], 1)

    def test_film_preview_with_live_lut_and_failed_step(self):
        base, trial, saved, live, failed, cancel = boot(
            self.card, SHELF + " " + SEPIA, ":home b18 S b26 =Portra_400 P b20",
            "S b42", LUT + " =Bleach_bypass P b22", ":busy R b22", "P b28")
        self.assertEqual(trial["recent"], base["recent"])
        self.assertEqual(saved["recent"], [PORTRA, CHROME])
        self.assertEqual(saved["table_sum"], trial["table_sum"])
        self.assertEqual((failed["preview"], failed["focus"], failed["table_sum"]),
                         (1, "Bleach bypass", live["table_sum"]))
        self.assertEqual((cancel["film"], cancel["live_name"], cancel["table_sum"]),
                         (PORTRA, "Sepia", saved["table_sum"]))
        for s in (base, trial, saved, live, failed, cancel):
            self.assertEqual(s["lut_recent"], ["Sepia"])

    def test_migrate_recipe_history_and_keep_bindings(self):
        boot(self.card, SEPIA + SAVE)
        legacy = self.cfg.read_bytes().replace(b" / Library 1", b"")
        self.cfg.write_bytes(re.sub(rb"library=.*\n", b"recent0=174653391\nrecent1=197831194\n", legacy))
        s, = boot(self.card, "b5")
        self.assertEqual((s["loaded"], s["slots"], s["recent"]), (1, 2, [PORTRA, CHROME]))
        self.assertEqual((s["luts"], s["lut_recent"]), ([], ["Sepia"]))
        boot(self.card, LUT + " =Sepia" + STAR + SAVE)
        self.assertIn(b"library=v1/", self.cfg.read_bytes())
        self.assertNotIn(b"recent0=", self.cfg.read_bytes())

    def test_bad_library_envelope_recovers_from_new(self):
        boot(self.card, SEPIA + SAVE)
        raw = self.cfg.read_bytes()
        record = next(line for line in raw.splitlines(True) if line.startswith(b"library="))
        for bad in (b"", record + record, record.replace(b"v1", b"v2"), record[:-2] + b"!\n",
                    record.replace(b"v1//", b"v1/01234567/")):
            self.cfg.write_bytes(raw.replace(record, bad))
            self.new.write_bytes(raw)
            s, = boot(self.card, "b5")
            self.assertEqual((s["loaded"], s["films"], s["luts"]), (2, [], ["Sepia"]))

    def test_capacity_short_write_deferral_and_recovery(self):
        boot(self.card, SEPIA + SAVE)
        raw = self.cfg.read_bytes()
        limit = raw.index(b"library=") - raw.index(b"lens_auto=") + 10
        s, = boot(self.card, LUT + f" :cap{limit} =Sepia" + STAR + SAVE)
        self.assertTrue(s["save_issue"])
        self.assertEqual(raw, self.cfg.read_bytes())
        self.assertFalse(self.new.exists())
        busy, done = boot(self.card, LUT + " =Sepia :busy" + STAR + SAVE, ":free b150")
        self.assertEqual((busy["pending"], done["pending"]), (1, 0))
        cold, = boot(self.card, "b4")
        self.assertEqual((cold["luts"], cold["lut_recent"]), ([], ["Sepia"]))


if __name__ == "__main__":
    if sys.argv[1:] == ["--trace"]:
        with tempfile.TemporaryDirectory() as tmp:
            print(json.dumps(replay(Path(tmp)), ensure_ascii=False))
    else:
        unittest.main(verbosity=2)

"""Shutter contacts, menu events and storage interlocks on private simulator cards.

H is a single menu event. :half, :full and :up hold/release raw contacts.
These tests do not capture photos or model the camera's image pipeline.
"""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

from test_library import CHROME, LUT, PORTRA, SAVE, SHELF, STAR, TUNE, boot
from test_saves import DUAL, RETRY, record


class Shooting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="nova shutter ")
        self.addCleanup(tmp.cleanup)
        self.card = Path(tmp.name)

    def test_playback_is_opt_in_temporary_and_refuses_busy_camera(self):
        interface = ":home b18 =Interface S b20 =High_quality_playback"
        original, active, busy, off, again = boot(
            self.card, ":off" + SAVE, interface + " R" + SAVE,
            interface + " :busy L b20", ":free L" + SAVE, interface + " R" + SAVE)
        cold, = boot(self.card, SAVE)
        self.assertEqual([x["hq"] for x in (original, active, busy, off, again, cold)],
                         [0, 1, 1, 0, 1, 0])
        self.assertEqual(original["writes"], again["writes"])

    def test_one_confirmed_note_and_xmp_on_copy_only(self):
        tools = ":home b18 =Tools S b20"
        mark = tools + " =Tag_next_photo S b12 :close b18"
        keep = tools + " =Keep_photo_recipe S b12 S" + SAVE
        _, _, start, armed, shot, kept = boot(
            self.card, ":off :home b18 S b26 =Portra_400 S b25",
            TUNE + " =Strength L L" + SAVE, LUT + " =Sepia S b25 =Opacity L L" + SAVE, mark,
            ":full b3 :up :dcf101 b154", keep)
        self.assertEqual([x["writes"] for x in (armed, shot, kept)],
                         [start["writes"], start["writes"], start["writes"] + 1])
        cfg = self.card / "NOVA.CFG"
        saved = cfg.read_bytes()
        # The 100 -> 101 counter transition belongs to the capture numbered 100.
        self.assertIn(b"photo_note=v1,P1010100,0,60,0,0,0,80,", saved)
        current, = boot(self.card, SAVE)
        self.assertEqual(current["loaded"], 1)
        self.assertEqual(saved, cfg.read_bytes())
        raw_sidecar = self.card / "P1010100.XMP"
        raw_sidecar.write_bytes(b"existing RAW edits")
        # Only the JPEG signature and the matching DCF name are used.
        original = b"\xff\xd8\xff\xe1\x00\x02\xff\xd9"
        jpeg = self.card / "P1010100.JPG"
        wrong = self.card / "P1010101.JPG"
        for path in (jpeg, wrong):
            path.write_bytes(original)
        def export(path):
            return subprocess.run([sys.executable, "-B", "tools/photo_xmp.py", cfg, path],
                                  capture_output=True)
        self.assertNotEqual(export(wrong).returncode, 0)
        self.assertFalse(wrong.with_suffix(".JPG.xmp").exists())
        result = export(jpeg)
        self.assertEqual(result.returncode, 0, result.stderr)
        xmp = jpeg.with_suffix(".JPG.xmp")
        note = ET.parse(xmp)
        self.assertEqual([note.findtext(".//{*}" + key) for key in
                          ("Film", "Strength", "LUT", "Opacity", "GrainRequested")],
                         [PORTRA, "60", "Sepia", "80", "0"])
        self.assertEqual(jpeg.read_bytes(), original)
        self.assertEqual(raw_sidecar.read_bytes(), b"existing RAW edits")
        xmp.write_bytes(b"private edits")
        self.assertNotEqual(export(jpeg).returncode, 0)
        self.assertEqual(xmp.read_bytes(), b"private edits")
        cfg.write_bytes(saved.replace(b"P1010100", b"P1010101"))
        self.assertNotEqual(export(wrong).returncode, 0)
        (self.card / "NOVA.NEW").write_bytes(saved)
        fallback, = boot(self.card, ":close b10")
        self.assertEqual(fallback["loaded"], 2)

    def test_no_note_for_unmatched_shot_burst_or_early_confirmation(self):
        tools = ":home b18 =Tools S b20"
        mark = tools + " =Tag_next_photo S b12 :close b18"
        keep = tools + " =Keep_photo_recipe S b12 S" + SAVE
        for command in (":half b2 :up :dcf101 b160", ":full b3 :up :dcf103 b150",
                        ":full b2 :up :dcf101 b3", ":full b2 :up :dcf101 b155 :full b2 :up b150"):
            with self.subTest(command=command):
                boot(self.card, ":off :home b18 S b26 =Portra_400 S b25" + SAVE, mark,
                     command, keep)
                self.assertNotIn(b"photo_note=", (self.card / "NOVA.CFG").read_bytes())

    def test_compact_chip_follows_colour_and_hud_without_changing_lut(self):
        interface = ":home b18 =Interface S b20"
        start, film, mixed, paused, restored = boot(
            self.card, ":off :home b18 S b26 =Portra_400 S b25" + SAVE,
            interface + " =Compact_colour_chip R" + SAVE, LUT + " =Bleach_bypass S b26" + SAVE,
            ":home b18 K80000" + SAVE, ":home b18 K80000" + SAVE)
        self.assertEqual((start["chip_kind"], film["chip_kind"]), (1, 4 | (3 << 8)))
        self.assertEqual(film["chip"].strip(), PORTRA)
        self.assertEqual(film["table_sum"], start["table_sum"])
        self.assertEqual(mixed["chip"], PORTRA + " Bleach bypass")
        self.assertEqual(paused["chip_kind"], 1)
        self.assertNotIn(PORTRA, paused["chip"])
        cold, off, hidden = boot(self.card, SAVE, interface + " =Status_chip_in_live_view L" + SAVE,
                                 ":home b18 K80000" + SAVE)
        for state in (restored, cold):
            self.assertEqual((state["chip"], state["table_sum"]), (mixed["chip"], mixed["table_sum"]))
        self.assertEqual((off["chip"], hidden["chip"], hidden["paused"]), ("", "", 1))

    def test_fn_release_short_long_chord_busy_and_existing_combo(self):
        interface = ":home b18 =Interface S b20"
        native, _, short, chord, held, restored, shelf = boot(
            self.card, ":off :home b18 S b26 =Portra_400 S b25 :close :hold80,61",
            interface + " =Hold_Fn2 R" + SAVE,
            ":hold80,54", ":hold80,-60", ":hold80,55",
            ":hold80,180", interface + " =Hold_Fn2 R" + SAVE + " :hold80,55 b25")
        self.assertEqual((native["pulses"], short["pulses"], chord["pulses"]), (61, 8, 0))
        self.assertEqual([x["paused"] for x in (short, chord, held, restored)], [0, 0, 1, 0])
        self.assertEqual((held["pulses"], restored["pulses"], restored["table_sum"]),
                         (0, 0, native["table_sum"]))
        self.assertEqual((shelf["open"], shelf["focus"]), (1, PORTRA))
        cold, busy, reserved, afae = boot(
            self.card, ":close :hold80,4", ":busy :hold80,60",
            ":free " + interface + " =Open_NOVA_with R R :close :hold80000,62", ":hold400,64")
        self.assertEqual((cold["pulses"], busy["paused"], reserved["pulses"], afae["pulses"]),
                         (8, 0, 62, 64))
        self.assertFalse(busy["open"])

    def test_fn1_old_shortcut_stays_native_and_fn2_can_recall(self):
        interface = ":home b18 =Interface S b20"
        _, saved, edited = boot(
            self.card, ":off :home b18 S b26 =Classic_Chrome S b25",
            TUNE + " =Save_film_tuning S" + SAVE, TUNE + " =Strength L L" + SAVE)
        self.assertEqual((saved["strength"], edited["strength"]), (80, 60))
        cfg = self.card / "NOVA.CFG"
        old = cfg.read_bytes()
        self.assertIn(b"hold_fn1=0\n", old)
        cfg.write_bytes(old.replace(b"hold_fn1=0\n", b"hold_fn1=5\n"))
        tap, held, attempted, recall = boot(
            self.card, ":close b45 :hold80000,6", ":hold80000,100",
            interface + " =Hold_Fn1 R S" + SAVE + " :hold80000,55",
            interface + " =Hold_Fn2 R R R R R" + SAVE + " :hold80,100 b145")
        self.assertEqual(tap["loaded"], 1)
        for state, scans in ((tap, 6), (held, 100), (attempted, 55)):
            self.assertEqual((state["pulses"], state["action"], state["strength"]), (scans, 0, 60))
        self.assertEqual((recall["pulses"], recall["action"], recall["strength"]), (0, 5, 80))
        self.assertEqual((recall["table_sum"], recall["recent"]), (saved["table_sum"], saved["recent"]))
        self.assertIn(b"hold_fn1=0\n", cfg.read_bytes())
        self.assertIn(b"hold_fn2=5\n", cfg.read_bytes())

    def test_fn_identification_rejects_reserved_duplicate_and_forgets_masks(self):
        # These two bits are synthetic simulator inputs, not camera mappings.
        interface = ":off :home b18 =Interface S b20"
        _, afae, dup, three, four = boot(
            self.card, interface + " =Hold_Fn3 R R R =Hold_Fn4 R R R R"
            " =Identify_Fn3 S b20 K400 K400 S b15 B b20" + SAVE, ":hold400,60",
            interface + " =Identify_Fn3 S b20 K10000 K10000 S b20"
            " =Identify_Fn4 S b20 K10000 K10000 S b20 B b20 :close :hold20000,55",
            ":hold10000,55 b20", interface + " =Identify_Fn4 S b20 K20000 K20000 S b20"
            + SAVE + " :hold20000,55 b20")
        self.assertEqual((afae["pulses"], dup["pulses"]), (60, 55))
        self.assertEqual((three["lut_screen"], four["open"], four["action"]), (1, 1, 4))
        cold, = boot(self.card, ":close :hold10000,55")
        self.assertEqual((cold["pulses"], cold["open"]), (55, 0))

    def test_per_film_tuning_cold_start_compare_cancel_and_recall(self):
        shelf = ":home b18 S b26"
        _, portra, _, chrome = boot(
            self.card, ":off " + shelf + " =Portra_400 S b25",
            TUNE + " =Strength L L =Film_variant R =WB_warmth R =Save_film_tuning S" + SAVE,
            shelf + " =Classic_Chrome S b25",
            TUNE + " =Strength R =WB_warmth L =Save_film_tuning S" + SAVE)
        self.assertEqual((portra["strength"], portra["variant"], portra["warm"]), (60, 1, 1))
        self.assertEqual((chrome["strength"], chrome["variant"], chrome["warm"]), (70, 0, 0))
        b, a, again, cancel, selected, recalled, removed = boot(
            self.card, shelf + " =Portra_400 P b25", "t618,52 b21", "t618,52 b21", "H b20",
            shelf + " =Portra_400 S b25", TUNE + " =Strength R =Recall_film_tuning S b23",
            "=Delete_film_tuning S b10 S" + SAVE)
        for expected, states in ((chrome, (a, cancel)), (portra, (b, again, selected, recalled, removed))):
            for state in states:
                for key in ("table_sum", "strength", "variant", "film", "warm", "tint", "grain"):
                    self.assertEqual(state[key], expected[key], key)
        self.assertEqual(cancel["recent"], chrome["recent"])
        self.assertEqual((self.card / "NOVA.CFG").read_bytes().count(b"film_tune="), 1)

    def test_film_tuning_preserves_lut_and_is_distinct_from_lens_binding(self):
        start, saved, lens, other, lut, selected = boot(
            self.card, ":close :lens2 b145", TUNE + " =Strength L L =Save_film_tuning S" + SAVE,
            TUNE + " =Recall_lens_recipe S" + SAVE, ":close :lens1 b145",
            LUT + " =Sepia S b25 =Opacity L L" + SAVE, ":home b18 S b26 =Portra_400 S b25")
        self.assertEqual((start["strength"], saved["strength"], lens["strength"]), (80, 60, 80))
        self.assertEqual(other["film"], CHROME)
        self.assertEqual((selected["film"], selected["strength"], selected["live_name"], selected["opacity"]),
                         (PORTRA, 60, "Sepia", 80))
        self.assertEqual(selected["lut_recent"], lut["lut_recent"])

    def test_film_tuning_rejects_partial_duplicate_and_excess_records(self):
        boot(self.card, ":off :home b18 S b26 =Portra_400 S b25",
             TUNE + " =Strength L L =Save_film_tuning S" + SAVE)
        cfg = self.card / "NOVA.CFG"
        raw = cfg.read_bytes()
        line = next(k for k in raw.splitlines(True) if k.startswith(b"film_tune="))
        def encode(key, strength):
            body = f"v1,{key},100,{strength},0,1,0,0,0,".encode()
            check = 37
            for ch in body:
                check = (33 * check + ch) & 0x0fffffff
            return b"film_tune=" + body + str(check).encode() + b"\n"
        for bad in (line + line, line[:-6] + b"\n", encode(1, 101),
                    b"".join(encode(i, 50) for i in range(1, 18))):
            cfg.write_bytes(raw.replace(line, bad))
            (self.card / "NOVA.NEW").write_bytes(raw)
            state, = boot(self.card, ":close b10")
            self.assertEqual((state["loaded"], state["film"], state["strength"]), (2, PORTRA, 60))

    def test_tuning_transfer_between_virtual_cards(self):
        import runpy
        tool = runpy.run_path("tools/film_tuning.py")
        _, tuned = boot(self.card, ":off :home b18 S b26 =Portra_400 S b25",
                        TUNE + " =Strength L L =WB_tint L =Save_film_tuning S" + SAVE)
        src = (self.card / "NOVA.CFG").read_bytes()
        package = tool["export_pack"](src)
        self.assertNotIn(b"library=", package)
        dst = self.card / "second"
        dst.mkdir()
        boot(dst, ":off :home b18 S b26 =Classic_Chrome S b25" + SAVE)
        cfg = dst / "NOVA.CFG"
        plain = cfg.read_bytes()
        for damaged in (package[:-1], package[:-7], package.replace(b",60,", b",80,")):
            with self.assertRaises(ValueError):
                tool["merge"](plain, damaged)
        cfg.write_bytes(tool["merge"](plain, package))
        after, = boot(dst, ":home b18 S b26 =Portra_400 S b25")
        self.assertEqual((after["loaded"], after["strength"], after["tint"], after["table_sum"]),
                         (1, 60, -1, tuned["table_sum"]))

    def test_home_pause_restores_output_without_committing_a_selection(self):
        film = ":off " + SHELF + " =Portra_400 S b25"
        mix = LUT + " =Sepia S b25 =Opacity L L" + SAVE
        _, before, paused, still, after, again = boot(
            self.card, film, mix, ":home b18 K80000 b18", "S b15 :close b145",
            ":home b18 K80000 b18 :close b145", ":home b18 K80000 :close b145")
        self.assertNotEqual(before["table_sum"], 0)
        self.assertEqual(before["opacity"], 80)
        for state in (paused, still, again):
            self.assertEqual((state["paused"], state["table_sum"]), (1, 0))
        cold, = boot(self.card, ":close b45")
        for state in (after, cold):
            self.assertEqual((state["paused"], state["table_sum"]), (0, before["table_sum"]))
        for state in (paused, still, after, again, cold):
            for key in ("film", "live_name", "strength", "variant", "opacity", "recent", "lut_recent"):
                self.assertEqual(state[key], before[key], key)
        self.assertEqual(again["writes"], before["writes"])

    def test_colour_pause_interlocks_and_lens_change(self):
        before, busy, rec, shutter, paused, changed, resumed = boot(
            self.card, ":close :modeP :lens1 b145", ":home b18 :busy K80000",
            ":free r1 K80000", "r0 :half K80000", ":up b145 K80000",
            ":close :lens2 b145", ":home b18 K80000")
        for state in (busy, rec, shutter, resumed):
            self.assertEqual((state["paused"], state["table_sum"]), (0, before["table_sum"]))
        for state in (paused, changed):
            self.assertEqual((state["paused"], state["film"], state["table_sum"]), (1, CHROME, 0))

    def test_lumix_mono_curve_strength_colour_toggle_and_restart(self):
        mono, tone_only, again, zero, low, rich, full = boot(
            self.card, ":off " + SHELF + " =Monochrome S b35",
            TUNE + " =Look_colour S b18", "S b18", "=Strength " + "L " * 8 + "b18",
            "R b18", ":home b18 S b26 =L.Monochrome S b32",
            TUNE + " =Strength " + "R " * 9 + "b18" + SAVE)
        cold, = boot(self.card, "b12")
        self.assertEqual((mono["film"], rich["film"], cold["film"]),
                         ("Monochrome", "L.Monochrome", "L.Monochrome"))
        self.assertEqual([s["strength"] for s in (mono, zero, low, rich, full, cold)],
                         [80, 0, 10, 10, 100, 100])
        for state in (tone_only, zero):
            self.assertFalse(state["table"])
        for state in (mono, again, low, rich, full, cold):
            self.assertEqual((state["table"], state["live"], state["grain"]), (1, 0, 1))
            self.assertEqual(state["table_sum"], mono["table_sum"])
            self.assertFalse(state["errors"])

    def test_lumix_mono_preview_and_live_lut_are_reversible(self):
        mono, tinted, clear, trial, original, cancel = boot(
            self.card, ":off " + SHELF + " =L.Monochrome S b35",
            LUT + " =Sepia S b28", "=Sepia S b28",
            ":home b18 S b26 =Portra_400 P b28", "K400 b22", ":half H b28 :up b145")
        self.assertEqual((tinted["live_name"], trial["film"]), ("Sepia", PORTRA))
        for state in (tinted, trial):
            self.assertNotEqual(state["table_sum"], mono["table_sum"])
        for state in (clear, original, cancel):
            self.assertEqual((state["film"], state["table"], state["live"]), ("L.Monochrome", 1, 0))
            self.assertEqual(state["table_sum"], mono["table_sum"])
        self.assertFalse(cancel["preview"] or cancel["open"])

    def test_compare_to_original_then_shutter_preserves_both_libraries(self):
        _, saved, preview, original, half, full, idle = boot(
            self.card, ":off " + SHELF + " =Portra_400" + STAR + " S b34",
            LUT + " =Sepia" + STAR + " S b24" + SAVE,
            LUT + " =Bleach_bypass P b28", "K400 b22",
            ":busy :half H b28", ":full b145", ":up :free b142")
        self.assertEqual(preview["live_name"], "Bleach bypass")
        self.assertNotEqual(preview["table_sum"], saved["table_sum"])
        self.assertEqual((original["preview"], original["original"]), (1, 1))
        self.assertEqual(original["table_sum"], saved["table_sum"])
        self.assertFalse(half["open"])
        cold, = boot(self.card, "b10")
        for state in (half, full, idle, cold):
            self.assertEqual((state["film"], state["live_name"]), (PORTRA, "Sepia"))
            self.assertEqual(state["table_sum"], saved["table_sum"])
            for key in ("films", "recent", "luts", "lut_recent"):
                self.assertEqual(state[key], [PORTRA] if key in ("films", "recent") else ["Sepia"])
            self.assertFalse(state["preview"] or state["pending"] or state["errors"])
        self.assertEqual(idle["writes"], saved["writes"])

    def test_two_cancelled_previews_keep_independent_strength_and_opacity_after_boot(self):
        # At 80% synthetic Sepia can round back to the film-only table.
        # These two LUTs remain distinguishable in both catalogues.
        film, saved, trial, original, cancel, preview, restored = boot(
            self.card, ":off " + SHELF + " =Portra_400" + STAR + " S b44 " + TUNE + " =Strength L L b26",
            LUT + " =Bleach_bypass" + STAR + " S b28 =Opacity L L b26" + SAVE,
            LUT + " =False_colour P b28", "K400 b22", ":half H b28 :up b145",
            ":home b18 S b26 =Classic_Chrome P b28", ":half H b28 :up b145")
        cold, = boot(self.card, "b12")
        self.assertEqual((trial["live_name"], preview["film"]), ("False colour", CHROME))
        self.assertTrue(trial["preview"] and original["original"] and preview["preview"])
        self.assertEqual(len({s["table_sum"] for s in (film, saved, trial, preview)}), 4)
        self.assertEqual(original["table_sum"], saved["table_sum"])
        self.assertEqual(restored["writes"], saved["writes"])
        for state in (saved, cancel, restored, cold):
            self.assertEqual((state["film"], state["strength"]), (PORTRA, 60))
            self.assertEqual((state["live_name"], state["opacity"]), ("Bleach bypass", 80))
            self.assertEqual(state["table_sum"], saved["table_sum"])
            self.assertEqual((state["films"], state["recent"]), ([PORTRA], [PORTRA]))
            self.assertEqual((state["luts"], state["lut_recent"]), (["Bleach bypass"], ["Bleach bypass"]))
            self.assertFalse(state["preview"] or state["pending"] or state["errors"])

    def test_compact_shelf_shutter_cancels_the_tuned_film_preview(self):
        tuned, preview, half, idle = boot(
            self.card, ":off " + SHELF + " =Portra_400 S b44 " + TUNE +
            " =Strength L L =Film_WB R =WB_warmth R =WB_tint L =Film_variant R b14"
            " =Grain_type R =Grain_(photos) R =Texture_(video_/_live) R R b24" + SAVE,
            "low :home b16 S b24 =Classic_Chrome P b20",
            ":busy :half H b32", ":up :free b158")
        self.assertEqual((preview["low"], preview["film"], preview["preview"]), (1, CHROME, 1))
        self.assertNotEqual(preview["table_sum"], tuned["table_sum"])
        cold, = boot(self.card, "b10")
        for state in (tuned, half, idle, cold):
            self.assertEqual((state["film"], state["variant"], state["strength"]), (PORTRA, 1, 60))
            self.assertEqual((state["awb"], state["warm"], state["tint"]), (0, 1, -1))
            self.assertEqual((state["grain"], state["grain_type"], state["video_texture"]), (2, 1, 2))
            self.assertEqual(state["table_sum"], tuned["table_sum"])
            self.assertFalse(state["preview"] or state["pending"] or state["errors"])
        self.assertEqual(idle["writes"], tuned["writes"])

    def test_pending_lut_survives_shutter_recording_and_busy_card(self):
        seq = boot(self.card, DUAL, LUT + " =Sepia" + STAR + " S b18 :half H b145",
                   ":full b150", ":up b72", "r1 b148", "r0 :busy b145", ":free b145")
        self.assertTrue(seq[4]["rec"] and seq[5]["busy"])
        self.assertEqual([s["writes"] for s in seq], [1, 1, 1, 1, 1, 1, 2])
        self.assertEqual([s["pending"] for s in seq], [0, 1, 1, 1, 1, 1, 0])
        self.assertFalse(any(s["errors"] for s in seq))
        self.assertEqual([record(self.card / f"NVA80{i}.SAV")[0] for i in "AB"], [3, 2])
        cold, = boot(self.card, "b4")
        self.assertEqual((cold["loaded"], cold["luts"], cold["live_name"]), (3, ["Sepia"], "Sepia"))

    def test_manual_retry_after_torn_slot_respects_held_shutter(self):
        _, half, failed, stopped, retry, idle = boot(
            self.card, DUAL, ":tearA " + LUT + " =Sepia" + STAR + " S b18 :half H b150",
            ":up b190", "b180", ":intact :full " + RETRY, ":up b180")
        self.assertEqual([s["errors"] for s in (half, failed, stopped, retry, idle)], [0, 1, 3, 3, 3])
        self.assertTrue(stopped["save_issue"])
        self.assertEqual((retry["writes"], retry["pending"]), (1, 1))
        self.assertEqual((idle["writes"], idle["pending"], idle["save_issue"]), (2, 0, 0))
        self.assertEqual(record(self.card / "NVA80A.SAV")[0], 3)
        cold, = boot(self.card, "b4")
        self.assertEqual((cold["loaded"], cold["live_name"], cold["luts"]), (3, "Sepia", ["Sepia"]))

    def test_demo_lens_change_waits_for_shutter_card_and_recording(self):
        seq = boot(self.card, ":close :modeP :lens1 b145", ":half :lens2 b36",
                   ":full b145", ":up :busy b122", ":free r1 b135", "r0 b160")
        self.assertEqual([s["lens"] for s in seq], [1, 2, 2, 2, 2, 2])
        self.assertEqual([s["film"] for s in seq], [CHROME] * 5 + [PORTRA])
        self.assertEqual([s["writes"] for s in seq], [1] * 5 + [2])
        self.assertFalse(any(s["errors"] for s in seq))

    def test_demo_lens_removal_unknown_and_custom_dial_do_not_select_a_film(self):
        states = boot(self.card, ":close :modeP :lens1 :zoom25 b155", ":lens0 b80",
                      ":lens3 b95", ":modeC :lens2 b95", ":modeA b155", ":zoom25 b155")
        self.assertEqual([s["lens"] for s in states], [1, 0, 3, 2, 2, 2])
        self.assertEqual([s["status"] for s in states[1:3]], ["No lens", "Unassigned"])
        self.assertEqual([s["film"] for s in states], [CHROME] * 4 + [PORTRA] * 2)
        self.assertEqual([s["writes"] for s in states], [1] * 4 + [2] * 2)
        self.assertFalse(any(s["errors"] for s in states))

    def test_grain_stages_during_held_shutter_and_card_activity(self):
        for choice, steps, expected in (
                ("off", "", (1, 0, 0, 0)),
                ("Lumix", " =Grain_(photos) R b14", (2, 0, 1, 1)),
                ("Rough", " =Grain_type R =Grain_(photos) R b14", (2, 1, 1, 0))):
            with self.subTest(choice=choice), tempfile.TemporaryDirectory() as tmp:
                card = Path(tmp)
                states = boot(card, ":off " + SHELF + " =Portra_400 S b44 " + TUNE + steps + SAVE,
                              ":half :busy b20", ":full b156", ":up b146", ":free b165")
                for state in states:
                    self.assertEqual((state["grain"], state["grain_type"],
                                      state["grain_stage"], state["lumix_stage"]), expected)
                    self.assertEqual(state["writes"], states[0]["writes"])
                    self.assertFalse(state["pending"] or state["errors"])
                cold, = boot(card, "b12")
                self.assertEqual((cold["grain"], cold["grain_type"]), expected[:2])
                self.assertEqual((cold["grain_stage"], cold["lumix_stage"]), (0, 0))

    def test_grain_is_opt_in_each_session_and_can_be_removed(self):
        fine, rough, saved = boot(
            self.card, ":off " + SHELF + " =Portra_400 S b44 " + TUNE + " =Grain_(photos) R b14",
            "=Grain_type R b14", "=Grain_type L b14" + SAVE)
        cold, changed, off = boot(self.card, "b10", TUNE + " =Grain_(photos) R b14",
                                  "=Grain_(photos) L L b14")
        # The stored choice and actual installation requests are distinct.
        self.assertEqual([s["grain"] for s in (saved, cold, changed, off)], [2, 2, 3, 1])
        self.assertEqual([(s["grain_stage"], s["lumix_stage"])
                          for s in (fine, rough, saved, cold, changed, off)],
                         [(1, 1), (1, 0), (1, 1), (0, 0), (2, 2), (0, 0)])

    def test_confirm_saved_grain_after_boot_without_changing_strength(self):
        for kind, change in ((0, ""), (1, " =Grain_type R")):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                card = Path(tmp)
                boot(card, ":off " + SHELF + " =Portra_400 S b44 " + TUNE +
                     change + " =Grain_(photos) R b14" + SAVE)
                cold, opened, cancelled, accepted = boot(
                    card, TUNE + " =Grain_(photos) b18", "S b16", "B b16", "S b16 S b16")
                for s in (cold, opened, cancelled, accepted):
                    self.assertEqual((s["grain"], s["grain_type"]), (2, kind))
                for s in (cold, opened, cancelled):
                    self.assertEqual((s["grain_stage"], s["lumix_stage"]), (0, 0))
                self.assertEqual((accepted["grain_stage"], accepted["lumix_stage"]), (1, 1 - kind))
                again, = boot(card, "b18")
                self.assertEqual((again["grain_stage"], again["lumix_stage"]), (0, 0))

    def test_grain_refusals_leave_the_reported_fallback(self):
        for fault, expected, message in (
                (":grain_mismatch", (1, 0, 0), "left off"),
                (":lumix_mismatch", (2, 1, 0), "Rough grain used")):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as tmp:
                state, = boot(Path(tmp), ":off " + SHELF + " =Portra_400 S b44 " +
                              TUNE + " " + fault + " =Grain_(photos) R b14")
                self.assertEqual((state["grain"], state["grain_stage"], state["lumix_stage"]), expected)
                self.assertIn(message, state["effect_status"])


if __name__ == "__main__":
    unittest.main()

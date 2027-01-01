"""Shutter contacts, menu events and storage interlocks on private simulator cards.

H is a single menu event. :half, :full and :up hold/release raw contacts.
These tests do not capture photos or model the camera's image pipeline.
"""
from pathlib import Path
import tempfile
import unittest

from test_library import CHROME, LUT, PORTRA, SAVE, SHELF, STAR, TUNE, boot
from test_saves import DUAL, RETRY, record


class Shooting(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="nova shutter ")
        self.addCleanup(tmp.cleanup)
        self.card = Path(tmp.name)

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

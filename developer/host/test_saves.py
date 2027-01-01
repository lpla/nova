"""Exercise autosave through menu commands on a private native or Unicorn card."""
from pathlib import Path
import struct
import tempfile
import unittest

from test_library import LUT, SAVE, STAR, boot

TOOLS = ":home b18 =Tools S b22 "
DUAL = TOOLS + "=Redundant_saves S b20" + SAVE
RETRY = TOOLS + "=Retry_save S b20" + SAVE
SEPIA = LUT + " =Sepia S b18" + SAVE
BLEACH = LUT + " =Bleach_bypass S b18" + SAVE


def checksum(data):
    h = 2166136261
    for byte in data:
        h = ((h ^ byte) * 16777619) & 0xffffffff
    return h


def record(path):
    raw = path.read_bytes()
    magic, seq, size = struct.unpack_from("<4sII", raw)
    body = raw[12:-4]
    if (magic != b"GXS\x01" or size != len(body) or not body.endswith(b"end\n") or
            checksum(raw[:-4]) != struct.unpack("<I", raw[-4:])[0]):
        raise AssertionError("Invalid snapshot")
    return seq, body


class Saves(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.card = Path(tmp.name)
        self.cfg, self.new, self.a, self.b = [
            self.card / name for name in ("NOVA.CFG", "NOVA.NEW", "NVA80A.SAV", "NVA80B.SAV")
        ]

    def test_round_trip_new_and_unknown_lines(self):
        text = b"look_strength=75\nother.fork=1=two\ns9.future=abc\nlens_custom=on\n"
        self.cfg.write_bytes(b"# broken")
        self.new.write_bytes(text)
        start, enabled = boot(self.card, "b18", DUAL)
        self.assertEqual((start["loaded"], enabled["pending"]), (2, 0))
        self.assertEqual((self.cfg.read_bytes(), self.new.read_bytes()), (b"# broken", text))
        self.assertEqual((record(self.a)[0], record(self.b)[0]), (1, 2))
        self.assertEqual(record(self.a)[1], record(self.b)[1])
        self.assertIn(b"other.fork=1=two\ns9.future=abc\nlens_custom=on\n", record(self.a)[1])
        changed, = boot(self.card, SEPIA)
        self.assertEqual((changed["loaded"], record(self.a)[0], record(self.b)[0]), (4, 3, 2))
        self.assertEqual(self.new.read_bytes(), text)
        off, = boot(self.card, DUAL)
        self.assertEqual((off["loaded"], off["live_name"]), (3, "Sepia"))
        self.assertFalse(any(f.exists() for f in (self.a, self.b, self.new)))
        self.assertEqual(self.cfg.read_bytes().count(b"other.fork=1=two\n"), 1)
        cold, = boot(self.card, "b18")
        self.assertEqual((cold["loaded"], cold["strength"], cold["live_name"]), (1, 75, "Sepia"))

    def test_torn_second_seed_and_failed_export(self):
        self.cfg.write_bytes(b"look_strength=67\n")
        fail, = boot(self.card, ":tearB " + DUAL)
        self.assertTrue(fail["errors"])
        good = self.a.read_bytes()
        restored, = boot(self.card, ":tearCFG " + DUAL)
        self.assertEqual((restored["loaded"], restored["strength"]), (3, 67))
        self.assertTrue(restored["pending"])
        self.assertEqual(self.a.read_bytes(), good)
        cold, = boot(self.card, "b18")
        self.assertEqual((cold["loaded"], cold["strength"]), (3, 67))

    def test_retries_stop_and_resume_only_on_request_or_change(self):
        boot(self.card, DUAL, SEPIA)
        previous = self.a.read_bytes()
        fail, limit, quiet, retry = boot(self.card, ":tearB " + BLEACH, "b190", ":intact b190", RETRY)
        self.assertTrue(fail["pending"])
        self.assertEqual((limit["errors"], limit["save_issue"]), (3, 3))
        self.assertEqual((quiet["errors"], quiet["writes"], quiet["pending"]), (3, 0, 1))
        self.assertEqual((retry["writes"], retry["pending"]), (1, 0))
        self.assertEqual((self.a.read_bytes(), record(self.b)[0]), (previous, 4))
        self.assertEqual(boot(self.card, "b5")[0]["live_name"], "Bleach bypass")

    def test_corruption_uses_older_slot_then_untouched_cfg(self):
        legacy = b"look_strength=77\n"
        self.cfg.write_bytes(legacy)
        boot(self.card, DUAL, SEPIA, BLEACH)
        a, b = self.a.read_bytes(), self.b.read_bytes()
        for i in (4, 8, 24, len(b) - 1):
            with self.subTest(offset=i):
                self.b.write_bytes(b[:i] + bytes([b[i] ^ 1]) + b[i + 1:])
                cold, = boot(self.card, ":close b145")
                self.assertEqual((cold["loaded"], cold["live_name"], cold["writes"]), (3, "Sepia", 0))
        self.a.write_bytes(a[:24])
        old, = boot(self.card, ":close b145")
        self.assertEqual((old["loaded"], old["strength"], old["writes"]), (1, 77, 0))
        self.assertEqual(self.cfg.read_bytes(), legacy)
        self.cfg.unlink()
        broken, = boot(self.card, SEPIA)
        self.assertEqual((broken["loaded"], broken["save_issue"], broken["writes"]), (-1, 2, 0))
        self.assertFalse(self.cfg.exists())

    def test_reboot_busy_preview_and_card_swap(self):
        boot(self.card, DUAL, SEPIA)
        first = self.a.read_bytes()
        preview, waiting, saved, swap = boot(self.card,
            LUT + " =Bleach_bypass P b155", "B b24 :busy =Sepia" + STAR + SAVE,
            ":free b150", ":gx31 b48 " + BLEACH)
        self.assertEqual((preview["preview"], preview["writes"], waiting["writes"]), (1, 0, 0))
        self.assertEqual((saved["writes"], saved["luts"]), (1, ["Sepia"]))
        self.assertEqual((swap["writes"], swap["pending"]), (1, 1))
        self.assertEqual(self.a.read_bytes(), first)
        self.assertEqual(boot(self.card, "b4")[0]["live_name"], "Sepia")

    def test_unknown_format_and_excess_keys_do_not_get_overwritten(self):
        self.a.write_bytes(b"OTHER")
        self.cfg.write_bytes(b"look_strength=76\n")
        conflict, = boot(self.card, DUAL)
        self.assertEqual((conflict["writes"], self.a.read_bytes()), (0, b"OTHER"))
        self.assertFalse(self.b.exists())
        raw = b"look_strength=76\nfuture=" + b"x" * 512 + b"\n"
        self.cfg.write_bytes(raw)
        overflow, = boot(self.card, SEPIA)
        self.assertEqual((overflow["writes"], overflow["save_issue"]), (0, 1))
        self.assertEqual(self.cfg.read_bytes(), raw)


if __name__ == "__main__":
    unittest.main(verbosity=2)

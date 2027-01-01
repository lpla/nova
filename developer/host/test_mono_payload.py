"""Exercise the actual 1.3 plan builder and packed tables. No image processor."""
from collections import Counter
from pathlib import Path
import struct
import sys
import unittest

from payload_vm import StubImage

LOCAL = ("cur_plan", "comp_tab", "film_tab", "film_ok", "film_key",
         "first_gx3", "lut_tab", "lut_loaded", "lut_loaded_base")
Y = (0, 8, 16, 24, 32, 40, 48, 56, 63)
MONO = b"".join(bytes((y, 32, 32)) * 81 for y in Y)


class Mono(unittest.TestCase):
    def setUp(self):
        d = self.d = StubImage(IMAGE, local=LOCAL)
        s = self.s = d.symbols
        self.enabled = False
        d.stub("p_ip_hook", self.publish)
        d.word(s["film_wb_on"], 0)
        # 32-bit layout of look in looks.h. Resolve by name across catalogues.
        self.ids = {}
        for i in range(d.read(s["n_looks"])):
            name = d.read(s["looks"] + i * 76)
            self.ids[bytes(d.vm.mem_read(name, 32)).split(b"\0", 1)[0].decode()] = i + 1

    def publish(self, on, *_):
        self.enabled = bool(on)
        return 1

    def select(self, name, strength, colour=1):
        d, s = self.d, self.s
        d.vm.mem_write(s["cfg"], struct.pack("<4I", self.ids[name] if name else 0, strength, 0, colour))
        d.call("feat_apply_engine")
        plan = d.read(s["cur_plan"])
        self.assertEqual(self.enabled, bool(plan))
        if not plan:
            return None
        self.assertEqual(d.vm.mem_read(plan + 4, 2), b"\1\7")
        # plan.packed starts at offset 64. Verify the absolute output that
        # would be supplied to both paths, including the final lattice cell.
        return list(struct.iter_unpack("<HH", d.vm.mem_read(plan + 64, 729 * 4)))

    def test_neutral_table_at_partial_and_full_strength(self):
        for name in ("Monochrome", "L.Monochrome"):
            for strength in (1, 10, 50, 80, 90, 100):
                with self.subTest(name=name, strength=strength):
                    packed = self.select(name, strength)
                    self.assertIsNotNone(packed)
                    self.assertEqual(Counter(packed), Counter({(y, 32 * 64 + 32): 81 for y in Y}))
                    self.assertEqual(self.d.vm.mem_read(self.s["comp_tab"], len(MONO)), MONO)

    def test_off_and_tone_only_clear_previous_table(self):
        for args in (("Monochrome", 0), ("L.Monochrome", 80, 0), ("Vivid", 100), (None, 100)):
            self.assertIsNotNone(self.select("Monochrome", 80))
            self.assertIsNone(self.select(*args))

    def test_live_lut_is_applied_after_mono(self):
        d, s = self.d, self.s
        d.word(s["n_luts"], 1)
        d.word(s["first_gx3"], 1)
        d.word(s["lut_loaded"], 0)
        d.word(s["lut_loaded_base"], 0)
        d.word(s["cfg"] + 14 * 4, 1)
        # A camera-style overlay with a distinct tint on the neutral axis.
        table = bytearray()
        for y in Y:
            for cb in Y:
                for cr in Y:
                    table.extend((y, 29 if cb == 32 else cb, 37 if cr == 32 else cr))
        d.vm.mem_write(s["lut_tab"], bytes(table))
        for opacity, cb, cr in ((100, 29, 37), (0, 32, 32), (100, 29, 37)):
            d.word(s["ui_lut_strength"], opacity)
            out = self.select("L.Monochrome", 80)
            self.assertEqual({value for _, value in out}, {cb * 64 + cr})
        self.assertGreater(len(set(self.select("Vivid", 80))), 9)

    def test_lut_film_retains_existing_blend(self):
        d, s = self.d, self.s
        name = "L.Monochrome D"
        d.word(s["film_ok"], 1)
        d.word(s["film_key"], 8 * self.ids[name])
        d.vm.mem_write(s["film_tab"], MONO)
        for strength, coloured in ((80, 720), (100, 0)):
            out = self.select(name, strength)
            self.assertEqual(sum(pair != 32 * 64 + 32 for _, pair in out), coloured)

    def test_optional_local_reference(self):
        if not REFERENCE:
            self.skipTest("local release LUTs not supplied")
        from pack import read
        pack = read(REFERENCE)
        start = 8 + 2212 * 9
        self.assertEqual(pack[start:start + 20].split(b"\0", 1)[0], b"Mono (luma only)")
        self.assertEqual(pack[start + 24:start + 24 + len(MONO)], MONO)


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    REFERENCE = Path(sys.argv.pop(1)) if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else None
    unittest.main()

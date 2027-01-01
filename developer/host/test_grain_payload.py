"""Run NOVA's linked grain worker on small synthetic bands, without a camera.

The native blend is a sentinel. These checks cover NOVA's decision about
replacing the sentinel and which planes it writes, never real JPEGs or AF.
"""
from pathlib import Path
import struct
import sys
import unittest

from payload_vm import StubImage


class Grain(unittest.TestCase):
    BASE = 0x21000000
    Y, C, OUT_Y, OUT_C = (0x21001000, 0x21002000, 0x21003000, 0x21004000)
    STRIDE, H = 32, 4

    def setUp(self):
        d = self.d = StubImage(IMAGE)
        for address in (self.BASE, self.Y, self.C, self.OUT_Y, self.OUT_C):
            d.page(address)
        self.now = 2000
        self.priorities = []
        self.flushes = []
        self.rq = self.BASE + 0x13C
        self.native = 0
        self.length = self.STRIDE * self.H
        self.luma = bytes([128]) * self.length
        self.chroma = bytes(range(self.length))
        self.rough = bytes([41]) * self.length
        d.vm.mem_write(self.Y, self.luma)
        d.vm.mem_write(self.C, self.chroma)
        d.stub(0xE31D2, self.blend)
        d.stub(0x325E8, lambda *_: self.now)
        d.stub(0x2E6F0, lambda ptr, *_: d.word(ptr, 58))
        d.stub(0x2CE18, lambda tid, value, _: self.priorities.append((tid, value)))
        d.stub(0x20BB2, lambda at, size, _: self.flushes.append((at, size)))
        d.word(d.symbols["nova_g9_cfg"], 0x80000001)  # Lumix Low

    def blend(self, rq, *_):
        self.assertEqual(rq, self.rq)
        self.native += 1
        for address in (self.OUT_Y, self.OUT_C):
            self.d.vm.mem_write(address, self.rough)
        return 17  # check that NOVA preserves the worker's result

    def stats(self):
        return struct.unpack("<9I", self.d.vm.mem_read(self.d.symbols["nova_g9_stats"], 36))

    def band(self, n, *, forced=True, playback=False, bands=1, fmt=0, width=32):
        d = self.d
        d.word(d.symbols["grain_req"], (n << 1) | int(forced))
        d.word(self.BASE + 4, width)
        d.word(self.BASE + 8, self.H * bands)
        d.word(self.BASE + 20, self.Y)
        fields = [0] * 20
        fields[:3] = fmt, width, self.H
        fields[5:7] = self.Y, self.C
        fields[10] = self.STRIDE
        fields[12:14] = self.OUT_Y, self.OUT_C
        fields[19] = int(playback)
        d.vm.mem_write(self.rq, struct.pack("<20I", *fields))
        before = self.native
        self.assertEqual(d.call("nova_g9_blend", self.rq), 17)
        self.assertEqual(self.native, before + 1)
        self.assertEqual(d.vm.mem_read(self.Y, self.length), self.luma)
        self.assertEqual(d.vm.mem_read(self.C, self.length), self.chroma)
        return tuple(bytes(d.vm.mem_read(a, self.length)) for a in (self.OUT_Y, self.OUT_C))

    def test_luma_only_and_worker_priority(self):
        y, c = self.band(1)
        self.assertNotIn(y, (self.rough, self.luma))
        self.assertEqual(c, self.chroma)
        self.assertEqual(self.priorities, [(58, 154), (58, 44)])
        self.assertEqual(self.flushes, [(a, self.length) for a in (self.OUT_Y, self.OUT_C, self.Y, self.C)])
        self.assertEqual(self.stats()[:5], (1, 1, 0, 0, 0))

    def test_half_height_chroma_stays_within_band(self):
        _, c = self.band(1, fmt=1)
        half = self.length // 2
        self.assertEqual(c, self.chroma[:half] + self.rough[half:])

    def test_queue_and_idle_boundary(self):
        self.band(1)
        self.now += 200
        self.assertEqual(self.band(2)[1], self.chroma)  # close together, no queue
        self.now += 100
        self.assertEqual(self.band(4), (self.rough, self.rough))  # two requests outstanding
        self.now += 1499
        self.assertEqual(self.band(4), (self.rough, self.rough))  # caught up but still held
        self.now += 1500
        self.assertEqual(self.band(5)[1], self.chroma)
        self.assertEqual(self.stats()[:5], (5, 3, 2, 0, 0))

    def test_change_in_queue_does_not_split_the_current_picture(self):
        self.band(1, bands=2)
        self.now += 100
        self.assertEqual(self.band(3, bands=2)[1], self.chroma)
        self.assertEqual(self.stats()[6], 1)
        self.now += 100
        self.assertEqual(self.band(3, bands=2), (self.rough, self.rough))
        self.assertEqual(self.stats()[6], 2)

    def test_native_playback_invalid_and_disabled_keep_native_result(self):
        expected = (self.rough, self.rough)
        self.assertEqual(self.band(1, forced=False), expected)
        self.assertEqual(self.band(1, playback=True), expected)
        self.assertEqual(self.band(2, width=self.STRIDE + 1), expected)
        self.d.word(self.d.symbols["nova_g9_cfg"], 0)
        self.assertEqual(self.band(3), expected)
        self.assertFalse(self.flushes or self.priorities)
        self.assertEqual(self.stats()[:5], (4, 0, 0, 1, 1))


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)

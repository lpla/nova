"""Run NOVA's linked grain worker on small synthetic bands, without a camera.

The native blend is a sentinel. These checks cover NOVA's decision about
replacing the sentinel and which planes it writes, never real JPEGs or AF.
"""
from pathlib import Path
import struct
import sys
import unittest

from payload_vm import StubImage


class GrainNotice(unittest.TestCase):
    """Observe actual menu messages, independently of the shared status string."""
    # Word indices in the 1.3 config struct (src/feat.h).
    LIMIT, LEVEL, TYPE = 37, 47, 54

    def setUp(self):
        d = self.d = StubImage(IMAGE, local=("grain_changed", "limit_changed"))
        self.cfg = d.symbols["cfg"]
        self.toasts = []
        self.writes = []
        self.video = 0xfff5f7ff
        self.fault = None
        self.levels = []
        d.stub("p_peek32", lambda *_: self.video)
        d.stub("p_peek16", lambda *_: 0xb510)
        d.stub("p_code_patch", self.write)
        d.stub("menu_toast", self.toast)
        d.stub("grain_state", lambda *_: 0x100)
        d.stub("grain_set", self.set_level)
        d.stub("grain_off", lambda *_: 0)
        d.stub("g9g_hook_set", lambda *_: -1 if self.fault == "lumix" else 0)
        d.stub("g9g_hook_off", lambda *_: 0)

    def write(self, address, data, size):
        self.assertEqual(size, 4)
        self.video = self.d.read(data)
        self.writes.append((address, self.video))

    def toast(self, msg, ms, unused):
        text = bytes(self.d.vm.mem_read(msg, 80)).split(b"\0", 1)[0].decode()
        self.toasts.append((text, ms))

    def set_level(self, level, *_):
        self.levels.append(level)
        return -1 if self.fault == "grain" else 0

    def change(self, level, kind):
        self.d.word(self.cfg + 4 * self.LEVEL, level)
        self.d.word(self.cfg + 4 * self.TYPE, kind)
        self.d.call("grain_changed", 0)

    def test_boot_message_is_not_a_grain_result(self):
        self.d.call("feat_apply_rec_limit")
        status = self.d.call("feat_status")
        self.assertEqual(bytes(self.d.vm.mem_read(status, 20)), b"29:59 limit restored")
        self.change(2, 0)
        self.assertEqual(self.levels, [1])
        self.assertEqual(self.toasts, [])
        self.assertEqual(self.writes, [])

    def test_limit_messages_belong_only_to_the_video_setting(self):
        for off in (1, 0):
            self.d.word(self.cfg + 4 * self.LIMIT, off)
            self.d.call("limit_changed", 0)
            expected = "29:59 limit removed (takes effect at next recording)" if off else "29:59 limit restored"
            self.assertEqual(self.toasts, [(expected, 1800)])
            self.toasts.clear()
            previous = list(self.writes)
            for kind in (0, 1):
                for level in range(5):
                    self.change(level, kind)
            self.assertEqual(self.writes, previous)
            self.assertEqual(self.d.read(self.cfg + 4 * self.LIMIT), off)
            self.assertEqual(self.toasts, [])
        self.assertEqual([value for _, value in self.writes], [0xbd102000, 0xfff5f7ff])

    def test_both_warnings_survive_and_do_not_repeat_on_success(self):
        for stage, message in (("grain", "Grain: firmware bytes differ, left off"),
                               ("lumix", "Lumix grain: firmware bytes differ, Rough grain used")):
            self.fault = stage
            self.change(2, 0)
            self.assertEqual(self.toasts, [(message, 1400)])
            self.toasts.clear()
            self.fault = None
            self.change(2, 0)
            self.assertEqual(self.toasts, [])


class GrainBench(unittest.TestCase):
    BASE = 0x21000000
    Y, C, OUT_Y, OUT_C = (0x21001000, 0x21002000, 0x21003000, 0x21004000)
    STRIDE, H = 32, 4

    def setup_grain(self, image):
        d = self.d = StubImage(image, local=("hdr_mem",))
        self.assertEqual(d.ram, "grain_diag_open" in d.symbols)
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
        d.stub(0x325E8, lambda *_: self.now & 0xFFFFFFFF)
        d.stub(0x2E6F0, lambda ptr, *_: d.word(ptr, 58))
        d.stub(0x2CE18, self.priority)
        d.stub(0x20BB2, lambda at, size, _: self.flushes.append((at, size)))
        d.word(d.symbols["nova_g9_cfg"], 0x80000001)  # Lumix Low

    def priority(self, tid, value, _):
        self.priorities.append((tid, value))

    def blend(self, rq, *_):
        self.assertEqual(rq, self.rq)
        self.native += 1
        for address in (self.OUT_Y, self.OUT_C):
            self.d.vm.mem_write(address, self.rough)
        return 17  # check that NOVA preserves the worker's result

    def stats(self):
        return struct.unpack("<9I", self.d.vm.mem_read(self.d.symbols["nova_g9_stats"], 36))

    def band(self, n, *, forced=True, playback=False, bands=1, fmt=0, width=32, full_height=None):
        d = self.d
        d.word(d.symbols["grain_req"], (n << 1) | int(forced))
        d.word(self.BASE + 4, width)
        d.word(self.BASE + 8, self.H * bands if full_height is None else full_height)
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


class Grain(GrainBench):
    def setUp(self):
        self.setup_grain(IMAGE)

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
        # Five shots per level. Keep the request counter running across series.
        n = 0
        for level in (1, 2, 3):
            with self.subTest(level=level):
                self.d.word(self.d.symbols["nova_g9_cfg"], 0x80000000 | level)
                before = self.stats()
                self.assertEqual(self.band(n + 1)[1], self.chroma)
                self.assertEqual(self.stats()[7] >> 8, level)
                self.now += 200
                self.assertEqual(self.band(n + 2)[1], self.chroma)  # close together, no queue
                self.now += 100
                # Two requests outstanding. Keep both bands of this shot native.
                native = (self.rough, self.rough)
                self.assertEqual(self.band(n + 4, bands=2), native)
                self.now += 100
                self.assertEqual(self.band(n + 4, bands=2), native)
                self.now += 1499  # since the last band, 1,599 ms since the first
                self.assertEqual(self.band(n + 4), native)
                self.now += 1500
                self.assertEqual(self.band(n + 5)[1], self.chroma)
                after = self.stats()
                self.assertEqual(after[6] - before[6], 5)
                self.assertEqual(tuple(a - b for a, b in zip(after[:5], before[:5])), (6, 3, 2, 0, 0))
                n += 5
                self.now += 1500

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

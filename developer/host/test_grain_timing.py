"""Exercise the actual diagnostic worker, RAM publisher and host decoder in one VM.

The native blend, task priority calls and elapsed times are synthetic. No USB.
"""
from pathlib import Path
import sys
import unittest

import grain_monitor as monitor
from payload_vm import HEADER
from test_grain_payload import GrainBench


class GrainTiming(GrainBench):
    def setUp(self):
        self.setup_grain(IMAGE)
        d = self.d
        self.assertTrue(d.ram)
        self.assertEqual(monitor.header_address(IMAGE), d.symbols["hdr_mem"])
        self.native_ms = 7
        self.extra_ms = 11
        self.poll_ms = 1000
        d.page(HEADER)
        d.vm.mem_write(HEADER, b"GXCM")
        d.word(HEADER + 4, 1)
        d.word(HEADER + 8, 512)
        d.word(HEADER + 0x7C, monitor.CAP_GRAIN | monitor.CAP_GRAIN_AREA | monitor.ram.CAP_RAM)
        d.stub("ucam_ram_header", lambda *_: HEADER)
        d.stub("p_plain_shooting", lambda *_: 1)
        d.stub("p_arena_free", lambda *_: 1)
        d.stub("p_battery_bars", lambda *_: 3)
        d.stub("p_recording", lambda *_: 0)
        d.stub("p_pool3", lambda *_: 0)
        d.call("ram_reset")

    def blend(self, rq, *_):
        self.now += self.native_ms
        return super().blend(rq)

    def priority(self, tid, value, unused):
        super().priority(tid, value, unused)
        if value == 44:  # last operation before the worker records end-of-band
            self.now += self.extra_ms

    def poll(self):
        self.poll_ms += 250
        self.d.word(HEADER + 0x114, self.poll_ms)
        self.d.call("ram_poll", self.poll_ms)
        return bytes(self.d.vm.mem_read(HEADER, 512))

    def history(self):
        return monitor.collect(self.poll, lambda: self.poll_ms / 1000, lambda _: None)

    def test_native_time_extra_and_band_gaps_survive_clock_wrap(self):
        self.now = 0xFFFFFFF8
        self.band(1, bands=2)
        with self.assertRaisesRegex(monitor.MonitorError, "Unfinished"):
            monitor.decode(self.poll())
        self.now += 13
        self.band(3, bands=2)
        self.assertEqual(self.history(), dict(incomplete=False, overwritten=0, shots=[
            dict(id=1, result="lumix", level="low", bands=2, mp=0.0, span_ms=49, work_ms=36, extra_ms=22)]))

    def test_two_complete_passes_with_one_request_counter_value(self):
        # Replay the two LCD rows with synthetic clocks. A repeated request
        # count is possible and is not a reliable exposure identifier.
        for native, extra, gap in ((160, 1000, 76), (29, 176, 15)):
            self.native_ms, self.extra_ms = native, extra
            self.band(1, bands=2)
            self.now += gap
            self.band(1, bands=2)
        history = self.history()
        self.assertFalse(history["incomplete"])
        self.assertEqual([(r["id"], r["result"], r["bands"], r["span_ms"], r["work_ms"], r["extra_ms"])
                          for r in history["shots"]],
                         [(1, "lumix", 2, 2396, 2320, 2000), (2, "lumix", 2, 425, 410, 352)])

    def test_six_passes_depend_on_when_the_counter_advances(self):
        # A GX80 burst produced six two-band passes. The log does not
        # contain request counters. Compare two hypothetical schedules
        # with three new requests each and no idle gap within the series.
        lumix = ("lumix",) * 6
        fallback = ("lumix", "rough_queue") + ("rough_hold",) * 4
        for counts, expected in (
                ((3, 3, 3, 3, 3, 3), lumix),       # all visible at the first decision
                ((4, 6, 6, 6, 6, 6), fallback)):    # two more before the second
            self.now += 1500
            for n, result in zip(counts, expected):
                for _ in range(2):
                    chroma = self.band(n, bands=2)[1]
                    self.assertEqual(chroma, self.chroma if result == "lumix" else self.rough)
            history = self.history()
            self.assertFalse(history["incomplete"])
            rows = history["shots"][-6:]
            self.assertEqual(tuple(r["result"] for r in rows), expected)
            self.assertTrue(all(r["bands"] == 2 for r in rows))

    def test_actual_decisions_two_bands_and_recovery(self):
        self.native_ms = 0  # exact time since last band at the decision point
        for level in (1, 2, 3):
            self.d.word(self.d.symbols["nova_g9_cfg"], 0x80000000 | level)
            self.now += 1500
            n = 5 * (level - 1)
            self.assertEqual(self.band(n + 1)[1], self.chroma)
            self.now += 200
            self.assertEqual(self.band(n + 2)[1], self.chroma)
            self.now += 100
            for _ in range(2):
                self.assertEqual(self.band(n + 4, bands=2)[1], self.rough)
            self.now += 1499
            self.assertEqual(self.band(n + 4)[1], self.rough)
            self.now += 1500
            self.assertEqual(self.band(n + 5)[1], self.chroma)
        history = self.history()
        self.assertFalse(history["incomplete"])
        self.assertEqual(len(history["shots"]), 15)
        for i, row in enumerate(history["shots"]):
            self.assertEqual(row["level"], ("low", "standard", "high")[i // 5])
            self.assertEqual(row["result"], ("lumix", "lumix", "rough_queue", "rough_hold", "lumix")[i % 5])
            self.assertEqual(row["extra_ms"], 11 if row["result"] == "lumix" else 0)
            self.assertEqual(row["bands"], 2 if i % 5 == 2 else 1)

    def test_native_effect_playback_disabled_and_zero_ticks(self):
        self.band(1, forced=False)
        self.band(1, playback=True)
        self.d.word(self.d.symbols["nova_g9_cfg"], 0)
        self.band(1)
        self.assertEqual(self.history()["shots"], [
            dict(id=1, result="native", level=None, bands=1, mp=0.0, span_ms=7, work_ms=7, extra_ms=0)])
        self.d.word(self.d.symbols["nova_g9_cfg"], 0x80000001)
        self.native_ms = self.extra_ms = 0
        self.band(2)
        self.assertEqual(self.history()["shots"][-1]["work_ms"], 0)

    def test_invalid_layout_refusal_and_interrupted_shot_are_never_counted(self):
        self.band(1, full_height=0)
        self.band(2, width=self.STRIDE + 1)
        self.band(3, bands=2)
        self.band(4)  # height changed before the second band
        self.band(5, full_height=6)
        self.band(5, full_height=6)  # too many rows
        self.band(6, bands=2)
        self.d.word(self.d.symbols["nova_g9_cfg"], 0x80000002)
        self.band(6, bands=2)
        history = self.history()
        self.assertTrue(history["incomplete"])
        self.assertEqual([row["id"] for row in history["shots"]], [1])
        self.assertEqual(history["shots"][0]["bands"], 1)

    def test_fast_producer_replay_wrap_and_warm_restart(self):
        for i in range(1, 41):
            self.native_ms = i
            self.band(i)
        history = self.history()
        self.assertEqual(history["overwritten"], 24)
        self.assertEqual([r["id"] for r in history["shots"]], list(range(25, 41)))
        self.assertTrue(all(r["work_ms"] == r["id"] + 11 for r in history["shots"]))
        self.d.call("ram_reset")
        self.assertIsNone(monitor.decode(bytes(self.d.vm.mem_read(HEADER, 512))))
        self.assertEqual(self.history(), dict(incomplete=False, overwritten=0, shots=[]))
        self.band(41)
        self.assertEqual(self.history()["shots"][0]["id"], 1)


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)

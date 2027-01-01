"""Run NOVA's unmodified Ring.frames with a clock and a three-slot producer."""
from contextlib import nullcontext
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from ram_monitor import camera_module
from stream_timing import GapWindow, StreamTiming

cam = camera_module()


class Producer:
    """30 Hz. Four delays in different places can produce the same two frame numbers."""
    def __init__(self, mode):
        self.mode = mode
        self.elapsed = 0
        self.loads = 0
        self.delayed = False

    def time(self):
        return 100 + self.elapsed / 1000

    def sleep(self, seconds):
        self.elapsed += round(1000 * seconds)

    def delay(self, operation):
        if self.mode == operation and self.loads == 1 and not self.delayed:
            self.delayed = True
            self.elapsed += 100

    def header(self):
        if self.elapsed > 17:
            self.delay("header")
        return self.slots(815 + self.elapsed * 30 // 1000)

    @staticmethod
    def slots(seq):
        slots = [None] * 3
        for q in range(seq - 2, seq + 1):
            slots[q % 3] = (q, 32, q, 0)
        return SimpleNamespace(ok=lambda: True, now=0, state=1, nslots=3, seq=seq, latest=seq % 3,
                               slot_size=32, slots=slots, format=cam.FMT_MJPEG, width=1920, height=1080)

    def read(self, addr, n):
        if addr == 0:
            return bytes(n)
        self.loads += 1
        delay = 17
        if self.loads == 2 and self.mode != "normal":
            delay = 127 if self.mode == "torn" else 26
        self.elapsed += delay
        return bytes(n)


class DelayedVerification(Producer):
    """Approximate the third GX80 trace. Slot publication phase is synthetic."""
    def __init__(self, payload, verify):
        super().__init__("verification")
        self.payload, self.verify = payload, verify
        self.elapsed = 9  # 25 ms until slot 976 becomes available
        self.pending = None

    def header(self):
        if self.pending is not None:
            self.elapsed += {975: 0, 976: self.verify}.get(self.pending, 2)
            self.pending = None
        return self.slots(975 + self.elapsed * 30 // 1000)

    def read(self, addr, n):
        self.pending = addr
        self.elapsed += {975: 0, 976: self.payload}.get(addr, 9)
        return bytes(n)


class DelayedHeader(Producer):
    """Model the post-update trace with a header sampled before its reply is delayed."""
    def __init__(self, delay):
        super().__init__("header")
        # Two initial headers select and validate 552. Then poll for changes.
        self.delays = iter((0, 0, 3, 1, delay, 1, 2))

    def header(self):
        seq = 552 + (self.elapsed + 13) * 30 // 1000
        self.elapsed += next(self.delays, 1)
        return self.slots(seq)

    def read(self, addr, n):
        if addr != 552:
            self.elapsed += 10
        return bytes(n)


def replay_trace(clock, waits, count):
    origin = clock.elapsed
    ring = cam.Ring(clock, 0)
    ring.hdr = clock.header
    stats, frames = {}, []
    with patch.object(cam, "time", clock):
        it = ring.frames(stats=stats, timeout=2)
        for _ in range(count):
            frame = next(it)
            frames.append((frame.seq, clock.elapsed - origin))
            clock.elapsed += waits.get(frame.seq, 0)
        it.close()
    return frames, stats


def receive(mode, instrument):
    clock = Producer(mode)
    ring = cam.Ring(clock, 0)
    ring.hdr = clock.header
    device = SimpleNamespace(source=SimpleNamespace(ring=ring), sample=lambda: clock.delay("ram"),
                             heartbeat=lambda: clock.delay("heartbeat"))
    trace = StreamTiming(lambda: clock.elapsed * 1_000_000)
    stats, frames = {}, []
    with patch.object(cam, "time", clock), (trace.watch(device) if instrument else nullcontext()):
        it = ring.frames(stats=stats, timeout=2, tick=device.heartbeat)
        for _ in range(5):
            item = trace.next_frame(it) if instrument else next(it)
            frames.append((item.seq, clock.elapsed))
            device.sample()
            clock.delay("pause")
        it.close()
    return frames, stats, trace.report()


class Timing(unittest.TestCase):
    def test_slow_header_before_payload_can_skip_one_frame(self):
        frames, stats = replay_trace(DelayedHeader(61), {552: 2, 554: 2}, 5)
        self.assertEqual(frames[:3], [(552, 0), (554, 84), (555, 99)])
        self.assertEqual([seq for seq, _ in frames[3:]], [556, 557])
        self.assertEqual(stats, {"skipped": 1})
        self.assertEqual(replay_trace(DelayedHeader(61), {}, 5)[1], stats)
        control, stats = replay_trace(DelayedHeader(1), {552: 2, 554: 2}, 5)
        self.assertEqual([seq for seq, _ in control], list(range(552, 557)))
        self.assertEqual(stats, {})

    def test_slow_read_and_verification_can_skip_an_intact_slot(self):
        def replay(payload_ms, verify_ms, consumer_ms):
            return replay_trace(DelayedVerification(payload_ms, verify_ms), {976: consumer_ms}, 6)

        # The header verifying 976 already advertises 978 before the
        # application processes 976. No slot overwrite or USB error required.
        frames, stats = replay(38, 37, 7)
        self.assertEqual(frames[:3], [(975, 0), (976, 100), (978, 118)])
        self.assertEqual([seq for seq, _ in frames[3:]], [979, 980, 981])
        self.assertEqual(stats, {"skipped": 1})
        self.assertEqual(replay(38, 37, 0)[1], stats)
        for delays in ((9, 37, 7), (38, 2, 7), (9, 2, 7)):
            with self.subTest(delays=delays):
                frames, stats = replay(*delays)
                self.assertEqual([seq for seq, _ in frames], list(range(975, 981)))
                self.assertEqual(stats, {})

    def test_normal_or_overwritten_slot(self):
        for mode in ("normal", "torn"):
            with self.subTest(mode=mode):
                frames, stats, report = receive(mode, True)
                self.assertEqual((frames, stats), receive(mode, False)[:2])
                if mode == "normal":
                    self.assertEqual([seq for seq, _ in frames], list(range(815, 820)))
                    self.assertEqual(stats, {})
                    self.assertFalse(report["before_gap"])
                else:
                    self.assertGreaterEqual(stats["torn"], 1)
                    self.assertNotIn(816, [seq for seq, _ in frames])
                    self.assertEqual(report["max_us"]["payload"], 127_000)

    def test_same_gap_different_origins(self):
        for mode in ("pause", "ram", "heartbeat", "header"):
            with self.subTest(mode=mode):
                frames, stats, report = receive(mode, True)
                self.assertEqual((frames, stats), receive(mode, False)[:2])
                self.assertEqual(frames[:2], [(815, 17), (818, 144)])
                self.assertEqual([seq for seq, _ in frames[2:]], [819, 820, 821])
                self.assertEqual(stats, {"skipped": 2})
                self.assertTrue(report["before_gap"])
                self.assertEqual(report["max_us"]["consumer" if mode == "pause" else mode], 100_000)
                operations = {e[0] for e in report["slow"]} - {"reader", "consumer"}
                self.assertEqual(operations, set() if mode == "pause" else {mode})

    def test_failure_is_timed_and_methods_are_restored(self):
        clock = Producer("normal")
        ring = cam.Ring(clock, 0)
        def fail():
            clock.sleep(.2)
            raise OSError("private failure")
        device = SimpleNamespace(source=SimpleNamespace(ring=ring), sample=fail, heartbeat=lambda: None)
        trace = StreamTiming(lambda: clock.elapsed * 1_000_000)
        with self.assertRaises(OSError), trace.watch(device):
            for _ in range(110):
                ring.tr.read(ring.addr, 512)
                ring.tr.read(1, 64)
            device.sample()
        self.assertIs(device.sample, fail)
        self.assertEqual(ring.tr.read, clock.read)
        report = trace.report()
        self.assertEqual(report["count"], {"payload": 110, "ram": 1})
        self.assertEqual(len(report["tail"]), 96)
        self.assertEqual(report["max_us"]["ram"], 200_000)
        self.assertNotIn("private failure", json.dumps(report))

    def test_bounded_followup(self):
        window = GapWindow()
        for seq, ms in [(815, 17), (818, 144), (819, 177), (820, 210)]:
            self.assertFalse(window.observe(seq, ms))
        self.assertTrue(window.observe(821, 244))
        self.assertEqual(window.gap, (815, 818, 144))
        self.assertEqual(window.following, 3)

    def test_deadline_and_failure_paths(self):
        for bad in (818, 817, 820):
            with self.subTest(bad=bad):
                window = GapWindow()
                self.assertFalse(window.observe(815, 17))
                self.assertFalse(window.observe(818, 144))
                self.assertFalse(window.expired(643))
                self.assertTrue(window.expired(644))
                with self.assertRaises(ValueError):
                    window.observe(bad, 200)


if __name__ == "__main__":
    unittest.main()

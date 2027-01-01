"""Synthetic pool, real NOVA preview and USB report logic. Never opens a device."""
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import grain_monitor as grain
from grain_report import summarize
import ram_monitor as monitor

ROOT = Path(__file__).resolve().parents[1]
ARM = bool(os.environ.get("NOVA_TEST_ARM"))
FIXTURE = ROOT / "out/fixture.bin"


class Bench:
    """The same step protocol on the native menu and the Cortex-A7 simulator."""
    def __init__(self, card):
        self.card = Path(card)
        self.time = 0
        self.running = False
        self.starts = self.stops = 0
        self.beat = False
        if ARM:
            from unicorn_lab import Simulator
            self.sim = Simulator(self.card, FIXTURE, ram=True)
        else:
            exe = os.environ.get("LAB_RAM_BIN", ROOT / "out/ram-sim")
            self.proc = subprocess.Popen([exe, self.card, "--ram"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         text=True, env=dict(os.environ, LAB_LUT=str(FIXTURE), LAB_CARD=card))

    def close(self):
        if not ARM:
            self.proc.stdin.close()
            self.proc.stdout.close()
            if self.proc.wait(timeout=10):
                raise AssertionError("Native simulation failed")

    def raw(self, op=0, a=250, b=0):
        if ARM:
            result = self.sim.call("lab_ram", op, a, b)
            if op == 15:
                return result
            if result:
                raise AssertionError("ARM simulation failed")
            return bytes(self.sim.vm.mem_read(self.sim.symbols["lab_header"], 512))
        print(op, a, b, file=self.proc.stdin, flush=True)
        for line in self.proc.stdout:
            if op == 15 and line.startswith("DRAW "):
                return int(line.split()[1])
            if line.startswith("GXCM "):
                return bytes.fromhex(line[5:])
        raise AssertionError("No simulator output")

    def step(self, op=0, a=250, b=0):
        return monitor.decode(self.raw(op, a, b))

    def key(self, mask):
        self.raw(6, mask)
        return self.step()

    def reopen(self):
        self.raw(13)
        return self.step()

    def gx80_pool(self):
        self.raw(14)
        return self.step()

    def draws(self, ticks=0, ms=16):
        return self.raw(15, ticks, ms)

    def arm(self):
        self.raw(7)
        self.raw()
        self.raw(6, 4096)  # physical SET in the lab
        return self.step()

    def clock(self):
        return self.time

    def sleep(self, seconds):
        self.time += seconds

    def sample(self):
        raw = self.raw(0, 100, int(self.running) | (2 if self.beat else 0))
        self.beat = False
        return monitor.decode(raw)

    def start(self):
        self.running = True
        self.starts += 1

    def heartbeat(self):
        if int(self.time * 10) % 10 == 0:
            self.beat = True

    def stop(self):
        self.stops += 1
        self.running = False

    def run(self, cycle=True):
        rows = []
        monitor.collect(self, rows, cycle, self.clock, self.sleep)
        return rows


class TestRAM(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.b = Bench(temp.name)
        self.addCleanup(self.b.close)

    def test_home_and_monitor_need_no_extra_labels(self):
        b = self.b
        b.raw(10, 84, 0)  # a film on the home card still fits in resident memory
        for _ in range(3):
            self.assertEqual(b.step()["requested"], 0)
            self.assertFalse(b.key(1)["flags"] & monitor.MENU)
            self.assertFalse(b.reopen()["flags"] & monitor.COMPACT)
        b.raw(7)
        r = b.step()
        self.assertTrue(r["flags"] & monitor.PAGE)
        self.assertEqual((r["requested"], r["granted"], r["refused"], r["released"]), (0, 0, 0, 0))

    def test_lens_page_leaves_colour_and_memory_alone(self):
        b = self.b
        b.raw(10, 84, 1)
        b.raw(21, 1, 1)
        b.raw(20)
        for key in (0, 4096, 2048, 32, 64):
            r = b.key(key)
            self.assertTrue(r["flags"] & monitor.MENU)
            self.assertFalse(r["flags"] & (monitor.PREVIEW | monitor.PAGE))
            self.assertEqual((r["phase"], r["camera"], r["requested"]), (0, 0, 0))
            self.assertEqual((r["film"], r["lut"]), (84, 1))
        self.assertTrue(b.key(128)["flags"] & monitor.MENU)
        self.assertFalse(b.key(1)["flags"] & monitor.MENU)

    def test_lens_only_redraws_when_readings_change(self):
        b = self.b
        b.raw(20)
        for lens, dial in ((1, 1), (2, 1), (2, 2), (2, 3), (0, 3)):
            b.raw(21, lens, dial)
            for _ in range(4 if lens else 1):
                b.step()
                self.assertEqual(b.draws(), 1)
            b.step()
            self.assertEqual(b.draws(), 0)
            self.assertEqual(b.draws(630), 10)
        self.assertFalse(b.key(1)["flags"] & monitor.MENU)

    def test_grain_history_is_read_only_and_replays_while_idle(self):
        b = self.b
        b.raw(16)
        self.assertEqual(grain.collect(b.raw, b.clock, b.sleep)["shots"], [])
        self.assertLessEqual(b.draws(8, 100), 4)
        for path in (1, 2, 3, 1, 4, 1, 1):
            b.raw(17, path, 2)
        self.assertTrue(b.draws())
        for key in (64, 32, 4096):  # older, newer, SET must never arm colour
            row = b.key(key)
            self.assertEqual((row["phase"], row["camera"], row["requested"]), (0, 0, 0))
        self.assertFalse(b.key(1)["flags"] & monitor.MENU)
        result = grain.collect(b.raw, b.clock, b.sleep)
        self.assertEqual([s["result"] for s in result["shots"]],
                         ["lumix", "rough_queue", "rough_hold", "lumix", "native", "lumix", "lumix"])
        self.assertEqual(result["shots"][0], dict(id=1, bands=2, mp=15.8, level="standard", result="lumix",
                                                 span_ms=46, work_ms=32, extra_ms=25))
        self.assertFalse(result["incomplete"])
        b.raw(18)
        self.assertTrue(grain.collect(b.raw, b.clock, b.sleep)["incomplete"])
        b.raw(8)
        self.assertEqual(grain.collect(b.raw, b.clock, b.sleep)["shots"], [])

    def test_grain_burst_uses_confirmed_count_and_pass_pattern(self):
        b = self.b
        # Reference, three exposures, recovery. The fourth pass is
        # already Rough, although the larger pass was still Lumix.
        for large, small in ((1, 1), (1, 2), (3, 3), (3, 3), (1, 1)):
            b.raw(17, large, 1)
            b.raw(19, small, 1)
        history = grain.collect(b.raw, b.clock, b.sleep)
        report = summarize(history, 1, 2, 3)
        self.assertEqual(report["first_rough"], dict(burst_index=1, pass_id=4, result="rough_queue"))
        photos = report["captures"]
        self.assertEqual([p["phase"] for p in photos], ["reference", "burst", "burst", "burst", "recovery"])
        self.assertEqual([r["mp"] for r in photos[0]["passes"]], [15.8, 2.8])
        self.assertEqual([p["work_ms"] for p in photos], [64, 39, 14, 14, 64])
        self.assertEqual([p["extra_ms"] for p in photos], [50, 25, 0, 0, 50])
        self.assertNotIn("span_ms", photos[0])

    def test_grain_burst_refuses_unreliable_attribution(self):
        b = self.b
        for op in (17, 19) * 4:
            b.raw(op, 1, 1)
        log = grain.collect(b.raw, b.clock, b.sleep)
        self.assertIsNone(summarize(log, 1, 2, 2)["first_rough"])
        for bad in (dict(log, incomplete=True), dict(log, overwritten=1), dict(log, shots=log["shots"][:-1])):
            with self.assertRaises(ValueError):
                summarize(bad, 1, 2, 2)
        with self.assertRaises(ValueError):
            summarize(log, 1, 2, 3)
        for change in (dict(mp=15.8), dict(mp=None), dict(bands=1), dict(level="high"), dict(id=1)):
            with self.subTest(change=change), patch.dict(log["shots"][3], change), self.assertRaises(ValueError):
                summarize(log, 1, 2, 2)
        for r in log["shots"]:
            del r["mp"]
        with self.assertRaises(ValueError):
            summarize(log, 1, 2, 2)
        # An operator-confirmed single does not depend on image dimensions.
        self.assertEqual(summarize(log, 7, 8, 0)["captures"][0]["work_ms"], 64)

    def test_grain_history_without_size_stays_unknown(self):
        b = self.b
        b.raw(17, 1, 1)
        raw = bytearray(b.raw())
        struct.pack_into("<I", raw, 0x7C, monitor.CAP_RAM | grain.CAP_GRAIN)
        with self.assertRaisesRegex(monitor.MonitorError, "legacy"):
            grain.decode(raw)
        struct.pack_into("<I", raw, 0x1EC, (2 << 16) | (1 << 8) | 1)
        row = grain.decode(raw)[-1]
        self.assertIsNone(row["mp"])
        self.assertEqual((row["result"], row["bands"]), ("lumix", 2))

    def test_grain_rejects_torn_unsupported_and_inconsistent_headers(self):
        b = self.b
        b.raw(17, 2, 3)
        raw = b.raw()
        for offset in (0x164, 0x1E0, 0x1FC):
            bad = bytearray(raw)
            struct.pack_into("<I", bad, offset, 0)
            self.assertIsNone(grain.decode(bad))
        for offset, value in ((0x7C, 64), (0x1E8, 2), (0x1EC, 0), (0x1F4, 123), (0x1F8, 1)):
            bad = bytearray(raw)
            struct.pack_into("<I", bad, offset, value)
            with self.assertRaises(monitor.MonitorError):
                grain.decode(bad)
        with self.assertRaisesRegex(monitor.MonitorError, "recording"):
            grain.decode(b.raw(0, 250, 1))

    def test_grain_reader_never_merges_sessions_or_fills_gaps(self):
        b = self.b
        for _ in range(3):
            b.raw(17, 1, 1)
        first = b.raw()
        with self.assertRaisesRegex(monitor.MonitorError, "10 s"):
            grain.collect(lambda: first, b.clock, b.sleep)
        second = bytearray(b.raw())
        struct.pack_into("<I", second, 0x16C, 99)  # epoch
        b.raw(17, 2, 1)
        for changed in (second, b.raw()):
            with self.assertRaisesRegex(monitor.MonitorError, "changed"):
                grain.collect(iter([first, changed]).__next__, b.clock, b.sleep)

    def test_grain_reader_only_requests_header_and_releases_interface(self):
        cam = monitor.camera_module()
        usb = Mock()
        with patch.object(monitor, "camera_module", return_value=cam), \
                patch.object(grain, "header_address", return_value=1234), \
                patch.object(cam, "LibUsb", return_value=usb), \
                patch.object(cam.E2Transport, "read", side_effect=[self.b.raw(), self.b.raw()]) as read:
            self.assertFalse(grain.read_usb(None)["shots"])
            self.assertEqual([call.args for call in read.call_args_list], [(1234, 512)] * 2)
            usb.close.assert_called_once()
        usb.reset_mock()
        with patch.object(monitor, "camera_module", return_value=cam), \
                patch.object(grain, "header_address", return_value=1234), \
                patch.object(cam, "LibUsb", return_value=usb), \
                patch.object(cam.E2Transport, "_one_raw", side_effect=cam.UsbError("offline")) as read:
            with self.assertRaisesRegex(cam.UsbError, "offline"):
                grain.read_usb(None)
            read.assert_called_once()
            usb.reset.assert_not_called()
            usb.close.assert_called_once()

    def test_only_first_shelf_frame_requests_labels(self):
        b = self.b
        self.assertEqual(b.step()["leased"], 0)
        self.assertEqual(b.key(4096)["leased"], 96000)
        b.key(128)  # back to home, same menu session
        b.key(4096)
        for _ in range(6):
            self.assertEqual(b.step()["granted"], 1)
        closed = b.key(1)
        self.assertEqual((closed["leased"], closed["released"], closed["refused"]), (0, 1, 0))
        self.assertEqual(b.reopen()["granted"], 2)  # menu resumes directly on the shelf
        b.raw(8)  # warm restart has already destroyed the previous pool
        r = b.step()
        self.assertEqual((r["leased"], r["released"], r["release_errors"]), (0, 0, 0))

    def test_refusal_lasts_until_next_opening(self):
        b = self.b
        b.raw(1, 280000, 160000)
        self.assertTrue(b.key(4096)["flags"] & monitor.COMPACT)
        b.raw(1, 280000, 256000)
        b.key(128)
        b.key(4096)
        r = b.step()
        self.assertEqual((r["granted"], r["refused"], r["lease_reason"]), (0, 1, 4))
        b.key(1)
        self.assertEqual(b.reopen()["leased"], 96000)

    def test_paired_cycle_after_visiting_shelf_returns_lease(self):
        b = self.b
        b.key(4096)
        b.key(128)
        b.arm()
        rows = b.run()
        self.assertEqual((rows[0]["leased"], rows[-1]["released"], rows[-1]["leased"]), (96000, 1, 0))

    def test_gx80_trace_replays_original_three_openings(self):
        b = self.b
        first = b.gx80_pool()
        self.assertEqual((first["free_bytes"], first["largest"]), (294232, 294224))
        for visit in range(3):
            if visit:
                b.reopen()
            b.raw(3, 1)  # old firmware requested textures on every open
            opened = b.step()
            self.assertEqual((opened["free_bytes"], opened["largest"], opened["leased"]),
                             (294232, 198216, 0) if visit else (198224, 198216, 96000))
            self.assertEqual((opened["refused"], opened["lease_reason"]), (visit, 4 if visit else 0))
            closed = b.key(1)
            self.assertEqual((closed["free_bytes"], closed["largest"], closed["leased"],
                              closed["released"]), (294232, 198216, 0, 1))

    def test_gx80_trace_defers_split_until_shelf_and_resets_on_restart(self):
        b = self.b
        b.gx80_pool()
        for _ in range(3):
            b.key(1)
            r = b.reopen()
            self.assertEqual((r["requested"], r["free_bytes"], r["largest"]), (0, 294232, 294224))
        self.assertEqual(b.key(4096)["leased"], 96000)
        self.assertEqual(b.key(1)["largest"], 198216)
        r = b.reopen()  # remembered shelf, same pool
        self.assertTrue(r["flags"] & monitor.COMPACT)
        self.assertEqual((r["leased"], r["refused"], r["lease_reason"]), (0, 1, 4))
        b.raw(8)
        self.assertEqual(b.step()["largest"], 294224)
        self.assertEqual(b.reopen()["leased"], 96000)

    def test_gx80_repeated_home_shelf_and_colour_cycles(self):
        # One simulated boot throughout. This exercises the allocator and
        # preview state machines, without transferring video or timing a USB link.
        b = self.b
        b.raw(8)
        b.gx80_pool()
        for _ in range(100):
            r = b.reopen()
            self.assertEqual((r["requested"], r["largest"]), (0, 294224))
            self.assertEqual(b.key(1)["released"], 0)
        for i in range(100):
            with self.subTest(cycle=i + 1):
                b.reopen()
                shelf = b.key(4096)
                self.assertEqual(shelf["leased"], 0 if i else 96000)
                self.assertEqual(bool(shelf["flags"] & monitor.COMPACT), bool(i))
                b.key(128)  # back to the home page within the same opening
                b.arm()
                r = b.run()[-1]  # validates all eight phases and restoration
                self.assertEqual((r["phase"], r["granted"], r["released"], r["refused"]), (11, 1, 1, i))
                self.assertEqual((r["free_bytes"], r["largest"], r["leased"]), (294232, 198216, 0))
                self.assertFalse(any(r[k] for k in ("release_errors", "last_err", "query_errors",
                                                     "reason", "film", "lut", "camera")))
                self.assertEqual((b.starts, b.stops), (i + 1, i + 1))

    def test_gx80_trace_release_failure_and_manual_profile(self):
        b = self.b
        b.gx80_pool()
        b.key(4096)
        b.raw(2, 4)
        r = b.key(1)
        self.assertEqual((r["free_bytes"], r["released"], r["release_errors"], r["leased"]),
                         (198224, 0, 1, 96000))
        b.raw(2, 0)
        b.raw(8)
        b.raw(1, 280000, 256000)
        self.assertEqual(b.reopen()["free_bytes"], 184000)
        self.assertEqual(b.key(1)["largest"], 256000)

    def test_paired_cycle_and_restoration(self):
        b = self.b
        self.assertEqual(b.arm()["phase"], 1)
        rows = b.run()
        self.assertEqual((b.starts, b.stops), (1, 1))
        self.assertEqual(set(r["phase"] for r in rows), set(range(1, 12)))
        first, last = rows[0], rows[-1]
        self.assertEqual((first["leased"], first["largest"], first["free_bytes"]), (0, 256000, 280000))
        self.assertEqual((last["leased"], last["largest"], last["free_bytes"]), (0, 256000, 280000))
        self.assertEqual((last["film"], last["lut"], last["released"]), (0, 0, 0))
        self.assertTrue(all(not r["requested"] and not r["flags"] & monitor.COMPACT for r in rows))
        self.assertEqual([r["film"] for r in rows if r["phase"] == 4][0], 84)
        self.assertFalse(list(b.card.iterdir()))
        if ARM:
            state = b.sim.advance("")
            self.assertEqual(state["writes"], 0)
        with self.assertRaisesRegex(monitor.MonitorError, "Incomplete coverage"):
            monitor.validate([r for r in rows if r["phase"] != 4])
        stale = [dict(r, produced=100) if r["phase"] == 4 else r for r in rows]
        with self.assertRaisesRegex(monitor.MonitorError, "No camera output"):
            monitor.validate(stale)

    def test_observe_never_operates_webcam(self):
        rows = self.b.run(cycle=False)
        self.assertTrue(all(r["phase"] == 0 for r in rows))
        self.assertEqual((self.b.starts, self.b.stops), (0, 0))

    def settle_monitor(self):
        self.b.raw(7)
        for _ in range(5):
            r = self.b.step()
        self.assertEqual(self.b.draws(), 0)
        return r

    def test_idle_monitor_keeps_polling_without_continuous_redraws(self):
        b = self.b
        first = self.settle_monitor()
        # 630 iterations at 16 ms. A periodic refresh every 63 iterations.
        self.assertEqual(b.draws(630), 10)
        last = b.step()
        self.assertEqual(last["samples"] - first["samples"], 40)
        self.assertEqual(b.draws(), 0)

    def test_monitor_redraws_on_visible_values_and_validity(self):
        b = self.b
        self.settle_monitor()
        for op, a, c in ((1, 270000, 256000), (1, 270000, 220000),
                         (2, 1, 0), (2, 0, 0), (10, 84, 0)):
            b.raw(op, a, c)
            b.step()
            self.assertEqual(b.draws(), 1)
            b.step()
            self.assertEqual(b.draws(), 0)

    def test_monitor_redraws_on_usb_phase_and_cancel_even_at_constant_pool(self):
        b = self.b
        self.settle_monitor()
        b.key(4096)
        b.step(0, 250, 3)  # first production and heartbeat
        self.assertEqual(b.draws(), 1)
        b.step(0, 250, 3)
        self.assertEqual(b.draws(), 0)
        for _ in range(5):
            b.step(0, 250, 3)
        self.assertEqual(b.draws(), 1)
        b.raw(5, 1)
        # ram_step cancels after publishing the last observation of Vivid.
        # Repaint immediately, even before the next header reports RAM_ABORT.
        b.step(0, 250, 3)
        self.assertEqual(b.draws(), 1)
        r = b.step(0, 250, 3)
        self.assertEqual((r["phase"], r["film"], r["reason"]), (12, 0, 7))

    def test_cannot_start_without_local_arm(self):
        with self.assertRaisesRegex(monitor.MonitorError, "locally"):
            self.b.run()
        self.assertEqual((self.b.starts, self.b.stops), (0, 0))

    def test_arming_refuses_active_colour_and_preserves_it(self):
        self.b.raw(10, 1, 0)
        r = self.b.arm()
        self.assertEqual((r["phase"], r["film"], r["reason"]), (0, 1, 5))

    def test_minima_include_zero_and_invalid_is_not_zero(self):
        b = self.b
        b.raw(3, 0)
        b.raw(1, 230000, 180000)
        a = b.step()
        self.assertEqual((a["largest"], a["min_largest"]), (180000, 180000))
        b.raw(1, 100000, 170000)
        r = b.step()
        self.assertEqual((r["query_errors"], r["largest"], r["min_free"]), (1, None, 230000))
        b.raw(1, 200000, 0)
        b.raw()
        b.raw(1, 250000, 190000)
        r = b.step()
        self.assertEqual((r["min_free"], r["min_largest"], r["largest"]), (200000, 0, 190000))

    def test_fragmentation_and_exact_reserve(self):
        b = self.b
        b.raw(3, 0)
        b.raw(1, 280000, 96000+131072-1)
        b.raw(3, 1)
        low = b.step()
        self.assertTrue(low["flags"] & monitor.COMPACT)
        self.assertEqual((low["lease_reason"], low["refused"], low["leased"]), (4, 1, 0))
        b.raw(3, 0)
        b.raw(1, 280000, 96000+131072)
        b.raw(3, 1)
        enough = b.step()
        self.assertEqual((enough["largest"], enough["leased"], enough["granted"]), (131072, 96000, 1))
        self.assertFalse(enough["flags"] & monitor.COMPACT)

    def test_busy_record_query_alloc_and_release_failures(self):
        b = self.b
        b.raw(3, 1)
        b.raw(11, 96000)
        self.assertEqual(b.step()["lease_reason"], 1)
        b.raw(3, 0)
        b.raw(4, 1, 1)
        b.raw(3, 1)
        r = b.step()
        self.assertEqual((r["lease_reason"], r["largest"], r["query_errors"]), (2, None, 0))
        b.raw(4, 0, 1)
        for fault, reason in ((1, 3), (2, 5)):
            b.raw(3, 0)
            b.raw(2, fault)
            b.raw(3, 1)
            self.assertEqual(b.step()["lease_reason"], reason)
        b.raw(3, 0)
        b.raw(2, 4)
        b.raw(3, 1)
        b.raw(3, 0)
        r = b.step()
        self.assertEqual((r["release_errors"], r["leased"], r["released"]), (1, 96000, 1))
        b.raw(3, 1)
        self.assertEqual(b.step()["lease_reason"], 1)

    def test_clock_wrap_rate_limit_and_restart(self):
        b = self.b
        a = b.step()
        self.assertEqual(b.step(0, 249)["seq"], a["seq"])
        self.assertEqual(b.step(0, 1)["seq"], a["seq"]+1)
        b.raw(0, (monitor.MASK - 40 - a["tick"] - 250) & monitor.MASK)
        wrapped = b.step()
        self.assertEqual(wrapped["tick"], 209)
        b.raw(8)
        r = b.step()
        self.assertEqual((r["epoch"], r["seq"], r["leased"], r["samples"]), (2, 1, 0, 1))

    def test_reject_legacy_stale_torn_and_malformed_headers(self):
        raw = bytearray(self.b.raw())
        for offset, value in ((0x164+31*4, 0), (0x164, 2), (0x114, 999999)):
            broken = raw.copy()
            struct.pack_into("<I", broken, offset, value)
            self.assertIsNone(monitor.decode(broken))
        for offset, value in ((0, 0), (0x7C, 0), (0x168, 17), (0x164+5*4, 99)):
            broken = raw.copy()
            struct.pack_into("<I", broken, offset, value)
            with self.assertRaises(monitor.MonitorError):
                monitor.decode(broken)
        with self.assertRaises(monitor.MonitorError):
            monitor.decode(raw[:504])

    def in_preview(self):
        b = self.b
        b.arm()
        for _ in range(14):
            r = b.step(0, 250, 3)
        self.assertTrue(r["flags"] & monitor.PREVIEW)
        self.assertTrue(r["film"] and r["lut"])

    def abort(self, op, a, why, b=0):
        self.in_preview()
        self.b.raw(op, a, b)
        self.b.raw(0, 250, 3)
        r = self.b.step(0, 250, 3)
        self.assertEqual((r["phase"], r["reason"], r["film"], r["lut"]), (12, why, 0, 0))
        self.assertFalse(r["flags"] & monitor.PREVIEW)

    def test_cancel_fn2(self):
        self.abort(6, 128, 1)

    def test_cancel_half_press(self):
        self.abort(6, 1, 1)

    def test_cancel_recording(self):
        self.abort(4, 1, 3, 1)

    def test_cancel_playback(self):
        self.abort(4, 0, 3)

    def test_cancel_low_battery(self):
        self.abort(5, 1, 7)

    def test_cancel_read_error(self):
        self.abort(2, 1, 6)

    def test_cancel_webcam_error(self):
        self.abort(9, monitor.MASK, 4)

    def test_arm_expires_and_cannot_restart_itself(self):
        b = self.b
        b.arm()
        b.raw(0, 300000)
        self.assertEqual(b.step(0, 250, 3)["phase"], 12)

    def test_stalled_clock_stops_owned_session(self):
        b = self.b
        b.arm()
        original = b.sample
        def stalled():
            return None if b.running else original()
        with patch.object(b, "sample", stalled), self.assertRaisesRegex(monitor.MonitorError, "stalled"):
            b.run()
        self.assertEqual((b.starts, b.stops), (1, 1))

    def test_keepalive_loss_restores_without_host(self):
        b = self.b
        b.arm()
        b.raw(0, 250, 3)
        for _ in range(22):
            r = b.step(0, 250, 1)
        self.assertEqual((r["phase"], r["reason"], r["film"], r["lut"]), (12, 4, 0, 0))

    def test_legacy_client_compatibility_and_safe_default(self):
        cam = monitor.camera_module()
        h = cam.Hdr(self.b.raw())
        self.assertTrue(h.ok())
        self.assertEqual((h.state, h.tvosd_slot0, h.produced), (0, 0, 0))
        with patch.object(monitor, "Camera", side_effect=AssertionError), patch("argparse.ArgumentParser.print_help"):
            self.assertEqual(monitor.main([]), 0)

    def test_usb_adapter_uses_one_client_and_never_reads_images(self):
        cam = monitor.camera_module()
        self.b.arm()
        raw = self.b.raw()
        fake = Mock()
        fake.ring.tr.read.return_value = raw
        fake.ring.hdr.return_value = cam.Hdr(raw)
        with patch.object(monitor, "camera_module", return_value=cam), \
                patch.object(cam, "UsbSource", side_effect=lambda args: fake) as attach:
            camera = monitor.Camera()
            args = attach.call_args.args[0]
            self.assertEqual((args.source, args.start, args.hud, args.sink), ("usb", None, "off", "null"))
            self.assertFalse(args.reader_thread)
            self.assertTrue(args.no_fallback and args.stop_on_exit)
            fake.args = args
            camera.start()
            camera.heartbeat()
            camera.stop()
            camera.close()
            self.assertTrue(camera.stop_confirmed)
            self.assertEqual(fake.args.start, "mjpeg")
            fake.ring.tr.read.assert_called_once_with(fake.ring.addr, 512)
            fake._start_chain.assert_called_once()
            fake._tick.assert_called_once()
            fake._stop_wait.assert_called_once()
            fake.close.assert_called_once()

    def test_start_ack_loss_and_unconfirmed_stop(self):
        cam = monitor.camera_module()
        self.b.arm()
        raw = self.b.raw()
        source = Mock()
        source.ring.tr.read.return_value = raw
        source.ring.hdr.return_value = cam.Hdr(raw)
        source._start_chain.side_effect = TimeoutError("Lost acknowledgement")
        with patch.object(monitor, "camera_module", return_value=cam), patch.object(cam, "UsbSource", return_value=source):
            camera = monitor.Camera()
            with self.assertRaises(TimeoutError):
                camera.start()
            source._stop_wait.assert_called_once()
            self.assertTrue(camera.stop_confirmed)
            source.ring.hdr.return_value.state = 1
            with self.assertRaisesRegex(monitor.MonitorError, "take over"):
                camera.start()
            source._start_chain.assert_called_once()
            with self.assertRaisesRegex(monitor.MonitorError, "stop not confirmed"):
                camera.stop()

    def test_no_colour_test_without_a_host(self):
        b = self.b
        b.arm()
        for _ in range(25):
            r = b.step(0, 250, 1)
        self.assertEqual((r["phase"], r["film"], r["lut"]), (1, 0, 0))

    def test_low_memory_cycle_and_return_to_compact_labels(self):
        b = self.b
        b.raw(3, 0)
        b.raw(1, 220000, 180000)
        b.raw(3, 1)
        b.arm()
        rows = b.run()
        self.assertTrue(all(r["flags"] & monitor.COMPACT and not r["leased"]
                            for r in rows if r["flags"] & monitor.MENU))
        self.assertFalse(rows[-1]["flags"] & monitor.COMPACT)
        self.assertEqual(rows[-1]["lease_reason"], 4)

    def test_cycle_rejects_reboot_during_capture(self):
        b = self.b
        b.arm()
        sample = b.sample
        def reboot():
            if b.running:
                b.raw(8)
            return sample()
        with patch.object(b, "sample", reboot), self.assertRaisesRegex(monitor.MonitorError, "restarted"):
            b.run()
        self.assertEqual((b.starts, b.stops), (1, 1))


if __name__ == "__main__":
    unittest.main(verbosity=2)

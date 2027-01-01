"""Exercise the linked 1.3 display and webcam paths with deterministic peripherals.

Run with a directory from tools/port13/gx80_lab.py build. Only NOVA is
executable. The tests use synthetic buffers, a virtual clock and stubbed OS
calls. They never open a camera, start a USB client or load a firmware dump.
"""
from pathlib import Path
import struct
import sys
import unittest

from unicorn import UC_HOOK_CODE, arm_const as arm

from payload_vm import ArmImage, HEADER, RW, RX


class Device(ArmImage):
    """Addresses below describe the test fixture for the 1.3 build only."""

    def __init__(self, path):
        super().__init__(path, local=("gui_in", "hdr_mem", "HPD_ORIG", "HPD_ON", "FMT_ORIG", "FMT_1080"))
        self.now = 2000
        self.pages = {}
        self.stub("p_ticks", lambda *_: self.now)

    def page(self, addr, protection=RW):
        base = addr & ~4095
        if base not in self.pages:
            self.vm.mem_map(base, 4096, protection)
            self.pages[base] = protection
        elif self.pages[base] != protection:
            raise ValueError("Conflicting mock page permissions")

    def read(self, addr):
        return struct.unpack("<I", self.vm.mem_read(addr, 4))[0]

    def stub(self, fn, handler):
        if isinstance(fn, str):
            addr = self.symbols[fn]
        else:
            addr = fn
            self.page(addr, RX)

        def invoke(vm, pc, size, _):
            result = handler(*(vm.reg_read(arm.UC_ARM_REG_R0 + i) for i in range(3)))
            vm.reg_write(arm.UC_ARM_REG_R0, result or 0)
            vm.reg_write(arm.UC_ARM_REG_PC, vm.reg_read(arm.UC_ARM_REG_LR))

        self.vm.hook_add(UC_HOOK_CODE, invoke, begin=addr, end=addr)


class DisplayRelease(unittest.TestCase):
    FRONT = 0x0564CD00
    DELAY = 0x2E53C

    def setUp(self):
        d = self.d = Device(IMAGE)
        self.cleared, self.cleaned, self.lost = [], [], []
        self.swaps = 0
        for address, value in ((0x01D93650, self.FRONT), (0x03C0543C, 0xFFFFFFFF),
                               (0x03DC3058 + 0x2C, 0)):  # shadow, TV off, no replacement surface
            d.page(address)
            d.word(address, value)
        d.stub("p_memset", lambda dest, value, size: self.cleared.append((dest, value, size)))
        d.stub(0x43423C, lambda dest, size, _: self.cleaned.append((dest, size)))
        d.stub("hud_buffer_lost", lambda front, *_: self.lost.append(front))
        d.stub("hud_swap_end", lambda *_: None)
        for address in (0x2B582C, 0x2B5866, 0x2B5BCC):  # visibility lock, apply and unlock
            d.stub(address, lambda *_: None)
        d.word(d.symbols["disp_state_v"], 2)  # DISP_OWN
        d.word(d.symbols["disp_F"], self.FRONT)
        d.word(d.symbols["disp_release_wait_ms"], 0)
        d.call("disp_release", 1, 0)  # DISP_REL_CLOSE
        d.call("disp_poll", d.now + 1499)
        self.assertEqual(d.call("disp_front"), self.FRONT)
        self.assertFalse(self.cleared)

    def check_released(self, timeout):
        d = self.d
        self.assertEqual(d.call("disp_owned"), 0)
        self.assertEqual(d.read(d.symbols["disp_state_v"]), 0)
        self.assertEqual(d.read(d.symbols["disp_F"]), 0)
        d.call("disp_poll", d.now + 3000)  # no second release
        stats = d.symbols["disp_st"]
        self.assertEqual((d.read(stats + 24), d.read(stats + 28)), (1, int(timeout)))

    def test_timeout_without_gui(self):
        self.d.call("disp_poll", self.d.now + 1500)
        rows = [self.FRONT + y * 5120 for y in range(480)]
        self.assertEqual(self.cleared, [(row, 0, 720 * 4) for row in rows])
        self.assertEqual(self.cleaned, [(row, 720 * 4) for row in rows])
        self.assertEqual(self.lost, [self.FRONT])
        self.check_released(True)

    def test_gui_finishes_during_wait(self):
        d = self.d
        d.word(d.symbols["gui_in"], 1)

        def finish_swap(vm, pc, size, _):
            # At the first simulated sleep, run NOVA's real swap completion
            # with the sleep's return address. Resume the waiting poll there.
            self.swaps += 1
            self.assertEqual(self.swaps, 1)
            self.assertEqual(d.read(d.symbols["disp_state_v"]), 3)  # DISP_RELEASING
            for i in range(3):
                vm.reg_write(arm.UC_ARM_REG_R0 + i, 0)
            vm.reg_write(arm.UC_ARM_REG_PC, d.symbols["disp_swap_post"] | 1)

        d.page(self.DELAY, RX)
        d.vm.hook_add(UC_HOOK_CODE, finish_swap, begin=self.DELAY, end=self.DELAY)
        d.call("disp_poll", d.now + 1500)
        self.assertEqual(self.swaps, 1)
        self.assertEqual((len(self.cleared), len(self.cleaned), len(self.lost)), (0, 0, 0))
        self.check_released(False)


class WebcamStop(unittest.TestCase):
    SITES = (0x21A110, 0x28D4C4)  # Virtual sink detection, output format
    HPD = 0x01F5631D
    ENCODER = 0x01D7C918
    CALLBACKS = 0x0200D134
    CONFIG = 0x01F52298
    FRAME = 0x30004000

    def setUp(self):
        d = self.d = Device(IMAGE)
        self.header = d.symbols["hdr_mem"] | 0x10000000
        self.writes, self.requests, self.encoder = [], [], []
        self.log_writes = 0
        self.delay_start = False
        # All empty at start: LCD/TV, encoder, allocator, memory blocks,
        # HDMI manager, callback table and a synthetic TV display object.
        for addr in (*self.SITES, self.HPD, self.CONFIG, self.CALLBACKS, self.ENCODER,
                     0x03DC3058, 0x01D766AC, 0x02012FF4, 0x02013000, 0x03DF9670, 0x01D784E4,
                     0x01D7D2CC, self.header, HEADER, self.FRAME):
            d.page(addr)
        self.original = [d.read(d.symbols[n]) for n in ("HPD_ORIG", "FMT_ORIG")]
        self.active = [d.read(d.symbols[n]) for n in ("HPD_ON", "FMT_1080")]
        for addr, value in zip(self.SITES, self.original):
            d.word(addr, value)
        for i, value in enumerate((0x2DEFB1, 0x2DEFB3, 0x2DF091), 1):
            d.word(self.CALLBACKS + 4*i, value)
        d.word(0x01D7C968 + 12, 1)  # capture enabled
        d.word(0x01D766AC + 4, HEADER)
        d.word(HEADER + 0x14, 1920 | (1080 << 16))
        d.word(HEADER + 0x18, 3)
        d.word(HEADER + 0x3C, 1920 | (1080 << 16))
        self.config = struct.pack("<12I", *range(12))
        d.vm.mem_write(self.CONFIG, self.config)
        d.stub("p_recording", lambda *_: 0)
        d.stub("ui_hook_active", lambda *_: 1)
        d.stub("ui_call", self.request)
        d.stub("p_code_patch", self.write_site)
        d.stub("p_call", self.firmware_call)
        d.stub("p_file_write", self.log_stall)
        self.assertEqual(d.call("ucam_init"), 0)

    def request(self, fn, cfg, unused):
        self.assertEqual(fn, 0x36B287)
        self.requests.append(bytes(self.d.vm.mem_read(cfg, 48)))
        return 1

    def log_stall(self, path, buf, size):
        self.assertFalse(self.d.ram, "Diagnostic mode must not write a stall log")
        self.log_writes += 1
        return size

    def write_site(self, addr, source, size):
        self.assertIn(addr, self.SITES)
        self.assertEqual(size, 4)
        self.writes.append(addr)
        self.d.word(addr, self.d.read(source))

    def firmware_call(self, fn, arg, unused):
        if fn == 0x2FB8C9:  # virtual encoder off/on
            self.encoder.append(arg)
            if arg and self.delay_start:
                return
            self.d.word(self.ENCODER, arg)
            self.d.word(self.ENCODER + 4, arg)
        else:
            self.assertIn(fn, (0x434128, 0x2FB8FD, 0x2FB913))  # cache, size, budget

    def tick(self, elapsed):
        self.d.now += elapsed
        self.d.call("ucam_poll")

    def sites(self):
        return [self.d.read(addr) for addr in self.SITES]

    def start(self):
        d = self.d
        # 1080p, HD output, layer JPEG, virtual attachment
        self.assertEqual(d.call("ucam_start_mjpeg", 3 | 0x100 | 0x200 | 0x4000, 0), 0)
        self.assertEqual(self.sites(), self.active)
        self.assertEqual(d.read(self.HPD) & 255, 1)
        self.tick(500)
        self.assertEqual(d.call("ucam_state"), 1)
        self.assertEqual(self.encoder[-1], 1)
        # One synthetic callback arms the real stall detector. Nothing reads a camera.
        slot = d.read(self.header + 0x88)
        self.assertEqual(slot, 0x0C400000)  # first JPEG slot in the mock arena
        d.page(slot | 0x10000000)
        d.vm.mem_write(self.FRAME + 0x400, b"\xff\xd8test\xff\xd9")
        d.call("ucam_jpeg_cb", 0, 1, self.FRAME, 0x408)
        self.assertEqual(d.read(self.header + 0x28), 1)

    def stall(self):
        self.tick(999)
        self.assertEqual(self.d.read(self.header + 0x150), 0)
        self.tick(1)
        self.assertEqual(self.d.read(self.header + 0x150), 1)
        self.assertEqual(bool(self.log_writes), not self.d.ram)
        self.tick(1500)
        self.assertEqual(self.encoder[-2:], [1, 0])

    def recover(self, reverted):
        self.stall()
        self.tick(300)
        self.assertEqual(self.encoder[-1], 1)
        for i in reverted:
            self.d.word(self.SITES[i], self.original[i])
        self.d.vm.mem_write(self.HPD, bytes(1))
        self.writes.clear()
        self.tick(2200)  # stage 3, 2500 ms since the encoder was stopped
        self.assertEqual(self.d.read(self.HPD) & 255, 1)
        self.assertEqual(self.writes, [self.SITES[i] for i in reverted])
        self.assertEqual(self.sites(), self.active)

    def stop(self, expected):
        d = self.d
        self.assertEqual(d.call("ucam_stop"), 0)
        self.tick(149)
        self.assertEqual(d.call("ucam_state"), 2)
        self.tick(1)
        self.assertEqual(d.call("ucam_state"), 0)
        self.assertEqual(self.encoder[-1], 0)
        self.assertEqual(d.read(self.HPD) & 255, 0)
        self.assertEqual(d.read(self.CALLBACKS + 12), 0x2DF091)
        self.assertEqual(self.requests[-1], self.config)
        self.assertEqual(self.sites(), expected)

    def test_normal_stop(self):
        self.start()
        self.stop(self.original)

    def test_encoder_waits_for_recovery(self):
        self.start()
        self.stall()
        self.tick(1)
        self.tick(298)
        self.assertEqual(self.encoder, [1, 0])
        self.tick(1)
        self.assertEqual(self.encoder, [1, 0, 1])
        self.stop(self.original)

    def test_single_restart_on_deadline(self):
        self.start()
        self.stall()
        self.tick(300)
        self.assertEqual(self.encoder, [1, 0, 1])
        self.stop(self.original)

    def test_slow_restart_respects_backoff(self):
        self.start()
        self.stall()
        self.delay_start = True
        self.tick(300)
        self.tick(1)
        self.tick(1998)
        self.assertEqual(self.encoder, [1, 0, 1])
        self.tick(1)
        self.assertEqual(self.encoder, [1, 0, 1, 1])
        self.stop(self.original)

    def test_unexpected_stop_still_restarts(self):
        self.start()
        self.d.word(self.ENCODER, 0)
        self.d.word(self.ENCODER + 4, 0)
        self.tick(1)
        self.assertEqual(self.encoder, [1, 1])
        self.stop(self.original)

    def test_stop_during_recovery_and_start_again(self):
        self.start()
        self.stall()
        self.stop(self.original)
        self.start()
        self.tick(1)
        self.assertEqual(self.encoder, [1, 0, 0, 1])
        self.stop(self.original)

    def test_recovery_and_next_session(self):
        self.start()
        self.recover([])
        self.stop(self.original)
        self.start()
        self.stop(self.original)

    def test_reverted_sink(self):
        self.start()
        self.recover([0])
        self.stop(self.original)

    def test_reverted_format(self):
        self.start()
        self.recover([1])
        self.stop(self.original)

    def test_both_reverted(self):
        self.start()
        self.recover([0, 1])
        self.stop(self.original)

    def test_unrelated_change_survives_stop(self):
        self.start()
        self.recover([])
        self.d.word(self.SITES[0], 0x11223344)
        self.stop([0x11223344, self.original[1]])

    def test_leave_preexisting_override_alone(self):
        self.d.word(self.SITES[0], self.active[0])
        self.start()
        self.recover([])
        self.stop([self.active[0], self.original[1]])


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)

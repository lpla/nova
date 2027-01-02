"""Exercise the linked GX80 FW 1.3 reader. Only synthetic, read-only camera pages."""
from collections import namedtuple
from pathlib import Path
import struct
import sys
import unittest

from unicorn import UC_HOOK_MEM_READ, UC_PROT_READ

from lens_samples import PRIME_25, ZOOM_12_32
from payload_vm import HEADER, StubImage

# Independent fixture for the generated 1.3 gx80_state.h layout.
S2, EVT = 0x01F5D0C8, 0x01F562C0
CAM, BLOCKED, CARD = 0x01D78CB8, 0x01D78CD8, 0x01D78686
OLD_FLAG, FLAG, POINTER = 0x01D78BF4, 0x01D78BFC, 0x01FC8DD4
# GX80 1.3, independently observed with the 12–32 mm in live view.
MODEL = 0x00059000
MODE, DIAL, DRIVE = S2 + 0x348, EVT + 0x2A, S2 + 0x37E
MOVIE, BURST, BUSY = S2 + 0x3D1, S2 + 0x8F7, S2 + 0x474
OK, NO_LENS, BLOCK, CHANGE, NAME, RANGE, PAUSE = range(7)
Reading = namedtuple("Reading", "tick count reason mode dial cam drive length name wide tele")
FIELDS = struct.Struct("<8I32s2I")
LOCAL = ("d13_state", "lens_draw", "inf_fw")


class Profile(unittest.TestCase):
    def test_build_target_and_opt_in(self):
        image = StubImage(IMAGE, local=LOCAL)
        label = bytes(image.vm.mem_read(image.call("inf_fw", 0), 16)).split(b"\0", 1)[0]
        self.assertEqual(label, b"GX80 1.3")
        for symbol in ("lens_diag_open", "lens_draw", "d13_state"):
            self.assertEqual(symbol in image.symbols, image.ram, symbol)


class Lens(unittest.TestCase):
    def setUp(self):
        d = self.d = StubImage(IMAGE, local=LOCAL, require_ram=True)
        for address in (MODE, DIAL, DRIVE, MOVIE, BURST, BUSY, CAM, BLOCKED, CARD, FLAG, POINTER, MODEL):
            d.page(address, UC_PROT_READ)
        self.time = 1000
        self.keys = self.recording = 0
        self.live = self.arena = 1
        self.byte(MODE, 11)
        self.byte(DIAL, 11)
        self.byte(CARD, 1)
        self.byte(FLAG, 1)
        d.word(CAM, 1)
        d.word(POINTER, MODEL)
        self.model()
        d.page(HEADER)
        d.stub("ucam_ram_header", lambda *_: HEADER)
        d.stub("p_plain_shooting", lambda *_: self.live)
        d.stub("p_arena_free", lambda *_: self.arena)
        d.stub("p_battery_bars", lambda *_: 3)
        d.stub("p_recording", lambda *_: self.recording)
        d.stub("p_pool3", lambda *_: 0)
        d.stub("nova_raw_keys", lambda *_: self.keys)
        d.stub("p_ticks", lambda *_: self.time)
        d.call("s9_cfg_defaults")
        d.call("pages_init")
        d.call("ram_reset")
        d.call("menu_open_classic")
        self.reads = []

        def observe(vm, kind, addr, size, value, user):
            self.reads.append(addr)
        for addr in (OLD_FLAG, FLAG, POINTER):
            d.vm.hook_add(UC_HOOK_MEM_READ, observe, begin=addr, end=addr)

        def unexpected(*_):
            self.fail("Unexpected file, key, camera or colour operation")
        for name in ("p_file_read", "p_file_write", "p_file_remove", "p_fopen", "p_key_inject",
                     "p_ui_call", "feat_apply_look", "feat_lut_select", "p_poke8", "p_poke16", "p_poke32"):
            if name in d.symbols:
                d.stub(name, unexpected)
        self.poll()
        self.assertEqual(self.reads, [])
        d.call("lens_diag_open")

    def tearDown(self):
        self.assertNotIn(OLD_FLAG, self.reads)

    def byte(self, addr, value):
        self.d.vm.mem_write(addr, bytes([value]))

    def model(self, name=b"SIM ZOOM", wide=12, tele=32):
        self.d.vm.mem_write(MODEL, struct.pack("<10x32s6xHH", name, wide, tele))

    def state(self):
        data = self.d.vm.mem_read(self.d.symbols["d13_state"], FIELDS.size)
        return Reading(*FIELDS.unpack(data))

    def poll(self, delay=250):
        self.time = (self.time + delay) & 0xFFFFFFFF
        self.d.call("ram_poll", self.time)
        return self.state()

    def stable(self):
        for count in (1, 2, 3, 4, 4):
            row = self.poll()
            self.assertEqual((row.count, row.reason), (count, OK))
        return row

    def rejected(self, reason):
        row = self.poll()
        self.assertEqual((row.reason, row.count, row.length, row.name, row.wide, row.tele),
                         (reason, 0, 0, bytes(32), 0, 0))

    def test_zoom_prime_and_mismatched_event(self):
        zoom = self.stable()
        self.assertEqual((zoom.name[:zoom.length], zoom.wide, zoom.tele), (b"SIM ZOOM", 12, 32))
        self.model(b"SIM PRIME", 25, 25)
        prime = self.stable()
        self.assertEqual((prime.name[:prime.length], prime.wide, prime.tele), (b"SIM PRIME", 25, 25))
        self.byte(MODE, 16)
        mixed = self.stable()
        self.assertEqual((mixed.dial, mixed.mode), (11, 16))
        self.byte(DIAL, 16)
        self.assertEqual(self.stable().dial, 16)
        self.byte(DIAL, 30)  # unnamed event, never infer a C slot
        self.assertEqual(self.stable().dial, 30)
        self.byte(DRIVE, 8)
        self.assertEqual(self.stable().drive, 8)
        self.model(b"SIM OTHER", 25, 25)
        self.stable()
        self.model(b"SIM OTHER", 25, 50)
        self.stable()

    def test_field_zoom_with_padding_and_drive_8(self):
        self.byte(DRIVE, 8)
        name, wide, tele = ZOOM_12_32
        self.model(name.encode("ascii"), wide, tele)
        reads = []
        def watch(vm, kind, addr, size, value, user):
            reads.append((addr - MODEL, size))
        self.d.vm.hook_add(UC_HOOK_MEM_READ, watch, begin=MODEL, end=MODEL + 4095)
        row = self.stable()
        self.assertEqual((row.dial, row.mode, row.cam, row.drive), (11, 11, 1, 8))
        self.assertEqual((row.length, row.name, row.wide, row.tele),
                         (30, name.encode("ascii") + b"\0\0", 12, 32))
        # Stop at the NUL. The gap before the two range fields is not lens data.
        sample = [(offset, 1) for offset in range(10, 41)] + [(48, 2), (50, 2)]
        self.assertEqual(reads, sample * 5)

    def test_field_lens_change_clears_previous_name(self):
        self.byte(DRIVE, 8)
        for sample, length in ((ZOOM_12_32, 30), (PRIME_25, 15), (ZOOM_12_32, 30)):
            name, wide, tele = sample
            self.model(name.encode("ascii"), wide, tele)
            row = self.stable()
            self.assertEqual((row.length, row.name, row.wide, row.tele),
                             (length, name.encode("ascii").ljust(32, b"\0"), wide, tele))

    def test_cadence_wrap_gap_and_detach(self):
        self.time = 0xFFFFFE00
        first = self.poll()
        self.assertEqual(first.count, 1)
        self.reads.clear()
        self.assertEqual(self.poll(249), first)
        self.assertEqual(self.reads, [])
        self.assertEqual(self.poll(1).count, 2)
        self.assertEqual(self.poll().count, 3)
        self.assertEqual(self.poll(1500).count, 4)
        self.assertEqual(self.poll(1501).count, 1)
        self.byte(OLD_FLAG, 1)
        self.byte(FLAG, 0)
        self.reads.clear()
        self.rejected(NO_LENS)
        self.assertNotIn(POINTER, self.reads)
        self.byte(FLAG, 1)
        self.stable()

    def test_invalid_blocks_never_dereferenced(self):
        self.stable()
        # Include the old synthetic location and both aligned neighbours.
        # Unmapped reads fault in Unicorn. Catch reads on the mapped page too.
        def unexpected(*_):
            self.fail("Read from a rejected lens block")
        hook = self.d.vm.hook_add(UC_HOOK_MEM_READ, unexpected, begin=MODEL, end=MODEL + 4095)
        for addr in (0, 1, MODEL - 2, MODEL + 1, MODEL + 2, MODEL + 4096,
                     (29 << 20) - 2, 29 << 20, 0x021A1000, (64 << 20) - 52,
                     (64 << 20) - 50, 0xFFFFFFFE):
            with self.subTest(pointer=addr):
                self.d.word(POINTER, addr)
                self.rejected(BLOCK)
        self.d.vm.hook_del(hook)
        self.d.word(POINTER, MODEL)
        self.stable()

    def test_no_partial_identity(self):
        for name in (b"", b"   ", b"ABC\x1f", b"A\x80", b"\x7f", b"Z" * 32):
            with self.subTest(name=name):
                self.model(name)
                self.rejected(NAME)
        for wide, tele in ((0, 1), (12, 11), (12, 2001)):
            self.model(wide=wide, tele=tele)
            self.rejected(RANGE)
        name = b"Z" * 30 + b" "
        self.model(name, 1, 2000)
        row = self.stable()
        self.assertEqual((row.length, row.name), (31, name + b"\0"))

    def test_pause_without_fetching_lens(self):
        for address, value in ((CAM, 2), (BLOCKED, 1), (CARD, 0), (BUSY, 1),
                               (BURST, 1), (MOVIE, 1), (DRIVE, 13), (HEADER + 12, 1)):
            old = self.d.vm.mem_read(address, 1)[0]
            self.byte(address, value)
            self.rejected(PAUSE)
            self.byte(address, old)
        for key, value in (("live", 0), ("arena", 0), ("recording", 1), ("keys", 1), ("keys", 2)):
            old = getattr(self, key)
            setattr(self, key, value)
            self.rejected(PAUSE)
            setattr(self, key, old)
        self.assertEqual(self.reads, [])
        self.stable()

    def test_change_during_read(self):
        for addr, value, reason in ((POINTER, 0, CHANGE), (FLAG, 0, CHANGE),
                                    (DIAL, 16, CHANGE), (BUSY, 1, PAUSE)):
            self.stable()
            old = self.d.vm.mem_read(addr, 1)[0]
            def interrupt(*_):
                if addr == POINTER:
                    self.d.word(addr, value)
                else:
                    self.byte(addr, value)
            hook = self.d.vm.hook_add(UC_HOOK_MEM_READ, interrupt, begin=MODEL + 48, end=MODEL + 48)
            self.rejected(reason)
            self.d.vm.hook_del(hook)
            if addr == POINTER:
                self.d.word(addr, MODEL)
            else:
                self.byte(addr, old)

    def test_only_while_open_and_reset_on_reentry(self):
        before = self.stable()
        self.d.call("menu_key", 4096, 4096)
        self.assertEqual(self.poll().count, 4)
        self.d.call("menu_key", 128, 128)
        self.reads.clear()
        self.poll()
        self.assertEqual(self.reads, [])
        self.d.call("lens_diag_open")
        self.assertEqual(self.state().name, bytes(32))
        self.assertEqual(self.poll().count, 1)
        self.assertEqual(self.state().name, before.name)
        self.d.call("menu_key", 1, 1)
        self.reads.clear()
        self.poll()
        self.assertEqual(self.reads, [])


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(Profile)
    if StubImage(IMAGE).ram:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(Lens))
    sys.exit(not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful())

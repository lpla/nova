"""Warm-restart regressions for the linked GX80 1.3 image (PRs 46 and 49).

Run with the output directory from tools/port13/gx80_lab.py build.
Only NOVA runs. Camera state, OS calls, input curves and storage are synthetic.
"""
from pathlib import Path
import struct
import sys
import unittest

from payload_vm import StubImage


# Journal ABI shared by the card dispatcher and the payload (src/unhook.h).
JOURNAL, END, MAGIC = 0x90A800, 0x90FF00, 0x314A564E
CAPACITY = (END - JOURNAL - 32) // 24
DATA_LIMIT = CAPACITY - 48
SCRATCH = 0x50000  # isolated data page in a journalled range


class Restart(unittest.TestCase):
    def setUp(self):
        locals_ = ("nj_on", "uh_replay", "rom_desc", "rom_fam", "film_key", "film_ok", "grain_apply")
        d = self.d = StubImage(IMAGE, local=locals_)
        for fn in (0x31CCC, 0x31D60):  # single-threaded fixture, no interrupt lock
            d.stub(fn, lambda *_: 0)
        d.page(SCRATCH)
        d.word(JOURNAL, MAGIC)
        d.word(JOURNAL + 4, MAGIC ^ 0xFFFFFFFF)
        # LLVM may narrow private flags in zero-initialised storage to one byte.
        d.vm.mem_write(d.symbols["nj_on"], b"\x01")
        self.assertEqual(self.counts(), (0, 0))

    def counts(self):
        return self.d.read(JOURNAL + 8), self.d.read(JOURNAL + 20)

    def replay(self):
        count = self.d.call("uh_replay", JOURNAL, CAPACITY, count=10_000_000)
        self.assertLessEqual(count, CAPACITY)
        self.assertEqual(self.d.read(JOURNAL), 0)
        return count


class Journal(Restart):
    def test_contained_writes_keep_original_bytes(self):
        d = self.d
        original = b"abcdefgh"
        d.vm.mem_write(SCRATCH, original)
        for i in range(8):
            d.call("p_poke8", SCRATCH + i, 0)
        d.call("p_poke16", SCRATCH, 0x1122)
        d.call("p_poke32", SCRATCH + 4, 0x55667788)
        d.call("p_poke8", SCRATCH + 7, 0x99)
        self.assertEqual(self.counts(), (1, 0))
        self.assertEqual(d.vm.mem_read(SCRATCH, 8), bytes.fromhex("2211000088776699"))
        self.assertEqual(self.replay(), 1)
        self.assertEqual(d.vm.mem_read(SCRATCH, 8), original)

    def test_partial_overlap_replays_newest_first(self):
        d = self.d
        d.vm.mem_write(SCRATCH, b"abcd")
        # A word covers more than the earlier halfword. A subsequent byte
        # belongs to the new word, even where the original entries overlap.
        d.call("p_poke16", SCRATCH + 2, 0x1234)
        d.call("p_poke32", SCRATCH, 0xDEADBEEF)
        d.call("p_poke8", SCRATCH + 2, 0x55)
        self.assertEqual(self.counts(), (2, 0))
        self.assertEqual(self.replay(), 2)
        self.assertEqual(d.vm.mem_read(SCRATCH, 4), b"abcd")

    def test_preserve_later_external_change(self):
        d = self.d
        d.call("p_poke32", SCRATCH, 0x01020304)
        d.call("p_poke8", SCRATCH + 1, 0xAA)
        d.word(SCRATCH, 0x12345678)
        self.assertEqual(self.replay(), 0)
        self.assertEqual(d.read(SCRATCH), 0x12345678)

    def test_full_data_area_allows_reuse_but_keeps_code_reserve(self):
        d = self.d
        d.call("p_poke32", SCRATCH, 1)
        # The remaining entries are empty fixture slots. Exercise the capacity
        # check without filling the whole log via hundreds of emulated calls.
        d.word(JOURNAL + 8, DATA_LIMIT)
        d.call("p_poke8", SCRATCH + 1, 2)
        self.assertEqual(self.counts(), (DATA_LIMIT, 0))
        d.call("p_poke8", SCRATCH + 16, 3)
        self.assertEqual(self.counts(), (DATA_LIMIT, 1))
        self.assertEqual(self.replay(), 1)
        self.assertEqual(d.read(SCRATCH), 0)
        self.assertEqual(d.read(SCRATCH + 16), 3)

    def test_live_task_keeps_its_journal(self):
        d = self.d
        task = 0x1C00000
        d.page(task)
        d.word(task, 0x54485244)
        d.word(task + 0xD8, 123)
        d.word(JOURNAL + 12, task)
        d.word(JOURNAL + 16, 123)
        d.call("p_poke16", SCRATCH, 0x7654)
        self.assertEqual(d.call("uh_replay", JOURNAL, CAPACITY), 0xFFFFFFFF)
        self.assertEqual((d.read(JOURNAL), d.read(SCRATCH)), (MAGIC, 0x7654))
        d.word(task, 0)
        self.assertEqual(self.replay(), 1)
        self.assertEqual(d.read(SCRATCH), 0)

    def test_film_changes_restore_descriptors_and_colour_families(self):
        d, s = self.d, self.d.symbols
        for fn in ("grain_apply", "feat_apply_engine", "pstyle_refresh"):
            d.stub(fn, lambda *_: 0)
        # Actual 1.3 descriptor and family layouts. Use the original tables
        # embedded in NOVA. Input curve samples are zero on the virtual page.
        for page in range(0x599000, 0x59C000, 4096):
            d.page(page)
        tables = {0x599F1C: bytes(d.vm.mem_read(s["rom_desc"], 45 * 24)),
                  0x59A354: bytes(d.vm.mem_read(s["rom_fam"], 9 * 318))}
        for address, original in tables.items():
            d.vm.mem_write(address, original)
        ids = {}
        for i in range(d.read(s["n_looks"])):
            ptr = d.read(s["looks"] + i * 76)
            ids[bytes(d.vm.mem_read(ptr, 32)).split(b"\0", 1)[0].decode()] = i + 1
        films = (("Doc Chrome", 80), ("Portrait 400", 60), ("Vivid", 100))
        for n, (name, strength) in enumerate(films * 4):
            index = ids[name]
            d.vm.mem_write(s["cfg"], struct.pack("<4I", index, strength, 0, 1))
            d.word(s["film_key"], 8 * index)  # cache hit, no card access
            d.vm.mem_write(s["film_ok"], b"\x01")
            d.call("feat_apply_look", count=90_000_000, timeout=10_000_000)
            if not n:
                used, _ = self.counts()
                self.assertGreater(used, 0)
            self.assertEqual(self.counts(), (used, 0), (n + 1, name))
        for address, original in tables.items():
            self.assertNotEqual(d.vm.mem_read(address, len(original)), original)
        self.assertGreater(self.replay(), 0)
        for address, original in tables.items():
            self.assertEqual(d.vm.mem_read(address, len(original)), original)


class CameraSettings(Restart):
    CFG_SLOT, CFG_CUSTOM_SLOTS, CFG_AUTO = 81, 82, 84  # word offsets in config (src/feat.h)
    BUFFER, STYLE, CUSTOM = 0x31000000, 0x40079, 0x1D79B28
    SLOTS = (0x40E10, 0x41010, 0x41210, 0x41610, 0x42010, 0x42210)
    APP_STATE, VALID, RELOAD, REINIT = 0x2B0575, 0x3181C5, 0x364941, 0x2B2165

    def setUp(self):
        super().setUp()
        d = self.d
        # Settings regions, version fingerprints and a virtual file buffer.
        for address in (0x20000, 0xC2978, 0x364940, 0xBE56E, self.CUSTOM,
                        self.BUFFER, self.BUFFER + 4096, *range(0x40000, 0x45000, 4096)):
            d.page(address)
        self.valid = [1, 1]
        self.calls = []
        d.stub("p_call", self.firmware)

    def firmware(self, fn, *_):
        self.calls.append(fn)
        if fn == self.VALID:
            return self.valid.pop(0)
        self.assertIn(fn, (self.APP_STATE, self.RELOAD, self.REINIT))
        return 1

    def snapshot(self):
        return bytes(self.d.vm.mem_read(0x40000, 0x5000))

    def prepare(self, slots=False):
        d = self.d
        d.vm.mem_write(self.STYLE, b"\x01")
        for i, base in enumerate(self.SLOTS):
            d.vm.mem_write(base, bytes([i + 1]))
        self.saved = self.snapshot()
        self.size = d.call("g9cs_build", self.BUFFER, 6144, int(slots), count=4_000_000)
        self.assertEqual(self.size, 4822 if slots else 762)
        self.assertEqual(d.call("g9cs_validate", self.BUFFER, self.size, count=4_000_000), 0)
        d.vm.mem_write(self.STYLE, b"\x02")
        for base in self.SLOTS:
            d.vm.mem_write(base, b"\x07")
        self.previous = self.snapshot()

    def commit(self, slots=False):
        return self.d.call("g9cs_commit_job", self.BUFFER, self.size, int(slots), 0,
                           count=60_000_000, timeout=8_000_000)

    def test_recovered_style_survives_replay_of_other_changes(self):
        self.prepare()
        self.d.call("p_poke32", SCRATCH, 42)
        self.assertEqual(self.commit(), 0)
        self.assertIn(self.REINIT, self.calls)
        self.assertEqual(self.d.vm.mem_read(self.STYLE, 1), b"\x01")
        restored = self.snapshot()
        self.assertEqual(self.replay(), 1)
        self.assertEqual(self.d.read(SCRATCH), 0)
        self.assertEqual(self.snapshot(), restored)
        self.assertEqual(self.counts(), (1, 0))

    def test_later_manual_selection_survives(self):
        self.prepare()
        self.assertEqual(self.commit(), 0)
        self.d.vm.mem_write(self.STYLE, b"\x03")
        self.assertEqual(self.replay(), 0)
        self.assertEqual(self.d.vm.mem_read(self.STYLE, 1), b"\x03")

    def test_slot_restore_requires_opt_in(self):
        self.prepare(slots=True)
        self.assertEqual(self.commit(), 0)
        expected = bytearray(self.previous)
        expected[self.STYLE - 0x40000] = 1
        self.assertEqual(self.snapshot(), expected)
        self.assertEqual(self.counts(), (0, 0))

    def test_all_six_virtual_slots_survive_replay(self):
        self.prepare(slots=True)
        self.assertEqual(self.commit(slots=True), 0)
        self.assertEqual(self.snapshot(), self.saved)
        self.assertEqual(self.replay(), 0)
        self.assertEqual(self.snapshot(), self.saved)
        self.assertEqual(self.counts(), (0, 0))

    def test_failed_validation_rolls_back_without_journalling(self):
        self.prepare(slots=True)
        self.valid = [1, 0]
        self.assertEqual(self.commit(slots=True), (-16) & 0xFFFFFFFF)
        self.assertNotIn(self.RELOAD, self.calls)
        self.assertEqual(self.snapshot(), self.previous)
        self.assertEqual(self.counts(), (0, 0))

    def test_custom_mode_and_changed_file_refused_before_writing(self):
        self.prepare()
        self.d.word(self.CUSTOM, 1)
        self.assertEqual(self.commit(), (-15) & 0xFFFFFFFF)
        self.d.word(self.CUSTOM, 0)
        self.d.vm.mem_write(self.BUFFER + 64, b"\x01")
        self.assertEqual(self.commit(), (-10) & 0xFFFFFFFF)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.snapshot(), self.previous)
        self.assertEqual(self.counts(), (0, 0))

    def test_boot_only_requests_reload_for_enabled_different_settings(self):
        # Isolate the boot policy. The tests above run the actual commit job.
        d = self.d
        cfg = d.symbols["cfg"]
        queued = []
        d.stub("p_ticks", lambda *_: 1234)
        d.stub("g9cs_init", lambda *_: 0)
        d.stub("g9cs_file_crc", lambda *_: saved)
        d.stub("g9cs_current_crc", lambda slots, ptr, _: d.word(ptr, 123))
        d.stub("g9cs_restore", lambda slot, slots, _: queued.append((slot, slots)))
        d.word(cfg + 4 * self.CFG_SLOT, 2)
        for enabled, saved, slots in ((0, 456, 0), (1, 0, 0), (1, 123, 0), (1, 456, 0), (1, 456, 1)):
            queued.clear()
            d.word(cfg + 4 * self.CFG_AUTO, enabled)
            d.word(cfg + 4 * self.CFG_CUSTOM_SLOTS, slots)
            d.call("feat_cs_boot")
            self.assertEqual(queued, [(2, slots)] if enabled and saved == 456 else [])


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)

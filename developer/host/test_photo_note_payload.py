"""Replay GX80 1.3 still numbering in the linked image with a synthetic DCF page."""
from pathlib import Path
import sys
import unittest

from payload_vm import HEADER, StubImage


class PhotoNote(unittest.TestCase):
    COUNTER = 0x03E213E0
    KEEP = HEADER  # Zeroed item: min == 0 selects Keep, not Clear.
    OUTPUT = HEADER + 128

    def setUp(self):
        d = self.d = StubImage(IMAGE)
        d.page(self.COUNTER)
        d.page(HEADER)
        self.now, self.keys = 40000, 0
        d.stub("p_ticks", lambda *_: self.now)
        d.stub("nova_raw_keys", lambda *_: self.keys)
        d.stub("feat_photo_ready", lambda *_: 1)
        d.stub("feat_settings_fit", lambda *_: 1)
        d.stub("tr", lambda text, *_: text)
        for name in ("menu_toast", "p_recording", "feat_webcam_running",
                     "feat_preview_active", "feat_colour_paused"):
            d.stub(name, lambda *_: 0)

    def label(self, row="photo_status"):
        ptr = self.d.call(row, self.KEEP)
        return bytes(self.d.vm.mem_read(ptr, 16)).split(b"\0")[0]

    def note(self):
        # photo_save appends to the caller's NUL-terminated CFG buffer.
        self.d.vm.mem_write(self.OUTPUT, b"\0")
        end = self.d.call("photo_save", self.OUTPUT, self.OUTPUT + 512)
        self.assertTrue(self.OUTPUT <= end < self.OUTPUT + 512)
        return bytes(self.d.vm.mem_read(self.OUTPUT, end - self.OUTPUT))

    def counter(self, number, folder=107):
        self.d.word(self.COUNTER, (folder << 16) | number)

    def arm(self, number, folder=107):
        self.counter(number, folder)
        self.d.call("photo_arm", 0)

    def poll(self, elapsed, keys=0):
        self.now += elapsed
        self.keys = keys
        self.d.call("photo_poll", self.now, 0)

    def shoot(self, number):
        self.arm(number)
        self.assertEqual(self.label(), b"Armed")
        self.poll(50, keys=2)
        self.counter(number + 1)
        self.poll(300)
        self.poll(3999)
        self.assertEqual(self.label(), b"Waiting")
        self.poll(1)

    def test_two_consecutive_raw_jpeg_numbers(self):
        # The independent reference is the file displayed in Panasonic playback.
        for number, expected in ((258, b"P1070258"), (259, b"P1070259")):
            self.shoot(number)
            self.assertEqual(self.label(), expected)
            self.assertEqual(self.note(), b"")
            self.d.call("photo_arm", 0)  # cancel in review, then arm the next shot
            self.assertEqual(self.label(), b"Off")
            self.assertEqual(self.label("photo_saved"), b"-")

    def test_keep_only_the_reviewed_shot(self):
        self.shoot(1)
        self.d.call("photo_keep", self.KEEP)
        self.assertEqual(self.label("photo_saved"), b"P1070001")
        saved = self.note()
        self.assertTrue(saved.startswith(b"photo_note=v1,P1070001,"), saved)
        self.shoot(2)
        self.counter(4)  # another exposure before confirmation
        self.d.call("photo_keep", self.KEEP)
        self.assertEqual(self.note(), saved)

    def test_invalid_start_or_unreliable_transition(self):
        for folder, number in ((99, 1), (1000, 1), (107, 0), (107, 9999)):
            with self.subTest(folder=folder, number=number):
                self.arm(number, folder)
                self.assertEqual(self.label(), b"Off")
        for folder, number in ((107, 260), (108, 259), (107, 257)):
            with self.subTest(folder=folder, number=number):
                self.arm(258)
                self.poll(50, keys=2)
                self.counter(number, folder)
                self.poll(300)
                self.poll(5000)
                self.assertEqual(self.label(), b"Not matched")
                self.d.call("photo_keep", self.KEEP)
                self.assertEqual(self.note(), b"")


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)

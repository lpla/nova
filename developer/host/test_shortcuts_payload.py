"""Run key_after in the linked GX80 image with synthetic key and UI pages."""
from pathlib import Path
import sys
import unittest

from payload_vm import HEADER, StubImage

HALF, MENU, FN1, FN2, AFAE = 0x01, 0x1000, 0x80000, 0x80, 0x400
FILM_EVENT = 0x80000012  # QUICK_EVENT | QUICK_FILM
APP, SCREEN = 0x01D6DBD4, 0x01D6DBA0


class Keys(unittest.TestCase):
    def setUp(self):
        self.d = d = StubImage(IMAGE, local=("q_head", "q_keys", "nova_S"))
        self.s = d.symbols
        d.page(HEADER)
        d.page(APP)
        d.word(APP, 1)
        d.word(SCREEN, 0x1001)
        d.word(self.s["nova_boot"] + 4, 4)
        d.word(self.s["quick_fn"] + 4, 2)
        self.native = self.recording = 0
        d.stub("s9_native_active", lambda *_: self.native)
        d.stub("p_recording", lambda *_: self.recording)
        d.stub("feat_webcam_running", lambda *_: 0)

    def scan_words(self, first, second):
        d = self.d
        d.word(self.s["nova_S"] + 28, 0)  # GUI heartbeat
        d.word(HEADER, first)
        d.word(HEADER + 4, second)
        d.call("key_after", HEADER)
        return d.read(HEADER), d.read(HEADER + 4)

    def scan(self, key):
        first, second = self.scan_words(key, key)
        self.assertEqual(first, second)
        return first

    def events(self):
        return [self.d.read(self.s["q_keys"] + 4 * i)
                for i in range(self.d.read(self.s["q_head"]))]

    def test_release_and_native_keys(self):
        self.assertEqual(self.scan(AFAE), AFAE)
        self.scan(0)
        self.assertEqual([self.scan(FN2) for _ in range(54)], [0] * 54)
        self.assertEqual([self.scan(0) for _ in range(9)], [FN2] * 8 + [0])
        self.assertEqual([self.scan(FN2) for _ in range(88)], [0] * 88)
        self.assertEqual(self.events(), [])
        self.assertEqual([self.scan(0) for _ in range(9)], [0] * 9)
        self.assertEqual(self.events(), [FILM_EVENT])

    def test_fn1_direct_even_with_stale_shortcut(self):
        # A re-created Fn1 pulse can open filters instead of Post Focus on 1.3.
        # Assert unmodified samples, including when the two input words differ.
        self.d.word(self.s["quick_fn"], 5)  # Old Recall film tuning action
        for duration in (1, 6, 54, 55, 100):
            with self.subTest(duration=duration):
                for i in range(duration):
                    sample = (FN1, FN1 if i else 0)
                    self.assertEqual(self.scan_words(*sample), sample)
                self.assertEqual([self.scan(0) for _ in range(9)], [0] * 9)
                self.assertEqual(self.events(), [])

    def test_interrupted_gestures_do_not_replay(self):
        self.assertEqual(self.scan(FN2), 0)
        self.assertEqual(self.scan(FN2 | 3), 3)
        self.assertEqual(self.scan(0), 0)
        self.assertEqual(self.scan(FN2), 0)
        self.native = 1
        self.assertEqual(self.scan(MENU), MENU)
        self.native = 0
        self.assertEqual(self.scan(0), 0)
        self.recording = 1
        self.assertEqual(self.scan(FN2), FN2)
        self.recording = 0
        self.assertEqual(self.scan(FN2), FN2)
        self.assertEqual(self.scan(0), 0)
        self.assertEqual(self.events(), [])

    def test_fn2_half_press_cancels_even_after_threshold_and_rearms(self):
        # Film Simulation runs on release. Focusing must still cancel a long hold.
        expected = []
        for duration in (54, 55, 100):
            for remaining in (HALF, FN2):
                with self.subTest(duration=duration, remaining=remaining):
                    for _ in range(duration):
                        self.assertEqual(self.scan(FN2), 0)
                    for _ in range(5):
                        self.assertEqual(self.scan(FN2 | HALF), HALF)
                    self.assertEqual(self.scan(remaining), remaining & HALF)
                    self.assertEqual([self.scan(0) for _ in range(9)], [0] * 9)
                    self.assertEqual(self.events(), expected)

                    for _ in range(55):
                        self.assertEqual(self.scan(FN2), 0)
                    self.assertEqual(self.events(), expected)
                    self.assertEqual([self.scan(0) for _ in range(9)], [0] * 9)
                    expected.append(FILM_EVENT)
                    self.assertEqual(self.events(), expected)

    def test_fn2_short_replay_stops_on_entering_native_submenu(self):
        self.assertEqual(self.scan(FN2), 0)
        self.assertEqual(self.scan(0), FN2)
        self.d.word(SCREEN, 0x1010)
        self.assertEqual(self.scan(0), 0)
        self.d.word(SCREEN, 0x1001)
        self.assertEqual([self.scan(0) for _ in range(8)], [0] * 8)
        self.assertEqual(self.events(), [])

    def test_s9_set_in_submenu_and_on_plain_screen(self):
        self.d.word(self.s["s9_enabled"], 1)
        self.d.word(SCREEN, 0x1010)
        self.assertEqual(self.scan(MENU), 0)
        self.assertEqual([self.scan(0) for _ in range(9)], [MENU] * 8 + [0])
        self.assertEqual(self.events(), [])
        self.d.word(SCREEN, 0x1001)
        self.scan(MENU)
        self.scan(0)
        self.assertEqual(self.events(), [0x80000000])

    def test_s9_held_menu_still_opens_classic(self):
        self.d.word(self.s["s9_enabled"], 1)
        for _ in range(55):
            self.scan(MENU)
        self.assertEqual(self.events(), [0x80000001])


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)

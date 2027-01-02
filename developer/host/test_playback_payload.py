"""Main-image selection in the linked 1.3 module, with a stub JPEG reader."""
from pathlib import Path
import struct
import sys
import unittest

from payload_vm import HEADER, StubImage

SITE, ORIGINAL, READ = 0xEB95F0, 0xF86CF00C, 0xEC56CC
STREAM, DATA, OUT, GOT = HEADER, HEADER + 128, HEADER + 16, HEADER + 20


def mpf():
    # Build the two-image little-endian MP Index, independently of the C signature.
    data = b"\xff\xe2\x00\x60MPF\x00II" + struct.pack("<HIH", 42, 8, 3)
    data += struct.pack("<HHI4s", 0xB000, 7, 4, b"0100")
    data += struct.pack("<HHII", 0xB001, 4, 1, 2)
    data += struct.pack("<HHIII", 0xB002, 7, 32, 50, 0)
    data += struct.pack("<IIII", 0x80030000, 5400000, 0, 2)
    data += struct.pack("<IIII", 0x40010002, 230000, 5399600, 0)
    return data.ljust(96, b"\0") + b"\xff\xd8"


class Playback(unittest.TestCase):
    def setUp(self):
        d = self.d = StubImage(IMAGE, local=("pb_read",))
        d.page(HEADER)
        d.page(SITE)
        d.word(SITE, ORIGINAL)
        self.ready, self.record, self.webcam = 1, 0, 0
        self.writes = []
        self.error = 0
        self.received = 1

        def patch(addr, value, n):
            self.assertEqual((addr, n), (SITE, 4))
            self.writes.append(d.read(value))
            d.word(addr, self.writes[-1])

        def read(stream, count, out):
            d.word(GOT, self.received)
            self.assertEqual((stream, out), (STREAM, OUT))
            d.word(OUT, self.marker)
            return self.error

        d.stub("feat_photo_ready", lambda *_: self.ready)
        d.stub("p_code_patch", patch)
        d.stub("p_recording", lambda *_: self.record)
        d.stub("feat_webcam_running", lambda *_: self.webcam)
        d.stub(READ, read)

    def marker_read(self, data, prefix=0, marker=0xe2, count=1, pos=None):
        d = self.d
        self.marker = marker
        raw = b"\0" * prefix + data
        d.vm.mem_write(DATA, raw)
        d.vm.mem_write(STREAM, struct.pack("<III", DATA, len(raw), prefix + 2 if pos is None else pos))
        self.assertEqual(d.call("pb_read", STREAM, count, OUT, GOT), self.error)
        self.assertEqual(bytes(d.vm.mem_read(DATA, len(raw))), raw)
        return d.read(OUT)

    def test_selects_only_the_expected_preview_and_restores(self):
        d, data = self.d, mpf()
        self.assertEqual(self.marker_read(data), 0xe2)
        self.assertEqual(d.call("playback_set", 1), 1)
        self.assertEqual(d.call("playback_set", 1), 1)
        self.assertEqual(len(self.writes), 1)
        self.assertNotEqual(self.writes[0], ORIGINAL)
        for offset in range(4):
            self.assertEqual(self.marker_read(data, offset), 0xef)
        self.assertEqual(d.call("playback_set", 0), 1)
        self.assertEqual(self.writes[-1], ORIGINAL)
        self.assertEqual(self.marker_read(data), 0xe2)

    def test_malformed_exif_truncated_or_busy_is_untouched(self):
        self.assertEqual(self.d.call("playback_set", 1), 1)
        data = mpf()
        for i in range(len(data)):
            self.assertEqual(self.marker_read(data[:i]), 0xe2)
        for i in (0, 3, 5, 8, 16, 36, 58, 66, 70, 74, 86, 97):
            self.assertEqual(self.marker_read(data[:i] + bytes([data[i] ^ 1]) + data[i+1:]), 0xe2)
        for i in (62, 78, 82):
            self.assertEqual(self.marker_read(data[:i] + bytes(4) + data[i+4:]), 0xe2)
        for pos in (0, 1, 99, 0xffffffff):
            self.assertEqual(self.marker_read(data, pos=pos), 0xe2)
        for marker in (0xe0, 0xe1, 0xef, 0xda):
            self.assertEqual(self.marker_read(data, marker=marker), marker)
        self.assertEqual(self.marker_read(data, count=2), 0xe2)
        for attr, value in (("webcam", 1), ("record", 1), ("error", 1), ("received", 0)):
            prev = getattr(self, attr)
            setattr(self, attr, value)
            self.assertEqual(self.marker_read(data), 0xe2)
            setattr(self, attr, prev)

    def test_busy_or_unexpected_word_never_written(self):
        self.ready = 0
        self.assertFalse(self.d.call("playback_set", 1))
        self.ready = 1
        self.d.word(SITE, ORIGINAL ^ 1)
        self.assertFalse(self.d.call("playback_set", 1))
        self.assertEqual(self.writes, [])
        self.d.word(SITE, ORIGINAL)
        self.assertTrue(self.d.call("playback_set", 1))
        self.d.word(SITE, ORIGINAL ^ 1)
        self.assertFalse(self.d.call("playback_set", 0))
        self.assertEqual(len(self.writes), 1)


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)

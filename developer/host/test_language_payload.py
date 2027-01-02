"""Run the linked 1.3 translator and English fallback with an in-memory v1 pack."""
from pathlib import Path
import struct
import sys
import unittest

from payload_vm import HEADER, StubImage


def string_id(raw):
    result = 0x811C9DC5
    for byte in raw:
        result = ((result ^ byte) * 0x01000193) & 0xFFFFFFFF
    return result


def pack():
    # Match the measured Spanish block size without needing any font files.
    entries = [(string_id(b"Test"), b"Hola")]
    entries.extend((string_id(f"Row {i}".encode()), b"A" * 31) for i in range(649))
    text, table = bytearray(), bytearray()
    for key, value in sorted(entries):
        table.extend(struct.pack("<II", key, len(text)))
        text.extend(value + b"\0")
    text[-1:] = b"B" * 47 + b"\0"
    block = struct.pack("<4sIII", b"LBLK", len(entries), 8, len(text)) + table + text + bytes(8 * 8)
    return struct.pack("<4sHH4sII32s", b"NLNG", 1, 1, b"es", 52, len(block), b"Spanish") + block


class Language(unittest.TestCase):
    def setUp(self):
        d = self.d = StubImage(IMAGE)
        self.raw = pack()
        self.assertEqual(len(self.raw), 52 + 26100)
        self.open = False
        self.notices = 0
        d.page(HEADER)
        d.vm.mem_write(HEADER, b"Test\0")
        d.stub("nm_language", lambda *_: 4)  # Auto -> Spanish
        d.stub("p_fopen", self.begin)
        d.stub("p_fseek", self.seek)
        d.stub("p_fread", self.read)
        d.stub("p_fclose", self.end)
        d.stub("feat_note", self.note)

    def begin(self, name, *_):
        self.assertFalse(self.open)
        self.assertEqual(bytes(self.d.vm.mem_read(name, 16)), b"a:\\NOVALANG.BIN\0")
        self.open = True
        self.pos = 0

    def seek(self, pos, *_):
        self.assertTrue(self.open)
        self.pos = pos

    def read(self, address, length, *_):
        self.assertTrue(self.open)
        data = self.raw[self.pos:self.pos + length]
        if length == 26100:
            self.assertGreaterEqual(address, self.d.symbols["_end"])
            self.assertLessEqual(address + length, 0x90A800)
        if data:
            self.d.vm.mem_write(address, data)
        self.pos += len(data)
        return len(data)

    def end(self, *_):
        self.assertTrue(self.open)
        self.open = False

    def note(self, *_):
        self.notices += 1

    def check(self, code, word):
        self.d.call("i18n_init")
        self.assertFalse(self.open)
        self.assertEqual(self.d.call("i18n_lang"), code)
        address = self.d.call("tr", HEADER)
        self.assertEqual(bytes(self.d.vm.mem_read(address, 5)), word + b"\0")

    def test_bad_pack_after_valid_pack_and_recovery(self):
        good = self.raw
        for bad in (good[:32], good[:-1], good[:-8] + struct.pack("<II", 1, 0)):
            self.raw = good
            self.check(5, b"Hola")
            self.raw = bad
            self.check(1, b"Test")
            self.d.call("i18n_tick")
        self.assertEqual(self.notices, 3)
        self.raw = good
        self.check(5, b"Hola")

    def test_finder_control(self):
        self.check(5, b"Hola")
        self.d.vm.mem_write(HEADER, b"Scale finder\0")
        address = self.d.call("tr", HEADER)
        self.assertEqual(self.d.vm.mem_read(address, 17), b"Escala del visor\0")


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main()

"""Run NOVA's linked GX80 1.3 indicator with synthetic inputs in Unicorn.

The camera's display controller and the physical EVF viewport are outside
this test. All coordinates refer to NOVA's logical drawing surface.
"""
from pathlib import Path
import struct
import sys
import unittest

from payload_vm import HEADER, StubImage


class CompactIndicator(unittest.TestCase):
    WIDTH, HEIGHT = 176, 28
    SIZE = 4 * WIDTH * HEIGHT
    GUARD = b"\xa7" * 32
    BATTERY = 0x01D78670
    LOOK, HUD, LUT = 0, 10, 14  # word offsets in config (feat.h)

    def setUp(self):
        d = self.d = StubImage(IMAGE, local=("chip_txt", "chip_kind", "d_chip"))
        self.s = d.symbols
        d.stub("p_ticks", lambda *_: 40000)
        d.page(self.BATTERY)
        self.sprite = HEADER + len(self.GUARD)
        end = self.sprite + self.SIZE
        for address in range(HEADER, end + len(self.GUARD), 4096):
            d.page(address)
        d.vm.mem_write(HEADER, self.GUARD)
        d.vm.mem_write(end, self.GUARD)
        for i in range(1, d.read(self.s["n_looks"]) + 1):
            name = d.call("film_name", i)
            if bytes(d.vm.mem_read(name, 39)).split(b"\0")[0] == b"Classic Chrome":
                self.config(self.LOOK, i)
                break
        else:
            self.fail("Classic Chrome missing")
        self.config(self.HUD, 1)
        d.word(self.s["compact_chip"], 1)

    def config(self, field, value):
        self.d.word(self.s["cfg"] + 4 * field, value)

    def colour(self, index):
        # theme in menu.h is ARGB. The OSD sprite uses RGBA.
        argb = self.d.read(self.s["T"] + 4 * index)
        return ((argb << 8) | (argb >> 24)) & 0xFFFFFFFF

    def render(self, code, bars, label):
        d = self.d
        d.vm.mem_write(self.BATTERY, bytes([code]))
        kind = d.call("feat_chip_text", self.s["chip_txt"])
        self.assertEqual(kind, 4 | ((bars + 1) << 8))
        self.assertEqual(bytes(d.vm.mem_read(self.s["chip_txt"], 80)).split(b"\0")[0], label)
        d.word(self.s["chip_kind"], kind)
        d.call("d_chip", 0, self.sprite, self.WIDTH, self.HEIGHT)
        self.assertEqual(d.vm.mem_read(HEADER, len(self.GUARD)), self.GUARD)
        self.assertEqual(d.vm.mem_read(self.sprite + self.SIZE, len(self.GUARD)), self.GUARD)
        raw = d.vm.mem_read(self.sprite, self.SIZE)
        return list(struct.iter_unpack(f"<{self.WIDTH}I", raw))

    def test_labels_and_battery_pixels(self):
        text, accent, warn, line = map(self.colour, (4, 6, 8, 10))
        for lut in (b"", b"Sepia", b"Bleach bypass"):
            self.config(self.LUT, int(bool(lut)))
            self.d.word(self.s["n_luts"], int(bool(lut)))
            self.d.vm.mem_write(self.s["lut_name"], lut.ljust(20, b"\0"))
            baseline = None
            for code, bars in ((1, 3), (2, 2), (3, 1), (4, 0), (5, 0), (6, 0), (0, -1), (7, -1), (255, -1)):
                with self.subTest(lut=lut, code=code):
                    pixels = self.render(code, bars, b"Classic Chrome\n" + lut)
                    labels = [row[:156] for row in pixels]
                    self.assertTrue(any(accent in row for row in labels))
                    self.assertEqual(any(text in row for row in labels), bool(lut))
                    # An unknown battery gives extra room to the labels.
                    if bars < 0:
                        if not lut:
                            self.assertEqual(pixels[13][160:171], (pixels[13][159],) * 11)
                        continue
                    if baseline is None:
                        baseline = labels
                    self.assertEqual(labels, baseline)
                    if bars == 0:
                        self.assertEqual((pixels[13][160], pixels[13][170]), (warn, warn))
                        self.assertEqual(pixels[13][165], pixels[13][159])
                    else:
                        for i, x in enumerate((160, 164, 168)):
                            for row in pixels[9:19]:
                                self.assertEqual(row[x:x+3], (text if i < bars else line,) * 3)

    def test_hide_and_restore(self):
        before = self.render(1, 3, b"Classic Chrome\n")
        self.config(self.HUD, 0)
        self.assertEqual(self.d.call("feat_chip_text", self.s["chip_txt"]), 0)
        self.assertEqual(self.d.vm.mem_read(self.s["chip_txt"], 1), b"\0")
        self.config(self.HUD, 1)
        self.assertEqual(self.render(1, 3, b"Classic Chrome\n"), before)


class LiveView(unittest.TestCase):
    APP, SCREEN, TV, DISPLAY = 0x01D6DBD4, 0x01D6DBA0, 0x03C0543C, 0x03DC3084
    MIRROR, TOUCH, SURFACE = 0x03DFCE90, 0x03E035F0, 0x03C45000
    SETTINGS, STATE = 0x01F600C8, 0x01F5D0C8
    MODE, FINDER = SETTINGS + 0x197, STATE + 0x24

    def setUp(self):
        d = self.d = StubImage(IMAGE, local=("e_chip", "e_guide", "e_safe", "e_dim", "e_rec", "hidden_reason_now"))
        for address in (self.APP, self.SCREEN, self.TV, self.DISPLAY, self.MIRROR,
                        self.SURFACE, self.SETTINGS, self.STATE):
            d.page(address)
        for i in range(22):
            d.page(self.TOUCH + i * 0x254)
        d.word(self.APP, 1)
        d.word(self.SCREEN, 0x1001)
        d.word(self.TV, 0xFFFFFFFF)
        d.word(self.DISPLAY, self.SURFACE)
        d.word(self.MIRROR + 4, 0x10010000)
        d.vm.mem_write(self.SURFACE + 8, struct.pack("<3H", 1280, 720, 5120))
        d.word(self.SURFACE + 16, 0x0564CD00)
        d.word(self.SURFACE + 20, 0x059D0D00)

        def clear(dst, value, size):
            d.vm.mem_write(dst, bytes([value & 255]) * size)
            return dst

        d.stub("p_memset", clear)
        d.stub("hud_installed", lambda *_: 1)  # Register elements without installing camera hooks.
        self.assertEqual(d.call("ovl_init"), 1)
        self.chip = d.read(d.symbols["e_chip"])
        self.assertTrue(self.chip)
        self.assertEqual((d.read(self.chip + 8), d.read(self.chip + 12)), (176, 28))

    def byte(self, address, value):
        self.d.vm.mem_write(address, bytes([value]))

    def position(self):
        self.d.call("hud_layout")
        # hud_elem in hud.h has nine 32-bit fields before x, y and placed.
        x, y, placed = struct.unpack("<3i", self.d.vm.mem_read(self.chip + 36, 12))
        self.assertEqual(placed, 1)
        self.assertTrue(0 <= x <= 720 - 176 and 0 <= y <= 480 - 28)
        return x, y

    def test_display_styles_and_native_obstruction(self):
        for finder in (0, 1, 0):
            self.byte(self.FINDER, finder)
            for style in (0, 1):
                # Give the inactive display the opposite style.
                self.byte(self.SETTINGS + 0x1C1, style if finder else 1 - style)
                self.byte(self.SETTINGS + 0x1C2, 1 - style if finder else style)
                for mode in (0, 1):
                    with self.subTest(finder=finder, style=style, mode=mode):
                        self.byte(self.MODE, mode)
                        flags = 1 | (finder << 7) | ((1 - style) << 6) | ((1 - mode) << 3)
                        self.assertEqual(self.d.call("hud_style"), flags)
                        self.assertEqual(self.d.call("hidden_reason_now"), 0)
                        x, y = self.position()
                        # A synthetic native touch region occupies the preferred slot.
                        # Touch coordinates have half the resolution and inclusive endpoints.
                        hit = struct.pack("<HHBx4H", 1, 0x102F, 1, x // 2, y // 2,
                                          (x + 175) // 2, (y + 27) // 2)
                        self.d.vm.mem_write(self.TOUCH, hit)
                        bx, by = self.position()
                        self.assertTrue(abs(bx - x) >= 176 or abs(by - y) >= 28)
                        self.d.vm.mem_write(self.TOUCH, bytes(len(hit)))
                        self.assertEqual(self.position(), (x, y))

    def test_guide_cleanup_and_lcd_recovery(self):
        d = self.d
        # Inspect the requested segments before composition. No GPU or camera locks.
        d.stub("p_ticks", lambda *_: 40000)
        for fn in ("hud_lock", "hud_unlock", "hud_tick"):
            d.stub(fn, lambda *_: 0)
        self.byte(self.MODE, 1)
        self.byte(self.SETTINGS + 0x1C2, 1)  # Keep the rear LCD in monitor style.

        def segments(symbol, count):
            boxes = []
            for i in range(count):
                elem = d.read(d.symbols[symbol] + 4 * i)
                self.assertTrue(elem)
                if d.read(elem + 56):  # hud_elem.want
                    x, y, placed = struct.unpack("<3i", d.vm.mem_read(elem + 36, 12))
                    self.assertTrue(placed)
                    boxes.append((x, y, d.read(elem + 8), d.read(elem + 12)))
            return boxes

        def extent(boxes):
            self.assertTrue(boxes)
            left, top, right, bottom = zip(*((x, y, x + w, y + h) for x, y, w, h in boxes))
            return min(left), min(top), max(right), max(bottom)

        def frame(finder, style, guides=0, safe=1):
            self.byte(self.FINDER, finder)
            self.byte(self.SETTINGS + 0x1C1, style)  # LVF Disp.Style
            d.word(d.symbols["cfg"] + 4 * 39, guides)  # 1 = 2.39:1
            d.word(d.symbols["cfg"] + 4 * 42, safe)    # 1 = 90% action
            d.call("ovl_tick", 40000)
            return segments("e_guide", 20), segments("e_safe", 18)

        d.word(self.STATE + 0x67C, 0x100)  # 4:3 image
        lcd = frame(0, 1, guides=1)
        self.assertEqual(tuple(map(len, lcd)), (20, 16))
        frame(1, 1, guides=1)
        self.assertEqual(frame(1, 1, safe=0), ([], []))
        frame(1, 1, guides=1)
        self.assertEqual(frame(0, 1, guides=1), lcd)
        self.assertEqual(frame(0, 1, safe=0), ([], []))

        # Upstream #55: measure the LCD against its own picture bounds. A finder
        # style must recover its own segments, without assuming LCD coordinates.
        for aspect, bounds in (
            (0x100, (72, 24, 648, 456)),   # 4:3
            (0x200, (36, 24, 684, 456)),   # 3:2
            (0x300, (36, 58, 684, 422)),   # 16:9
            (0x400, (144, 24, 576, 456)),  # 1:1
        ):
            with self.subTest(aspect=aspect):
                d.word(self.STATE + 0x67C, aspect)
                lines, safe = frame(0, 1)
                self.assertEqual(lines, [])
                self.assertEqual(extent(safe), bounds)
                second = frame(1, 1)
                first = frame(1, 0)
                for guides, area in (second, first):
                    self.assertEqual(guides, [])
                    self.assertTrue(area)
                self.assertEqual(frame(1, 0, safe=0), ([], []))
                self.assertEqual(frame(1, 0), first)
                self.assertEqual(frame(1, 1), second)
                self.assertEqual(frame(0, 1), ([], safe))
                self.assertEqual(frame(0, 1, safe=0), ([], []))

        # Opt-in projection. Full-height monitor style only. The first LVF
        # style shows a reduced picture of unknown size, so omit the marks.
        d.word(d.symbols["finder_scale"], 1)
        for aspect, bounds in (
            (0x100, (208, 36, 1072, 684)), (0x200, (156, 36, 1124, 684)),
            (0x300, (64, 36, 1216, 684)), (0x400, (316, 36, 964, 684)),
        ):
            with self.subTest(scaled=aspect):
                d.word(self.STATE + 0x67C, aspect)
                rear = frame(0, 1)
                self.assertEqual(extent(frame(1, 1)[1]), bounds)
                self.assertEqual(frame(1, 0, guides=1), ([], []))
                self.assertEqual(extent(frame(1, 1)[1]), bounds)
                self.assertEqual(frame(0, 1), rear)
                self.assertEqual(frame(1, 1, safe=0), ([], []))
        d.word(self.STATE + 0x67C, 0x100)
        self.assertEqual(extent(frame(1, 1, guides=1)[0]), (160, 159, 1120, 560))
        self.assertEqual(extent(frame(1, 1, guides=6)[0]), (280, 0, 1000, 720))
        d.word(self.STATE + 0x67C, 0x999)
        self.assertEqual(frame(1, 1, guides=1), ([], []))
        self.assertEqual(frame(2, 1, guides=1), ([], []))
        d.word(d.symbols["finder_scale"], 0)
        d.word(self.STATE + 0x67C, 0x100)
        self.assertEqual(frame(1, 1, guides=1), lcd)

        # All eight guide ratios plus Off, with each safe area and shading.
        # Exercise removal and rebuilding with the same menu values.
        d.stub("p_recording", lambda *_: 1)  # exercise the optional red border
        d.word(d.symbols["cfg"] + 4 * 18, 1)
        d.word(d.symbols["cfg"] + 4 * 41, 2)
        d.word(d.symbols["finder_scale"], 1)
        for aspect in (0x100, 0x200, 0x300, 0x400):
            d.word(self.STATE + 0x67C, aspect)
            for guide in range(9):
                for safe in range(3):
                    for eye, style in ((0, 1), (1, 1), (1, 0), (1, 1), (0, 1)):
                        lines, area = frame(eye, style, guides=guide, safe=safe)
                        shade = segments("e_dim", 48)
                        border = segments("e_rec", 18)
                        w, h = (1280, 720) if eye else (720, 480)
                        self.assertEqual(len(border), 18)
                        self.assertEqual(extent(border), (0, 0, w, h))
                        if eye and not style:
                            self.assertEqual(lines + area + shade, [])
                        for x, y, width, height in lines + area + shade + border:
                            self.assertTrue(0 <= x < x + width <= w and 0 <= y < y + height <= h)
                            self.assertEqual((x % 4, width % 4), (0, 0))
                            self.assertLessEqual(width * height, 65536)

    def test_leave_and_return_to_live_view(self):
        d = self.d
        for finder in (0, 1):
            self.byte(self.FINDER, finder)
            self.byte(self.MODE, 1)
            self.assertEqual(d.call("hidden_reason_now"), 0)
            for address, away, live, reason in (
                (self.APP, 2, 1, 1),  # Another app, e.g. playback
                (self.SCREEN, 0, 0x1001, 2),
                (d.symbols["disp_state_v"], 2, 0, 8),  # NOVA owns the display
            ):
                d.word(address, away)
                self.assertEqual(d.call("hidden_reason_now"), reason)
                d.word(address, live)
                self.assertEqual(d.call("hidden_reason_now"), 0)
            self.byte(self.MODE, 10)  # Information only, no live image
            self.assertEqual(d.call("hidden_reason_now"), 2)
            self.byte(self.MODE, 1)
            self.assertEqual(d.call("hidden_reason_now"), 0)


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)

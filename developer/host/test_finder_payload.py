"""Exercise the linked GX80 1.3 renderer and hand-back in synthetic OSD memory.

menu_draw supplies deterministic ARGB bands. The conversion, hashes, buffer
selection, redraw decision, copy and cleanup run on the emulated ARM CPU.
The VM has no display controller, camera ROM, physical RAM or clock model.
"""
from functools import lru_cache
from pathlib import Path
import struct
import sys
import unittest

from payload_vm import HEADER, RW, StubImage

A, B = 0x0564CD00, 0x059D0D00
STRIDE, HEIGHT = 5120, 720
SIZE = STRIDE * HEIGHT
GUARD = b"\xe7" * 256
FILL = b"\x93" * SIZE
SURFACE, RECORD, SHADOW = 0x03DC3084, 0x03DC2FA8, 0x01D93650
TV, EYE, STYLE = 0x03C0543C, 0x01F5D0EC, 0x01F60289
TICKS, CLEAN, INVALIDATE = 0x325E8, 0x43423C, 0x434128
ALIAS = 0x10000000


@lru_cache(None)
def pattern(index, delta):
    # Independent reference, including transparent pixels with nonzero RGB.
    raw, lcd, finder = [], [], []
    for row in range(48):
        y = 48 * index + row
        colours = [((x + 3 * y) % 4 * 85 << 24) | (y << 10) | (x ^ delta) for x in range(720)]
        raw.append(struct.pack("<720I", *colours))
        osd = [((c & 0xFFFFFF) << 8 | (c >> 24)) if c >> 24 else 0 for c in colours]
        lcd.append(struct.pack("<720I", *osd))
        finder.append(bytes(400) + struct.pack("<1080I", *(osd[x * 2 // 3] for x in range(1080))) + bytes(400))
    return b"".join(raw), lcd, b"".join(finder[y * 2 // 3] for y in range(72))


class Finder(unittest.TestCase):
    def setUp(self):
        d = self.d = StubImage(IMAGE, local=("render", "menu_surface_changed", "nova_S", "band", "dead", "pg_disp", "e_chip"))
        self.s = d.symbols
        self.assertEqual(B - A, SIZE)
        base = A & ~4095
        d.vm.mem_map(base, SIZE * 2 + 4096, RW)
        d.vm.mem_write(A - len(GUARD), GUARD + FILL + FILL + GUARD)
        for address, value in ((SURFACE, RECORD), (RECORD + 4, 7), (RECORD + 16, B | ALIAS),
                               (RECORD + 20, A | ALIAS), (SHADOW, A | ALIAS), (TV, 0xFFFFFFFF),
                               (EYE, 1), (HEADER, 0)):
            d.page(address)
            d.word(address, value)
        d.page(STYLE)
        d.vm.mem_write(RECORD + 8, struct.pack("<3H", 1280, 720, STRIDE))
        self.byte(STYLE, 1)
        self.assertEqual(d.read(self.s["finder_scale"]), 0)
        d.word(self.s["finder_scale"], 1)
        d.word(self.s["disp_state_v"], 2)
        d.word(self.s["disp_F"], A)
        d.word(self.s["disp_release_wait_ms"], 0)
        self.clean, self.invalidate, self.change = [], [], {}
        self.interrupt = None
        self.index = 0
        self.now = 2000
        d.stub(TICKS, lambda *_: self.now)
        d.stub(CLEAN, lambda dest, n, _: self.clean.append((dest, n)))
        d.stub(INVALIDATE, lambda dest, n, _: self.invalidate.append((dest, n)))
        for addr in (0x2B582C, 0x2B5866, 0x2B5BCC):
            d.stub(addr, lambda *_: None)
        d.stub("menu_draw", self.draw)

    def tearDown(self):
        self.assertEqual(self.d.vm.mem_read(A - len(GUARD), len(GUARD)), GUARD)
        self.assertEqual(self.d.vm.mem_read(B + SIZE, len(GUARD)), GUARD)

    def byte(self, addr, value):
        self.d.vm.mem_write(addr, bytes([value]))

    def draw(self, *_):
        i = self.index
        self.index += 1
        self.d.vm.mem_write(self.s["band"], pattern(i, self.change.get(i, 0))[0])
        if self.interrupt and i == 3:
            self.interrupt()

    def run_arm(self, name, *args):
        return self.d.call(name, *args, count=40_000_000, timeout=12_000_000)

    def render(self, sent, front=A):
        self.index = 0
        self.clean.clear()
        before = self.d.read(self.s["nova_S"] + 16)
        self.run_arm("render")
        self.assertEqual(self.d.read(self.s["nova_S"] + 16), before + int(sent is not None))
        if sent is not None:
            self.assertEqual(self.index, 10)
            self.assertEqual(self.d.read(self.s["nova_S"] + 68), sent)
            self.assertEqual(self.d.read(self.s["nova_S"] + 72), front)

    def pixels(self, buf, expected):
        actual = self.d.vm.mem_read(buf, SIZE)
        if actual != expected:
            idx = next(i for i, (a, b) in enumerate(zip(actual, expected)) if a != b)
            self.fail(f"Mismatch at row {idx // STRIDE}, byte {idx % STRIDE} of {buf:#x}")

    def expected(self, finder=True, outside=b"\x00"):
        if finder:
            return b"".join(pattern(i, self.change.get(i, 0))[2] for i in range(10))
        return (b"".join(row + outside * (STRIDE - len(row)) for i in range(10)
                         for row in pattern(i, self.change.get(i, 0))[1]) + outside * (240 * STRIDE))

    def test_setting_is_an_experimental_session_toggle(self):
        d = self.d
        # See struct page and struct item in menu.h. Check the linked descriptor
        # as well as the renderer, so a missing menu row cannot go unnoticed.
        page = self.s["pg_disp"]
        rows = [d.read(page + 8) + i * 52 for i in range(d.read(page + 12))]
        toggle, = [r for r in rows if d.read(r + 8) == self.s["finder_scale"]]
        self.assertEqual(d.vm.mem_read(d.read(toggle), 13), b"Scale finder\0")
        self.assertEqual(d.vm.mem_read(toggle + 4, 2), bytes((0, 1)))  # IT_TOGGLE, FL_EXP

    def test_idle_partial_switch_and_return(self):
        d = self.d
        self.byte(EYE, 0)
        self.render(10)
        self.pixels(A, self.expected(False, b"\x93"))
        self.assertEqual(self.clean, [(A + y * STRIDE, 2880) for y in range(480)])
        for style in (1, 0):
            self.byte(STYLE, style)
            self.byte(EYE, 1)
            self.assertEqual(d.call("menu_surface_changed"), 1)
            self.render(10)
            self.assertEqual(self.clean, [(A + y * STRIDE, STRIDE) for y in range(720)])
            self.pixels(A, self.expected())
            self.assertEqual(d.call("menu_surface_changed"), 0)
            self.render(0)
            self.assertEqual(self.clean, [])
            for i in (0, 4, 9):
                self.change[i] = self.change.get(i, 0) ^ 1
            self.render(3)
            self.pixels(A, self.expected())
            self.assertEqual(self.clean, [(A + (i*72 + r)*STRIDE, STRIDE) for i in (0, 4, 9) for r in range(72)])
            self.byte(EYE, 0)
            self.assertEqual(d.call("menu_surface_changed"), 1)
            self.render(10)
            self.pixels(A, self.expected(False))
            self.pixels(B, FILL)

    def test_bad_target_or_ownership_does_not_write(self):
        d, s = self.d, self.s
        for address, bad in ((SURFACE, 0), (SURFACE, RECORD + 1), (SURFACE, 0x03E13FFC),
                             (RECORD + 8, 719 << 16 | 1280), (RECORD + 8, 720 << 16 | 1279),
                             (RECORD + 12, STRIDE - 4), (RECORD + 12, 2 << 16 | STRIDE),
                             (RECORD + 16, A), (RECORD + 20, B + 4),
                             (SHADOW, B), (s["disp_F"], A + 4), (s["dead"], 1), (EYE, 2)):
            with self.subTest(address=hex(address), bad=bad):
                old = d.read(address)
                d.word(address, bad)
                self.render(None)
                self.assertEqual(self.clean, [])
                self.pixels(A, FILL)
                self.pixels(B, FILL)
                d.word(address, old)
        d.call("disp_release", 1, 0)
        self.render(None)
        self.assertEqual(self.clean, [])

    def test_default_and_hdmi_keep_lcd_size(self):
        for enabled, tv in ((0, 0xFFFFFFFF), (1, 0)):
            self.d.word(self.s["finder_scale"], enabled)
            self.d.word(TV, tv)
            self.render(10 if enabled == 0 else 0)
            self.pixels(A, self.expected(False, b"\x93"))
            self.pixels(B, FILL)

    def test_mid_frame_switch_and_bad_shadow_recover(self):
        d = self.d
        self.interrupt = lambda: self.byte(EYE, 0)
        self.render(None)
        self.assertEqual(len(self.clean), 3 * 72)
        self.interrupt = None
        self.assertEqual(d.call("menu_surface_changed"), 1)
        self.render(10)
        self.pixels(A, self.expected(False))
        self.byte(EYE, 1)
        self.interrupt = lambda: d.word(SHADOW, B)
        self.render(None)
        self.assertEqual(len(self.clean), 3 * 72)
        self.assertEqual(d.call("menu_surface_changed"), 0)
        self.interrupt = None
        d.word(SHADOW, A)
        self.assertEqual(d.call("menu_surface_changed"), 1)
        self.render(10)
        self.pixels(A, self.expected())
        self.pixels(B, FILL)

    def test_copy_from_new_front_after_swap(self):
        d = self.d
        self.render(10)
        self.clean.clear()
        d.word(self.s["disp_sync_on"], 0)
        self.assertEqual(d.call("disp_swap_pre", 7, HEADER, 0x972532), 0)  # frozen
        self.assertEqual(d.read(HEADER), 0)
        self.byte(EYE, 0)  # hand back before any LCD repaint
        d.call("disp_release", 1, 0)
        self.assertEqual(d.call("disp_swap_pre", 7, HEADER, 0x972532), 1)
        self.assertEqual(d.read(self.s["disp_state_v"]), 3)
        d.word(HEADER, 1)
        self.run_arm("disp_swap_post", 7, HEADER, 0x972532)
        self.assertEqual(self.invalidate, [(B + y * STRIDE, STRIDE) for y in range(HEIGHT)])
        self.assertEqual(self.clean, [(A + y * STRIDE, STRIDE) for y in range(HEIGHT)])
        self.pixels(A, FILL)
        self.pixels(B, FILL)
        self.assertEqual(d.read(self.s["disp_state_v"]), 0)
        self.assertEqual(d.read(RECORD + 12) >> 16, 1)

    def present_after_close(self):
        d = self.d
        d.word(self.s["disp_sync_on"], 0)
        self.assertEqual(d.call("disp_swap_pre", 7, HEADER, 0x972532), 1)
        d.word(HEADER, 1)
        self.run_arm("disp_swap_post", 7, HEADER, 0x972532)
        self.assertEqual(d.read(self.s["disp_state_v"]), 0)

    def test_present_just_before_deadline_across_tick_wrap(self):
        d, stats = self.d, self.s["disp_st"]
        self.render(10)
        self.now = 0xFFFFFC00
        d.call("disp_release", 1, 0)
        self.byte(EYE, 0)
        self.now = (self.now + 1499) & 0xFFFFFFFF
        self.run_arm("disp_poll", self.now)
        self.assertEqual(d.read(self.s["disp_state_v"]), 2)
        self.present_after_close()
        self.run_arm("disp_poll", self.now + 1)
        self.assertEqual((d.read(stats + 24), d.read(stats + 28)), (1, 0))
        self.assertEqual((d.read(stats + 40), d.read(stats + 44)), (1499, 1499))
        self.pixels(A, FILL)
        self.pixels(B, FILL)

    def test_close_ignores_loop_timestamp_from_before_release(self):
        d, stats = self.d, self.s["disp_st"]
        d.call("disp_release", 1, 0)
        # nova_task sampled this tick before dispatching the key that closed the menu.
        self.run_arm("disp_poll", self.now - 1)
        self.assertEqual(d.call("disp_front"), A)
        self.assertEqual(self.clean, [])
        self.now += 70
        self.present_after_close()
        self.assertEqual((d.read(stats + 24), d.read(stats + 28)), (1, 0))
        self.assertEqual(d.read(stats + 40), 70)
        self.pixels(A, FILL)
        self.pixels(B, FILL)

    def test_handover_ignores_stale_tick_but_still_times_out_across_wrap(self):
        d, stats = self.d, self.s["disp_st"]
        self.now = 0xFFFFFFFA
        d.call("disp_release", 2, 1)
        for delta in (-10, 0, 1499):
            self.run_arm("disp_poll", (self.now + delta) & 0xFFFFFFFF)
            self.assertEqual(d.call("disp_front"), A)
            self.assertEqual(self.clean, [])
        self.run_arm("disp_poll", (self.now + 1500) & 0xFFFFFFFF)
        self.assertEqual(d.call("disp_owned"), 0)
        self.assertEqual((d.read(stats + 24), d.read(stats + 28)), (1, 1))
        self.assertEqual(struct.unpack("<5I", d.vm.mem_read(stats + 212, 20)),
                         (1, 1, 0, 2, 1500))
        self.assertEqual(len(self.clean), 480)
        self.pixels(B, FILL)

    def test_late_present_after_finder_to_lcd_timeout_only_releases_once(self):
        d, stats = self.d, self.s["disp_st"]
        self.render(10)
        d.call("disp_release", 1, 0)
        self.byte(EYE, 0)
        self.now += 1500
        self.run_arm("disp_poll", self.now)
        self.assertEqual(d.read(self.s["disp_state_v"]), 0)
        self.pixels(A, bytes(SIZE))
        self.now += 1
        self.clean.clear()
        self.present_after_close()
        self.run_arm("disp_poll", self.now)
        self.assertEqual((d.read(stats + 24), d.read(stats + 28)), (1, 1))
        self.assertEqual(struct.unpack("<5I", d.vm.mem_read(stats + 212, 20)),
                         (1, 0, 1, 1, 1500))
        self.assertEqual(self.clean, [])
        self.pixels(A, bytes(SIZE))
        self.pixels(B, FILL)

    def test_second_front_timeout(self):
        d = self.d
        d.word(self.s["disp_F"], B)
        d.word(SHADOW, B)
        self.byte(RECORD + 14, 1)
        self.render(10, B)
        self.pixels(B, self.expected())
        self.clean.clear()
        d.call("disp_release", 1, 0)
        self.run_arm("disp_poll", 3500)
        self.assertEqual(struct.unpack("<5I", d.vm.mem_read(self.s["disp_st"] + 212, 20)),
                         (1, 1, 1, 1, 1500))
        self.pixels(B, bytes(SIZE))
        self.assertEqual(self.clean, [(B + y * STRIDE, STRIDE) for y in range(HEIGHT)])
        self.assertEqual(d.read(self.s["disp_state_v"]), 0)
        self.pixels(A, FILL)

    def test_warm_reset_needs_the_same_surface(self):
        d = self.d
        self.render(10)
        self.clean.clear()
        d.word(SHADOW, B)
        self.run_arm("disp_reset")
        self.assertEqual(self.clean, [])
        self.pixels(A, self.expected())
        self.pixels(B, FILL)

    def test_warm_reset_clears_the_extended_frame(self):
        self.render(10)
        self.clean.clear()
        self.run_arm("disp_reset")
        self.assertEqual(self.d.read(self.s["finder_scale"]), 0)
        self.assertEqual(self.clean, [(A + y * STRIDE, STRIDE) for y in range(HEIGHT)])
        self.pixels(A, bytes(SIZE))
        self.pixels(B, FILL)

    def test_idle_warm_restart_and_unowned_render(self):
        self.d.word(self.s["disp_state_v"], 0)
        self.render(None)
        self.assertEqual(self.clean, [])
        self.run_arm("disp_reset")
        self.assertEqual(self.d.read(self.s["finder_scale"]), 0)
        self.pixels(A, FILL)
        self.pixels(B, FILL)

    def start_overlay(self, label=b""):
        d = self.d
        d.word(self.s["disp_state_v"], 0)
        d.word(self.s["disp_F"], 0)
        for address, value in ((0x01D6DBD4, 1), (0x01D6DBA0, 0x1001), (0x03DFCE94, 0x10010000),
                               (0x01F5D744, 0x100)):
            d.page(address)
            d.word(address, value)
        for i in range(22):
            d.page(0x03E035F0 + i * 0x254)
        for fn in (0x31CCC, 0x31D60, 0x98B31E, "feat_boot_chip_pending"):
            d.stub(fn, lambda *_: 0)
        d.stub("disp_install", lambda *_: 1)
        def chip(p, *_):
            d.vm.mem_write(p, label + b"\0")
            return int(bool(label))

        d.stub("feat_chip_text", chip)
        d.vm.mem_write(A, bytes(2 * SIZE))
        self.assertEqual(d.call("ovl_init"), 1)

    def test_doc_chrome_does_not_hide_safe_area(self):
        self.start_overlay(b"Doc Chrome")
        d = self.d
        chip = d.read(self.s["e_chip"])
        for eye, info, left, top, right, bottom in (
            (1, 1, 208, 36, 1072, 684), (0, 0, 72, 24, 648, 456),
            (1, 0, 208, 36, 1072, 684), (0, 1, 72, 24, 648, 456)
        ):
            self.byte(EYE, eye)
            self.byte(0x01F600C8 + 0x197, info)
            for enabled in (0, 1, 0):
                d.word(self.s["cfg"] + 4 * 42, enabled)
                self.run_arm("ovl_tick", 40000)
                self.run_arm("ovl_tick", 41000)
                x, y, placed = struct.unpack("<3i", d.vm.mem_read(chip + 36, 12))
                self.assertEqual(placed, 1)
                self.assertEqual(d.call("hud_has_extended", A), int(eye and enabled))
                if enabled:
                    self.assertTrue(x + 176 <= left or x >= left + 4 or y + 28 <= top or y >= bottom)
                    for row in (top, bottom - 1):
                        self.assertTrue(all(d.read(A + STRIDE * row + i * 4) for i in range(left, right)))
                    for col in (left, right - 4):
                        self.assertTrue(all(d.read(A + STRIDE * j + col * 4) for j in range(top, bottom)))
                else:
                    self.assertEqual((x, y), (208, 120 if info else 8))

    def test_overlay_both_buffers_native_pixels_and_stale_view(self):
        self.start_overlay()
        d = self.d
        def back():
            self.run_arm("hud_swap_begin", B)
            d.call("hud_swap_end", 0)

        def pixel(buf, x, y):
            return d.read(buf + STRIDE * y + x * 4)

        # Both lower corners are beyond the LCD. Put a native control in one tile.
        native = B + STRIDE * 682 + 1060 * 4
        d.word(native, 0xABCD1234)
        d.word(self.s["cfg"] + 4 * 42, 1)
        self.run_arm("ovl_tick", 2000)
        self.assertNotEqual(pixel(A, 1060, 682), 0)
        self.assertEqual(pixel(B, 208, 36), 0)
        back()
        self.assertNotEqual(pixel(B, 208, 36), 0)
        self.assertEqual(pixel(B, 1060, 682), 0xABCD1234)
        self.assertEqual(pixel(B, 1064, 682), 0)
        # An eye switch before the next task tick must suppress old segments.
        self.byte(EYE, 0)
        back()
        self.assertEqual(pixel(B, 208, 36), 0)
        self.run_arm("ovl_tick", 2600)
        self.assertNotEqual(pixel(A, 72, 24), 0)
        self.assertEqual(pixel(A, 1060, 682), 0)
        d.word(self.s["cfg"] + 4 * 42, 0)
        self.run_arm("ovl_tick", 3000)
        back()
        self.pixels(A, bytes(SIZE))
        self.assertEqual(d.read(native), 0xABCD1234)
        d.word(native, 0)
        self.pixels(B, bytes(SIZE))

    def test_overlay_dim_and_vertical_guide_fit_last_row(self):
        self.start_overlay()
        d = self.d
        d.word(0x01F5D744, 0x300)
        d.word(self.s["cfg"] + 4 * 39, 8)   # 9:16 guide in 16:9
        d.word(self.s["cfg"] + 4 * 41, 2)
        self.run_arm("ovl_tick", 2000)
        self.assertEqual(d.read(A + STRIDE * 710 + 1268 * 4), 102)
        self.assertNotEqual(d.read(A + STRIDE * 719 + 436 * 4), 0)
        self.assertEqual(d.read(A + STRIDE * 300 + 640 * 4), 0)
        self.byte(STYLE, 0)
        self.run_arm("ovl_tick", 2200)
        self.pixels(A, bytes(SIZE))
        self.pixels(B, bytes(SIZE))


if __name__ == "__main__":
    IMAGE = Path(sys.argv.pop(1))
    unittest.main(verbosity=2)

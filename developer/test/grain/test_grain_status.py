"""Check the menu callbacks with a synthetic video setting and grain backends.

Run from developer/ with python3 test/grain/test_grain_status.py. No camera,
firmware image, third-party library or platform SDK is needed.
"""
import os
from pathlib import Path
import subprocess
import tempfile

SRC = Path(__file__).resolve().parents[2] / "src"
features = (SRC / "feat.c").read_text()
pages = (SRC / "pages.c").read_text()
menu = (SRC / "menu.c").read_text()


def section(source, first, after):
    start = source.index(first)
    return source[start:source.index(after, start)]


def callback(name):
    start = pages.index("static void " + name + "(item *it) {")
    return pages[start:pages.index("}", start) + 1]


MOCK = r"""
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "feat.h"
#include "menu.h"
#include "grain.h"
#include "g9grain.h"

config cfg;
const look looks[] = {{.grain = 1}};
const int n_looks = 1;
static int fault, calls, writes, installs;
static item *picker;
static int pick_pend;
static const char *last;
static u32 video = 0xfff5f7ffu;

u16 p_peek16(u32 a) { (void)a; return 0xb510; }
u32 p_peek32(u32 a) { (void)a; return video; }
void p_code_patch(u32 a, const u8 *bytes, u32 n) {
    (void)a;
    assert(n == 4);
    video = bytes[0] | ((u32)bytes[1] << 8) | ((u32)bytes[2] << 16) | ((u32)bytes[3] << 24);
    writes++;
}
int grain_set(int level, int size) { (void)level; (void)size; installs++; return fault == 1 ? -1 : 0; }
int g9g_hook_set(int level) { (void)level; return fault == 2 ? -1 : 0; }
void g9g_hook_off(void) {}
void grain_off(void) {}
u32 grain_state(void) { return 0x100u; }
void menu_toast(const char *msg, u32 ms) { (void)ms; calls++; last = msg; }
"""

CHECK = r"""
int main(void) {
    const char *names[] = { "Film default", "Off", "Low" };
    item row = { .type = IT_CHOICE, .val = &cfg.grain, .choices = names, .nch = 3, .changed = grain_changed };
    char text[64];
    assert(!feat_grain_pending());         /* no film */
    cfg.look = 1;
    assert(feat_grain_pending());          /* film default with grain */
    cfg.grain = 1;
    assert(!feat_grain_pending());         /* explicit Off */
    cfg.grain = 2;
    limit_changed(0);
    calls = 0;
    value_text(&row, text);
    assert(!strcmp(text, "Inactive (SET)") && !installs);
    picker = &row;
    pick_apply(2);
    value_text(&row, text);
    assert(!strcmp(text, "Low") && installs == 1 && !calls && cfg.grain == 2);
    picker = &row;
    pick_apply(2);
    assert(installs == 1);                 /* already active */
    for (int i = 0; i < 3; i++) {
        int off = i == 1;
        cfg.rec_limit_off = off;
        calls = 0;
        limit_changed(0);
        assert(calls == 1 && strstr(last, off ? "limit removed" : "limit restored"));
        u32 saved = video;
        int previous = writes;
        calls = 0;
        for (int type = 0; type < 2; type++)
            for (int level = 0; level <= 4; level++) {
                cfg.grain_type = type;
                cfg.grain = level;
                grain_changed(0);
                assert(cfg.rec_limit_off == off && video == saved && writes == previous);
                if (calls) { fprintf(stderr, "Unexpected grain toast: %s\n", last); return 1; }
            }
    }
    cfg.grain_type = 0;
    for (fault = 1; fault <= 2; fault++) {
        cfg.grain = 2;
        calls = 0;
        grain_changed(0);
        assert(calls == 1 && strstr(last, fault == 1 ? "left off" : "Rough grain used"));
        assert(cfg.grain == (fault == 1 ? 1 : 2));
    }
    fault = 0;
    calls = 0;
    grain_changed(0);
    assert(!calls);
    puts("30 quiet changes, both recording-limit states, both warnings and retry OK");
}
"""

if __name__ == "__main__":
    # Compile just the two settings and their UI paths. Keep all other firmware calls out.
    unit = "\n".join((MOCK, section(features, "static char status[", "/* ---------- tone curves"),
                      section(features, "static int grain_session;", "/* The limit for MP4"),
                      callback("limit_changed"), callback("grain_changed"),
                      section(menu, "int fmt_int(", "int fmt_hex("),
                      section(menu, "char *s_cat(", "static int s_has("),
                      section(menu, "static inline int clampi(", "/* ---"),
                      section(menu, "static void value_text(", "static void change("),
                      section(menu, "static void pick_apply(", "static void lut_op_changed("), CHECK))
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "grain-test"
        subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-I", str(SRC), "-x", "c", "-",
                        "-o", str(binary)], input=unit, text=True, check=True)
        subprocess.run([str(binary)], check=True)

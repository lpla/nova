"""Build the real plan, lookup tables and packer with synthetic camera services."""
import os
from pathlib import Path
import subprocess
import tempfile

SRC = Path(__file__).resolve().parents[1] / "src"
features = (SRC / "feat.c").read_text()


def section(first, after):
    start = features.index(first)
    return features[start:features.index(after, start)]


MOCK = r"""
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "feat.h"
#include "lutc.h"
#include "lut3d.h"

config cfg;
int n_luts = 1, film_wb_on, wb_shift_ab, wb_shift_gm, ui_lut_strength = 100;
static int g_tune, vlog, film;
static u8 film_tab[2187], comp_tab[2187], lut_tab[2187], lut_mix[2187];
int p_ip_hook(int on) { return on; }
int look_count(void) { return n_looks; }
const look *look_get(int i) { return &looks[i - 1]; }
int tone_active(void) { return 0; }
static int lutfilm_active(void) { return film; }
static int lut_vbase(void) { return vlog; }
static int lut_load(int idx) { return idx == 0; }
static void set_status(const char *msg) { (void)msg; assert(0); }
static void lut_blend(const u8 *src, u8 *dst, int s, int vb) {
    assert(s == 100 && !vb);
    memcpy(dst, src, 2187);
}
#define rec_blend(...) assert(0)
#define film_wb_of(...) assert(0)
"""

CHECK = r"""
static int find(const char *name) {
    for (int i = 0; i < n_looks; i++) if (!strcmp(name, looks[i].name)) return i + 1;
    assert(0);
    return 0;
}
static void check_table(int active, int cb, int cr) {
    u8 t[2187];
    feat_apply_engine();
    assert(feat_hw_table(t) == active);
    if (!active) return;
    assert(cur_plan && cur_plan->lut_flags == 7);
    for (int i = 0; i < 729; i++) {
        assert(t[3*i] == (i / 81 == 8 ? 63 : 8 * (i / 81)));
        assert(t[3*i+1] == cb && t[3*i+2] == cr);
        assert(cur_plan->packed[2*i+1] == cb * 64 + cr);
    }
}
int main(void) {
    lut9_identity(lut_tab);
    for (int i = 0; i < 729; i++) {
        lut_tab[i*3+1] = 29;
        lut_tab[i*3+2] = 37;
    }
    const char *names[] = {"Monochrome", "L.Monochrome"};
    for (int j = 0; j < 2; j++) {
        cfg.look = find(names[j]);
        cfg.look_colour = 1;
        cfg.look_strength = 0;
        check_table(0, 0, 0);
        for (int s = 1; s <= 100; s++) {
            cfg.look_strength = s;
            check_table(1, 32, 32);
        }
        cfg.lut = 1;
        check_table(1, 29, 37);
        cfg.lut = 0;
        check_table(1, 32, 32);
        vlog = 1;
        check_table(0, 0, 0);
        vlog = 0;
        cfg.look_colour = 0;
        check_table(0, 0, 0);
    }
    cfg.look_colour = 1;
    for (int i = 1; i <= n_looks; i++) {
        if (i == find(names[0]) || i == find(names[1])) continue;
        cfg.look = i;
        check_table(0, 0, 0);  /* no pack loaded */
    }
    puts("Both Lumix curves, strength 0 through 100, tint and catalogue isolation OK");
}
"""

# Extract only the plan and the two public entry points. The same test can
# be run against the original feat.c, where the mono assertions fail.
start = features.index("\n}", features.index("static void companion_lut(void)\n{")) + 2
source = (MOCK + section("typedef struct { u32 serial; u8 lut_on", "int film_wb_on =") +
          features[start:features.index("/* ---------- camera UI theme", start)] + CHECK)
with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "check.c"
    binary = Path(tmp) / "check"
    path.write_text(source)
    subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O1", "-I", str(SRC), str(path),
                    str(SRC / "looks.c"), str(SRC / "lutc.c"), str(SRC / "lut3d.c"), "-o", str(binary)], check=True)
    subprocess.run([str(binary)], cwd=tmp, check=True)

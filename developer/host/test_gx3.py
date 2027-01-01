"""Validate a synthetic card LUT again after the directory scan."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = "s9menu gfx menu pages looks assets lut3d cube opengate ui can filmdb lutc g9menu i18n"
TEST = r'''
#define main simulator_main
#define p_fopen sim_fopen
#include "sim.c"
#undef p_fopen
#undef main
#include <assert.h>

volatile u32 nova_card_events;
int c24_fix_extra;
int nova_fs_ok(void) { return 1; }
int g9cs_current_crc(int slots, u32 *out) { return -1; }
u32 g9cs_file_crc(int slot) { return 0; }
int g9cs_restore(int slot, int slots) { return -1; }

int p_fopen(const char *path)
{
    if (strcmp(path, "a:\\LUT01.GX3")) return sim_fopen(path);
    strm = fopen("out/LUT01.GX3", "rb");
    return strm ? 0 : -1;
}

static void gx3(int version, int bad, int extra)
{
    FILE *f = fopen("out/LUT01.GX3", "wb");
    unsigned char data[16+2187+1] = {'G','X','3','L',1,0,'T','e','s','t'};
    data[4] = version;
    data[16+2186] = bad ? 64 : 63;
    size_t n = 16+2187+extra;
    assert(f && fwrite(data, 1, n, f) == n);
    assert(fclose(f) == 0);
}

int main(void)
{
    unsigned char table[2187];
    gx3(1,0,0);
    g_init(bb);
    feat_init();
    int idx = n_luts - 1;
    assert(feat_lut_is_card(idx) && feat_lut_table(idx, table));
    gx3(2,0,0);
    assert(!feat_lut_table(idx, table));
    gx3(1,1,0);
    assert(!feat_lut_table(idx, table));
    gx3(1,0,1);
    assert(!feat_lut_table(idx, table));
    gx3(1,0,-1);
    assert(!feat_lut_table(idx, table));
    gx3(1,0,0);
    assert(feat_lut_table(idx, table) && table[2186] == 63);
    puts("GX3 version, length, node range and retry OK");
    return 0;
}
'''

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    (root / "out").mkdir()
    (root / "test.c").write_text(TEST)
    # The upstream host build still contains two ARM-only fences. Translate
    # just those fences in the temporary host copy, leaving src/ intact.
    feature = (ROOT / "src/feat.c").read_text().replace(
        '__asm volatile("dmb ish" ::: "memory");', '__atomic_thread_fence(__ATOMIC_SEQ_CST);')
    (root / "feat.c").write_text(feature)
    subprocess.run([os.environ.get("CC", "cc"), "-std=gnu11", "-O1", "-DCUBE_HOST",
                    "-Wno-pointer-to-int-cast", "-Wno-comment",
                    "-Ihost", "-Isrc", str(root / "test.c"), str(root / "feat.c"),
                    "host/nm_mock.c", *[f"src/{name}.c" for name in MODULES.split()],
                    "-o", str(root / "test")], cwd=ROOT, check=True)
    raise SystemExit(subprocess.run([str(root / "test")], cwd=root).returncode)

"""A short card read must not change the active LUT, input base or film."""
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

static void gx3(int short_read)
{
    FILE *f = fopen("out/LUT01.GX3", "wb");
    unsigned char data[16 + 2187] = {'G','X','3','L',0,0,'T','e','s','t'};
    for (int i = 16; i < sizeof data; ++i) data[i] = i % 53;
    size_t n = short_read ? 172 : sizeof data;
    assert(f && fwrite(data, 1, n, f) == n);
    assert(fclose(f) == 0);
}

int main(void)
{
    u8 before[2187], after[2187];
    gx3(0);
    g_init(bb);
    feat_init();
    pages_init();
    cfg.look = 1;
    int slot = n_luts;
    assert(feat_lut_is_card(slot - 1));
    feat_lut_select(slot);
    menu_open();
    assert(menu_test_select("Live LUT") >= 0);
    menu_key(K_MENU, K_MENU);
    assert(menu_test_select("Input base") >= 0);
    for (int base = 0; base < 2; ++base) {
        assert(cfg.lut == slot && cfg.look == 1 - base && feat_hw_table(before));
        gx3(1);
        menu_key(K_RIGHT, K_RIGHT);
        feat_apply_engine();
        fprintf(stderr, "After short read: film=%d lut=%d base=%d\n",
                cfg.look, cfg.lut, feat_lut_base(slot - 1));
        if (cfg.lut != slot || cfg.look != 1 - base || feat_lut_base(slot - 1) != base)
            return 1;
        assert(feat_hw_table(after) && !memcmp(before, after, sizeof before));
        gx3(0);
        menu_key(K_RIGHT, K_RIGHT);
        assert(cfg.lut == slot && cfg.look == base && feat_lut_base(slot - 1) == 1 - base);
        assert(feat_hw_table(after) && memcmp(before, after, sizeof before));
    }
    puts("Both input base changes, retry and film restoration OK");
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

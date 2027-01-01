"""Fail a variant read in Fine-tune and retry without reloading the film."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = "s9menu gfx menu pages looks assets lut3d cube opengate ui can filmdb lutc g9menu i18n"
TEST = r'''
#define main simulator_main
#include "sim.c"
#undef main
#include <assert.h>

volatile u32 nova_card_events;
int c24_fix_extra;
int nova_fs_ok(void) { return 1; }
int g9cs_current_crc(int slots, u32 *out) { return -1; }
u32 g9cs_file_crc(int slot) { return 0; }
int g9cs_restore(int slot, int slots) { return -1; }

enum mode { GOOD, SHORT_READ, INVALID_NODE, MOVED };

static void pack(enum mode fault)
{
    FILE *f = fopen("out/NOVALUTS.BIN", "wb");
    unsigned char header[] = {'N','L','U','T', 52,0, 164,8};
    assert(f && fwrite(header, 1, 8, f) == 8);
    /* Portra 400 has its canonical table in slot 48, alternates 49, 51, 50. */
    for (int i = 0; i < 52; ++i) {
        unsigned char row[2212] = {0};
        snprintf((char *)row, 20, "Scan %d", i);
        if (i == (fault == MOVED ? 47 : 48)) strcpy((char *)row, "Kodak Portra 400");
        memset(row + 24, i, 2187);
        if (i == 49 && fault == INVALID_NODE) row[24 + 2186] = 64;
        size_t n = i == 49 && fault == SHORT_READ ? 184 : sizeof row;
        assert(fwrite(row, 1, n, f) == n);
        if (n != sizeof row) break;
    }
    assert(fclose(f) == 0);
}

int main(int argc, char **argv)
{
    int moved = argc > 1;
    u8 before[2187], after[2187];
    pack(moved ? MOVED : GOOD);
    g_init(bb);
    feat_init();
    pages_init();
    cfg.look = 4;
    feat_apply_look();
    assert(feat_hw_table(before) && before[0] == (moved ? 47 : 48));
    menu_open();
    menu_key(K_DIAL, K_DIAL);
    menu_key(K_MENU, K_MENU);
    assert(menu_test_select("Film variant") >= 0);
    if (!moved) pack(SHORT_READ);
    menu_key(K_RIGHT, K_RIGHT);
    feat_apply_look();
    fprintf(stderr, "After failed change: film=%d variant=%d table=%d\n",
            cfg.look, cfg.film_var, feat_hw_table(after));
    if (cfg.film_var != 0 || !feat_hw_table(after) || memcmp(before, after, sizeof before))
        return 1;
    if (moved) return 0;
    pack(INVALID_NODE);
    menu_key(K_MENU, K_MENU);
    assert(!cfg.film_var && feat_hw_table(after) && !memcmp(before, after, sizeof before));
    pack(GOOD);
    menu_key(K_RIGHT, K_RIGHT);
    assert(cfg.film_var == 1 && feat_hw_table(after) && after[0] == 49);
    menu_key(K_LEFT, K_LEFT);
    assert(!cfg.film_var && feat_hw_table(after) && !memcmp(before, after, sizeof before));
    puts("Short read, invalid sample, retry and return to canonical OK");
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
    subprocess.run([str(root / "test")], cwd=root, check=True)
    subprocess.run([str(root / "test"), "moved"], cwd=root, check=True)

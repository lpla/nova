"""Generated LUTs, short and invalid reads, retry and Off. No camera data."""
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

enum data_mode { GOOD, SHORT_READ, INVALID_NODE };

static void pack(enum data_mode mode)
{
    FILE *f = fopen("out/NOVALUTS.BIN", "wb");
    unsigned char header[] = {'N','L','U','T', 2,0, 164,8};
    assert(f && fwrite(header, 1, 8, f) == 8);
    for (int i = 0; i < 2; ++i) {
        unsigned char row[2212] = {0};
        strcpy((char *)row, i ? "Second" : "First");
        memset(row + 24, i ? 41 : 17, 2187);
        if (i && mode == INVALID_NODE) row[24 + 2186] = 64;
        size_t size = i && mode == SHORT_READ ? 48 : sizeof row;
        assert(fwrite(row, 1, size, f) == size);
    }
    assert(fclose(f) == 0);
}

static void select_row(const char *label)
{
    assert(menu_test_select(label) >= 0);
    menu_key(K_MENU, K_MENU);
    for (int i = 0; i < 25; ++i) menu_tick(now_ms += 33);
}

int main(void)
{
    u8 before[2187], after[2187];
    pack(GOOD);
    g_init(bb);
    feat_init();
    pages_init();
    menu_open();
    select_row("Live LUT");
    select_row("First");
    assert(cfg.lut == 1 && feat_hw_table(before) && before[0] == 17);
    pack(SHORT_READ);
    select_row("Second");
    int active = feat_hw_table(after);
    fprintf(stderr, "After short read: selection=%d active=%d\n", cfg.lut, active);
    if (cfg.lut != 1 || !active || memcmp(before, after, sizeof before)) return 1;
    /* Rebuild from the cached raw table, not just the previously mixed table. */
    feat_apply_engine();
    assert(feat_hw_table(after) && !memcmp(before, after, sizeof before));
    pack(INVALID_NODE);
    select_row("Second");
    feat_apply_engine();
    assert(cfg.lut == 1 && feat_hw_table(after) && !memcmp(before, after, sizeof before));
    pack(GOOD);
    select_row("Second");
    assert(cfg.lut == 2 && feat_hw_table(after) && after[0] == 41);
    select_row("Off");
    assert(cfg.lut == 0 && !feat_hw_table(after));
    puts("Selection, cached nodes, invalid data, retry and Off OK");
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

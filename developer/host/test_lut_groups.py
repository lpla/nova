"""Exercise Live LUT group navigation through the host menu, without a card."""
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
#include "lutgroups.h"

volatile u32 nova_card_events;
int c24_fix_extra;
int nova_fs_ok(void) { return 1; }
int g9cs_current_crc(int slots, u32 *out) { return -1; }
u32 g9cs_file_crc(int slot) { return 0; }
int g9cs_restore(int slot, int slots) { return -1; }

static void expect_jump(const char *from, u32 direction, const char *to)
{
    int target = menu_test_select(to);
    assert(target >= 0 && menu_test_select(from) >= 0);
    menu_key(direction, direction);
    assert(cfg.lut == 0);
    if (menu_test_sel() != target) {
        fprintf(stderr, "%s -> %s: expected row %d, got %d\n", from, to, target, menu_test_sel());
        exit(1);
    }
}

int main(void)
{
    g_init(bb);
    feat_init();
    /* The menu adds an extra Built-in heading between the card and group 0.
     * Leave group 1 empty and include two entries in each built-in group. */
    const char *names[] = {"A1", "A2", "B1", "B2", "Card"};
    const int groups[] = {0, 0, 2, 2, LUT_GROUP_CARD};
    n_luts = sizeof groups / sizeof groups[0];
    for (int i = 0; i < n_luts; ++i) {
        strcpy(lut_name[i], names[i]);
        lut_group[i] = groups[i];
    }
    pages_init();
    menu_open();
    assert(menu_test_select("Live LUT") >= 0);
    menu_key(K_MENU, K_MENU);
    expect_jump("Off", K_RIGHT, "Card");
    expect_jump("Card", K_RIGHT, "A1");
    expect_jump("A2", K_RIGHT, "B1");
    expect_jump("B1", K_LEFT, "A1");
    expect_jump("B2", K_LEFT, "A1");
    expect_jump("A1", K_LEFT, "Card");
    expect_jump("Card", K_LEFT, "Card");
    expect_jump("B2", K_RIGHT, "B2");
    expect_jump("A1", K_DOWN, "A2");
    expect_jump("B1", K_UP, "A2");
    puts("Group navigation and unchanged selection OK");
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

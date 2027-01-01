"""Replay touch events through the original simulator and menu hit targets."""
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

static void tick(void) { menu_tick(now_ms += 33); frame(); }

static void gesture(int x, int y, int end_x, int end_y)
{
    menu_touch(x, y, 1);
    tick();
    menu_touch(end_x, end_y, 3);
    tick();
    menu_touch(end_x, end_y, 2);
    tick();
}

int main(void)
{
    g_init(bb);
    feat_init();
    pages_init();
    menu_open();
    for (int i = 0; i < 20; ++i) tick();
    menu_key(K_DISP, K_DISP);
    tick();
    assert(menu_compact());
    /* Start and end inside the same dismiss target, but clearly drag. */
    gesture(360, 438, 360, 411);
    fprintf(stderr, "DISP after vertical drag: %d\n", menu_compact());
    if (!menu_compact()) return 1;
    gesture(360, 200, 360, 310);
    assert(menu_compact());
    gesture(360, 438, 360, 438);
    assert(!menu_compact());
    /* Horizontal comparison still steps the film shelf. */
    menu_key(K_MENU, K_MENU);
    for (int i = 0; i < 20; ++i) tick();
    menu_key(K_DISP, K_DISP);
    tick();
    int before = menu_test_sel();
    gesture(432, 210, 220, 210);
    assert(menu_compact() && menu_test_sel() != before);
    puts("Vertical drags, tap and horizontal DISP navigation OK");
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

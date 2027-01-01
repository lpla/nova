"""Exercise retries with failed writes in the upstream simulator."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = "s9menu gfx menu pages looks assets lut3d cube opengate ui can filmdb lutc g9menu i18n"
TEST = r'''
#define main simulator_main
#define p_fopen sim_fopen
#define p_file_write sim_write
#define p_recording sim_recording
#include "sim.c"
#undef p_recording
#undef p_file_write
#undef p_fopen
#undef main
#include <assert.h>

volatile u32 nova_card_events;
int p_recording(void) { return 0; }
int c24_fix_extra;
int nova_fs_ok(void) { return 1; }
int g9cs_current_crc(int slots, u32 *out) { return -1; }
u32 g9cs_file_crc(int slot) { return 0; }
int g9cs_restore(int slot, int slots) { return -1; }

static unsigned writes_new, writes_cfg;
static int fail_cfg = 1;

int p_file_write(const char *path, const void *buf, u32 len)
{
    if (strstr(path, "NOVA.NEW")) writes_new++;
    if (strstr(path, "NOVA.CFG")) {
        writes_cfg++;
        if (fail_cfg) return -1;
    }
    FILE *f = fopen(path + 3, "wb");
    assert(f && fwrite(buf, 1, len, f) == len);
    assert(fclose(f) == 0);
    return len;
}

int p_fopen(const char *path)
{
    if (!strstr(path, "NOVA.NEW") && !strstr(path, "NOVA.CFG")) return sim_fopen(path);
    strm = fopen(path + 3, "rb");
    return strm ? 0 : -1;
}

static void ticks(int count)
{
    while (count--) { now_ms += 500; feat_autosave_tick(p_ticks(), 0); }
}

int main(void)
{
    p_poke32(0x01d6dbd4, 1);
    g_init(bb);
    feat_init();
    ticks(1);
    cfg.look_strength = 63;
    ticks(40);
    fprintf(stderr, "After 20 s: NEW=%u CFG=%u\n", writes_new, writes_cfg);
    assert(writes_new == 1 && writes_cfg == 3);
    fail_cfg = 0;
    ticks(20);
    assert(writes_cfg == 3);
    feat_save();
    ticks(6);
    assert(writes_new == 1 && writes_cfg == 4);
    cfg.look_strength = 60;
    ticks(12);
    assert(writes_new == 2 && writes_cfg == 5);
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

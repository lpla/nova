"""Two generated GX3 files with identical screen labels on a simulated card."""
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

/* The stock simulator has no GX3 files. Only map the two fixtures. */
int p_fopen(const char *path)
{
    if (!strcmp(path, "a:\\LUT01.GX3")) strm = fopen("out/LUT01.GX3", "rb");
    else if (!strcmp(path, "a:\\LUT02.GX3")) strm = fopen("out/LUT02.GX3", "rb");
    else return sim_fopen(path);
    return strm ? 0 : -1;
}

static void gx3(const char *file, int value)
{
    FILE *f = fopen(file, "wb");
    unsigned char data[16 + 2187] = {'G','X','3','L',0,0,'T','w','i','n'};
    memset(data + 16, value, 2187);
    assert(f && fwrite(data, 1, sizeof data, f) == sizeof data);
    assert(fclose(f) == 0);
}

static void rescan(void)
{
    p_poke8(0x01d78682u, 1);
    ++nova_card_events;
    now_ms += 300;
    feat_tick(p_ticks(), 0);
}

int main(void)
{
    u8 nodes[2187];
    gx3("out/LUT02.GX3", 41);
    g_init(bb);
    feat_init();
    pages_init();
    int slot = n_luts;
    feat_lut_select(slot);
    assert(cfg.lut == slot && feat_hw_table(nodes) && nodes[0] == 41);

    /* A different .GX3 file with the same label now precedes the active one. */
    gx3("out/LUT01.GX3", 17);
    rescan();
    fprintf(stderr, "After insert: selected=%d expected=%d\n", cfg.lut, slot + 1);
    if (cfg.lut != slot + 1) return 1;
    assert(feat_hw_table(nodes) && nodes[0] == 41);
    assert(remove("out/LUT02.GX3") == 0);
    rescan();
    assert(!cfg.lut && !feat_hw_table(nodes));

    /* An inactive cached slot can also change owners. */
    feat_lut_select(slot);
    assert(feat_hw_table(nodes) && nodes[0] == 17);
    feat_lut_select(0);
    gx3("out/LUT01.GX3", 29);
    rescan();
    feat_lut_select(slot);
    assert(feat_hw_table(nodes) && nodes[0] == 29);
    feat_lut_select(0);
    cfg.look = 1;
    feat_apply_look();
    feat_lut_set_base(slot - 1, 1);
    feat_lut_select(slot);
    assert(cfg.lut == slot && !cfg.look);
    assert(remove("out/LUT01.GX3") == 0);
    rescan();
    assert(!cfg.lut && cfg.look == 1);
    puts("File identity, disappearance, cache invalidation and V-Log restore OK");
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

/* Virtual short-name directory. The firmware presents 0x80 byte records.
 * Exercise the real listing and conversion code with both delivery modes. */
#include "../src/cube.h"

struct lab_entry { const char *path; int flags, color, require, hide; };
static const struct lab_entry samples[] = {
    {"ZULU", 16, 0}, {"ALPHA", 16, 0, 0, 64}, {"..", 16, 0}, {"a=b", 16, 0},
    {"ZOO.CUB", 0, 1}, {"AB.CUB", 0, 2, 0, 64}, {"HIDE.CUB", 2, 0},
    {"ALPHA\\GREEN.CUB", 0, 1}, {"ALPHA\\Blue.cub", 0, 2},
    {"ZULU\\Blue.cub", 0, 3, 0, 256}, {"ZULU\\NEW.CUB", 0, 3, 256, 0}, {"ZULU\\DEEP", 16, 0},
    {"ZULU\\DEEP\\BAD.CUB", 0, 2}, {"ZULU\\WRONG.CUBE", 0, 0},
};
static int lab_has(int i)
{
    if (!(lab_gx3_mask & 32)) return 0;
    if (samples[i].hide & lab_gx3_mask) return 0;
    if (samples[i].require && !(samples[i].require & lab_gx3_mask)) return 0;
    return 1;
}

int fs_get_volume(int d, void **v)
{
    if (!fs_ready || !(lab_gx3_mask & 32)) return -1;
    *v = &lab_gx3_mask;
    return 0;
}
static int lab_directory_open;
int fs_find(void *v, fs_find_spec *s, int *h, void *a, int *f, u32 limit, int *h2)
{
    if (lab_directory_open || (s->cb && (lab_gx3_mask & 128))) return -1;
    const char *pat = s->path;
    const char *root = "\\LUTS\\";
    while (*root) if (*pat++ != *root++) return -1;
    *h = lab_directory_open = 1;
    for (unsigned i = 0; i < sizeof samples / sizeof *samples; i++) {
        if (!lab_has(i)) continue;
        const char *p = pat, *name = samples[i].path;
        while (*p && *p == *name) p++, name++;
        if (*p != '*') continue;
        int n = 0;
        while (name[n] && name[n] != '\\') n++;
        if (name[n] || n > 12) continue;
        if (p[2] == 'C' && (n < 5 || cube_compare(name + n - 4, ".CUB"))) continue;
        u8 e[FS_ENT_SIZE];
        p_memset(e, 0, sizeof e);
        p_memcpy(e, name, n);
        e[0x58] = samples[i].flags;
        if (s->cb) ((int (*)(const u8 *, u32 *))s->cb)(e, 0);
        else if (*f < s->max) { p_memcpy((u8 *)a + *f * FS_ENT_SIZE, e, sizeof e); (*f)++; }
    }
    return 0;
}
int fs_find_close(int h, int h2) { if (h) lab_directory_open = 0; return 0; }

static u8 *lab_cube_file(const char *path, u32 *size)
{
    static char data[] = "LUT_3D_SIZE 2\n0 0 0\n0 0 0\n0 0 0\n0 0 0\n0 0 0\n0 0 0\n0 0 0\n0 0 0\n";
    if (lab_directory_open || !(lab_gx3_mask & 32)) return 0;
    const char *dir = CUBE_DIR;
    while (*dir) if (*path++ != *dir++) return 0;
    for (unsigned i = 0; i < sizeof samples / sizeof *samples; i++) {
        if (!lab_has(i) || cube_compare(samples[i].path, path)) continue;
        int color = samples[i].color;
        if (color == 3 && (lab_gx3_mask & 512)) color = 1;
        *size = sizeof data - 1;
        for (u32 j = sizeof "LUT_3D_SIZE 2\n" - 1; j < *size; j += 6)
            for (int k = 0; k < 3; k++) data[j + 2*k] = color == k + 1 ? '1' : '0';
        return (u8 *)data;
    }
    return 0;
}

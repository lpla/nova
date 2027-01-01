/* cc -std=c11 -DCUBE_HOST host/test_cube.c -o /tmp/cube-test && /tmp/cube-test
 * Synthetic tables only. Use the actual parser and its stream interface. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "../src/cube.c"

static char input[8192];
static int pos;
int p_fopen(const char *path) { (void)path; pos = 0; return 0; }
int p_fsize(void) { return (int)strlen(input); }
int p_fseek(u32 n) { pos = (int)n; return 0; }
int p_fread(void *buf, u32 n)
{
    if (n > (u32)(p_fsize() - pos)) n = (u32)(p_fsize() - pos);
    memcpy(buf, input + pos, n);
    pos += (int)n;
    return (int)n;
}
void p_fclose(void) {}
static int open_dir;
int fs_get_volume(int d, void **v) { *v = &open_dir; return 0; }
int fs_find(void *v, fs_find_spec *s, int *h, void *a, int *f, u32 l, int *h2)
{
    assert(!open_dir); if (!s->cb) return -1;
    *h = open_dir = 1;
    if (strstr(s->path, "*.CUB")) return 0;
    int root = !strcmp(s->path, "\\LUTS\\*.*");
    u8 e[FS_ENT_SIZE] = {0};
    e[0x58] = root ? 16 : 0;
    for (int i = root ? 9 : 6; i > 0; i--) {
        snprintf((char *)e, 13, root ? "DIR%05d" : "FILE%04d.CUB", i);
        ((int (*)(const u8 *, u32 *))s->cb)(e, 0);
    }
    return 0;
}
int fs_find_close(int h, int h2) { assert(h == open_dir); open_dir = 0; return 0; }

static void catalog_limits(void)
{
    u32 work[FS_ENT_SIZE / 4];
    char names[32][CUBE_NAME_LEN], path[CUBE_PATH_LEN], leaf[9];
    assert(cube_list(names, 32, work, sizeof work) == 32);
    assert(!strcmp(names[0], "DIR00001\\FILE0001.CUB"));
    assert(!strcmp(names[31], "DIR00006\\FILE0002.CUB"));
    cube_path(path, names[31]);
    cube_display_name(leaf, names[31]);
    assert(!strcmp(path, "a:\\LUTS\\DIR00006\\FILE0002.CUB") && !strcmp(leaf, "FILE0002"));
    assert(!open_dir);
}

static int convert(const char *header, const char *first)
{
    static u32 work[CUBE_WORK_SIZE / 4];
    u8 table[CUBE_TABLE_BYTES];
    snprintf(input, sizeof input, "%s\n%s\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1", header, first);
    return cube_convert("test", table, 0, work, sizeof work, 0);
}

int main(void)
{
    catalog_limits();
    const char *size = "LUT_3D_SIZE 2";
    assert(convert(size, "0 0 0") == CUBE_OK);
    assert(convert("LUT_3D_SIZE 2\nDOMAIN_MIN -1 0 0\nDOMAIN_MAX 1 1 2", "0e1 0 0 # black") == CUBE_OK);
    assert(convert("LUT_3D_SIZE 2\nLUT_3D_INPUT_RANGE -1.5 1", "0 0 0") == CUBE_OK);
    assert(convert("LUT_3D_SIZE 2\nDOMAIN_MIN 0 0", "0 0 0") == CUBE_E_DOMAIN);
    assert(convert("LUT_3D_SIZE 2\nDOMAIN_MAX 1 0 1", "0 0 0") == CUBE_E_DOMAIN);
    assert(convert("LUT_3D_SIZE 2\nLUT_3D_INPUT_RANGE -200 200", "0 0 0") == CUBE_E_DOMAIN);
    assert(convert("LUT_3D_SIZE 2\nLUT_3D_INPUT_RANGE 0 1x", "0 0 0") == CUBE_E_DOMAIN);
    assert(convert("LUT_3D_SIZE 2.4", "0 0 0") == CUBE_E_SIZE);
    assert(convert(size, "0x 0 0") != CUBE_OK);
    assert(convert(size, "0 0 0 0") != CUBE_OK);
    assert(convert(size, "0 0 0\n0 0") != CUBE_OK);
    puts("Cube domains, sizes and samples OK");
}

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
int fs_get_volume(int d, void **v) { return -1; }
int fs_find(void *v, fs_find_spec *s, int *h, void *a, int *f, u32 l, int *h2) { return -1; }
int fs_find_close(int h, int h2) { return 0; }

static int convert(const char *header, const char *first)
{
    static u32 work[CUBE_WORK_SIZE / 4];
    u8 table[CUBE_TABLE_BYTES];
    snprintf(input, sizeof input, "%s\n%s\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1", header, first);
    return cube_convert("test", table, 0, work, sizeof work, 0);
}

int main(void)
{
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

/* cc -std=c11 -fsanitize=address,undefined host/test_language.c -o /tmp/nova-language */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define CUBE_HOST 1
#include "../src/i18n.c"

config cfg;
const font F_XS, F_SM, F_MD, F_MDB, F_LG, F_ROW, F_XL, F_S9L;
static u8 file[1024 * 1024];
static u32 length, position, opened, notices;
static int missing, seek_error;

int nm_language(void) { return 4; }  /* Auto -> Spanish */
void feat_note(const char *msg, u32 ms) { assert(msg && ms); notices++; }
void *p_memcpy(void *dst, const void *src, u32 n) { return memcpy(dst, src, n); }
int p_fopen(const char *path)
{
    assert(!opened && !strcmp(path, "a:\\NOVALANG.BIN"));
    if (missing) return -1;
    opened = 1;
    position = 0;
    return 0;
}
int p_fread(void *dst, u32 n)
{
    assert(opened && position <= length);
    if (n > length - position) n = length - position;
    memcpy(dst, file + position, n);
    position += n;
    return (int)n;
}
int p_fseek(u32 pos)
{
    assert(opened);
    if (seek_error || pos > length) return -1;
    position = pos;
    return 0;
}
void p_fclose(void) { assert(opened); opened = 0; }

enum { BLOCK = 52, TABLE = BLOCK + 16, TEXT = TABLE + 16,
       FONT = TEXT + 8, GLYPH = FONT + 12, DATA = GLYPH + 12,
       END = DATA + 4 + 7 * 8 };

static void put(u32 offset, u32 value) { memcpy(file + offset, &value, 4); }

static void sample(void)
{
    length = END;
    memset(file, 0, END + 4);
    memcpy(file, "NLNG\1\0\1\0es", 10);
    put(12, BLOCK);
    put(16, END - BLOCK);
    memcpy(file + BLOCK, "LBLK", 4);
    put(BLOCK + 4, 2);
    put(BLOCK + 8, 8);
    put(BLOCK + 12, 8);
    put(TABLE, fnv("Test"));
    put(TABLE + 8, ~0u);
    put(TABLE + 12, 5);
    memcpy(file + TEXT, "Hola\0\xc3\xa9", 8);
    put(FONT, 1);
    put(FONT + 4, 2);
    put(FONT + 8, 0x410);
    file[GLYPH + 6] = file[GLYPH + 7] = 2;
    file[DATA] = 0x81;        /* two clear pixels */
    file[DATA + 1] = 0x1f;    /* two solid pixels */
}

static void accept(void)
{
    const u8 *blob;
    i18n_init();
    assert(!opened && i18n_lang() == 5 && !i18n_last_error);
    assert(!strcmp(tr("Test"), "Hola"));
    assert(i18n_glyph(&F_XS, 0x410, &blob) && blob[1] == 0x1f);
}

static void reject(void)
{
    const u8 *blob;
    u32 before = notices;
    i18n_init();
    assert(!opened && i18n_lang() == 1 && i18n_last_error < 0);
    assert(!strcmp(tr("Test"), "Test") && !i18n_glyph(&F_XS, 0x410, &blob));
    assert(!i18n_stats[2] && !i18n_stats[4]);
    i18n_tick();
    assert(notices == before + 1);  /* no retry loop */
}

static void real_pack(const char *path)
{
    FILE *f = fopen(path, "rb");
    assert(f);
    length = (u32)fread(file, 1, sizeof file, f);
    assert(feof(f) && length >= 8 && length >= 8u + file[6] * I18N_DIRENT);
    fclose(f);
    for (unsigned i = 0; i < file[6]; i++) {
        const u8 *code = file + 8 + i * I18N_DIRENT;
        int li = 2;
        while (li < NL && memcmp(code, LANGS[li].code, 2)) li++;
        assert(li < NL && !load(li) && i18n_lang() == li && !opened);
    }
    printf("Accepted %u language blocks\n", file[6]);
}

int main(int argc, char **argv)
{
    sample();
    accept();
    missing = 1; reject(); missing = 0;
    seek_error = 1; reject(); seek_error = 0;
    for (length = 0; length < END; length++) reject();

    /* Invalid metadata, wrong text boundaries, damaged glyphs and runs. */
    const u32 cases[][2] = {
        {0, 0}, {4, 2 + (1u << 16)}, {4, 1 + (65u << 16)}, {8, 0},
        {12, 8}, {12, ~0u}, {16, ~0u}, {16, END - BLOCK - 4},
        {BLOCK, 0}, {BLOCK + 4, ~0u}, {BLOCK + 8, 9}, {BLOCK + 12, ~0u},
        {TABLE, ~0u}, {TABLE + 12, 2}, {TABLE + 12, 8},
        {TEXT + 4, 0x0080c000}, {TEXT + 4, 0x41808000},
        {FONT, ~0u}, {FONT + 4, ~0u}, {FONT + 4, 1}, {GLYPH, 2},
        {DATA, 0x2f81}, {DATA, 0x0f81}, {END - 8, 1}
    };
    for (unsigned i = 0; i < sizeof cases / sizeof *cases; i++) {
        sample();
        accept();
        put(cases[i][0], cases[i][1]);
        reject();
    }
    sample();
    put(4, 1 + (2u << 16));
    memmove(file + BLOCK + 44, file + BLOCK, END - BLOCK);
    put(12, BLOCK + 44);
    memcpy(file + BLOCK, file + 8, 44);
    length = END + 44;
    reject();  /* ambiguous matching language */
    file[BLOCK] = 'i'; file[BLOCK + 1] = 't';
    accept();
    length = BLOCK;  /* truncated directory after matching entry */
    reject();
    sample();
    accept();
    for (int i = 1; i < argc; i++) real_pack(argv[i]);
    printf("Language fallback, %u truncations, metadata, UTF-8 and glyph checks passed\n", END);
    return 0;
}

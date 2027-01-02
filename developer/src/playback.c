/* GX80 1.3. MPF recognition and branch encoding adapted from s3rcc,
 * frxncyyy/nova#51, faaebeeffaaf10e20524cb4e6ab16aa5bb259d4a.
 * No recording path, file or JPEG bytes are changed. This switch is never
 * read from a card. It is re-armed explicitly on each boot. */
#include "feat.h"
int playback_hq;
static volatile int active;

#if NOVA_FW == 13 && !defined(CUBE_HOST)
#include "unhook_tab.inc"

/* The PR's generated dual-firmware table is pinned by gx80_lab.py. The
 * reader is the positive, short BL in this exact entry. Check its encoding
 * against the live word before installing, and own only our own replacement.
 * No lookup in the 1.2 relocator, and no new addresses in its replay. */
enum { PB = 67 };
_Static_assert(UNHOOK_N == 69, "Review playback restoration entry");
static u32 site(void)
{
    const u8 *a = UNHOOK_A3 + 3 * PB;
    return 2u * (a[0] | a[1] << 8 | a[2] << 16) + 4 * (int)UNHOOK_D13[PB];
}

static u32 le32(const u8 *p) { return p[0] | (u32)p[1] << 8 | (u32)p[2] << 16 | (u32)p[3] << 24; }
/* p = FF E2 of a segment with n bytes available: 1 = the camera's main + preview MPF index */
static int pb_preview(const u8 *p, u32 n)
{
    static const u8 HEAD[] __attribute__((aligned(4))) = {
        0xff,0xe2, 0,96, 'M','P','F',0, 'I','I',42,0, 8,0,0,0, 3,0,
        0,0xb0,7,0, 4,0,0,0, '0','1','0','0',                    /* MPFVersion 0100 */
        1,0xb0,4,0, 1,0,0,0, 2,0,0,0,                            /* NumberOfImages 2 */
        2,0xb0,7,0, 32,0,0,0, 50,0,0,0, 0,0,0,0,                 /* MPEntry, 2 x 16 bytes at +50 */
        0,0,3,0x80                                                /* entry 1: primary, baseline JPEG */
    };
    u32 i = 0;
    if (n < 98) return 0;
    if (!((u32)p & 3))                                            /* aligned: a word at a time */
        for (; i + 4 <= sizeof HEAD; i += 4) { u32 a, b; __builtin_memcpy(&a, p + i, 4); __builtin_memcpy(&b, HEAD + i, 4); if (a != b) return 0; }
    for (; i < sizeof HEAD; i++) if (p[i] != HEAD[i]) return 0;
    u32 main = le32(p + 62), size = le32(p + 78), off = le32(p + 82);
    return !le32(p + 66) && le32(p + 70) == 2 && le32(p + 74) == 0x40010002u && !le32(p + 86) &&  /* entry 2: preview */
           size && size < main && off >= 98 && off < main && size <= ~0u - off && p[96] == 0xff && p[97] == 0xd8;
}

typedef int (*marker_reader)(const u32 *, u32, u8 *, u32 *);
static int pb_read(const u32 *stream, u32 count, u8 *out, u32 *got)
{
    u32 op = UNHOOK_O[PB];
    u32 dest = site() + 4 + ((op & 1023) << 12) + (((op >> 16) & 2047) << 1);
    int rc = ((marker_reader)(dest | 1))(stream, count, out, got);
    if (rc || !active || count != 1 || !got || *got != 1 || !out || *out != 0xe2) return rc;
    u32 pos = stream[2], len = stream[1];
    if (!stream[0] || pos < 2 || pos > len || len - pos < 96 || stream[0] > ~0u - len) return rc;
    if (pb_preview((const u8 *)stream[0] + (pos - 2), len - pos + 2) &&
        !p_recording() && !feat_webcam_running()) *out = 0xef;
    return rc;
}

static int bl_ok(u32 from, u32 to) { i32 off = (i32)((to & ~1u) - (from + 4)); return off >= -0x1000000 && off < 0x1000000; }
static void bl_enc(u32 from, u32 to, u8 *o)
{
    i32 off = (i32)((to & ~1u) - (from + 4));
    u32 s = ((u32)off >> 24) & 1, i1 = ((u32)off >> 23) & 1, i2 = ((u32)off >> 22) & 1;
    u32 j1 = (~(i1 ^ s)) & 1, j2 = (~(i2 ^ s)) & 1;
    u32 hi = 0xf000 | (s << 10) | (((u32)off >> 12) & 0x3ff), lo = 0xd000 | (j1 << 13) | (j2 << 11) | (((u32)off >> 1) & 0x7ff);
    o[0] = (u8)hi; o[1] = (u8)(hi >> 8); o[2] = (u8)lo; o[3] = (u8)(lo >> 8);
}

static int install(int on)
{
    u32 addr = site(), orig = UNHOOK_O[PB];
    if (orig != 0xf86cf00cu || !bl_ok(addr, (u32)pb_read)) return 0;
    u8 bytes[4];
    bl_enc(addr, (u32)pb_read, bytes);
    u32 ours = le32(bytes), expected = on ? ours : orig;
    u32 live = p_peek32(addr);
    if (live == expected) return 1;
    if (live != (on ? orig : ours)) return 0;
    if (!on) for (int i = 0; i < 4; ++i) bytes[i] = orig >> (8 * i);
    p_code_patch(addr, bytes, 4);
    return p_peek32(addr) == expected;
}
#endif

int playback_set(int on)
{
    on = !!on;
    playback_hq = active;
    if (on == active) return 1;
    if (!feat_photo_ready()) return 0;
#if NOVA_FW == 13 && !defined(CUBE_HOST)
    if (!install(on)) return 0;
#elif !defined(CUBE_HOST)
    return 0;
#endif
    active = playback_hq = on;
    return 1;
}

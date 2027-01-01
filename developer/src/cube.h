/* cube.h - streaming Adobe/Resolve .cube 3D LUT -> GX80 9x9x9 YCbCr table (same bytes as tools/cube2gx3.py except
 * +-1 LSB where the float reference lands on a rounding tie: integer maths here; emu.py checks this),
 * plus the SD-card listing of a:\LUTS\*.CUB through the firmware's directory API (map/fs-directory.md).
 * Pass dayFS, 19 Nov 2026. Freestanding: no libc, no floating point, no 64-bit division, no unaligned access.
 *
 * Output table format (lut3d.h): 729 x {Y, Cb, Cr}, 6 bit each, index (iy*9 + icb)*9 + icr = the 2187 bytes a .GX3
 * file holds after its 16-byte header. Feed it to lut3d_pack() exactly like a table read from a .GX3 file.
 *
 * Memory: everything lives in the caller's work buffer (CUBE_WORK_SIZE is enough for every N from 2 to 65);
 * stack use ~320 bytes in cube_convert (clang -fstack-usage: 240 + 44 + 28), 80 bytes + the firmware's ~2.5 KiB
 * inside cube_list.
 * Context: a task that may use the file system (NOVA's own task). Not reentrant (uses p_fopen's single stream).
 */
#ifndef CUBE_H
#define CUBE_H
#include "plat.h"

#define CUBE_TABLE_BYTES 2187u
#define CUBE_WORK_SIZE   0xD200u                /* 53.7 KB: need = 3036 + 12*N*N bytes (N = 65 -> 53736)      */
#define CUBE_WORK_NEED(n) (3036u + 12u * (u32)(n) * (u32)(n))
#define CUBE_FOLDERS     6
#define CUBE_NAME_LEN    22     /* DIR8 + separator + 8.3 file + NUL */
#define CUBE_PATH_LEN    (sizeof CUBE_DIR - 1 + CUBE_NAME_LEN)
#define CUBE_DIR         "a:\\LUTS\\"
#define CUBE_VLOG_LIFT   2

enum {                                          /* cube_convert / cube_list return codes (0 = ok)              */
    CUBE_OK = 0,
    CUBE_E_OPEN  = -1,                          /* p_fopen failed                                              */
    CUBE_E_READ  = -2,                          /* p_fread error                                               */
    CUBE_E_NOSIZE = -3,                         /* data before / without LUT_3D_SIZE                           */
    CUBE_E_SIZE  = -4,                          /* LUT_3D_SIZE outside 2..65                                   */
    CUBE_E_1D    = -5,                          /* LUT_1D_SIZE present (1D / shaper LUTs not supported)        */
    CUBE_E_COUNT = -6,                          /* number of data lines != N^3                                 */
    CUBE_E_WORK  = -7,                          /* work buffer too small for this N                            */
    CUBE_E_DOMAIN = -8,                         /* DOMAIN_MAX <= DOMAIN_MIN on some channel                     */
    CUBE_E_FS    = -9                           /* cube_list: volume not available / firmware error            */
};

/* Convert the .cube file at `path` (e.g. "a:\\LUTS\\PORTRA4.CUB") into `table` (CUBE_TABLE_BYTES).
 * clip = 0: cube2gx3.py default (out-of-gamut nodes get the LUT's delta), clip = 1: cube2gx3.py --clip.
 * clip | CUBE_VLOG_LIFT: the table is for NOVA's V-Log base (the V-Log record without its 12.5 % black lift): each node is
 * lifted first (Y' = 32 + 0.875 Y, chroma x 0.875, 8-bit units) and the cube sampled there, so T(node) = cube(lift(node)).
 * title: optional (may be 0), receives the TITLE "..." text, NUL-terminated, at most 31 chars.
 * work: 4-byte aligned, work_len >= CUBE_WORK_NEED(N) (CUBE_WORK_SIZE always suffices).
 * Returns CUBE_OK or a CUBE_E_* code; `table` is only valid on CUBE_OK. */
int cube_convert(const char *path, u8 *table, int clip, void *work, u32 work_len, char *title);

typedef struct { const char *path; u16 flags, max; u32 zero; void *cb; u32 user; } fs_find_spec;
#define FS_ENT_SIZE 0x80u

/* Firmware short names only. List root files, then one level of folders in
 * ASCII order. Each path is relative to CUBE_DIR. The firmware's array
 * fallback sees at most work_len / FS_ENT_SIZE entries per directory. */
int cube_list(char names[][CUBE_NAME_LEN], int max, void *work, u32 work_len);
int cube_compare(const char *a, const char *b);
void cube_path(char *dst, const char *name); /* dst has CUBE_PATH_LEN bytes */

/* Display name: name without extension, at most 8 chars + NUL (dst >= 9 bytes). */
void cube_display_name(char *dst, const char *name);

#endif

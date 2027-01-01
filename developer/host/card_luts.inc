/* Two synthetic .GX3 files with identical screen labels and different colors.
 * Only for offline menu replays. The simulator never opens a physical card. */
enum { LAB_GX3_BYTES = 16 + 2187 };
static int lab_gx3_mask;

static u8 *lab_gx3_file(const char *path)
{
    static u8 bytes[LAB_GX3_BYTES] = {'G','X','3','L',1,0,'T','w','i','n'};
    static const char *const paths[] = { "a:\\LUT01.GX3", "a:\\LUT02.GX3" };
    for (int i = 0; i < 2; ++i) {
        if (!(lab_gx3_mask & (1 << i))) continue;
        const char *a = path, *b = paths[i];
        while (*a && *a == *b) ++a, ++b;
        if (*a || *b) continue;
        bytes[4] = lab_gx3_mask & 8 ? 2 : 1;
        for (int j = 16; j < LAB_GX3_BYTES; ++j) bytes[j] = i ? 41 : lab_gx3_mask & 4 ? 29 : 17;
        if (lab_gx3_mask & 16) bytes[LAB_GX3_BYTES - 1] = 64;
        return bytes;
    }
    return 0;
}

static void lab_mount_gx3(int mask)
{
    extern volatile u32 nova_card_events;
    lab_gx3_mask = mask;
    p_poke8(0x01d78682u, 1); /* card-present flag in the simulated memory */
    ++nova_card_events;
}

/* Private GX80 settings slots. Include after write_verified in feat.c.
 * Only NOVA's task uses nova_scratch. No second settings buffer or heap.
 * Header: magic + version, sequence and body length, little endian.
 * Trailer: FNV-1a over the entire header and payload for accidental damage. */
static const char *const slots_path[2] = { "a:\\NVA80A.SAV", "a:\\NVA80B.SAV" };
enum { SLOT_HEADER = 12, SLOT_OVERHEAD = SLOT_HEADER + 4 };
static struct {
    u32 serial, card;
    int latest, owned, foreign, degraded;
} slots;
extern volatile u32 nova_card_events;
int cfg_redundant;

static void slots_reset(void)
{
    slots.serial = 0;
    slots.latest = -1;
    slots.card = nova_card_events;
    slots.owned = slots.foreign = slots.degraded = 0;
}

static u32 get_le32(const char *p)
{
    const u8 *b = (const u8 *)p;
    return b[0] | (u32)b[1] << 8 | (u32)b[2] << 16 | (u32)b[3] << 24;
}

static void put_le32(char *p, u32 v)
{
    for (int i = 0; i < 4; i++) p[i] = (char)(v >> (8 * i));
}

/* Return the body length, zero for absent and -1 for unusable. A file
 * with unknown magic/version must never be replaced or removed. */
static int slot_read(int k, u32 *serial)
{
    char *buf = nova_scratch;
    int n = p_file_read(slots_path[k], buf, NOVA_SCRATCH);
    if (n < 0) return 0;
    if (n < 4 || buf[0] != 'G' || buf[1] != 'X' || buf[2] != 'S' || buf[3] != 1) {
        slots.foreign |= 1 << k;
        return -1;
    }
    slots.owned |= 1 << k;
    if (n <= SLOT_OVERHEAD || n >= NOVA_SCRATCH ||
        get_le32(buf + 8) != (u32)(n - SLOT_OVERHEAD) ||
        get_le32(buf + n - 4) != fnv(buf, n - 4)) return -1;
    *serial = get_le32(buf + 4);
    buf[n - 4] = 0;
    return n - SLOT_OVERHEAD;
}

static int slot_write(char *buf, int n)
{
    if (slots.foreign || slots.card != nova_card_events || n + SLOT_OVERHEAD >= NOVA_SCRATCH)
        return -1;
    for (int i = n; i > 0; i--) buf[SLOT_HEADER + i - 1] = buf[i - 1];
    buf[0] = 'G'; buf[1] = 'X'; buf[2] = 'S'; buf[3] = 1;
    put_le32(buf + 8, (u32)n);
    /* Seed both slots on first use. Never touch the last verified one. */
    int count = slots.latest < 0 ? 2 : 1;
    for (int i = 0; i < count; ++i) {
        int k = slots.latest == 0 ? 1 : 0;
        put_le32(buf + 4, slots.serial + 1);
        put_le32(buf + SLOT_HEADER + n, fnv(buf, n + SLOT_HEADER));
        int r = write_verified(slots_path[k], buf, n + SLOT_OVERHEAD);
        if (r) { slots.degraded = 1; return r; }
        slots.owned |= 1 << k;
        slots.latest = k;
        ++slots.serial;
    }
    slots.degraded = 0;
    return 0;
}

/* Disable only after CFG has verified. Remove the older generation first.
 * A failed removal leaves the current generation recoverable. */
static int slots_remove(void)
{
    if (slots.owned && slots.card != nova_card_events) return -1;
    int last = slots.latest == 0 ? 0 : 1;
    for (int i = 0; i < 2; i++) {
        int k = i ? last : 1 - last;
        if (!(slots.owned & (1 << k))) continue;
        if (p_file_remove(slots_path[k])) return -1;
        slots.owned &= ~(1 << k);
    }
    slots.latest = -1;
    slots.serial = 0;
    slots.degraded = 0;
    return 0;
}

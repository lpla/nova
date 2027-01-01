/* Pool 3 policy shared by the camera and the synthetic diagnostic backend.
 * Only the NOVA task takes the menu lease. Never borrow for a probe. */
static void *lease_p;
volatile u32 nova_lease_stats[4];   /* granted, refused, released, last largest free block */

static void *lease_refuse(u32 bytes, u32 why)
{
    nova_lease_stats[1]++;
#ifdef NOVA_RAM
    ram_lease(bytes, why);
#else
    (void)bytes; (void)why;
#endif
    return 0;
}

void *p_lease(u32 size)
{
    const u32 reserve = 128u * 1024;
    u32 r[3] = {0, 0, 0};
    void *p = 0;
    if (lease_p) return lease_refuse(size, LEASE_BUSY);
    if (pool3_recording()) return lease_refuse(size, LEASE_REC);
    if (p_pool3(r)) return lease_refuse(size, LEASE_QUERY);
    nova_lease_stats[3] = r[2];
#ifdef NOVA_RAM
    /* The diagnostic harness also exercises arbitrary request sizes. */
    if (size > r[2] || r[2] - size < reserve) return lease_refuse(size, LEASE_SMALL);
#else
    if (r[2] < size + reserve) return lease_refuse(size, LEASE_SMALL);
#endif
    if (pool3_get(size, &p) || !p) return lease_refuse(size, LEASE_ALLOC);
    lease_p = p;
    nova_lease_stats[0]++;
#ifdef NOVA_RAM
    ram_lease(size, LEASE_OK);
#endif
    return p;
}

void p_unlease(void *p)
{
    if (!p || p != lease_p) return;
#ifdef NOVA_RAM
    int failed = pool3_release(p) != 0;
    ram_release(failed);
    /* Keep a failed return outstanding. A second allocation would mask a leak. */
    if (failed) return;
#else
    pool3_release(p);
#endif
    lease_p = 0;
    nova_lease_stats[2]++;
}

static void lease_forget(void) { lease_p = 0; } /* warm restart recreates the pools */

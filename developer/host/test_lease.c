/* Normal camera policy, without the RAM monitor or the simulator's malloc. */
#include <assert.h>
#include "../src/ramdiag.h"

static int failed, gets_count, returns_count;
static u32 token;

static int pool3_recording(void) { return 0; }
int p_pool3(u32 r[3]) { r[1] = r[2] = 294224; return 0; }

static int pool3_get(u32 bytes, void **p)
{
    assert(bytes == 96000);
    ++gets_count;
    *p = &token;
    return 0;
}

static int pool3_release(void *p)
{
    assert(p == &token);
    ++returns_count;
    return failed;
}

#include "../src/lease.inc"

int main(void)
{
    void *first = p_lease(96000);
    assert(first == &token);
    p_unlease(&gets_count);
    assert(!returns_count);
    failed = -1;
    p_unlease(first);
    assert(returns_count == 1);
    /* A second shelf must fall back, even if the pool still looks large. */
    void *second = p_lease(96000);
    assert(!second && gets_count == 1);
    assert(nova_lease_stats[1] == 1 && nova_lease_stats[2] == 0);

    lease_forget(); /* only after the pools have been recreated */
    failed = 0;
    void *third = p_lease(96000);
    assert(third == &token && gets_count == 2);
    p_unlease(third);
    p_unlease(third);
    assert(returns_count == 2 && nova_lease_stats[2] == 1);
    assert(p_lease(96000) == &token);
    p_unlease(&token);
    return 0;
}

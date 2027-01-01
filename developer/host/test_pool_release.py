"""Exercise fw.c's pool return policy with an injected rel_mpl error. No camera."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
src = (ROOT / "src/fw.c").read_text()
start = src.index("static void *lease_p;")
end = src.index("#ifdef NOVA_TEST", start)

# Keep mock call arguments pointer-sized so the host can exercise p_lease too.
MOCK = r"""
#include <assert.h>
#include <stdint.h>
typedef uintptr_t u32;
static int failed, gets_count, returns_count;
static int token;
static int st_recording(void) { return 0; }
static int p_call(u32 fn, u32 pool, u32 a, u32 b, u32 c)
{
    assert(pool == 3 && !c);
    switch (fn) {
    case 0x33c69: ((u32 *)a)[2] = 294224; return 0;
    case 0x2ea1d:
        assert(a == 96000);
        *(void **)b = &token;
        ++gets_count;
        return 0;
    case 0x2f245:
        assert((void *)a == &token);
        ++returns_count;
        return failed;
    default: assert(0); return -1;
    }
}
"""

TEST = r"""
int main(void)
{
    void *p = p_lease(96000);
    assert(p == &token && gets_count == 1);
    p_unlease(0);
    p_unlease(&failed);
    assert(!returns_count);
    failed = -1;
    p_unlease(p);
    assert(returns_count == 1 && nova_lease_stats[2] == 0);
    assert(lease_p == p && lease_n == 96000);
    assert(!p_lease(96000) && gets_count == 1);

    lease_forget();
    failed = 0;
    p = p_lease(96000);
    assert(p && gets_count == 2);
    p_unlease(p);
    p_unlease(p);
    assert(returns_count == 2 && nova_lease_stats[2] == 1);
    assert(!lease_p && !lease_n);
    return 0;
}
"""

with tempfile.TemporaryDirectory() as d:
    binary = Path(d) / "test-pool"
    subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
                    "-x", "c", "-", "-o", binary], input=MOCK + src[start:end] + TEST,
                   text=True, check=True)
    subprocess.run([binary], check=True)
print("Pool release tests passed")

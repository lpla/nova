/* Synthetic pool and GXCM header. Uses the camera's actual lease policy.
 * No firmware, host USB or camera I/O. Inputs are scenarios, never pointers. */
#include "../src/usbcam.h"
#include "../src/graindiag.h"
#include "../src/rolls.h"

ucam_hdr lab_header;
static u32 total = 280000, largest = 256000, held, faults;
static u32 ram_labels[24000];
static int bars = 3, shooting = 1;
/* Optional replay of one GX80 1.3 session with the 96,000-byte shelf.
 * The 8 extra bytes and post-release largest block are observations.
 * They do not describe the allocator for other request sizes. */
static int gx80_trace;
static void gx80_cold_pool(void)
{
    total = 294232;
    largest = 294224;
}

volatile ucam_hdr *ucam_ram_header(void) { return &lab_header; }
int p_plain_shooting(void) { return shooting; }
int p_battery_bars(void) { return bars; }
static int pool3_recording(void) { return p_recording(); }
int p_pool3(u32 r[3])
{
    if (faults & 1) return -1;
    u32 used = held + (gx80_trace && held == 96000 ? 8u : 0u);
    r[1] = total > used ? total - used : 0;
    r[2] = largest > used ? largest - used : 0;
    return 0;
}
static int pool3_get(u32 bytes, void **p)
{
    if (lab_low || faults & 2 || bytes > sizeof ram_labels || held) return -1;
    *p = ram_labels;
    held = bytes;
    return 0;
}
static int pool3_release(void *p)
{
    if ((faults & 4) || p != ram_labels) return -1;
    if (gx80_trace && held == 96000) largest = 198216;
    held = 0;
    return 0;
}
#include "../src/lease.inc"

static void ram_boot(void)
{
    p_memset(&lab_header, 0, sizeof lab_header);
    lab_header.magic = UCAM_MAGIC;
    lab_header.version = UCAM_VERSION;
    lab_header.hdr_size = UCAM_HDR_SIZE;
    lab_header.caps = UCAM_CAP_RAM | UCAM_CAP_GRAIN | UCAM_CAP_GRAIN_AREA;
    ram_reset();
}

/* One deterministic clock for native and bare-metal tests. 1 = stream,
 * 2 = keep-alive. Pool sizes are scenario inputs, not an estimate of
 * what a webcam costs on a GX80. */
int lab_ram(int op, u32 a, u32 b)
{
    switch (op) {
    case 0:
        now_ms += a;
        lab_header.now = p_ticks();
        lab_header.heartbeat++;
        lab_header.state = (b & 1) ? UCAM_ST_RUN : UCAM_ST_OFF;
        ucs = b & 1;
        if (b & 1) {
            lab_header.format = UCAM_FMT_MJPEG;
            if (!(b & 4)) lab_header.produced += 4;
        }
        if (b & 2) lab_header.host_alive++;
        menu_tick(now_ms);
        feat_tick(p_ticks(), menu_is_open());
        ram_poll(p_ticks());
        if (!menu_is_open()) can_lease(0);
        break;
    case 1: gx80_trace = 0; total = a; largest = b; break;
    case 2: faults = a; break;
    case 3: can_lease(a); break;
    case 4: nm_mock_recording = a; shooting = b; break;
    case 5: bars = (int)a; break;
    case 6: menu_key(a, a); break;
    case 7: ram_open(); break;
    case 8:
        menu_close(); lease_forget(); can_lease_forget(); held = 0; ram_reset();
        if (gx80_trace) gx80_cold_pool();
        break;
    case 9: lab_header.last_err = a; break;
    case 10: cfg.look = a; cfg.lut = b; break;
    case 11: (void)p_lease(a); break;
    case 12: cfg.lang = a; i18n_tick(); break;
    case 13: menu_open_classic(); break;
    case 14:
        if (held) return -1;
        gx80_trace = 1; gx80_cold_pool();
        break;
    case 15: {
        /* Count frame requests on a settled page. Keep polling independently,
         * just like fw.c. No claim about the physical cost of rendering. */
        if (!a) return !!menu_animating();
        if (a > 4096 || !b || b > 1000) return -1;
        u32 last = now_ms;
        int frames = 0;
        while (a--) {
            now_ms += b;
            lab_header.now = p_ticks();
            ram_poll(p_ticks());
            if (menu_animating() || now_ms - last >= 1000) {
                menu_tick(now_ms);
                last = now_ms;
                frames++;
            }
        }
        return frames;
    }
    case 16: grain_diag_open(); break;
    case 17: case 19:
        /* Synthetic two-band passes for the UI and transport. The firmware
         * test exercises the real decision instead of passing in a path. */
        if (a < GRAIN_LUMIX || a > GRAIN_NATIVE || b < 1 || b > 3) return -1;
        grain_diag_band(a, b, op == 17 ? 4592u * 3448u : 1920u * 1440u,
                        0, 10, 12, a == GRAIN_LUMIX ? 23 : 12);
        grain_diag_band(GRAIN_CONTINUE, b, 0, 1, 37, 42, a == GRAIN_LUMIX ? 56 : 42);
        break;
    case 18: grain_diag_reject(); break;
    case 20: lens_diag_open(); break;
    case 21: {
        static const lens_info samples[] = {{"", 0, 0}, {"SIM ZOOM", 12, 32}, {"SIM PRIME", 25, 25}};
        if (a > 2 || b > 3) return -1;
        p_memcpy(&sim_lens, &samples[a], sizeof sim_lens);
        sim_mode = sim_dial = b;
        break;
    }
    default: return -1;
    }
    return 0;
}

/* Optional GX80 RAM monitor. Included by menu.c to share the two existing
 * chart buffers with DISP. All transitions run on the NOVA task, never in
 * the JPEG callback or during a band redraw. */
#include "usbcam.h"

static union { ram_sample s; u32 words[32]; } monitor;
#define R monitor.s
static u32 phase_start, stream_start, keepalive, keepalive_at;
static int owns_preview;
/* Only the NOVA task updates the monitor. Latch changes until the next
 * menu frame, even when a second poll happens to read the same values. */
static int ram_redraw;

void ram_reset(void)
{
    volatile ucam_hdr *h = ucam_ram_header();
    if (h) { h->ram[31] = 0; h->grain[6] = 0; }
    grain_reset();
    u32 epoch = R.epoch + 1;
    p_memset(&monitor, 0, sizeof monitor);
    R.epoch = epoch;
    R.version = 1;
    owns_preview = 0;
    ram_redraw = 0;
}

void ram_lease(u32 bytes, u32 why)
{
    ram_redraw = 1;
    R.requested = bytes;
    R.lease_reason = why;
    if (why) R.refused++;
    else { R.leased = bytes; R.granted++; }
}

void ram_release(int failed)
{
    ram_redraw = 1;
    if (failed) R.release_errors++;
    else { R.released++; R.leased = 0; }
}

static int measuring(void) { return R.phase >= RAM_ARMED && R.phase <= RAM_OFF_A; }

static void phase(u32 next, u32 now)
{
    ram_redraw = 1;
    R.phase = next;
    R.phase_samples = R.phase_min = 0;
    phase_start = now;
}

static void restore_colour(void)
{
    if (owns_preview) feat_end_preview(0);
    owns_preview = 0;
}

static void ram_abort(u32 why)
{
    if (!measuring()) return;
    restore_colour();
    R.reason = why;
    phase(RAM_ABORT, p_ticks());
}

static int ram_key(u32 k)
{
    ram_redraw = 1;
    if (measuring()) { ram_abort(RAM_CANCEL); return 1; }
    if (k != K_MENU) return 1;
    volatile ucam_hdr *h = ucam_ram_header();
    if (!h || h->state != UCAM_ST_OFF || cfg.look || cfg.lut || feat_preview_active() ||
        !cfg.look_strength || !ui_lut_strength || feat_ram_lut() > n_luts) {
        R.reason = RAM_COLOUR;
        return 1;
    }
    if (!(R.flags & RAM_VALID) || p_battery_bars() < 2 || R.release_errors) {
        R.reason = p_battery_bars() < 2 ? RAM_POWER : RAM_MODE;
        return 1;
    }
    R.reason = 0;
    keepalive = h->host_alive;
    phase(RAM_ARMED, p_ticks());
    return 1;
}

static void ram_row(int x, int y, const char *label, u32 value, int valid)
{
    char b[16];
    if (valid) fmt_int(b, (int)value);
    g_textb(&F_SM, x, y, label, C_TEXT2, 0);
    g_textb_r(&F_MDB, x + 554, y, valid ? b : "-", C_TEXT, 0);
}

static void ram_draw(int x, int y, int w, int h, u32 t)
{
    (void)h; (void)t;
    int es = i18n_lang() == LANG_ES;
    x += 38; y += 46;
    g_textb(&F_MDB, x, y, es ? "RAM   /   Grupo 3   (bytes)" : "RAM   /   Pool 3   (bytes)", C_ACCENT, 0);
    ram_row(x, y+48, es ? "Libre" : "Free", R.free_bytes, R.flags & RAM_VALID);
    ram_row(x, y+88, es ? "Mayor bloque" : "Largest block", R.largest, R.flags & RAM_VALID);
    ram_row(x, y+128, es ? "Bloque mínimo" : "Minimum largest block", R.min_largest, R.samples);
    ram_row(x, y+168, es ? "Reserva de NOVA" : "NOVA lease", R.leased, 1);
    ram_row(x, y+208, es ? "Rechazos" : "Refused", R.refused, 1);
    const char *msg = R.reason == RAM_COLOUR ? (es ? "Revisa película, LUT y webcam" : "Check film, LUT and webcam")
        : R.reason == RAM_POWER ? (es ? "Batería insuficiente" : "Insufficient battery")
        : R.reason ? (es ? "Prueba cancelada. Revisa el informe" : "Test cancelled. Check report")
        : R.phase == RAM_ARMED ? (es ? "Esperando al Mac  /  Fn2 cancela" : "Waiting for host  /  Fn2 cancels")
        : R.phase == RAM_STOP ? (es ? "Esperando parada USB" : "Waiting for USB stop")
        : measuring() ? (R.phase < RAM_STOP ? "USB ON   /   Fn2" : "USB OFF   /   Fn2")
        : (es ? "SET   Preparar prueba USB de color" : "SET   Arm USB colour test");
    g_textb_fit(&F_SM, x, y+270, msg, C_ACCENT, 0, w-76);
    if (measuring() && R.phase != RAM_ARMED && R.phase != RAM_STOP) {
        const char *colour = feat_preview_original() ? "A" : cfg.lut ? "Vivid + LUT" : cfg.look ? "Vivid" : "Base";
        g_textb_r(&F_MDB, x + 554, y+270, colour, C_TEXT, 0);
    }
}

void ram_open(void)
{
    R.reason = 0;
    phase(RAM_IDLE, p_ticks());
    menu_run_app(ram_draw, ram_key);
}

static int ram_page(void)
{
    return g_open && stk[sp].scr == SC_APP && app_draw == ram_draw;
}

/* A built-in tone record and a resident LUT make this independent of the
 * card pack. Reuse the normal preview save/restore path, never commit it. */
static int ram_film(void)
{
    for (int i = 0; i < n_looks; i++) {
        const char *s = looks[i].name, *name = "Vivid";
        while (*name && *s == *name) { s++; name++; }
        if (*name || *s || looks[i].lut >= 0) continue;
        dt_tab_key = -1; dt_tab_ok = 0; lp_idx = -2; lp_ok = 0;
        owns_preview = feat_preview_film(i+1, dt_tab, lp_tab);
        return owns_preview;
    }
    return 0;
}

static void ram_step(volatile ucam_hdr *h, u32 now)
{
    u32 age = now - phase_start;
    if (!ram_page()) { ram_abort(RAM_CANCEL); return; }
    if ((int)R.battery < 2) { ram_abort(RAM_POWER); return; }
    if (R.phase == RAM_ARMED) {
        if (age >= 300000u) { ram_abort(RAM_TIMEOUT); return; }
        if (h->state == UCAM_ST_OFF) return;
        if (h->state != UCAM_ST_RUN || h->format != UCAM_FMT_MJPEG || h->last_err) {
            ram_abort(RAM_USB); return;
        }
        /* Require fresh encoder output and a live PC before any preview. */
        if (!h->produced || !h->host_alive || h->host_alive == keepalive) return;
        stream_start = keepalive_at = now;
        keepalive = h->host_alive;
        phase(RAM_ON, now);
        return;
    }
    if (now - stream_start > 30000u || age > 6500u) { ram_abort(RAM_TIMEOUT); return; }
    if (h->last_err) { ram_abort(RAM_USB); return; }
    if (R.phase == RAM_STOP) {
        if (h->state == UCAM_ST_OFF) phase(RAM_OFF, now);
        return;
    }
    if (R.phase < RAM_STOP) {
        if (h->host_alive != keepalive) { keepalive = h->host_alive; keepalive_at = now; }
        if (h->state != UCAM_ST_RUN || now - keepalive_at > 5000u) { ram_abort(RAM_USB); return; }
    } else if (h->state != UCAM_ST_OFF) { ram_abort(RAM_USB); return; }
    if (age < 1500u) return;
    switch (R.phase) {
    case RAM_ON: case RAM_OFF:
        if (!ram_film()) { ram_abort(RAM_COLOUR); return; }
        break;
    case RAM_ON_FILM: case RAM_OFF_FILM:
        if (!feat_try_lut(feat_ram_lut())) { ram_abort(RAM_COLOUR); return; }
        break;
    case RAM_ON_BOTH: case RAM_OFF_BOTH:
        feat_compare_preview();
        break;
    case RAM_ON_A: case RAM_OFF_A:
        restore_colour();
        break;
    }
    phase(R.phase + 1, now);
    if (R.phase == RAM_DONE) menu_close();   /* let the usual close path release the lease */
}

static void barrier(void)
{
#ifdef __arm__
    __asm__ volatile("dmb" ::: "memory");
#endif
}

static void ram_publish(volatile ucam_hdr *h)
{
    /* Invalidate the trailing marker first. A DMA read straddling a
     * publication must not accept a mixture of two observations. */
    if (!++R.seq) R.seq = 1;
    h->ram[31] = 0;
    h->grain[6] = 0;
    barrier();
    h->ram[0] = R.seq;
    for (unsigned i = 1; i < 31; i++) h->ram[i] = monitor.words[i];
    grain_publish(h->grain, R.seq);
    barrier();
    h->ram[31] = R.seq;
}

void ram_poll(u32 now)
{
    if (R.seq && now - R.tick < 250u) return;
    volatile ucam_hdr *h = ucam_ram_header();
    if (!h) return;
    R.tick = now;
    R.battery = (u32)p_battery_bars();
    int rec = p_recording();
    int live = !rec && p_plain_shooting() && p_arena_free();
    if (g_open && stk[sp].scr == SC_APP && app_draw == lens_draw)
        lens_sample(now, live && h->state == UCAM_ST_OFF);
    u32 r[3] = {0, 0, 0};
    int valid = 0;
    if (!live) ram_abort(RAM_MODE);
    else if (p_pool3(r) || r[2] > r[1]) { R.query_errors++; ram_abort(RAM_QUERY); }
    else valid = 1;
    /* A new minimum also changes the current largest block or validity.
     * Sequence numbers and MJPEG counters never appear on this page. */
    if (valid != !!(R.flags & RAM_VALID) ||
        (valid && (R.free_bytes != r[1] || R.largest != r[2])) ||
        R.film != cfg.look || R.lut != cfg.lut) ram_redraw = 1;
    R.flags = (rec ? RAM_REC : 0) | (live ? RAM_LIVE : 0);
    R.free_bytes = R.largest = 0;
    if (valid) {
        R.flags |= RAM_VALID;
        R.free_bytes = r[1]; R.largest = r[2];
        if (!R.samples || r[1] < R.min_free) R.min_free = r[1];
        if (!R.samples || r[2] < R.min_largest) R.min_largest = r[2];
        R.samples++;
        if (!R.phase_samples || r[2] < R.phase_min) R.phase_min = r[2];
        R.phase_samples++;
    }
    if (menu_is_open()) R.flags |= RAM_MENU;
    if (ram_page()) R.flags |= RAM_PAGE;
    if (can_compact()) R.flags |= RAM_COMPACT;
    if (feat_preview_active()) R.flags |= RAM_PREVIEW;
    if (feat_preview_original()) R.flags |= RAM_ORIGINAL;
    R.film = cfg.look; R.lut = cfg.lut;
    R.camera = h->state; R.produced = h->produced; R.dropped = h->dropped;
    R.too_big = h->too_big; R.last_err = h->last_err; R.stalls = h->st_count;
    ram_publish(h);
    /* Change phase after the observation. The next sample belongs entirely
     * to the new colour state, including its pool measurement. */
    if (measuring()) ram_step(h, now);
}
#undef R

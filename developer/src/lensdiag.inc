/* Read-only GX80 1.3 field check. The diagnostic task keeps separate copies
 * for the open panel and the last closed-menu sample. Never call roll_poll
 * here or pass these samples to the colour engine, the card or USB. */
#include "boot.h"
#ifndef CUBE_HOST
#if NOVA_FW != 13
#error Lens diagnostic requires the rewritten GX80 1.3 tree
#endif
#include "gx80_state.h"
#endif

enum { D13_OK, D13_NO_LENS, D13_BLOCK, D13_CHANGE, D13_NAME, D13_RANGE, D13_PAUSE };
typedef struct {
    u32 tick, count, reason, mode, dial, cam, drive, length;
    lens_info lens;
} lens_reading;
static lens_reading d13_state;
static void lens_draw(int x, int y, int w, int h, u32 t);
static struct {
    lens_reading last;
    u32 valid, paused, rejected;
} d13_background __attribute__((used)); /* Linked-image test reads this exact layout. */
static int lens_redraw, lens_history, lens_gap, shutter_hold;
static u32 shutter_time;

static void lens_reset(void)
{
    p_memset(&d13_background, 0, sizeof d13_background);
    p_memset(&d13_state, 0, sizeof d13_state);
    lens_history = lens_gap = shutter_hold = 0;
}

/* Observe shutter input on every task tick, even between two samples.
 * The four-second hold matches NOVA's post-shutter write guard. */
static void lens_input(u32 now)
{
    if (nova_raw_keys() & 3) {
        shutter_hold = 1;
        shutter_time = now;
    } else if (shutter_hold && now - shutter_time >= 4000u) {
        shutter_hold = 0;
    }
    if (menu_is_open()) lens_gap = 1;
}

static int lens_mode_ok(const lens_reading *r)
{
    return r->dial == r->mode && (r->mode == 11 || r->mode == 16);
}

static int lens_name_copy(lens_reading *r, const volatile u8 *name)
{
    int seen = 0;
    for (unsigned i = 0; i < MODEL_MAX; i++) {
        unsigned c = name[i];
        if (!c) { r->length = i; return seen; }
        if (c < 32 || c > 126) return 0;
        if (c != ' ') seen = 1;
        r->lens.name[i] = (char)c;
    }
    return 0;  /* No terminator within the model field. */
}

static unsigned lens_read(lens_reading *r, int live, int background)
{
    if (!live || (nova_raw_keys() & 3)) return D13_PAUSE;
#ifdef CUBE_HOST
    if (!sim_ready) return D13_PAUSE;
    r->mode = sim_mode == 1 ? 11 : sim_mode == 2 ? 16 : sim_mode;
    r->dial = sim_dial == 1 ? 11 : sim_dial == 2 ? 16 : sim_dial;
    r->cam = 1;
    if (background && !lens_mode_ok(r)) return D13_PAUSE;
    if (!sim_lens.name[0]) return D13_NO_LENS;
    if (!lens_name_copy(r, (const u8 *)sim_lens.name)) return D13_NAME;
    r->lens.wide = sim_lens.wide;
    r->lens.tele = sim_lens.tele;
#else
    r->mode = st_mode();
    r->dial = st_mode_dial();  /* last event, not necessarily the current mode */
    r->cam = st_cam_mode();
    r->drive = st_drive_raw();
    if (r->cam != 1 || r->drive == 13 || st_recording() ||
        !st_card_present() || st_card_busy()) return D13_PAUSE;
    if (background && !lens_mode_ok(r)) return D13_PAUSE;
    if (!st_lens_attached()) return D13_NO_LENS;

    /* Check the live reference before computing any field address. Only the
     * exact block verified on GX80 1.3 is known. See docs/gx80/lens.md. */
    const u32 base = st_lens_block();
    if (base != NOVA_D13_LENS_BLOCK) return D13_BLOCK;
    if (!lens_name_copy(r, (const volatile u8 *)(base + 10u))) return D13_NAME;
    r->lens.wide = ST_R16(base + 48u);
    r->lens.tele = ST_R16(base + 50u);
    if (!st_lens_attached() || st_lens_block() != base ||
        r->mode != (u32)st_mode() || r->dial != (u32)st_mode_dial() ||
        r->cam != (u32)st_cam_mode() || r->drive != (u32)st_drive_raw()) return D13_CHANGE;
    if (st_recording() || !st_card_present() || st_card_busy() ||
        (nova_raw_keys() & 3)) return D13_PAUSE;
#endif
    if (r->lens.wide < 1 || r->lens.wide > r->lens.tele || r->lens.tele > 2000)
        return D13_RANGE;
    return D13_OK;
}

static int lens_same(const lens_reading *a, const lens_reading *b)
{
    if (a->reason != b->reason || a->mode != b->mode || a->dial != b->dial ||
        a->cam != b->cam || a->drive != b->drive || a->length != b->length ||
        a->lens.wide != b->lens.wide || a->lens.tele != b->lens.tele) return 0;
    for (unsigned i = 0; i < a->length; i++)
        if (a->lens.name[i] != b->lens.name[i]) return 0;
    return 1;
}

static void lens_sample(u32 now, int live, int background)
{
    lens_reading *prev = background ? &d13_background.last : &d13_state;
    lens_reading next;
    p_memset(&next, 0, sizeof next);
    next.tick = now;
    next.reason = lens_read(&next, live, background);
    if (next.reason) {
        next.length = 0;
        p_memset(&next.lens, 0, sizeof next.lens);
    }
    int same = lens_same(prev, &next);
    if (!next.reason) {
        next.count = 1;
        if (same && now - prev->tick <= (background ? 450u : 1500u) &&
            !(background && lens_gap))
            next.count = prev->count < 4 ? prev->count + 1 : 4;
    }
    if (background) {
        lens_gap = 0;
        if (!next.reason) d13_background.valid++;
        else if (next.reason == D13_PAUSE) d13_background.paused++;
        else d13_background.rejected++;
    } else if (!same || prev->count != next.count) lens_redraw = 1;
    p_memcpy(prev, &next, sizeof next);
}

static void lens_poll(u32 now, int live)
{
    extern int nova_fs_ok(void);
    if (menu_is_open()) {
        if (g_open && stk[sp].scr == SC_APP && app_draw == lens_draw && !lens_history)
            lens_sample(now, live, 0);
        return;
    }
    /* A long MENU press must not replace the previous snapshot on entry. */
    if (!nova_running() || s9_native_active() || (nova_raw_keys() & ~3u)) {
        lens_gap = 1;
        return;
    }
    lens_sample(now, live && !shutter_hold && nova_fs_ok(), 1);
}

static int lens_key(u32 k)
{
    if (k & (K_LEFT | K_RIGHT)) {
        lens_history = !!(k & K_RIGHT);
        if (!lens_history) p_memset(&d13_state, 0, sizeof d13_state);
        lens_redraw = 1;
    }
    return 1;
}

static const char *lens_status(const lens_reading *r, int es)
{
    switch (r->reason) {
    case D13_NO_LENS: return es ? "Sin objetivo" : "No lens";
    case D13_BLOCK:   return es ? "Ref. desconocida" : "Unknown reference";
    case D13_CHANGE:  return es ? "Cambio detectado" : "Changed";
    case D13_NAME:    return es ? "Nombre no válido" : "Invalid name";
    case D13_RANGE:   return es ? "Rango no válido" : "Invalid range";
    case D13_PAUSE:   return es ? "En pausa" : "Paused";
    default:          return r->count == 4 ? (es ? "Estable" : "Stable") :
                                             (es ? "Leyendo" : "Reading");
    }
}

static void lens_draw(int x, int y, int w, int h, u32 t)
{
    (void)t;
    int es = i18n_lang() == LANG_ES;
    const lens_reading *r = lens_history ? &d13_background.last : &d13_state;
    char b[MODEL_MAX + 4];
    x += 22; y += 30; w -= 44;
    const char *title = lens_history ? (es ? "D13 / Fondo" : "D13 / Background")
                                     : (es ? "Objetivo D13" : "Lens D13");
    int empty = lens_history && !r->count && !r->reason;
    g_textb(&F_MDB, x, y, title, C_ACCENT, 0);
    g_textb_r(&F_MDB, x + w - 60, y, empty ? (es ? "Sin muestras" : "No samples")
                                             : lens_status(r, es), C_TEXT, 0);
    fmt_int(b, r->count);
    s_cat(b, "/4");
    g_textb_r(&F_MDB, x + w, y, b, C_ACCENT, 0);
    g_line(x, y + 20, x + w, y + 20, 1, C_LINE);
    if (r->count) {
        b[0] = '['; b[1] = 0;
        s_cat(s_cat(b, r->lens.name), "]");
        const font *f = g_textb_w(&F_MDB, b, 0) <= w ? &F_MDB : &F_SM;
        g_textb_fit(f, x, y + 68, b, C_TEXT, 0, w);
        fmt_int(b, r->lens.wide);
        fmt_int(s_cat(b, " - "), r->lens.tele);
        s_cat(b, " mm");
        g_textb(&F_MDB, x, y + 112, b, C_TEXT, 0);
        fmt_int(b, r->length);
        s_cat(b, " bytes");
        g_textb_r(&F_SM, x + w, y + 112, b, C_TEXT2, 0);
    } else {
        g_textb(&F_MD, x, y + 85, es ? "Sin identificación" : "No identification", C_TEXT2, 0);
    }
    g_line(x, y + 138, x + w, y + 138, 1, C_LINE);
    const char *labels[] = { "Dial", es ? "Modo" : "Mode", es ? "Cámara" : "Camera",
                             es ? "Disparo" : "Drive" };
    u32 codes[] = { r->dial, r->mode, r->cam, r->drive };
    for (int i = 0; i < 4; i++) {
        int cx = x + w * (2 * i + 1) / 8;
        g_textb_c(&F_SM, cx, y + 178, labels[i], C_TEXT2, 0);
        fmt_int(b, (int)codes[i]);
        g_textb_c(&F_MDB, cx, y + 215, r->reason == D13_PAUSE || (!r->count && !r->reason)
                  ? "-" : b, C_TEXT, 0);
    }
    int bottom = y + h - 53;
    if (!lens_history) {
        g_textb_fit(&F_SM, x, bottom, es ? "Derecha   Última lectura con menú cerrado" :
                    "Right   Last reading with menu closed", C_TEXT2, 0, w);
    } else {
        g_textb(&F_SM, x, bottom, es ? "Izq.   Volver" : "Left   Back", C_TEXT2, 0);
        const char *labels[] = {"OK", es ? "Pausa" : "Paused", es ? "Error" : "Rejected"};
        u32 totals[] = {d13_background.valid, d13_background.paused, d13_background.rejected};
        for (int i = 0; i < 3; i++) {
            b[0] = 0;
            fmt_int(s_cat(s_cat(b, labels[i]), " "), (int)totals[i]);
            g_textb_fit(&F_SM, x + (i + 1) * w / 4, bottom, b, C_TEXT2, 0, w / 4 - 4);
        }
    }
}

void lens_diag_open(void)
{
    p_memset(&d13_state, 0, sizeof d13_state);
    lens_history = 0;
    lens_redraw = 1;
    menu_run_app(lens_draw, lens_key);
}

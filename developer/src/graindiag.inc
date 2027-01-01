/* Included by menu.c in the RAM profile only. No allocation, I/O, waiting
 * or display work on the image path. One producer (stills worker), one
 * reader (NOVA task). Only completed shots get a session number. */
#include "graindiag.h"

typedef struct {
    u32 id, info;  /* path in bits 0..7, strength 8..9, band count 16..31 */
    u32 span, work, extra;
} grain_shot;

static grain_shot grain_history[GRAIN_KEEP];
static u32 grain_latest, grain_flags;
static struct grain_accumulator { u32 start, info, work, extra; } pending_grain;
static u32 grain_cursor, grain_sent;

static u32 grain_load(const u32 *p) { return __atomic_load_n(p, __ATOMIC_RELAXED); }
static void grain_store(u32 *p, u32 v) { __atomic_store_n(p, v, __ATOMIC_RELAXED); }

/* Called by ram_reset during bring-up, before the still worker is in use.
 * Old slots are unreachable until overwritten, even on a warm restart. */
static void grain_reset(void)
{
    grain_store(&grain_latest, 0);
    grain_store(&grain_flags, 0);
    pending_grain.info = 0;
    grain_cursor = grain_sent = 0;
}

void grain_diag_reject(void)
{
    pending_grain.info = 0;
    grain_store(&grain_flags, GRAIN_LOST);
}

void grain_diag_band(u32 path, u32 level, int last, u32 enter, u32 blended, u32 end)
{
    struct grain_accumulator *p = &pending_grain;
    if (path) {
        if (p->info) grain_diag_reject();  /* previous geometry ended early */
        grain_store(&grain_flags, grain_load(&grain_flags) | GRAIN_BUSY);
        p->start = enter;
        p->info = path | (level << 8);
        p->work = p->extra = 0;
    }
    if (!p->info || ((p->info >> 8) & 3) != level) { grain_diag_reject(); return; }
    p->info += 1u << 16;
    p->work += end - enter;
    if ((p->info & 255) == GRAIN_LUMIX) p->extra += end - blended;
    if (!last) return;
    u32 span = end - p->start;
    if (p->extra > p->work || p->work > span) { grain_diag_reject(); return; }

    /* Invalidate the slot before reusing it. All shared words are atomic,
     * so even a reader overtaken by a full ring can safely discard a copy. */
    u32 id = grain_load(&grain_latest) + 1;
    if (!id) id = 1;
    grain_shot *slot = &grain_history[(id - 1) % GRAIN_KEEP];
    grain_store(&slot->id, 0);
    __atomic_thread_fence(__ATOMIC_RELEASE);
    grain_store(&slot->info, p->info);
    grain_store(&slot->span, span);
    grain_store(&slot->work, p->work);
    grain_store(&slot->extra, p->extra);
    __atomic_store_n(&slot->id, id, __ATOMIC_RELEASE);
    p->info = 0;
    __atomic_store_n(&grain_latest, id, __ATOMIC_RELEASE);
    grain_store(&grain_flags, grain_load(&grain_flags) & ~GRAIN_BUSY);
}

static int grain_read(u32 id, grain_shot *out)
{
    const grain_shot *slot = &grain_history[(id - 1) % GRAIN_KEEP];
    if (__atomic_load_n(&slot->id, __ATOMIC_ACQUIRE) != id) return 0;
    out->id = id;
    out->info = grain_load(&slot->info);
    out->span = grain_load(&slot->span);
    out->work = grain_load(&slot->work);
    out->extra = grain_load(&slot->extra);
    __atomic_thread_fence(__ATOMIC_ACQUIRE);
    return grain_load(&slot->id) == id;
}

/* Replay the retained history, newest first, in the spare GXCM words.
 * The next poll starts over when the producer publishes a new shot. */
static void grain_publish(volatile u32 *dst, u32 seq)
{
    u32 latest = __atomic_load_n(&grain_latest, __ATOMIC_ACQUIRE);
    if (!grain_cursor || grain_cursor > latest || latest - grain_cursor >= GRAIN_KEEP ||
        grain_sent != latest) grain_cursor = latest;
    grain_shot s;
    if (!grain_cursor) p_memset(&s, 0, sizeof s);
    else if (!grain_read(grain_cursor, &s)) return;
    dst[0] = latest;
    dst[1] = s.id;
    dst[2] = s.info | grain_load(&grain_flags);
    dst[3] = s.span;
    dst[4] = s.work;
    dst[5] = s.extra;
    __atomic_thread_fence(__ATOMIC_RELEASE);
    dst[6] = seq;
    grain_sent = latest;
    if (grain_cursor) grain_cursor--;
}

/* Snapshot once per menu frame, never halfway down the LCD. Navigation
 * changes only a viewport offset, never the history or any setting. */
enum { GRAIN_ROWS = 6 };
static grain_shot grain_rows[GRAIN_ROWS];
static u32 grain_offset, grain_top, grain_status, grain_count;

static void grain_refresh(void)
{
    grain_top = __atomic_load_n(&grain_latest, __ATOMIC_ACQUIRE);
    grain_status = grain_load(&grain_flags);
    if (grain_offset >= grain_top) grain_offset = 0;
    grain_count = 0;
    for (u32 i = grain_offset; i < GRAIN_KEEP && i < grain_top && grain_count < GRAIN_ROWS; i++) {
        if (!grain_read(grain_top - i, &grain_rows[grain_count])) break;
        grain_count++;
    }
}

static int grain_dirty(void)
{
    return grain_top != grain_load(&grain_latest) || grain_status != grain_load(&grain_flags);
}

static int grain_key(u32 k)
{
    if (k & (K_LEFT | K_DOWN)) {
        if (grain_offset + GRAIN_ROWS < grain_top && grain_offset + GRAIN_ROWS < GRAIN_KEEP)
            grain_offset++;
    } else if ((k & (K_RIGHT | K_UP)) && grain_offset) grain_offset--;
    return 1;
}

static void grain_number(int x, int y, u32 v)
{
    char b[16];
    if (v <= 999999) fmt_int(b, (int)v);
    g_textb_r(&F_MDB, x, y, v <= 999999 ? b : ">999999", C_TEXT, 0);
}

static void grain_draw(int x, int y, int w, int h, u32 t)
{
    (void)t;
    int es = i18n_lang() == LANG_ES;
    const char *state = grain_status & GRAIN_LOST ? (es ? "Registro incompleto" : "Incomplete log") :
                        grain_status & GRAIN_BUSY ? (es ? "Procesando..." : "Processing...") :
                        (es ? "Solo Lumix   /   ms" : "Lumix only   /   ms");
    x += 22; y += 30;
    g_textb(&F_MDB, x, y, es ? "Tiempos de grano" : "Grain timing", C_ACCENT, 0);
    g_textb_r(&F_SM, x + w - 44, y, state, grain_status & GRAIN_LOST ? C_RED : C_TEXT2, 0);
    if (!grain_count) {
        g_textb(&F_MDB, x, y + 120, es ? "Sin fotos medidas" : "No measured shots", C_TEXT, 0);
        g_textb_fit(&F_SM, x, y + 158, es ? "Elige Lumix y activa Grano (fotos) antes de disparar." :
                    "Choose Lumix and enable Grain (photos) before shooting.", C_TEXT2, 0, w - 44);
        return;
    }
    y += 40;
    g_textb_r(&F_SM, x + 70, y, es ? "Foto" : "Shot", C_TEXT2, 0);
    g_textb(&F_SM, x + 94, y, es ? "Resultado" : "Result", C_TEXT2, 0);
    g_textb(&F_SM, x + 271, y, es ? "Nivel" : "Level", C_TEXT2, 0);
    g_textb_r(&F_SM, x + 434, y, es ? "Tramo" : "Span", C_TEXT2, 0);
    g_textb_r(&F_SM, x + 530, y, es ? "Trabajo" : "Work", C_TEXT2, 0);
    g_textb_r(&F_SM, x + 626, y, "Extra", C_TEXT2, 0);
    for (u32 i = 0; i < grain_count; i++) {
        const grain_shot *s = &grain_rows[i];
        u32 path = s->info & 255, level = (s->info >> 8) & 3;
        const char *result = path == GRAIN_LUMIX ? "Lumix" :
            path == GRAIN_QUEUE ? (es ? "Rough / cola" : "Rough / queue") :
            path == GRAIN_HOLD ? (es ? "Rough / espera" : "Rough / hold") : (es ? "Nativo" : "Native");
        const char *strength = path == GRAIN_NATIVE ? "-" : level == 1 ? (es ? "Bajo" : "Low") :
            level == 2 ? (es ? "Estándar" : "Standard") : (es ? "Alto" : "High");
        int row = y + 34 + i * 36;
        grain_number(x + 70, row, s->id);
        g_textb(&F_MDB, x + 94, row, result, path == GRAIN_QUEUE || path == GRAIN_HOLD ? C_ACCENT : C_TEXT, 0);
        g_textb(&F_SM, x + 271, row, strength, C_TEXT2, 0);
        grain_number(x + 434, row, s->span);
        grain_number(x + 530, row, s->work);
        grain_number(x + 626, row, s->extra);
    }
    const char *hint = grain_top > GRAIN_ROWS ?
        (es ? "<  Anteriores       >  Recientes" : "<  Older       >  Newer") :
        (es ? "Más reciente arriba" : "Newest first");
    g_textb(&F_SM, x, y + h - 88, hint, C_TEXT2, 0);
    if (grain_top > GRAIN_KEEP)
        g_textb_r(&F_SM, x + 626, y + h - 88, es ? "Últimas 16" : "Last 16", C_ACCENT, 0);
}

void grain_diag_open(void)
{
    grain_offset = 0;
    grain_refresh();
    menu_run_app(grain_draw, grain_key);
}

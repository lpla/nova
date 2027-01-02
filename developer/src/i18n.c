/* i18n.c -- NOVA's languages (phase 4).
 *
 * Strings: NOVA keeps its English text in the code (the fallback: no file = English). The id of a string is the 32-bit
 * FNV-1a hash of its English UTF-8 bytes (gen/mkstrings.py computes the same). tr(english) hashes the text it is about to
 * draw and looks the id up in the current language's table; gfx.c and s9menu.c call it in every text primitive, so item
 * tables, choices, titles, toasts and help lines need no changes. A string that is not in the table (numbers, film names,
 * file names, a text changed since it was translated) is drawn as it is.
 * Card file a:\NOVALANG.BIN (gen/mklang.py from lang/<code>.txt): a directory and one block per language; only the block of
 * the current language is read, into the free RAM between NOVA's image and the restart journal (the payload build
 * has ~48 KiB more there than NOVA.BIN). A block = the sorted id table + UTF-8 texts + glyph packs for the letters the
 * language needs that the built-in fonts do not have (Cyrillic, Greek), one pack per text font (FONTS[] order).
 * Language: cfg.lang 0 = follow the camera (its language byte 0x3c64e70, mapped in CAM[]), else LANGS[cfg.lang]. */
#include "i18n.h"
#include "feat.h"
#include "gfx.h"
#include "natmenu.h"
typedef struct { const char *code, *name, *ename; } lang_t;
/* fixed list: cfg.lang indexes it (stable in NOVA.CFG whatever the card file holds); 0 = Auto */
static const lang_t LANGS[] = { {"", "Auto (camera)", "Auto (camera)"}, {"en", "English", "English"}, {"it", "Italiano", "Italian"}, {"de", "Deutsch", "German"},
    {"fr", "Fran\xc3\xa7" "ais", "French"}, {"es", "Espa\xc3\xb1ol", "Spanish"}, {"pt", "Portugu\xc3\xaas", "Portuguese"}, {"nl", "Nederlands", "Dutch"},
    {"sv", "Svenska", "Swedish"}, {"da", "Dansk", "Danish"}, {"nb", "Norsk", "Norwegian"}, {"fi", "Suomi", "Finnish"}, {"pl", "Polski", "Polish"},
    {"cs", "\xc4\x8c" "e\xc5\xa1tina", "Czech"}, {"hu", "Magyar", "Hungarian"}, {"ro", "Rom\xc3\xa2n\xc4\x83", "Romanian"}, {"tr", "T\xc3\xbcrk\xc3\xa7" "e", "Turkish"},
    {"ru", "\xd0\xa0\xd1\x83\xd1\x81\xd1\x81\xd0\xba\xd0\xb8\xd0\xb9", "Russian"}, {"uk", "\xd0\xa3\xd0\xba\xd1\x80\xd0\xb0\xd1\x97\xd0\xbd\xd1\x81\xd1\x8c\xd0\xba\xd0\xb0", "Ukrainian"},
    {"el", "\xce\x95\xce\xbb\xce\xbb\xce\xb7\xce\xbd\xce\xb9\xce\xba\xce\xac", "Greek"} };
#define NL (int)(sizeof LANGS / sizeof LANGS[0])
/* camera language index (Setup > Language, 28 values; read from the firmware's string tables, see README) -> LANGS[] */
static const signed char CAM[28] = { 1, 1, 3, 4, 5, 2, 1, 1, 17, 12, 13, 14, 7, 1, 1, 16, 6, 6, 1, 1, 4, 11, 9, 8, 19, 1, 1, 15 };
/* 0 ja 1 en 2 de 3 fr 4 es 5 it 6/7 zh 8 ru 9 pl 10 cs 11 hu 12 nl 13 th 14 ko 15 tr 16 pt 17 pt-BR 18 ar 19 fa 20 fr-CA 21 fi
 * 22 da 23 sv 24 el 25 vi 26 hi 27 ro; no firmware language for Norwegian and Ukrainian (choose them by hand) */
static u32 fnv(const char *s) { u32 h = 0x811c9dc5u; while (*s) h = (h ^ (u8)*s++) * 0x01000193u; return h; }
typedef struct { u32 id, off; } ent_t;
typedef struct { u32 n, blob; const u16 *cp; const glyph *g; const u8 *data; } pack_t;
static const ent_t *ents; static u32 nents; static const char *pool; static pack_t packs[I18N_NFONTS];
static int loaded = 1;                                  /* LANGS index of what is in RAM: 1 = English (nothing loaded) */
static int want_last = -1; static u32 gen_no = 1;
volatile u32 i18n_stats[6];                             /* loads, load failures (no file / no block / too big), strings, arena bytes, block bytes, lookups */
int i18n_lang(void) { return loaded; }
u32 i18n_generation(void) { return gen_no; }
const char *tr(const char *en)
{
    if (!nents || !en || !*en) return en;
    u32 h = fnv(en), lo = 0, hi = nents;
    while (lo < hi) { u32 m = (lo + hi) >> 1; u32 v = ents[m].id; if (v == h) return pool + ents[m].off; if (v < h) lo = m + 1; else hi = m; }
    /* Lab-only strings absent from the stock NOVALANG.BIN. */
    if (loaded == 5) {
        static const char *const es[][2] = {
#ifdef NOVA_RAM
            {"RAM monitor", "Monitor de RAM"},
            {"Grain timing", "Tiempos de grano"},
            {"Lens D13", "Objetivo D13"},
            {"Read lens and mode without changing settings", "Consulta el objetivo y el modo sin cambiar ajustes"},
            {"Last 16 processing passes with Lumix grain requested", "Últimos 16 pases con grano Lumix solicitado"},
            {"Pool 3 and optional USB preview test", "Grupo 3 y prueba de color opcional por USB"},
#endif
            {"Redundant saves", "Guardado doble"},
            {"Retry save", "Reintentar guardado"},
            {"Last verified save in this session", "Último guardado verificado de la sesión"},
            {"Keep CFG and alternate two verified copies. Turn off to export back to CFG",
             "Conserva CFG y alterna dos copias. Desactiva para volver a CFG"},
            {"Retry pending changes when safe after closing the menu",
             "Vuelve a guardar los cambios pendientes al cerrar el menú"},
            {"Larger text", "Texto grande"},
            {"Photo recipe", "Receta de foto"},
            {"Tag next photo", "Marcar próxima foto"},
            {"Keep photo recipe", "Guardar receta de foto"},
            {"Clear photo recipe", "Borrar receta de foto"},
            {"Note queued", "Receta pendiente de guardar"},
            {"Note cleared", "Receta borrada"},
            {"Check file number", "Comprueba el número de foto"},
            {"Close menu and take one photo", "Cierra el menú y haz una foto"},
            {"Armed", "En espera"}, {"Waiting", "Procesando"}, {"Not matched", "Sin asociar"},
            {"One still. Press again to cancel. No files opened", "Una foto. Pulsa de nuevo para cancelar. Sin abrir archivos"},
            {"Confirm file number to replace the last note in CFG", "Confirma el número para reemplazar la nota del CFG"},
            {"Remove the saved note from CFG", "Quita la nota guardada del CFG"},
            {"Need live view and ordinary CFG", "Usa directo y CFG normal con el color activo"},
            {"High quality playback", "Reproducción de alta calidad"},
#if NOVA_FW == 13
            {"Scale finder", "Escala del visor"},
            {"Centre NOVA in the finder until power off. Test on LCD first",
             "Centra NOVA en el visor hasta apagar. Prueba primero en el LCD"},
#endif
            {"Playback unchanged", "No se pudo cambiar la reproducción"},
            {"Use main JPEG at 1x until power off. May open more slowly",
             "Muestra el JPEG principal a 1x hasta apagar. Puede tardar más en abrir"},
            {"Compact colour chip", "Indicador compacto"},
            {"With status chip on, show film, LUT and battery bars",
             "Con el indicador activo, muestra película, LUT y barras de batería"},
            {"Long presses", "Pulsaciones largas"},
            {"Hold Fn1", "Mantener Fn1"}, {"Hold Fn2", "Mantener Fn2"},
            {"Disabled on 1.3. A tap can open filters instead of Post Focus",
             "Desactivado en 1.3. Un toque puede abrir filtros en vez de Post Focus"},
            {"Hold Fn3", "Mantener Fn3"}, {"Hold Fn4", "Mantener Fn4"},
            {"Identify Fn3", "Identificar Fn3"}, {"Identify Fn4", "Identificar Fn4"},
            {"Ready", "Lista"}, {"Unassigned", "Sin asignar"},
            {"Pause colour", "Pausar color"}, {"Colour paused", "Color en pausa"},
            {"Required each start for this key", "Hace falta identificar esta tecla en cada arranque"},
            {"In live view hold for 0.55 s and release. Existing assignments win",
             "En directo mantén 0,55 s y suelta. Las asignaciones actuales tienen prioridad"},
            {"Film presets", "Ajustes por película"},
            {"Save film tuning", "Guardar ajuste de película"},
            {"Recall film tuning", "Recuperar ajuste de película"},
            {"Delete film tuning", "Borrar ajuste de película"},
            {"Saved tuning", "Con ajuste"},
            {"No saved tuning", "Sin ajuste"},
            {"Choose a film", "Elige una película"},
            {"Choose a LUT film", "Elige una película con LUT"},
            {"Film list full", "Lista de películas llena"},
            {"Tuning queued", "Ajuste pendiente de guardar"},
            {"Tuning removed", "Ajuste eliminado"},
            {"Tuning restored", "Ajuste recuperado"},
            {"Camera busy", "Cámara ocupada"},
            {"Settings full", "Sin espacio en los ajustes"},
            {"Keep strength, variant, film WB, shifts and contrast for this film",
             "Guarda intensidad, variante, balance de blancos, desplazamientos y contraste"},
            {"Restore this film without changing the Live LUT", "Recupera los ajustes sin cambiar la LUT"},
            {"Remove only this preset and keep the current colour", "Borra solo el ajuste guardado y conserva el color actual"},
            {"High contrast", "Alto contraste"},
            {"Larger NOVA labels where they fit and larger help text",
             "Amplía la ayuda y los rótulos de NOVA cuando hay espacio"},
            {"Brighter secondary text in NOVA menus", "Aclara los textos secundarios de NOVA"},
        };
        for (unsigned i = 0; i < sizeof es / sizeof *es; i++) {
            const char *a = en, *b = es[i][0];
            while (*a && *a == *b) a++, b++;
            if (!*a && !*b) return es[i][1];
        }
    }
    return en;
}
/* glyph packs: FONTS[i] is the font whose letters pack i extends (identified by its glyph table: the F_SMALL-style aliases share it) */
extern const font F_XS, F_SM, F_MD, F_MDB, F_LG, F_ROW, F_XL, F_S9L;
static const glyph *font_key(int i) { static const font *const F[I18N_NFONTS] = { &F_XS, &F_SM, &F_MD, &F_MDB, &F_LG, &F_ROW, &F_XL, &F_S9L }; return F[i]->g; }
const glyph *i18n_glyph(const font *f, unsigned cp, const u8 **blob)
{
    if (cp < 0x100) return 0;
    if (f->g == F_XL.g && !packs[6].n) f = &F_LG;                     /* b25: no F_XL pack (mklang): the F_LG letter instead */
    if (f->g == F_MDB.g && !packs[3].n) f = &F_MD;                    /* rc1: no F_MDB pack (mklang): the F_MD letter (same 20 px) */
    for (int i = 0; i < I18N_NFONTS; i++) {
        const pack_t *p = &packs[i]; if (!p->n || font_key(i) != f->g) continue;
        u32 lo = 0, hi = p->n;
        while (lo < hi) { u32 m = (lo + hi) >> 1; if (p->cp[m] == cp) { *blob = p->data; return &p->g[m]; } if (p->cp[m] < cp) lo = m + 1; else hi = m; }
        return 0;
    }
    return 0;
}
/* ---- loading ---- */
static const char LANG_PATH[] = "a:\\NOVALANG.BIN";
#if defined(__arm__) && !defined(NOVA_LAB_ARM)
extern char _end[];
#define I18N_ARENA_END 0x0090a800u   /* b25: up to the warm-restart journal (unhook.h NJ_AT). Until b24 it ran to 0x90f800 and a
                                        large block (ru, 74 KB) overwrote the journal at 0x90a000 */
static u8 *arena(u32 *len) { u32 a = ((u32)_end + 63) & ~63u; *len = I18N_ARENA_END > a ? I18N_ARENA_END - a : 0; return (u8 *)a; }
#else
static u8 sim_arena[160 * 1024] __attribute__((aligned(64)));      /* PC simulator: the payload's free RAM, roughly */
static u8 *arena(u32 *len) { *len = sizeof sim_arena; return sim_arena; }
#endif
static u32 rd32(const u8 *p) { return (u32)p[0] | (u32)p[1] << 8 | (u32)p[2] << 16 | (u32)p[3] << 24; }
static void unload(void) { nents = 0; ents = 0; pool = 0; for (int i = 0; i < I18N_NFONTS; i++) packs[i].n = 0; loaded = 1; gen_no++; }
/* Version 1 is the packed layout emitted by gen/mklang.py. Validate the
 * selected block once, before making any of its pointers visible to draw
 * calls. The block is at most the arena size, including all alignment. */
static int valid_text(const u8 *p, u32 bytes)
{
    if (!bytes || p[bytes - 1]) return 0;
    for (u32 i = 0; i < bytes;) {
        unsigned c = p[i++];
        if (c < 0x80) continue;
        if (c < 0xc2 || c > 0xf4) return 0;
        unsigned n = c < 0xe0 ? 1 : c < 0xf0 ? 2 : 3;
        if (n > bytes - i) return 0;
        if ((c == 0xe0 && p[i] < 0xa0) || (c == 0xed && p[i] >= 0xa0) ||
            (c == 0xf0 && p[i] < 0x90) || (c == 0xf4 && p[i] >= 0x90)) return 0;
        while (n--) if ((p[i++] & 0xc0) != 0x80) return 0;
    }
    return 1;
}

static int read_pack(pack_t *p, const u8 **cursor, const u8 *end)
{
    const u8 *q = *cursor;
    if (end - q < 8) return 0;
    p->n = rd32(q);
    p->blob = rd32(q + 4);
    q += 8;
    if (p->n > (u32)(end - q) / (sizeof(u16) + sizeof(glyph))) return 0;
    p->cp = (const u16 *)q;
    q += (p->n * 2 + 3) & ~3u;
    p->g = (const glyph *)q;
    q += p->n * sizeof(glyph);
    if (p->blob > (u32)(end - q)) return 0;
    p->data = q;

    /* Both renderers consume runs until exactly w*h pixels are produced.
     * Each glyph starts at the end of the previous one, so validation is
     * linear even for a block with many small glyphs. */
    u32 pos = 0;
    for (u32 i = 0; i < p->n; i++) {
        const glyph *g = &p->g[i];
        if ((i && p->cp[i] <= p->cp[i-1]) || g->off != pos) return 0;
        u32 pixels = g->w * g->h;
        while (pixels) {
            if (pos == p->blob) return 0;
            u8 b = q[pos++];
            u32 run = (b & 0x80 ? b & 0x7f : b >> 4) + 1;
            if (run > pixels) return 0;
            pixels -= run;
        }
    }
    if (pos != p->blob) return 0;
    *cursor = q + ((pos + 3) & ~3u);
    return 1;
}

static int read_block(const u8 *a, u32 size)
{
    if (size < 16 || (size & 3) || a[0] != 'L' || a[1] != 'B' || a[2] != 'L' || a[3] != 'K')
        return 0;
    u32 ns = rd32(a + 4), np = rd32(a + 8), sb = rd32(a + 12);
    if (!ns || ns > (size - 16) / sizeof(ent_t) || np != I18N_NFONTS) return 0;
    const ent_t *table = (const ent_t *)(a + 16);
    const u8 *text = a + 16 + ns * sizeof(ent_t), *end = a + size;
    if (sb > (u32)(end - text) || !valid_text(text, sb)) return 0;
    for (u32 i = 0; i < ns; i++) {
        u32 off = table[i].off;
        if ((i && table[i].id <= table[i-1].id) || off >= sb || (off && text[off-1])) return 0;
    }
    const u8 *q = text + ((sb + 3) & ~3u);
    pack_t pending[I18N_NFONTS];
    for (u32 i = 0; i < np; i++)
        if (!read_pack(&pending[i], &q, end)) return 0;
    if (q != end) return 0;
    p_memcpy(packs, pending, sizeof packs);
    ents = table;
    pool = (const char *)text;
    nents = ns;
    return 1;
}

static int read_language(const char *code, u8 *a, u32 capacity)
{
    u8 hd[8], d[I18N_DIRENT];
    if (p_fread(hd, 8) != 8 || hd[0] != 'N' || hd[1] != 'L' || hd[2] != 'N' ||
        hd[3] != 'G' || hd[4] != 1 || hd[5] != 0) return -2;
    u32 n = hd[6] | hd[7] << 8, off = 0, size = 0;
    if (!n || n > 64) return -2;
    for (u32 i = 0; i < n; i++) {
        if (p_fread(d, sizeof d) != sizeof d) return -2;
        if (d[0] != (u8)code[0] || d[1] != (u8)code[1] || d[2]) continue;
        if (off) return -2;
        off = rd32(d + 4);
        size = rd32(d + 8);
        if (off < 8 + n * sizeof d || off > ~0u - size) return -2;
    }
    if (!off) return -3;
    if (size > capacity || size < 16) return -4;
    if (p_fseek(off) || p_fread(a, size) != (int)size) return -2;
    if (!read_block(a, size)) return -5;
    i18n_stats[2] = nents;
    i18n_stats[4] = size;
    return 0;
}

static int load(int li)
{
    unload();
    i18n_stats[2] = i18n_stats[4] = 0;
    if (li <= 1) return 0;
    if (p_fopen(LANG_PATH)) { i18n_stats[1]++; return -1; }
    u32 capacity;
    u8 *a = arena(&capacity);
    int r = read_language(LANGS[li].code, a, capacity);
    p_fclose();
    i18n_stats[3] = capacity;
    if (r) i18n_stats[1]++;
    else { loaded = li; i18n_stats[0]++; }
    gen_no++;
    return r;
}
int i18n_wanted(void) { int l = cfg.lang; if (l > 0 && l < NL) return l; int cam = nm_language(); return cam >= 0 && cam < 28 ? CAM[cam] : 1; }   /* the camera language byte 0x3c64e70 (natmenu.c) */
int i18n_last_error;
void i18n_tick(void)                                     /* NOVA's task: load the language when the wish changes */
{
    int w = i18n_wanted();
    if (w == want_last) return;
    want_last = w; i18n_last_error = load(w);
    if (i18n_last_error && w > 1) feat_note(LANGS[w].ename, 3000);   /* the file / block is missing: English stays */
}
void i18n_init(void) { want_last = -1; i18n_tick(); }
/* ---- the "Language" row: Auto, English, then every language of the fixed list (native names; when the current fonts cannot
 * draw a name, e.g. Cyrillic while a Latin language is loaded, the English name is shown) ---- */
static int can_draw(const char *s)
{
    while (*s) { const u8 *p = (const u8 *)s; unsigned c = *p++;
        if (c >= 0xe0) { c = ((c & 15) << 12) | ((p[0] & 63) << 6) | (p[1] & 63); p += 2; } else if (c >= 0xc0) { c = ((c & 31) << 6) | (p[0] & 63); p += 1; }
        s = (const char *)p; if (c < 0x180) continue;
        if (c >= 0x218 && c <= 0x21b) continue; const u8 *b; if (!i18n_glyph(&F_ROW, c, &b)) return 0; }
    return 1;
}
const char *i18n_lang_name(int i) { if (i < 0 || i >= NL) return "?"; return can_draw(LANGS[i].name) ? LANGS[i].name : LANGS[i].ename; }
int i18n_nlangs(void) { return NL; }

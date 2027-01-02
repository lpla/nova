/* ovl.c: NOVA's live-view overlays as HUD elements (hud.c, map/native-overlays.md). Camera only (NOVA task).
 *
 * Every overlay is a small sprite that the HUD present hook composites into the firmware's frames, in areas that hold no
 * native pixels (ownership guard), so NOVA never fights the firmware's own drawing. Content is drawn with gfx.c into the
 * sprite (g_target, 0xAARRGGBB) and converted in place to the OSD word 0xRRGGBBAA (g_to_osd).
 *
 * Sprite memory (all 4-byte aligned, 64 for the large ones):
 *   chip            176 x 28   BSS   19.25 KiB   start-up message, notes while the menu is closed, look
 *   recording frame 18 solid segments along the edges of the active raster
 *   frame guides    solid horizontal segments or two shared 4-pixel-wide vertical sprites
 *   darkening       up to 48 solid tiles outside the frame guide (no sprite memory; tiles over native info yield)
 *   safe area       up to 18 solid line segments (90 % / 80 % of the picture)
 * slim (phase 1): the info bar, the scope (histogram / waveform / clipping map) and the audio meters are gone; nothing
 * borrows the menu's band buffer any more (ovl_band_claim stays as a no-op entry point). */
#include "hud.h"
#include "disp.h"
#include "feat.h"
#include "menu.h"
#include "gfx.h"
u32 *nova_band(u32 *len);                  /* fw.c: the raw band buffer (138 KiB) */
#define CHIP_W 176                           /* the HUD's CHIP slot (<= 176 wide: the scope's first place starts at x 384) */
#define CHIP_H 28
#define NREC 18
#define NGUIDE 20
#define NDIM 48                              /* build 2: darkening tiles outside the frame guide (solid elements) */
#define NSAFE 18                             /* build 2: safe-area frame segments (solid elements) */
static u32 spr_chip[CHIP_W * CHIP_H] __attribute__((aligned(64)));
#if NOVA_FW == 13
#define VSEG (FINDER_H / 8)
#else
#define VSEG (SCR_H / 8)
#endif
static u32 spr_gvl[4 * VSEG] __attribute__((aligned(16))), spr_gvr[4 * VSEG] __attribute__((aligned(16)));
static hud_elem *e_chip, *e_rec[NREC], *e_guide[NGUIDE], *e_dim[NDIM], *e_safe[NSAFE];
static int d_key = -1, s_key = -1;
static int ready, refused, n_guides;
static char chip_txt[80]; static int chip_kind, chip_fixed;
/* b19: the start-up chip (kinds 5/6) sits at TOP CENTRE, just below the camera's top icon row (P / STD / flash / MP4 /
 * 4:3 L / RAW / AFS / metering / battery, y 8..40): x (720-176)/2 = 272, y 48..76. Notes and the look go back to the
 * chip slot (hud_layout's free place) afterwards. */
#define CHIP_BOOT_X ((SCR_W - CHIP_W) / 2)
#define CHIP_BOOT_Y 48
int hud_layout(void);
static int g_key = -1;
volatile u32 ovl_counts[4];               /* for the PC tools / emulator: installs, band claims, guide rebuilds, redraws */

static void draw_begin(u32 *px, int w, int h) { g_target(px, 0, 0, w, h, w); g_noclip(); }
static void draw_end(u32 *px, int w, int h) { g_to_osd(px, w, h, w); ovl_counts[3]++; }
static void d_chip(hud_elem *e, u32 *px, int w, int h, void *u) { (void)e; (void)u; draw_begin(px, w, h); feat_draw_chip(w, h, chip_txt, chip_kind); draw_end(px, w, h); }
static u32 osd(u32 c) { u32 a = c >> 24; return a ? (c << 8) | a : 0; }

static void setup(void)
{
    e_chip = hud_add(1, HUD_SLOT_CHIP, CHIP_W, CHIP_H, spr_chip, 0, d_chip, 0);
    for (int i = 0; i < NREC; i++) e_rec[i] = hud_add_solid(10, 4, 4, osd(RGB(235, 40, 40)));
    for (int i = 0; i < NGUIDE; i++) e_guide[i] = hud_add_solid(20, 4, 2, 0xffu);
    for (int i = 0; i < NDIM; i++) e_dim[i] = hud_add_solid(30, 4, 4, 0xffu);
    for (int i = 0; i < NSAFE; i++) e_safe[i] = hud_add_solid(31, 4, 4, 0xffu);
}
/* One snapshot per tick. The swap hook rejects stale placements independently
 * while the task rebuilds the pools. The chip keeps its own native-pixel guard. */
static int view = -2, screen_w, screen_h;
static void place_frame(hud_elem *e, int x, int y)
{
    e->framing = (u8)(view + 1);
    hud_place(e, x, y);
    e->seq++;
}
static void update_view(void)
{
    int next = hud_view();
    if (view == next) return;
    view = next;
    g_key = s_key = d_key = -1;
    screen_w = SCR_W; screen_h = SCR_H;
#if NOVA_FW == 13
    if (view > HUD_LCD) { screen_w = FINDER_W; screen_h = FINDER_H; }
#endif
    u32 irq; hud_lock(&irq);
    for (int i = 0; i < NREC; i++) {
        hud_elem *e = e_rec[i]; if (!e) continue;
        e->want = 0;
        if (view < 0) continue;
        if (i < 10) {
            e->w = screen_w / 5; e->h = 4;
            place_frame(e, i % 5 * e->w, i < 5 ? 0 : screen_h - 4);
        } else {
            e->w = 4; e->h = (screen_h - 8) / 4;
            place_frame(e, i < 14 ? 0 : screen_w - 4, 4 + (i - 10) % 4 * e->h);
        }
    }
    hud_unlock(irq);
}
static void picture(int *x0, int *y0, int *x1, int *y1)
{
    if (view == HUD_LCD) { hud_image_rect(x0, y0, x1, y1); return; }
    int w;
    switch (view) {
    case HUD_43: w = 960; break;
    case HUD_32: w = 1080; break;
    case HUD_169: w = screen_w; break;
    case HUD_SQUARE: w = screen_h; break;
    default: *x0 = *x1 = *y0 = *y1 = 0; return;
    }
    *x0 = (screen_w - w) / 2; *x1 = *x0 + w; *y0 = 0; *y1 = screen_h;
}
/* build 2: "Outside the frame": the area the frame guide crops away, darkened with solid tiles (one colour, no sprite
 * memory). Each tile is its own HUD element, so a tile that would cover a native element (camera info, AF frame,
 * touch icons) yields alone and leaves a gap exactly there: firmware pixels are never covered. */
static int tiles(hud_elem **pool, int *n, int max, int xs, int ys, int xe, int ye, int tw, int th, u32 col)
{
    xs = (xs + 3) & ~3; xe &= ~3; if (xe <= xs || ye <= ys) return 0;
    int w = xe - xs, h = ye - ys, nc = (w + tw - 1) / tw, nr = (h + th - 1) / th, k = 0;
    for (int r = 0; r < nr; r++) for (int c = 0; c < nc; c++) {
        if (*n >= max) return k;
        hud_elem *e = pool[(*n)++]; if (!e) continue;
        int x0 = (xs + w * c / nc) & ~3, x1 = c == nc - 1 ? xe : (xs + w * (c + 1) / nc) & ~3, y0 = ys + h * r / nr, y1 = ys + h * (r + 1) / nr;
        e->w = x1 - x0; e->h = y1 - y0; e->solid = col; place_frame(e, x0, y0); e->want = e->w > 0 && e->h > 0; k++;
    }
    return k;
}
static void dim_update(void)
{
    static const u8 A[6] = { 0, 51, 102, 153, 204, 255 };
    int x0, y0, x1, y1, a = 0, b = 0; picture(&x0, &y0, &x1, &y1);
    int kind = cfg.guide_dim > 0 && cfg.guide_dim <= 5 ? feat_guide_lines(x0, y0, x1, y1, &a, &b) : 0;
    if (x0 < 8) x0 = 8; if (y0 < 8) y0 = 8; if (x1 > screen_w - 8) x1 = screen_w - 8; if (y1 > screen_h - 8) y1 = screen_h - 8;   /* the 0..7 px margin is the recording frame's */
    int key = kind | cfg.guides << 2 | cfg.guide_dim << 6 | x0 << 9 | y0 << 19;
    if (key == d_key) return;
    d_key = key;
    u32 irq; hud_lock(&irq); int n = 0; u32 col = A[cfg.guide_dim > 5 ? 5 : cfg.guide_dim < 0 ? 0 : cfg.guide_dim];
    for (int i = 0; i < NDIM; i++) if (e_dim[i]) e_dim[i]->want = 0;
    int th = view > HUD_LCD ? 96 : 64, tw = view > HUD_LCD ? 160 : 120;
    if (kind == 1) { tiles(e_dim, &n, NDIM, x0, y0, x1, a, 160, th, col); tiles(e_dim, &n, NDIM, x0, b + 2, x1, y1, 160, th, col); }
    else if (kind == 2) { tiles(e_dim, &n, NDIM, x0, y0, a, y1, tw, th, col); tiles(e_dim, &n, NDIM, b + 2, y0, x1, y1, tw, th, col); }
    hud_unlock(irq);
}
/* build 2: safe area (90 % action / 80 % title) of the picture rect, as solid line segments that yield individually */
static void safe_update(void)
{
    int x0, y0, x1, y1; picture(&x0, &y0, &x1, &y1);
    int key = cfg.safe | cfg.guide_color << 3 | x0 << 9 | y0 << 19;
    if (key == s_key) return;
    s_key = key;
    u32 irq; hud_lock(&irq); int n = 0; u32 c = osd(feat_guide_colour());
    for (int i = 0; i < NSAFE; i++) if (e_safe[i]) e_safe[i]->want = 0;
    if (x1 > x0 && (cfg.safe == 1 || cfg.safe == 2)) {
        int tw = view > HUD_LCD ? 240 : 160, th = view > HUD_LCD ? 180 : 120;
        int pc = cfg.safe == 1 ? 5 : 10, w = x1 - x0, h = y1 - y0, l = x0 + w * pc / 100, r = x1 - w * pc / 100, t = y0 + h * pc / 100, bo = y1 - h * pc / 100;
        tiles(e_safe, &n, NSAFE, l, t, r, t + 3, tw, 3, c); tiles(e_safe, &n, NSAFE, l, bo - 3, r, bo, tw, 3, c);
        tiles(e_safe, &n, NSAFE, l, t + 3, l + 4, bo - 3, 4, th, c); tiles(e_safe, &n, NSAFE, r - 4, t + 3, r, bo - 3, 4, th, c);
    }
    hud_unlock(irq);
}
int ovl_ready(void) { return ready; }
/* install the present hook (once) and register the elements; 0 = HUD not available (overlays stay off) */
int ovl_init(void)
{
    if (refused) return 0;
    if (!hud_installed()) { int r = hud_install(); if (r < 0) { refused = r; return 0; } ovl_counts[0]++; }
    if (!ready) { setup(); ready = 1; }
    return 1;
}
int ovl_refused(void) { return refused; }
void ovl_band_claim(void) {}                /* slim: no element borrows the band buffer any more */
/* frame guide segments for the current picture rect and setting (rebuilt only when something changed) */
static void guides_update(void)
{
    int x0, y0, x1, y1, a = 0, b = 0; picture(&x0, &y0, &x1, &y1);
    int kind = feat_guide_lines(x0, y0, x1, y1, &a, &b);
    int key = kind | cfg.guides << 2 | cfg.guide_color << 6 | x0 << 9 | y0 << 19;
    if (key == g_key) return;
    g_key = key; ovl_counts[2]++;
    u32 irq; hud_lock(&irq);                                             /* re-shape the pool while the hook is out */
    for (int i = 0; i < NGUIDE; i++) if (e_guide[i]) e_guide[i]->want = 0;
    u32 c = osd(feat_guide_colour()); n_guides = 0;
    if (kind == 1) {                                                    /* letterbox: two horizontal lines, 10 segments each */
        int lw = x1 - x0, seg = (lw / 10) & ~3;
        for (int l = 0; l < 2; l++) for (int k = 0; k < 10 && n_guides < NGUIDE; k++) { hud_elem *e = e_guide[n_guides++]; if (!e) continue;
            e->w = seg; e->h = 2; e->solid = c; place_frame(e, x0 + (lw - 10 * seg) / 2 + k * seg, l ? b : a); e->want = 1; }
    } else if (kind == 2) {                                             /* pillarbox: two vertical lines, 8 segments each */
        int lh = y1 - y0, seg = lh / 8; if (seg > VSEG) seg = VSEG;
        for (int i = 0; i < 4 * seg; i++) { spr_gvl[i] = (i & 3) < 2 ? c : 0; spr_gvr[i] = (i & 3) >= 2 ? c : 0; }
        for (int l = 0; l < 2; l++) { int x = l ? b : a, xa = x & ~3; u32 *sp = (x - xa) < 2 ? spr_gvl : spr_gvr;
            for (int k = 0; k < 8 && n_guides < NGUIDE; k++) { hud_elem *e = e_guide[n_guides++]; if (!e) continue;
                e->w = 4; e->h = seg; e->solid = 0; e->spr[0] = e->spr[1] = sp; place_frame(e, xa, y0 + (lh - 8 * seg) / 2 + k * seg); e->want = 1; } }
    }
    hud_unlock(irq);
}
/* NOVA task, menu closed, every loop (~30 ms): decide what is visible, redraw what changed, let the HUD write it */
void ovl_tick(u32 now)
{
    char t[80]; int k = feat_chip_text(t);
    int feat_boot_chip_pending(void);
    int want_any = k || feat_boot_chip_pending() || cfg.guides || cfg.rec_frame2 || cfg.safe;
    if (!ready || !hud_installed()) { if (!want_any || !ovl_init()) return; }
    /* chip */
    int same = k == chip_kind; for (int i = 0; same && (t[i] || chip_txt[i]); i++) if (t[i] != chip_txt[i]) same = 0;
    if (!same) { for (int i = 0; i < 80; i++) { chip_txt[i] = t[i]; if (!t[i]) break; } chip_kind = k; hud_invalidate(e_chip); }
    { int boot = (k & 0xff) == 5 || (k & 0xff) == 6;
      if (boot != chip_fixed) { u32 irq; hud_lock(&irq);
          if (boot) { e_chip->slot = HUD_SLOT_FIXED; hud_place(e_chip, CHIP_BOOT_X, CHIP_BOOT_Y); }
          else { e_chip->slot = HUD_SLOT_CHIP; e_chip->placed = 0; }
          hud_unlock(irq); chip_fixed = boot; if (!boot) hud_layout(); } }
    if ((e_chip->want != 0) != (k != 0)) hud_show(e_chip, k != 0);
    /* recording frame */
    int last_view = view, last_g = g_key, last_d = d_key, last_s = s_key;
    update_view();
    int rf = view >= 0 && cfg.rec_frame2 && p_recording();
    for (int i = 0; i < NREC; i++) if (e_rec[i] && (e_rec[i]->want != 0) != rf) e_rec[i]->want = rf;
    /* frame guides, darkening outside them, safe area */
    guides_update(); dim_update(); safe_update();
    if (last_view != view || last_g != g_key || last_d != d_key || last_s != s_key)
        hud_layout();   /* re-place the status chip even when DISP and the active screen are unchanged */
    hud_tick(now);
}
/* menu opens / closes (fw.c): elements hidden by the HUD's menu-frame mode; the band goes back to the menu */
void ovl_menu(int open)
{
    if (open) { ovl_band_claim(); if (!ready) ovl_init(); }
}

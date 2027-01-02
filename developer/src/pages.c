#include "rolls.h"
#include "can.h"
#include "photo_note.h"
/* NOVA menu content. Items marked FL_RESEARCH are placeholders for features whose firmware side is still being mapped. */
#include "s9menu.h"                                 /* S9: */
#include "menu.h"
#include "feat.h"
#include "g9menu.h"   /* G9P */
#include "i18n.h"
#include "ui.h"
#if NOVA_FW == 13
#include "hud.h"
#endif
#define N(a) (int)(sizeof(a) / sizeof(a[0]))
#ifndef NOVA_VERSION
#define NOVA_VERSION "slim 1"
#endif
static void look_changed(item *it) { (void)it; feat_apply_look(); }
static void limit_changed(item *it) { (void)it; feat_apply_rec_limit(); menu_toast(feat_status(), 1800); }
#ifdef NOVA_TEST
static void act_shot(item *it) { (void)it; feat_screenshot(); }   /* slim: developer tool, TEST build only */
#endif
void pages_lang_names(void);
static void theme_changed(item *it);
static void act_reset(item *it) { (void)it; feat_reset_all(); theme_changed(0); menu_toast(tr("NOVA settings reset"), 1600); }
static void retry_cfg(item *it) { (void)it; feat_save(); }
static const char *inf_cfg(item *it) { (void)it; return feat_cfg_state(); }
/* word-wrapped small text */
static int wrap(const char *s, int x, int y, int w, u32 c)
{
    return ui_wrap(&F_SMALL, s, x, y + F_SMALL.ascent, w, 19, c, 0, 5);
}
static void curve_panel(const page *p, int sel, int x, int y, int w, int h)
{
    (void)p; (void)sel; (void)h; int lk = cfg.look;
    int gx = x + 16, gy = y + 46, gw = w - 32, gh = 150;
    const char *nm = lk ? film_name(lk) : (tone_active() ? "Custom tone" : "Camera default");
    g_textb_fit(&F_BOLD, gx, y + 12 + F_BOLD.ascent, nm, T.text, 0, gw);
    g_rrect(gx, gy, gw, gh, 8, RGB(20,20,24));
    for (int i = 1; i < 4; i++) { g_fill(gx + gw * i / 4, gy + 4, 1, gh - 8, T.line); g_fill(gx + 4, gy + gh * i / 4, gw - 8, 1, T.line); }
    /* x axis in stops: 10 stops below sensor clip across the width; y linear output */
    static int ys[240], yl[240]; int W = gw - 8, H = gh - 10;
    static u32 ckey; u32 key = 0x811c9dc5u ^ (u32)lk ^ ((u32)gx << 10) ^ ((u32)gy << 20);       /* the curve is recomputed only when something it depends on changed, not for every band of every frame */
    { const u8 *q = (const u8 *)&cfg; for (unsigned i = 0; i < sizeof cfg; i++) key = (key ^ q[i]) * 0x01000193u; key ^= (u32)tone_active() << 1; key |= 1; }
    if (key != ckey) { ckey = key;
    static const u16 P2[17] = {65535,62757,60097,57550,55109,52773,50535,48393,46341,44376,42495,40693,38968,37316,35734,34219,32768};   /* 2^(-k/16) * 65536 */
    for (int i = 0; i < W; i++) {
        u32 st = (u32)(10 * 256) * (u32)(W - 1 - i) / (u32)(W - 1), si = st >> 8, fr = st & 255, k = fr >> 4, f = fr & 15;
        u32 m = (P2[k] * (16 - f) + P2[k + 1] * f) >> 4;                 /* 2^(-frac) in 0.16 */
        u32 xin = (u32)(((unsigned long long)(16384u >> si) * m) >> 16);
        ys[i] = (gy + gh - 5) * 16 - look_curve_y(-1, (int)xin) * H / 1024; yl[i] = (gy + gh - 5) * 16 - look_curve_y(lk, (int)xin) * H / 1024;
    } }
    for (int pass = 0; pass < 2; pass++) { const int *v = pass ? yl : ys; u32 col = pass ? T.accent : T.dim; int th = pass ? 22 : 12;   /* half thickness in 1/16 px */
        for (int i = 0; i < W; i++) { int a = v[i > 0 ? i - 1 : 0], b2 = v[i], lo = a < b2 ? a : b2, hi = a < b2 ? b2 : a;
            for (int py = (lo - th) / 16 - 1; py <= (hi + th) / 16 + 1; py++) { int c16 = py * 16 + 8, d = c16 < lo ? lo - c16 : (c16 > hi ? c16 - hi : 0), cov = (th + 8 - d) * 255 / 16;
                if (cov <= 0) continue; if (cov > 255) cov = 255; g_plot(gx + 4 + i, py, (col & 0xffffff) | ((u32)cov << 24)); } } }
    g_text(&F_SMALL, gx, gy + gh + 4, "shadows", T.dim); g_text_r(&F_SMALL, gx + gw, gy + gh + 4, "highlights", T.dim);
    int yy = gy + gh + 30;
    if (lk) {
        const look *L = look_get(lk); char b[40]; b[0] = 0;
        yy += 19 * wrap(L->desc, x + 16, yy, w - 32, T.dim) + 8;
        g_text(&F_SMALL, x + 16, yy, L->group < N_LOOK_GROUPS ? look_groups[L->group] : "My looks", T.text);
        b[0] = 0; s_cat(b, "Mix "); fmt_int(b + 4, cfg.look_strength); s_cat(b, "%"); g_text_r(&F_SMALL, x + w - 16, yy, b, T.text);
    } else wrap("The camera's own curve for the selected Photo Style.", x + 16, yy, w - 32, T.dim);
}
static const char *inf_cur_look(item *it) { (void)it; return cfg.look ? film_name(cfg.look) : "Off"; }
static const char *inf_cur_lut(item *it) { (void)it; return (cfg.lut > 0 && cfg.lut <= n_luts) ? lut_name[cfg.lut - 1] : (n_luts ? "Off" : "No NOVALUTS.BIN"); }
/* These markers preserve the S9 My Menu keys. Both menu styles open
 * the shared film shelf and SC_LUT. Duplicating them as trees of item
 * structs consumed over 27 KiB of static storage on the camera. */
static const page pg_look_browser = { .title = "Look library", .icon = IC_FILTER_VINTAGE };
static const page pg_lut_browser = { .title = "Live LUT library", .icon = IC_LAYERS };
static item it_tone[] = {
 {"Contrast", IT_INT, 0, IC_CONTRAST, &cfg.t_contrast, 0,0, -50,50,5,0, look_changed, 0, "S-curve around middle grey", 0},
 {"Shadows", IT_INT, 0, IC_BRIGHTNESS_6, &cfg.t_shadows, 0,0, -50,50,5,0, look_changed, 0, "Open or deepen the dark tones", 0},
 {"Highlights", IT_INT, 0, IC_WB_SUNNY, &cfg.t_highlights, 0,0, -50,50,5,0, look_changed, 0, "Brighten or hold back the bright tones", 0},
 {"Midtones", IT_INT, 0, IC_EXPOSURE, &cfg.t_mid, 0,0, -50,50,5,0, look_changed, 0, "Overall brightness without moving black or white", 0},
 {"Black level", IT_INT, 0, IC_GRADIENT, &cfg.t_black, 0,0, 0,30,1,"%", look_changed, 0, "Raise the darkest output (matte look, video pedestal)", 0},
 {"White level", IT_INT, 0, IC_GRADIENT, &cfg.t_white, 0,0, 0,30,1,"%", look_changed, 0, "Lower the brightest output", 0},
};
static const page pg_tone = {"Tone tuner", IC_SHOW_CHART, it_tone, N(it_tone), curve_panel};
static const u32 BANDCOL[8] = { RGB(232,52,52), RGB(240,140,60), RGB(240,212,60), RGB(80,190,80), RGB(60,200,200), RGB(70,110,235), RGB(150,90,230), RGB(225,70,190) };
static void mixer_panel(const page *p, int sel, int x, int y, int w, int h)
{
    (void)p; (void)h; const int *ms = &cfg.cm_s0, *mh = &cfg.cm_h0;
    g_text(&F_BOLD, x + 16, y + 12, "Colour mixer", T.text);
    for (int i = 0; i < 8; i++) { int yy = y + 46 + i * 26, bw = (w - 60) * (100 + ms[i]) / 200; if (bw < 2) bw = 2;
        g_rrect(x + 16, yy + 3, 16, 16, 8, BANDCOL[i]); g_rrect(x + 42, yy + 7, w - 60, 8, 4, RGB(20,20,24)); g_rrect(x + 42, yy + 7, bw, 8, 4, (sel % 8) == i ? T.accent : BANDCOL[i]);
        g_fill(x + 42 + (w - 60) / 2, yy + 4, 1, 14, T.dim);
        if (mh[i]) { char b[8]; b[0] = 0; if (mh[i] > 0) s_cat(b, "+"); fmt_int(b + (mh[i] > 0), mh[i]); g_text_r(&F_SMALL, x + w - 6, yy - 1, b, T.dim); } }
    g_text(&F_SMALL, x + 16, y + 262, "bar = saturation, number = hue", T.dim);
}
#define MIX(i, f, lbl, help) {lbl, IT_INT, FL_EXP, IC_PALETTE, &cfg.f, 0,0, -100,100,5,"%", look_changed, 0, help, 0}
#define HUE(i, f, lbl) {lbl, IT_INT, FL_EXP, IC_TUNE, &cfg.f, 0,0, -24,24,1,0, look_changed, 0, "Rotates this colour band (units to be calibrated)", 0}
static void look_changed(item *it);
static item it_mixh[] = { HUE(0, cm_h0, "Reds"), HUE(1, cm_h1, "Oranges / skin"), HUE(2, cm_h2, "Yellows"), HUE(3, cm_h3, "Greens"), HUE(4, cm_h4, "Cyans"), HUE(5, cm_h5, "Blues"), HUE(6, cm_h6, "Violets"), HUE(7, cm_h7, "Magentas") };
static const page pg_mixh = {"Hue per colour", IC_TUNE, it_mixh, N(it_mixh), mixer_panel};
static item it_mix[] = { MIX(0, cm_s0, "Reds", "Saturation of this colour band only"), MIX(1, cm_s1, "Oranges / skin", "Skin tones live here"), MIX(2, cm_s2, "Yellows", 0), MIX(3, cm_s3, "Greens", "Foliage"), MIX(4, cm_s4, "Cyans", 0), MIX(5, cm_s5, "Blues", "Skies"), MIX(6, cm_s6, "Violets", 0), MIX(7, cm_s7, "Magentas", 0),
 {"Hue per colour", IT_SUB, FL_EXP, IC_TUNE, 0, 0,0, 0,0,0,0, 0, &pg_mixh, "Shift each band towards its neighbours", 0} };
static const page pg_mix = {"Colour mixer", IC_PALETTE, it_mix, N(it_mix), mixer_panel};
static void native_changed(item *it) { (void)it; feat_apply_native(); menu_toast(feat_status(), 2200); }
static void engine_changed(item *it) { (void)it; feat_apply_look(); }
static void variant_changed(item *it) { (void)it; feat_apply_look(); roll_manual(cfg.look); menu_toast(feat_status(), 1400); }
static const char *inf_variant(item *it)
{
    (void)it; static char b[40];
    if (!feat_film_is_lut(cfg.look)) return "No film variants";
    if (!feat_film_nvar(cfg.look)) return "Only one scan";
    b[0] = 0; s_cat(b, cfg.film_var ? feat_film_var_name(cfg.look, cfg.film_var) : "Canonical"); return b;
}
static void grain_changed(item *it) {
    (void)it;
    if (feat_grain_changed() < 0) menu_toast(feat_status(), 1400);
}
static const char *const GRAINS[] = {"Film default", "Off", "Low", "Standard", "High"};
static const char *const GTYPE[] = {"Lumix", "Rough"};      /* G9G */
static const char *const TEXT4[] = {"Off", "Low", "Standard", "High"};
static void tune_action(item *it) { menu_toast(tr(stock_action(it->min)), 1700); }
static const char *tune_status(item *it) {
    (void)it;
    return tr(stock_saved(cfg.look) ? "Saved tuning" : "No saved tuning");
}
#if defined(CUBE_HOST) || NOVA_FW == 12
static void lens_changed(item *it) { (void)it; roll_enable(); }
static void lens_link(item *it) { menu_toast(tr(roll_bind(it->min)),2000); }
static void lens_recall(item *it) { (void)it; menu_toast(tr(roll_recall()), 2000); }
static const char *lens_info_text(item *it) { (void)it; return roll_name(); }
static const char *lens_assignment(item *it) {
    (void)it;
    int id=roll_map(); return id?film_name(id):tr(roll_status());
}
#endif
static item it_looks[] = {
 {"Photo Styles", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},   /* b21 (D.26): the camera-menu styles at the top, clearly visible */
 {"Cinelike D / V in Photo Style", IT_TOGGLE, FL_EXP, IC_LOCK_OPEN, &cfg.cinelike, 0,0, 0,0,0,0, native_changed, 0, "The firmware's hidden styles 8 and 9 in the camera's own menu", 0},
 {"L.Monochrome D in Photo Style", IT_TOGGLE, FL_EXP, IC_FILTER_B_AND_W, &cfg.lmonod, 0,0, 0,0,0,0, look_changed, 0, "The camera's L.Monochrome gets Panasonic's L.Monochrome D curve; its name stays L.Monochrome", 0},
 {"Looks", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
 {"Look", IT_SUB, FL_EXP, IC_FILTER_VINTAGE, 0, 0,0, 0,0,0,0, 0, &pg_look_browser, "Film stocks (3D LUT films), cinema and camera looks", inf_cur_look},
 {"Live LUT", IT_SUB, FL_EXP, IC_LAYERS, 0, 0,0, 0,0,0,0, 0, &pg_lut_browser, "3D LUT in the camera's own colour stage: film stocks, false colour", inf_cur_lut},
#if defined(CUBE_HOST) || NOVA_FW == 12
 {"Film by lens", IT_TOGGLE, 0, IC_FILTER_VINTAGE, &roll_auto, 0,0, 0,0,0,0, lens_changed, 0, "Enable in P or A, close menu and wait one second", 0},
 {"Link current film", IT_ACTION, 0, IC_STAR, 0,0,0, 0,0,0,0, lens_link, 0, "Use this film when this lens is mounted", lens_info_text},
 {"Recall lens recipe", IT_ACTION, 0, IC_FILTER_VINTAGE, 0,0,0, 0,0,0,0, lens_recall, 0, "Close menu to restore the saved film and settings for this lens", lens_assignment},
 {"Unlink lens", IT_ACTION, 0, IC_RESTART_ALT, 0,0,0, 1,0,0,0, lens_link, 0, "Remove this lens binding", lens_assignment},
#endif
 {"Strength", IT_INT, 0, IC_TUNE, &cfg.look_strength, 0,0, 0,100,10,"%", look_changed, 0, "Film: blends its 3D LUT toward neutral (0) / full film (100). Other looks: camera curve to look", 0},
 {"Film variant", IT_INT, 0, IC_LAYERS, &cfg.film_var, 0,0, 0,4,1,0, variant_changed, 0, "Other scans of the same stock in the film LUT collection", inf_variant},
 {"Film WB", IT_TOGGLE, 0, IC_WB_SUNNY, &film_wb_on, 0,0, 0,0,0,0, engine_changed, 0, "Apply each film's characteristic white balance shift (warmth / tint) before the LUT so Auto WB does not cancel it", 0},
 {"WB warmth", IT_INT, 0, IC_THERMOSTAT, &wb_shift_ab, 0,0, -12,12,1,0, engine_changed, 0, "Amber (+) or blue (-) white balance shift before the film LUT. Peek (DISP.) to tune live", 0},
 {"WB tint", IT_INT, 0, IC_TUNE, &wb_shift_gm, 0,0, -12,12,1,0, engine_changed, 0, "Green (+) or magenta (-) white balance shift before the film LUT", 0},
 {"Tone tuner", IT_SUB, FL_NEW, IC_SHOW_CHART, 0, 0,0, 0,0,0,0, 0, &pg_tone, "Contrast, shadows, highlights and levels on any style", 0},
 {"Colour mixer", IT_SUB, FL_NEW, IC_PALETTE, 0, 0,0, 0,0,0,0, 0, &pg_mix, "Saturation and hue for eight colour bands", 0},
 {"Grain and texture", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
 {"Grain (photos)", IT_CHOICE, FL_EXP, IC_TEXTURE, &cfg.grain, GRAINS, N(GRAINS), 0,0,0,0, grain_changed, 0, "JPEG photos only (RAW untouched), through the camera's Rough Monochrome grain stage; type Lumix replaces its output by NOVA's Lumix grain. Try single shots first: long bursts may drop it; Exif may say Rough Monochrome", 0},
 {"Grain type", IT_CHOICE, FL_EXP, IC_TEXTURE, &cfg.grain_type, GTYPE, N(GTYPE), 0,0,0,0, grain_changed, 0, "Lumix: Panasonic's Grain Effect computed by NOVA (fine, mid-tone grain, luma only), adds ~0.7-1.1 s per JPEG (estimate). Bursts and shots under 1.5 s apart get Rough instead. Not yet tried on the camera", 0},   /* G9G */
 {"Texture (video / live)", IT_CHOICE, FL_EXP, IC_SCIENCE, &cfg.texture, TEXT4, N(TEXT4), 0,0,0,0, engine_changed, 0, "Not film grain: less noise reduction, more detail, so the sensor's own noise shows (stronger at high ISO). Subtle on the LCD: judge it on the file", 0},
 {"Options", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
 {"Look colour", IT_TOGGLE, FL_EXP, IC_GRADIENT, &cfg.look_colour, 0,0, 0,0,0,0, look_changed, 0, "Also apply the look's colour response, not only its tone", 0},
 {"Apply instantly", IT_TOGGLE, FL_EXP, IC_BOLT, &cfg.live, 0,0, 0,0,0,0, look_changed, 0, "Write tone and saturation into every frame (image-engine hook)", 0},
 {"Film presets", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
 {"Save film tuning", IT_ACTION, 0, IC_STAR, 0,0,0, STOCK_SAVE,0,0,0, tune_action, 0, "Keep strength, variant, film WB, shifts and contrast for this film", tune_status},
 {"Recall film tuning", IT_ACTION, 0, IC_TUNE, 0,0,0, STOCK_RECALL,0,0,0, tune_action, 0, "Restore this film without changing the Live LUT", tune_status},
 {"Delete film tuning", IT_ACTION, FL_DANGER, IC_RESTART_ALT, 0,0,0, STOCK_DELETE,0,0,0, tune_action, 0, "Remove only this preset and keep the current colour", 0},
};
static const char *const BR4K[] = {"Camera (100)", "125 Mbps", "150 Mbps", "200 Mbps"};
static const char *const GATE[] = {"Off", "4:3 24p"};   /* [video-fix 6] owner: one option only; 30p and 16:9 removed */
static void assist_changed2(item *it) { (void)it; feat_apply_assist(); }
static void video_changed(item *it) { (void)it; feat_apply_video(); menu_toast(feat_status(), 2000); }
static const char *const VQN[] = {"Camera menu", "FHD 60p 200M ALL-I", "FHD 30p 200M ALL-I", "FHD 24p 200M ALL-I", "FHD 60p 100M", "FHD 30p 100M", "FHD 24p 100M", "FHD 60p 50M", "FHD 30p 50M"};   /* b28: HD 720 60p removed (AVCHD id) */
static const char *const C24[] = {"Off", "24.00p (crop)", "23.98p full width", "24.00p full width"};
static void sscan_changed(item *it) { (void)it; feat_apply_sscan(); menu_toast(feat_status(), 1800); }
static void sscan_hz_changed(item *it) { (void)it; if (cfg.sscan) feat_apply_sscan(); }
static const char *inf_sshz(item *it) { (void)it; static char b[20]; b[0] = 0; char *p = b + fmt_int(b, cfg.sscan_hz / 100); *p++ = '.'; *p++ = (char)('0' + cfg.sscan_hz / 10 % 10); *p++ = (char)('0' + cfg.sscan_hz % 10); *p = 0; s_cat(p, " Hz"); return b; }
extern int og_uv; void og_uv_changed(void);
static void uv_changed(item *it) { (void)it; og_uv_changed(); }
static item it_video[] = {
 {"Remove 29:59 limit", IT_TOGGLE, FL_EXP, IC_TIMER, &cfg.rec_limit_off, 0,0, 0,0,0,0, limit_changed, 0, "Patches the limit check in RAM; reverts at power cycle", 0},
 {"Hidden quality", IT_CHOICE, FL_EXP, IC_MOVIE_FILTER, &cfg.vq, VQN, N(VQN), 0,0,0,0, video_changed, 0, "Hidden encoder modes (MP4). Records fine; clips play on a computer, not in the camera. Set back to Camera menu before power-off", 0},
 {"4K bitrate (experimental)", IT_CHOICE, FL_EXP, IC_SPEED, &cfg.br4k, BR4K, N(BR4K), 0,0,0,0, video_changed, 0, "4K modes incl. 4K 24p and open gate: encoder target raised; needs a V60+ card. Experimental: may stop or block recording (then set Camera, or pull the battery). Camera at every start", 0},
 {"Open gate", IT_CHOICE, FL_EXP, IC_ASPECT_RATIO, &cfg.open_gate, GATE, N(GATE), 0,0,0,0, video_changed, 0, "Rec Quality 4K 24p + Aspect Ratio 4:3: 3328x2496 24p from the full sensor height (crop 1.11). Not with 4K Photo", 0},
 {"4K 24p", IT_CHOICE, FL_EXP, IC_MOVIE_FILTER, &cfg.c24, C24, N(C24), 0,0,0,0, video_changed, 0, "Set Rec Quality 4K 24p first. 24.00p crop, or 23.98/24.00p full width (Aspect Ratio 16:9). Not with Open gate / Hidden quality", 0},
 {"Ultraviolet", IT_TOGGLE, FL_EXP, IC_VIGNETTE, &og_uv, 0,0, 0,0,0,0, uv_changed, 0, "Full-sensor open gate only: swaps the sensor's colour phase for a purple dream look", 0},
 {"Synchro Scan", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
 {"Synchro Scan", IT_TOGGLE, FL_EXP, IC_SHUTTER_SPEED, &cfg.sscan, 0,0, 0,0,0,0, sscan_changed, 0, "Creative Video mode: shutter 1/frequency to remove banding from screens and lights; the camera keeps showing its Tv", 0},
 {"Frequency", IT_INT, FL_EXP, IC_TUNE, &cfg.sscan_hz, 0,0, 2400,100000,10,0, sscan_hz_changed, 0, "0.1 Hz steps. Peek (DISP.) and turn the dial to tune it while watching the picture", inf_sshz},
 {"Audio", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
 {"Auto level control off", IT_TOGGLE, FL_EXP, IC_MIC, &cfg.alc_off, 0,0, 0,0,0,0, assist_changed2, 0, "Fixed microphone gain: no pumping, but watch for clipping", 0},
};
static const char *const GUIDES[] = {"Off", "2.39:1", "2:1", "1.85:1", "16:9", "4:3", "1:1", "4:5", "9:16"};
static const char *const DIM[] = {"Off", "20%", "40%", "60%", "80%", "Black"};
static const char *const SAFE[] = {"Off", "90% (action)", "80% (title)"};
static item it_over[] = {
 {"Frame guide", IT_CHOICE, FL_NEW, IC_CROP_FREE, &cfg.guides, GUIDES, N(GUIDES), 0,0,0,0, 0, 0, "Cinema and social-format frame lines over live view", 0},
 {"Outside the frame", IT_CHOICE, FL_NEW, IC_VIGNETTE, &cfg.guide_dim, DIM, N(DIM), 0,0,0,0, 0, 0, "Darkens the area the frame guide crops away. Tiles that would cover camera info leave a gap there", 0},
 {"Safe area", IT_CHOICE, FL_NEW, IC_CROP_FREE, &cfg.safe, SAFE, N(SAFE), 0,0,0,0, 0, 0, "Broadcast safe-area frame inside the picture (thirds and centre mark: use the camera's Guide Line / Center Marker)", 0},
};
static void ecm_changed(item *it) { (void)it; feat_apply_ecm(); menu_toast(feat_status(), 1600); }
static item it_expo[] = {
 {"Exposure comp. in M", IT_TOGGLE, FL_EXP, IC_EXPOSURE, &cfg.ecm, 0,0, 0,0,0,0, ecm_changed, 0, "Lets the camera's own exposure compensation work in M (useful with Auto ISO)", 0},
 G9P_EXPO_ITEMS,   /* G9P */
};
static item it_focus[] = {
 G9P_FOCUS_ITEMS,   /* G9P */
};
static void camui_changed(item *it) { (void)it; feat_apply_camui(); menu_toast(feat_status(), 2000); }
static const char *const CAMACC[] = {"Stock", "S9 colours", "+ flat images", "+ black background", "+ typeface", "Full S9 (rows)"};
static const char *const THEMES[] = {"Lumix yellow", "Leica red", "Teal", "Mono"};
static const char *const COMBO[] = {"Hold MENU", "Hold DISP.", "Hold Fn1"};
static const char *const SPLASH[] = {"Off", "LED", "Screen", "LED + Screen"};   /* phase 3: cfg.splash */
static const char *const MSTYLE[] = {"NOVA", "Lumix S9"};               /* S9: */
static void s9_style_changed(item *it) { (void)it; menu_close(); menu_open(); }   /* S9: reopen in the chosen style */
static const char *const ONOFF2[] = {"OFF", "ON"};                      /* S9: */
static const char *const S9BAR[] = {"Yellow (S9)", "Amber"};            /* S9 (build 3) */
static const char *lang_choices[NOVA_LANG_MAX + 1];
static void lang_changed(item *it) { (void)it; i18n_tick(); pages_lang_names(); }
void pages_lang_names(void) { for (int i = 0; i <= NOVA_LANG_MAX && i < i18n_nlangs(); i++) lang_choices[i] = i18n_lang_name(i); }   /* native names the current fonts can draw */
static void playback_change(item *it)
{
    if (!playback_set(*it->val)) menu_toast(tr("Playback unchanged"), 1800);
}
static const char *const HOLD_FN[] = {"Off", "Pause colour", "Film Simulation", "Live LUT", "Fine-tune", "Recall film tuning"};
#if !QUICK_FN1_ENABLED
static const char *fn1_disabled(item *it) { (void)it; return tr("Off"); }
#endif
#define HOLD_ROW(i) {"Hold Fn" #i, IT_CHOICE, FL_EXP, IC_TOUCH_APP, &quick_fn[(i)-1], HOLD_FN, N(HOLD_FN), 0,0,0,0, 0, 0, "In live view hold for 0.55 s and release. Existing assignments win", 0}
static item it_disp[] = {
 {"Language", IT_CHOICE, 0, IC_APPS, &cfg.lang, lang_choices, NOVA_LANG_MAX + 1, 0,0,0,0, lang_changed, 0, "Auto follows the camera's language. Translations come from NOVALANG.BIN on the card; without it NOVA stays in English", 0},
#ifndef NOVA_NO_S9                                                          /* S9: */
 {"Menu style", IT_CHOICE, 0, IC_APPS, &s9_enabled, MSTYLE, N(MSTYLE), 0,0,0,0, s9_style_changed, 0, "Lumix S9: a short MENU press opens one S9-style menu for camera settings and NOVA; holding MENU still opens this NOVA menu", 0},   /* S9: */
 {"S9 menu guide line", IT_CHOICE, 0, IC_INFO, &s9_guide, ONOFF2, N(ONOFF2), 0,0,0,0, 0, 0, "Soft keys at the bottom of the S9 menu (off = exact S9 row pitch)", 0},   /* S9: */
 {"S9 selection colour", IT_CHOICE, 0, IC_PALETTE, &s9_bar, S9BAR, N(S9BAR), 0,0,0,0, 0, 0, "Yellow as in the S9 manual art (default) or the amber of the real S9 screen", 0},   /* S9 (build 3) */
#endif
 {"Accent colour", IT_CHOICE, 0, IC_PALETTE, &cfg.theme, THEMES, N(THEMES), 0,0,0,0, theme_changed, 0, 0, 0},
 {"Open NOVA with", IT_CHOICE, 0, IC_SETTINGS, &cfg.open_combo, COMBO, N(COMBO), 0,0,0,0, 0, 0, "A short press keeps its normal camera function", 0},
 {"Status chip in live view", IT_TOGGLE, 0, IC_VISIBILITY, &cfg.hud, 0,0, 0,0,0,0, 0, 0, "Shows the active look while shooting", 0},
 {"Start-up indicator", IT_CHOICE, 0, IC_AUTO_AWESOME, &cfg.splash, SPLASH, N(SPLASH), 0,0,0,0, 0, 0, "Shows that NOVA is starting and when it is ready, then disappears by itself: a chip on the screen and / or the camera's lamp", 0},
 {"Touch control", IT_TOGGLE, 0, IC_TOUCH_APP, &menu_touch_on, 0,0, 0,0,0,0, 0, 0, "On by default: tap any row, drag to scroll, swipe from the left edge to go back. Off: NOVA's menus ignore taps (the panel still never reaches the camera while a menu is open)", 0},
 {"Larger text", IT_TOGGLE, 0, IC_VISIBILITY, &menu_large_text, 0,0, 0,0,0,0, 0, 0, "Larger NOVA labels where they fit and larger help text", 0},
 {"High contrast", IT_TOGGLE, 0, IC_VISIBILITY, &menu_contrast, 0,0, 0,0,0,0, 0, 0, "Brighter secondary text in NOVA menus", 0},
 G9P_DISP_ITEMS,   /* G9P */
 {"Camera UI", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
 {"Camera menu theme", IT_CHOICE, FL_EXP, IC_PALETTE, &cfg.cam_accent, CAMACC, N(CAMACC), 0,0,0,0, camui_changed, 0, "Restyles the camera's own menus like recent Lumix bodies; each level adds one part", 0},
 {"Red frame while recording", IT_TOGGLE, FL_EXP, IC_VIDEOCAM, &cfg.rec_frame2, 0,0, 0,0,0,0, 0, 0, "As on recent Lumix bodies", 0},
 {"Long presses", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
#if QUICK_FN1_ENABLED
 HOLD_ROW(1),
#else
 {"Hold Fn1", IT_INFO, 0, IC_INFO, 0,0,0, 0,0,0,0, 0, 0, "Disabled on 1.3. A tap can open filters instead of Post Focus", fn1_disabled},
#endif
 HOLD_ROW(2), HOLD_ROW(3), HOLD_ROW(4),
 {"Identify Fn3", IT_ACTION, FL_EXP, IC_TOUCH_APP, 0,0,0, 2,0,0,0, quick_identify, 0, "Required each start for this key", quick_status},
 {"Identify Fn4", IT_ACTION, FL_EXP, IC_TOUCH_APP, 0,0,0, 3,0,0,0, quick_identify, 0, "Required each start for this key", quick_status},
 {"Live view", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
 {"Compact colour chip", IT_TOGGLE, 0, IC_VISIBILITY, &compact_chip, 0,0, 0,0,0,0, 0, 0, "With status chip on, show film, LUT and battery bars", 0},
#if NOVA_FW == 13 || defined(CUBE_HOST)
 {"High quality playback", IT_TOGGLE, FL_EXP, IC_MONITOR, &playback_hq, 0,0, 0,0,0,0, playback_change, 0, "Use main JPEG at 1x until power off. May open more slowly", 0},
#endif
#if NOVA_FW == 13
 {"Scale finder", IT_TOGGLE, FL_EXP, IC_MONITOR, &finder_scale, 0,0, 0,0,0,0, 0, 0, "Centre NOVA in the finder until power off. Test on LCD first", 0},
#endif
};
#undef HOLD_ROW
extern int ucam_hud_on, ucam_ui_on;   /* usbcam.c: NOVA.CFG webcam_hud; 1 while a stream runs (refreshed by ucam_poll) */
static void act_webcam(item *it)       /* plain On/Off: On starts the basic stream (the PC app starts 1080p itself), Off stops any */
{
    int want = *it->val;
    if (want != feat_webcam_running()) feat_webcam_toggle();
    *it->val = feat_webcam_running();
    if (want && !*it->val) menu_toast(feat_status(), 2200);   /* only a refusal is reported */
}
#ifdef NOVA_RAM
#include "ramdiag.h"
#include "graindiag.h"
static void act_ram(item *it) { (void)it; ram_open(); }
static void act_grain_diag(item *it) { (void)it; grain_diag_open(); }
static void act_lens_diag(item *it) { (void)it; lens_diag_open(); }
#endif
static item it_tools[] = {
#ifdef NOVA_RAM
 {"RAM monitor", IT_ACTION, FL_EXP, IC_MEMORY, 0, 0,0, 0,0,0,0, act_ram, 0, "Pool 3 and optional USB preview test", 0},
 {"Grain timing", IT_ACTION, FL_EXP, IC_TEXTURE, 0, 0,0, 0,0,0,0, act_grain_diag, 0, "Last 16 processing passes with Lumix grain requested", 0},
 {"Lens D13", IT_ACTION, FL_EXP, IC_INFO, 0, 0,0, 0,0,0,0, act_lens_diag, 0, "Read lens and mode without changing settings", 0},
#endif
#ifdef NOVA_TEST
 {"Screenshot", IT_ACTION, FL_EXP, IC_SCREENSHOT_MONITOR, 0, 0,0, 0,0,0,0, act_shot, 0, "Save the screen overlay to the card as a BMP", 0},
#endif
 {"NOVA settings", IT_INFO, FL_LIVE, IC_SAVE, 0, 0,0, 0,0,0,0, 0, 0, "Last verified save in this session", inf_cfg},
 {"Redundant saves", IT_TOGGLE, 0, IC_SAVE, &cfg_redundant, 0,0, 0,0,0,0, 0, 0, "Keep CFG and alternate two verified copies. Turn off to export back to CFG", 0},
 {"Retry save", IT_ACTION, 0, IC_SAVE, 0, 0,0, 0,0,0,0, retry_cfg, 0, "Retry pending changes when safe after closing the menu", 0},
 {"Reset NOVA settings", IT_ACTION, FL_DANGER, IC_RESTART_ALT, 0, 0,0, 0,0,0,0, act_reset, 0, "Every NOVA setting back to its default and switched off; deletes NOVA.CFG", 0},
 {"USB webcam", IT_TOGGLE, FL_EXP, IC_USB, &ucam_ui_on, 0,0, 0,0,0,0, act_webcam, 0, "Streams the camera picture over USB to the GX80 Webcam app on the PC", 0},
 {"Webcam: camera HUD (experimental)", IT_TOGGLE, FL_EXP, IC_USB, &ucam_hud_on, 0,0, 0,0,0,0, 0, 0, "Adds the camera's HDMI on-screen info to the webcam picture. Experimental: may stop the stream after some seconds. Without HUD is the stable mode", 0},
 G9P_TOOLS_ITEMS,   /* G9P */
#if NOVA_FW == 13 || defined(CUBE_HOST)
 {"Photo recipe", IT_HEADER, 0, -1, 0,0,0,0,0,0,0,0,0,0,0},
 {"Tag next photo", IT_ACTION, FL_EXP, IC_PHOTO_CAMERA, 0,0,0,0,0,0,0, photo_arm, 0, "One still. Press again to cancel. No files opened", photo_status},
 {"Keep photo recipe", IT_ACTION, FL_DANGER, IC_SAVE, 0,0,0,0,0,0,0, photo_keep, 0, "Confirm file number to replace the last note in CFG", photo_status},
 {"Clear photo recipe", IT_ACTION, FL_DANGER, IC_RESTART_ALT, 0,0,0,1,0,0,0, photo_keep, 0, "Remove the saved note from CFG", photo_saved},
#endif
};
static const char *inf_shots(item *it) { (void)it; static char b[16]; fmt_int(b, (int)p_peek32(0x41e04)); return b; }
static const char *inf_fw(item *it)
{
    (void)it;
#if defined(CUBE_HOST)
    return "Simulator";
#elif NOVA_FW == 13
    return "GX80 1.3";
#else
    return "1.2 + loader v6";
#endif
}
static const char *inf_ver(item *it) { (void)it; return NOVA_VERSION; }
static item it_about[] = {
 {"NOVA", IT_INFO, 0, IC_AUTO_AWESOME, 0, 0,0, 0,0,0,0, 0, 0, "Runs from the SD card, in RAM only. Battery out = gone.", inf_ver},
 {"Firmware", IT_INFO, 0, IC_MEMORY, 0, 0,0, 0,0,0,0, 0, 0, 0, inf_fw},
 {"Shutter count", IT_INFO, 0, IC_PHOTO_CAMERA, 0, 0,0, 0,0,0,0, 0, 0, "Releases counted by the camera since it was made", inf_shots},
};
static const page pg_looks = {"Looks", IC_PALETTE, it_looks, N(it_looks), curve_panel};
static const page pg_video = {"Video", IC_VIDEOCAM, it_video, N(it_video), 0};
static const page pg_expo = {"Exposure", IC_EXPOSURE, it_expo, N(it_expo), 0};
static const page pg_focus = {"Focus", IC_CENTER_FOCUS_STRONG, it_focus, N(it_focus), 0};
static const page pg_over = {"Overlays", IC_GRID_ON, it_over, N(it_over), 0};
static const page pg_disp = {"Interface", IC_MONITOR, it_disp, N(it_disp), 0};
static const page pg_tools = {"Tools", IC_BUILD, it_tools, N(it_tools), 0};
static const page pg_about = {"About", IC_INFO, it_about, N(it_about), 0};
/* Exposure and Focus share a settings list with one intervening header. */
_Static_assert(N(it_expo) + 1 + N(it_focus) <= SETTINGS_ROWS, "Exposure & Focus overflow");
_Static_assert(N(it_looks) <= SETTINGS_ROWS && N(it_video) <= SETTINGS_ROWS &&
               N(it_over) <= SETTINGS_ROWS && N(it_disp) <= SETTINGS_ROWS &&
               N(it_tools) <= SETTINGS_ROWS && N(it_about) <= SETTINGS_ROWS &&
               N(it_tone) <= SETTINGS_ROWS && N(it_mixh) <= SETTINGS_ROWS &&
               N(it_mix) <= SETTINGS_ROWS, "Settings page overflow");
static const page *const TABS[] = {&pg_looks, &pg_video, &pg_expo, &pg_focus, &pg_over, &pg_disp, &pg_tools, &pg_about};
static void theme_changed(item *it)
{
    (void)it;
    static const u32 acc[] = { RGB(255,196,0), RGB(226,36,44), RGB(40,200,190), RGB(236,236,240) };
    static const u32 acct[] = { RGB(20,16,0), RGB(255,255,255), RGB(0,24,22), RGB(16,16,18) };
    T.accent = acc[cfg.theme]; T.accent_text = acct[cfg.theme];
    T.bg = (T.bg & 0xffffff) | ((u32)(cfg.opacity * 255 / 100) << 24);
}
void pages_init(void)
{
    pages_lang_names();
    theme_changed(0);
    menu_init(TABS, N(TABS));
    s9_init();                                                              /* S9: */
}

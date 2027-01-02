/* No access to DCIM. Arm one observation, then require a separate user
 * confirmation of the displayed DCF number to replace the one saved note. */
#include "photo_note.h"
#include "feat.h"
#include "can.h"
#include "i18n.h"
#include "utf8.h"
#include "g9_rating.h"

extern volatile u32 nova_card_events;
enum { IDLE, ARMED, PRESSED, SETTLING, REVIEW, MISSED };
static int state, down;
static u32 target, at, card;
static char candidate[192], saved[192];

static u32 checksum(const char *s, int n)
{
    u32 value = 37;
    for (int i = 0; i < n; ++i) value = (33 * value + (u8)s[i]) & 0x0fffffffu;
    return value;
}
static char *name_hex(char *dst, const char *name)
{
    char text[32];
    int n = utf8_copy(text, name, sizeof text);
    for (int i = 0; i < n; ++i) dst += fmt_hex(dst, (u8)text[i], 2);
    *dst++ = ',';
    *dst = 0;
    return dst;
}
static void snapshot(void)
{
    /* DCF + six small decimal fields, at most 2 x 62 hex digits and a check. */
    candidate[0] = 0;
    char *p = s_cat(candidate, "v1,P");
    p += fmt_int(p, (int)(target >> 16) * 10000 + (int)(target & 65535));
    *p++ = ',';
    int values[] = {cfg.film_var, cfg.look_strength, feat_grain_level(), cfg.grain_type,
                    feat_grain_pending(), ui_lut_strength};
    for (int i = 0; i < 6; ++i) {
        p += fmt_int(p, values[i]);
        *p++ = ',';
    }
    p = name_hex(p, cfg.look ? film_name(cfg.look) : "");
    p = name_hex(p, cfg.lut > 0 && cfg.lut <= n_luts ? lut_name[cfg.lut - 1] : "");
    fmt_int(p, checksum(candidate, (int)(p - candidate)));
}

void photo_reset(void)
{
    state = IDLE;
    saved[0] = 0;
}
void photo_arm(item *it)
{
    (void)it;
    if (state >= ARMED && state <= REVIEW) {
        state = IDLE;
        menu_toast(tr("Cancelled"), 1300);
        return;
    }
    if (!feat_photo_ready() || feat_colour_paused() || cfg_redundant) {
        menu_toast(tr("Need live view and ordinary CFG"), 1800);
        return;
    }
    /* On GX80 1.3 the counter names the NEXT still. A single advance
     * confirms this exposure, but the new value belongs to the next one.
     * Refuse an uninitialised number or a possible folder rollover. */
    target = g9r_last_shot_id();
    u32 folder = target >> 16, file = target & 65535;
    if (folder < 100 || folder > 999 || !file || file >= 9999) {
        menu_toast(tr("Check file number"), 1600);
        return;
    }
    state = ARMED;
    down = 0;
    card = nova_card_events;
    at = p_ticks();
    menu_toast(tr("Close menu and take one photo"), 1600);
}
void photo_poll(u32 now, int open)
{
    if (state == IDLE || state == MISSED) return;
    if (card != nova_card_events || p_recording() || feat_webcam_running() || cfg_redundant ||
        feat_colour_paused() || feat_preview_active()) { state = MISSED; return; }
    u32 id = g9r_last_shot_id();
    int full = !open && (nova_raw_keys() & 2);
    if (full && !down) {
        if (state != ARMED) { state = MISSED; return; }
        snapshot();
        state = PRESSED;
        at = now;
    }
    down = full;
    if (state == ARMED && (id != target || now - at >= 60000)) state = MISSED;
    if (state == PRESSED) {
        if (id == target + 1) { state = SETTLING; at = now; }
        else if (id != target || now - at >= 15000) state = MISSED;
    }
    if (state == SETTLING || state == REVIEW) {
        if (id != target + 1) state = MISSED;
        else if (!down && now - at >= 4000) state = REVIEW;
    }
}
static const char *number(const char *row)
{
    static char name[9];
    p_memcpy(name, row + 3, 8);
    name[8] = 0;
    return name;
}
const char *photo_status(item *it)
{
    (void)it;
    if (state == REVIEW) return number(candidate);
    if (state == ARMED) return tr("Armed");
    if (state == PRESSED || state == SETTLING) return tr("Waiting");
    return state == MISSED ? tr("Not matched") : tr("Off");
}
const char *photo_saved(item *it)
{
    (void)it;
    return saved[0] ? number(saved) : "-";
}
void photo_keep(item *it)
{
    char old[sizeof saved];
    if (!feat_photo_ready() || cfg_redundant || (!it->min && card != nova_card_events)) {
        menu_toast(tr("Camera busy"), 1600);
        return;
    }
    if (it->min) {
        saved[0] = 0;
        state = IDLE;
        menu_toast(tr("Note cleared"), 1400);
        return;
    }
    if (state != REVIEW || g9r_last_shot_id() != target + 1) {
        menu_toast(tr("Check file number"), 1600);
        return;
    }
    p_memcpy(old, saved, sizeof old);
    p_memcpy(saved, candidate, sizeof saved);
    if (!feat_settings_fit()) {
        p_memcpy(saved, old, sizeof old);
        menu_toast(tr("Settings full"), 1600);
        return;
    }
    state = IDLE;
    menu_toast(tr("Note queued"), 1400);
}
char *photo_save(char *dst, char *end)
{
    if (!saved[0]) return dst;
    int n = 0;
    while (saved[n]) ++n;
    if (end - dst <= n + 12) return 0;
    return s_cat(s_cat(s_cat(dst, "photo_note="), saved), "\n");
}
/* Treat names as opaque hex here. The Mac validates every field before
 * creating a sidecar. A bad or duplicate row cannot shadow the backup. */
int photo_load(const char *text)
{
    const char *found = 0;
    int len = 0;
    for (const char *s = text; *s;) {
        const char *start = s;
        while (*s && *s != '\n') ++s;
        int n = (int)(s - start);
        if (*s) ++s;
        int i = 0;
        while (i < n && i < 11 && start[i] == "photo_note="[i]) ++i;
        if (i != 11) continue;
        if (found || n < 36 || n - 11 >= (int)sizeof saved) return 0;
        found = start + 11;
        len = n - 11;
        if (found[0] != 'v' || found[1] != '1' || found[2] != ',' || found[3] != 'P' ||
            found[11] != ',') return 0;
        for (int j = 4; j < 11; ++j) if (found[j] < '0' || found[j] > '9') return 0;
        int k = len;
        while (k && found[k - 1] != ',') --k;
        char digits[12];
        if (!k || fmt_int(digits, checksum(found, k)) != len - k) return 0;
        for (int j = k; j < len; ++j) if (found[j] != digits[j-k]) return 0;
    }
    if (found) p_memcpy(saved, found, len);
    saved[len] = 0;
    return 1;
}

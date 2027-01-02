/* Only the key task touches the pending gesture. The menu task owns actions
 * and identification. No SD access, menu calls or colour changes in a scan. */
int quick_fn[4];
/* Never capture a disabled key, even if a stale action survives in RAM.
 * K_FN1 remains reserved during Fn3/Fn4 identification. */
static u32 fn_bits[4] = {QUICK_FN1_ENABLED ? K_FN1 : 0, K_FN2};
static u32 captured;
static int ticks_held, shortcut, pulse_left;

void quick_reset(void)
{
    captured = 0;
    ticks_held = shortcut = pulse_left = 0;
}

static int live_keys(void)
{
    return p_plain_shooting() && !p_recording() && !feat_webcam_running();
}

int quick_scan(u32 *keys, u32 combo, int may_start)
{
    u32 raw = keys[0];
    if (pulse_left) {
        /* Never carry a replay onto a different screen or into another key. */
        if (raw || !live_keys()) { quick_reset(); return 0; }
        keys[0] |= captured;
        keys[1] |= captured;
        if (!--pulse_left) quick_reset();
        return 0;
    }
    if (!captured) {
        if (!may_start || !raw || (raw & combo)) return 0;
        int i = 0;
        while (i < 4 && fn_bits[i] != raw) ++i;
        if (i == 4 || !quick_fn[i] ||
            (cfg.g9_fna_fn && cfg.g9_fna_btn == i + 1) ||
            (cfg.g9_fnb_fn && cfg.g9_fnb_btn == i + 1) || !live_keys()) return 0;
        captured = raw;
        shortcut = quick_fn[i];
    }
    if ((raw & ~captured) || !live_keys()) shortcut = 0;
    if (raw & captured) {
        keys[0] &= ~captured;
        keys[1] &= ~captured;
        if (ticks_held < 55) ++ticks_held;
        return 0;
    }
    if (shortcut && ticks_held < 55) {
        keys[0] |= captured;
        keys[1] |= captured;
        pulse_left = 7; /* same eight scans as the NOVA opening combo */
        return 0;
    }
    int action = shortcut;
    quick_reset();
    return action;
}

void quick_dispatch(int action)
{
    if (action < QUICK_COLOUR || action > QUICK_RECALL || menu_is_open() ||
        nova_raw_keys() || !feat_photo_ready()) return;
    if (action == QUICK_COLOUR) { feat_note(feat_colour_toggle(), 1400); return; }
    if (feat_colour_paused()) { feat_note(tr("Colour paused"), 1400); return; }
    if (action == QUICK_RECALL) { feat_note(tr(stock_action(STOCK_RECALL)), 1400); return; }
    sp = 0;
    menu_open_classic();
    if (action == QUICK_TUNE) push(SC_PAGE, SECT_FINETUNE, 0);
    else open_section(action == QUICK_LUT);
}

/* Fn3 and Fn4 have no verified raw masks in the GX80 port. Require two
 * independent matching events and explicit confirmation for this boot.
 * Neither a config file nor an existing key can supply an input mask. */
static int identifying, matches;
static u32 candidate;
static int identify_key(u32 key)
{
    const u32 reserved = 7u | K_UP | K_DOWN | K_LEFT | K_RIGHT | K_FN2 | K_PLAY |
        K_AFAE | K_DISP | K_MENU | K_MOVIE | K_DIAL | K_FN1 | 0xff000000u;
    if (key == K_MENU && matches == 2) {
        fn_bits[identifying] = candidate;
        return 0;
    }
    if (!key || (key & (key - 1)) || (key & reserved) || key == fn_bits[identifying ^ 1]) {
        matches = -1;
    } else {
        matches = matches == 1 && key == candidate ? 2 : 1;
        candidate = key;
    }
    return 1;
}

static void identify_draw(int x, int y, int w, int h, u32 t)
{
    (void)h; (void)t;
    int es = i18n_lang() == LANG_ES;
    g_textb(&F_MDB, x, y + 28, identifying == 2 ? "Fn3" : "Fn4", C_ACCENT, 0);
    const char *hint = matches < 0 ? (es ? "Tecla reservada. Repite desde el principio." : "Reserved key. Start again.") :
        matches == 2 ? (es ? "SET para usarla hasta apagar" : "SET to use until power off") :
        matches == 1 ? (es ? "Suelta y vuelve a pulsar la misma tecla" : "Release and press the same key again") :
        (es ? "Pulsa solo la tecla indicada" : "Press only the indicated key");
    g_textb_fit(&F_MD, x, y + 95, hint, C_TEXT, 0, w);
    if (matches > 0) {
        char hex[9];
        fmt_hex(hex, candidate, 8);
        g_textb(&F_SM, x, y + 152, hex, C_TEXT2, 0);
    }
}
void quick_identify(item *it)
{
    identifying = it->min;
    matches = 0;
    menu_run_app(identify_draw, identify_key);
}
const char *quick_status(item *it)
{
    return tr(fn_bits[it->min] ? "Ready" : "Unassigned");
}

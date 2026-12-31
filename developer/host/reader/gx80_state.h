/* Native test double of the read-only lens API. No firmware or memory access. */
#pragma once
#if !defined(NOVA_TEST_READER) || defined(CUBE_HOST) || NOVA_FW != 12
#error "Only the desktop reader test is allowed to include this file"
#endif
#include <stdlib.h>
#include <string.h>
extern lens_info sim_lens;
extern int sim_ready, sim_dial, sim_mode;
enum { ST_MODE_P = 0x0b, ST_MODE_A = 0x10 };
static int fault(const char *kind) {
    const char *request = getenv("LAB_READER_FAULT");
    return request && strcmp(request, kind) == 0;
}
static int mode_code(int n) { return n == 1 ? ST_MODE_P : n == 2 ? ST_MODE_A : -1; }
static int st_mode_dial(void) { return mode_code(sim_dial); }
static int st_mode(void) { return mode_code(sim_mode); }
static int st_cam_mode(void) { return sim_ready && !fault("not-photo") ? 1 : 6; }
static int st_recording(void) { return fault("recording"); }
static int st_card_present(void) { return !fault("no-card"); }
static int st_card_busy(void) { return fault("busy-card"); }
static int st_drive_raw(void) { return fault("drive-13") ? 13 : 0; }
static int st_lens_attached(void) {
    static unsigned calls;
    if (fault("detach")) return (++calls & 1u) != 0;
    return sim_lens.name[0] != 0;
}
static const char *st_lens_name(void) {
    static unsigned calls;
    static char duplicate[MODEL_MAX];
    if (fault("different-buffer") && (++calls & 1u)) {
        memcpy(duplicate,sim_lens.name,sizeof duplicate);
        return duplicate;
    }
    if (fault("null")) return NULL;
    if (fault("empty")) return "";
    if (fault("spaces")) return "   ";
    if (fault("control")) return "SIM\tPRIME";
    if (fault("long")) return "01234567890123456789012345678901";
    return sim_lens.name;
}
static int st_lens_wide_mm(void) {
    if (fault("zero")) return 0;
    if (fault("reversed")) return sim_lens.tele + 1;
    return sim_lens.wide;
}
static int st_lens_tele_mm(void) {
    return fault("out-of-range") ? 2001 : sim_lens.tele;
}

/* Synthetic encoder flags. Compile as a 32-bit UCAM_HOST test with Clang. */
#define UCAM_HOST
#include "usbcam.c"

static u32 now, running, delayed, starts, stops;

u32 p_ticks(void) { return now; }
int p_recording(void) { return 0; }
u32 p_peek32(u32 a) { return (a == UCAM_FW_ENC || a == UCAM_FW_ENC + 4) ? running : 0; }
u16 p_peek16(u32 a) { return 0; }
u8 p_peek8(u32 a) { return 0; }
void p_poke32(u32 a, u32 v) {}
void p_poke8(u32 a, u8 v) {}
void p_code_patch(u32 a, const u8 *b, u32 n) { __builtin_trap(); }
int ui_hook_active(void) { return 0; }
int ui_hook_enable(void) { return 0; }
int ui_call(u32 fn, u32 a, u32 b, u32 c, u32 d) { return 0; }
u32 p_call(u32 fn, u32 a, u32 b, u32 c, u32 d) {
    if (fn != (UCAM_FW_ENC_ONOFF | 1u)) __builtin_trap();
    if (a) {
        starts++;
        if (!delayed) running = 1;
    } else {
        stops++;
        running = 0;
    }
    return 0;
}

static void poll(u32 t) { now = t; ucam_poll(); }

unsigned exercise(unsigned scenario) {
    ucam_init();
    H->state = UCAM_ST_RUN;
    H->format = UCAM_FMT_MJPEG;
    lay_on = 1;
    if (scenario == 3) {
        poll(5000);
        return starts == 1 && !stops ? 0 : 4;
    }
    running = 1;
    delayed = (scenario == 2);
    heal_t0 = lay_done_tick = 2000;
    heal_stage = 1;
    heal_t = 3500;
    poll(5000);
    if (starts || stops != 1) return 5;
    if (scenario == 0) {
        poll(5001);
        poll(5299);
        if (starts) return 1;
    }
    poll(5300);
    if (scenario == 2) {
        poll(5301);
        poll(7299);
        if (starts != 1) return 3;
        poll(7300);
        return starts == 2 ? 0 : 6;
    }
    return starts == 1 && stops == 1 ? 0 : 2;
}

/* Optional 1.3 diagnostic. Only the still-grain worker submits bands. */
#pragma once
#include "plat.h"

enum { GRAIN_CONTINUE, GRAIN_LUMIX, GRAIN_QUEUE, GRAIN_HOLD, GRAIN_NATIVE };
enum { GRAIN_KEEP = 16, GRAIN_LOST = 1u << 10, GRAIN_BUSY = 1u << 11 };

/* The first band supplies the actual worker decision and full pass area.
 * The worker may develop more than one image for a shutter release.
 * All ticks are unsigned milliseconds on the same wrapping firmware clock. */
void grain_diag_band(u32 path, u32 level, u32 pixels, int last, u32 enter, u32 blended, u32 end);
void grain_diag_reject(void);
void grain_diag_open(void);

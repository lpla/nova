/* Optional GX80 RAM profile. No command field, allocation or file I/O. */
#pragma once
#include "plat.h"

enum { RAM_IDLE, RAM_ARMED, RAM_ON, RAM_ON_FILM, RAM_ON_BOTH, RAM_ON_A,
       RAM_STOP, RAM_OFF, RAM_OFF_FILM, RAM_OFF_BOTH, RAM_OFF_A, RAM_DONE, RAM_ABORT };
enum { RAM_VALID = 1, RAM_MENU = 2, RAM_COMPACT = 4, RAM_REC = 8, RAM_PREVIEW = 16,
       RAM_ORIGINAL = 32, RAM_LIVE = 64, RAM_PAGE = 128 };
enum { LEASE_OK, LEASE_BUSY, LEASE_REC, LEASE_QUERY, LEASE_SMALL, LEASE_ALLOC };
enum { RAM_CANCEL = 1, RAM_TIMEOUT, RAM_MODE, RAM_USB, RAM_COLOUR, RAM_QUERY, RAM_POWER };

/* 32 little-endian words in previously reserved GXCM space. Zero or unequal
 * sequence words mean an incomplete snapshot. The producer is the NOVA task. */
typedef struct {
    u32 seq, version, epoch, tick;
    u32 flags, phase, reason, samples;
    u32 free_bytes, largest, min_free, min_largest;
    u32 query_errors, requested, leased, granted;
    u32 refused, released, lease_reason, release_errors;
    u32 film, lut, camera, produced;
    u32 dropped, too_big, last_err, stalls;
    u32 phase_min, phase_samples, battery, end;
} ram_sample;

int p_pool3(u32 info[3]);
void ram_lease(u32 bytes, u32 reason);
void ram_release(int failed);
void ram_reset(void);
void ram_poll(u32 now);
void ram_open(void);
void lens_diag_open(void);

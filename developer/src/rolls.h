#pragma once
#include "plat.h"

enum { ROLL_N = 8, LENS_N = 4, MODEL_MAX = 32 };
typedef struct { char name[MODEL_MAX]; int wide, tele; } lens_info;
extern int roll_auto;
void roll_reset(void);
int roll_count(void);
int roll_at(int i);
void roll_manual(int film);
int roll_saved(const int *field);
char *roll_save(char *p, char *end);
void roll_load(const char *key, int length, const char *value);
void roll_finish(void);
void roll_poll(u32 now, int allow);
const char *roll_bind(int remove);
const char *roll_status(void);
const char *roll_name(void);
int roll_map(void);
void roll_enable(void);
int feat_try_film(int id);
#ifdef CUBE_HOST
extern lens_info sim_lens;
extern int sim_ready, sim_dial, sim_mode;
void roll_demo(void);
#endif

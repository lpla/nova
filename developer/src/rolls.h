#pragma once
#include "plat.h"

enum { LENS_N = 4, MODEL_MAX = 32 };
typedef struct { char name[MODEL_MAX]; int wide, tele; } lens_info;
extern int roll_auto;
void roll_reset(void);
int roll_count(void);
int roll_at(int i);
void roll_manual(int film);
void roll_confirm_lut(void);
int roll_saved(const int *field);
char *roll_save(char *p, char *end);
void roll_load(const char *key, int length, const char *value);
void roll_finish(void);
void roll_poll(u32 now, int allow);
const char *roll_bind(int remove);
const char *roll_recall(void);
const char *roll_status(void);
const char *roll_name(void);
int roll_map(void);
void roll_enable(void);
/* Simulator recipe. Movie, exposure and native camera controls are outside this model. */
typedef struct {
    int film, strength, variant, wb, warmth, tint, contrast, grain, texture;
    int variant_key;
} roll_recipe;
void roll_snapshot(roll_recipe *r);
void roll_restore(const roll_recipe *r);
enum { STOCK_SAVE, STOCK_RECALL, STOCK_DELETE };
const char *stock_action(int action);
int stock_saved(int id);
int stock_prepare(int id, roll_recipe *r);
int roll_verify(const char *text, int required);
int roll_bound_strength(void);
int roll_differs(void);
int roll_slots(void);
#ifdef CUBE_HOST
extern int lab_recipe_limit, lab_save_issue;
#endif
int feat_recipe_key(int film, int variant);
int feat_try_recipe(const roll_recipe *recipe);
#ifdef CUBE_HOST
extern lens_info sim_lens;
extern int sim_ready, sim_dial, sim_mode;
void roll_demo(void);
#endif

#pragma once
#include "plat.h"

/* Runtime ids are one-based for both media. Zero is Off, never a library item. */
enum library_list { FILM_STARS, LUT_STARS, FILM_HISTORY, LUT_HISTORY, LIBRARY_LISTS };
enum { LIBRARY_STARS = 48, LIBRARY_RECENT = 8 };
enum star_result { STAR_UNAVAILABLE, STAR_ADDED, STAR_REMOVED, STAR_FULL };

int library_count(enum library_list list);
int library_hidden(enum library_list list);
int library_at(enum library_list list, int index);
int library_contains(enum library_list list, int id);
enum star_result library_toggle(enum library_list list, int id);
void library_remember(enum library_list list, int id);
void library_reset(void);
void library_refresh(void);
char *library_save(char *p, char *end, int active_lut);
int library_read(const char *text, int required);
int library_loaded(void);
int library_active_lut(void);
u32 library_film_key(int id);
int library_resolve_film(u32 key);
int library_resolve_lut(u32 key);

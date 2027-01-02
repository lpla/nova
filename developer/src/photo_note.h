/* Single, explicitly confirmed note for the offline XMP writer. */
#pragma once
#include "menu.h"
void photo_reset(void);
void photo_poll(u32 now, int open);
void photo_arm(item *it);
void photo_keep(item *it);
const char *photo_status(item *it);
const char *photo_saved(item *it);
char *photo_save(char *dst, char *end);
int photo_load(const char *text);

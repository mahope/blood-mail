#pragma once
#include <stdint.h>

/* 1 is yes, 0 is no, and -1 is that this system does not say. */
int32_t mail_look_dark(void);
int32_t mail_look_still(void);
/* How large text is, in percent, or -1. */
int32_t mail_look_size(void);
/* Begins to open the graphics card, and does not wait for it. */
int32_t mail_look_warm(void);

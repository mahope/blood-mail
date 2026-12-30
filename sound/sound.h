#pragma once
#include <stdint.h>

/* 1 when this system has the sounds, and 0 when not. */
int32_t mail_sound_can(void);
/* Begins to play one of them and does not wait: 1 is that of mail, 2 a soft one, 3 a bell and 4 an alarm. 1 is done, and 0 is that nothing is played. */
int32_t mail_sound_play(int32_t which);

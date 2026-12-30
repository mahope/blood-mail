#pragma once
#include <stddef.h>
#include <stdint.h>

/* The icon beside the clock, and what comes from there. Only Windows does something. Texts are UTF-8 without a zero at the end. All of this is
   called from the thread with the window, apart from what `mail_tray_find` does before there is one. */

/* What the owner has asked for since the last time, as a sum. */
#define TRAY_OPEN 1 /* the window is to be there */
#define TRAY_QUIT 2 /* the program is to end */
#define TRAY_MAIL 4 /* what the last message told about is to be opened */

/* Asks the program that has this name already to show its window: 1 is that it does, 0 is that there is none. */
int32_t mail_tray_find(const uint8_t *name, size_t length);
/* Takes the name for this program, and hears what is asked from now on: 1 is done, 2 is that another program has it and shows its window, 0 is that
   the system has no such thing, and -1 is failed. While the other one is ending, this waits for it, but not for ever. */
int32_t mail_tray_begin(const uint8_t *name, size_t length, const uint8_t *title, size_t title_length);
/* From here on nothing is heard and the icon is gone. The name is still taken. */
void mail_tray_leave(void);
/* Gives up the name too. */
void mail_tray_end(void);
/* Shows the icon, or takes it away. */
void mail_tray_icon(int32_t on);
/* What stands under the pointer, after the name of the program. */
void mail_tray_says(const uint8_t *text, size_t length);
/* What was asked for, waiting for it as long as this in milliseconds. */
int32_t mail_tray_wait(int32_t most);
/* A message beside the clock. It makes no sound, and Windows holds it back when the owner does not want to be disturbed. */
void mail_tray_tell(const uint8_t *title, size_t title_length, const uint8_t *text, size_t length);
/* A number on the button of the window in the taskbar, or none for 0. */
void mail_tray_count(int32_t n);
/* Brings the window of this program to the front, also when it is small. */
void mail_tray_show(void);
/* Whether a window of this program is the one that is used now. */
int32_t mail_tray_front(void);
/* For how many seconds nobody has used the computer. */
int32_t mail_tray_unused(void);
/* Gives memory back that is not used now. */
void mail_tray_rest(void);

/* What Windows starts when this user signs in. `ask` is 0 to look, 1 to have this command started and 2 to have nothing started: 1 is that it is,
   2 is that it is, but was turned off in the settings of Windows, 3 is that another command is started under this name, 0 is that nothing is, and
   -1 is that it failed or that the system has no such thing. */
int32_t mail_tray_at_start(const uint8_t *name, size_t length, const uint8_t *command, size_t command_length, int32_t ask);

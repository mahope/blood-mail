#pragma once
#include "tray.h"
#include <windows.h>

/* What the files for Windows share. */

/* Something was asked for, from any thread. */
void tray_ask(LONG what);
/* UTF-8 to what Windows reads. What does not fit is left out, and never half a letter. */
int tray_wide(const uint8_t *text, size_t length, wchar_t *out, int room);

/* What Windows knows the program as: from a package, from the installer, or not at all. */
enum { KNOWN_NOT = 0, KNOWN_INSTALLED = 1, KNOWN_PACKAGE = 2 };
int tray_known(void);
/* The name that messages and the button in the taskbar have in common. Empty for a package, that has one already. */
const wchar_t *tray_identity(void);

/* Both are called from the thread that has COM and hears about the icon. */
BOOL tray_show_toast(const wchar_t *xml);
void tray_clear_toasts(void);

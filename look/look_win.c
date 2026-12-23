#include "look.h"
#include <windows.h>

/* "Choose your default app mode" in the settings of Windows. */
int32_t mail_look_dark(void) {
    DWORD light = 1, size = sizeof(light);
    LSTATUS r = RegGetValueW(HKEY_CURRENT_USER, L"Software\\Microsoft\\Windows\\CurrentVersion\\Themes\\Personalize",
                             L"AppsUseLightTheme", RRF_RT_REG_DWORD, NULL, &light, &size);
    if (r != ERROR_SUCCESS) { return -1; }
    return light == 0 ? 1 : 0;
}

/* "Animation effects" in the settings of Windows. */
int32_t mail_look_still(void) {
    BOOL moves = TRUE;
    if (!SystemParametersInfoW(SPI_GETCLIENTAREAANIMATION, 0, &moves, 0)) { return -1; }
    return moves ? 0 : 1;
}

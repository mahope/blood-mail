#define COBJMACROS
#include "tray_win.h"
#include <appmodel.h>
#include <shellapi.h>
#include <shobjidl.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

/* What Windows knows about the program, and the pages of its settings where the owner chooses. Nothing is written here: the installer and the
   package do that, and what opens mail is chosen in Windows by the owner alone. */

static wchar_t identity[96];
static int known = -1;

const wchar_t *tray_identity(void) { return known == KNOWN_INSTALLED ? identity : L""; }

int tray_known(void) { return known < 0 ? KNOWN_NOT : known; }

static BOOL in_package(void) {
    UINT32 length = 0;
    return GetCurrentPackageFullName(&length, NULL) != APPMODEL_ERROR_NO_PACKAGE;
}

int32_t mail_tray_identify(const uint8_t *id, size_t length, const uint8_t *title, size_t title_length) {
    wchar_t name[64];
    if (in_package()) {
        known = KNOWN_PACKAGE;
        return known;
    }
    tray_wide(id, length, identity, 96);
    tray_wide(title, title_length, name, 64);
    /* The installer writes this, and takes it away again. */
    known = RegGetValueW(HKEY_CURRENT_USER, L"Software\\RegisteredApplications", name, RRF_RT_REG_SZ, NULL, NULL, NULL) == ERROR_SUCCESS ? KNOWN_INSTALLED : KNOWN_NOT;
    /* The shortcut in the Start menu has the same name, so the window belongs to it, and so do the messages. */
    if (known == KNOWN_INSTALLED) { SetCurrentProcessExplicitAppUserModelID(identity); }
    return known;
}

int32_t mail_tray_writes(const uint8_t *kind, size_t length) {
    wchar_t ours[64], wants[80];
    LPWSTR has = NULL;
    IApplicationAssociationRegistration *all = NULL;
    if (tray_known() != KNOWN_INSTALLED) { return -1; }
    tray_wide(kind, length, ours, 64);
    _snwprintf(wants, 79, L"%ls.mailto", ours);
    wants[79] = 0;
    HRESULT com = CoInitializeEx(NULL, COINIT_APARTMENTTHREADED);
    int32_t answer = -1;
    if (SUCCEEDED(CoCreateInstance(&CLSID_ApplicationAssociationRegistration, NULL, CLSCTX_INPROC_SERVER, &IID_IApplicationAssociationRegistration, (void **)&all))) {
        HRESULT r = IApplicationAssociationRegistration_QueryCurrentDefault(all, L"mailto", AT_URLPROTOCOL, AL_EFFECTIVE, &has);
        answer = SUCCEEDED(r) && has != NULL && _wcsicmp(has, wants) == 0 ? 1 : 0;
        if (has != NULL) { CoTaskMemFree(has); }
        IApplicationAssociationRegistration_Release(all);
    }
    if (SUCCEEDED(com)) { CoUninitialize(); }
    return answer;
}

/* Letters, digits and a few others stand as they are in an address, and the rest by number. */
static void add_escaped(wchar_t *to, size_t room, const wchar_t *text) {
    size_t at = wcslen(to);
    for (; *text != 0 && at + 4 < room; text++) {
        wchar_t c = *text;
        if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '.' || c == '-' || c == '_') { to[at++] = c; } else if (c < 128) {
            _snwprintf(to + at, 4, L"%%%02X", (unsigned)c);
            at += 3;
        }
    }
    to[at] = 0;
}

int32_t mail_tray_settings(int32_t which, const uint8_t *title, size_t length) {
    wchar_t page[512] = L"ms-settings:startupapps", name[128];
    if (which == 2) {
        wcscpy(page, L"ms-settings:defaultapps");
        /* Windows 11 opens the part about this program. Windows 10 reads only the first of it. */
        if (tray_known() == KNOWN_PACKAGE) {
            UINT32 room = 128;
            if (GetCurrentApplicationUserModelId(&room, name) == ERROR_SUCCESS) {
                wcscat(page, L"?registeredAUMID=");
                add_escaped(page, 512, name);
            }
        } else if (tray_known() == KNOWN_INSTALLED) {
            tray_wide(title, length, name, 128);
            wcscat(page, L"?registeredAppUser=");
            add_escaped(page, 512, name);
        }
    }
    return (INT_PTR)ShellExecuteW(NULL, L"open", page, NULL, NULL, SW_SHOWNORMAL) > 32 ? 1 : 0;
}

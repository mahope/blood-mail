#define COBJMACROS
#include "tray_win.h"
#include <initguid.h>
#include <shellapi.h>
#include <shobjidl.h>
#include <stdio.h>
#include <string.h>
#include <wchar.h>

/* A window that is never shown, in a thread of its own, has the icon and hears what is asked. So it answers at once, also while the window of the program
   is busy, closed or being opened. What was asked is a few bits that the thread with the window looks at. */

#define FROM_ICON (WM_APP + 1)
#define FROM_ANOTHER (WM_APP + 2)
#define SHOW_COUNT (WM_APP + 3)
#define SHOW_ICON (WM_APP + 4)
#define TELL (WM_APP + 5)
#define END (WM_APP + 6)
#define HEARD 0x6d61696c

static HANDLE taken, thread, asked;
static volatile LONG asks;
/* When the owner asked it to end, and for how long it is taken to be ending because of that. */
static ULONGLONG quits_since;
#define ENDING 3000
static HWND hidden;
static UINT taskbar_is_new;
static wchar_t class_name[128], title[64];

/* What the icon says and tells. Written by one thread and read by the other. */
static SRWLOCK lock = SRWLOCK_INIT;
static wchar_t says[96], tell_title[64], tell_text[256], tell_toast[4096];

/* Only the thread of the hidden window has these. */
static BOOL has_icon, wants_icon;
/* Something is to be told as soon as there is an icon. */
static BOOL owes;
static ITaskbarList3 *bar;
static HWND counted;
static int counted_as;
static ULONGLONG counted_since;

int tray_wide(const uint8_t *text, size_t length, wchar_t *out, int room) {
    /* What does not fit is left out, and never half a letter. */
    if (length > (size_t)(room - 1) * 4) { length = (size_t)(room - 1) * 4; }
    wchar_t all[4100];
    int n = length == 0 ? 0 : MultiByteToWideChar(CP_UTF8, 0, (const char *)text, (int)length, all, 4099);
    if (n > room - 1) {
        n = room - 1;
        if (IS_HIGH_SURROGATE(all[n - 1])) { n--; }
    }
    if (n < 0) { n = 0; }
    memcpy(out, all, (size_t)n * sizeof(wchar_t));
    out[n] = 0;
    return n;
}

struct search { DWORD process; HWND found; };

static BOOL CALLBACK one_window(HWND h, LPARAM p) {
    struct search *s = (struct search *)p;
    DWORD process = 0;
    GetWindowThreadProcessId(h, &process);
    if (process != s->process || !IsWindowVisible(h) || GetWindow(h, GW_OWNER) != NULL) { return TRUE; }
    s->found = h;
    return FALSE;
}

/* The window of this program that can be seen, if any. */
static HWND shown(void) {
    struct search s = { GetCurrentProcessId(), NULL };
    EnumWindows(one_window, (LPARAM)&s);
    return s.found;
}

void mail_tray_show(void) {
    HWND h = shown();
    if (h == NULL) { return; }
    if (IsIconic(h)) { ShowWindow(h, SW_RESTORE); }
    SetForegroundWindow(h);
}

void tray_ask(LONG what) {
    if (what & TRAY_OPEN) { mail_tray_show(); }
    if (what & TRAY_QUIT) { quits_since = GetTickCount64(); }
    InterlockedOr(&asks, what);
    SetEvent(asked);
}

static HICON own_icon(void) {
    HICON i = (HICON)LoadImageW(GetModuleHandleW(NULL), MAKEINTRESOURCEW(1), IMAGE_ICON, GetSystemMetrics(SM_CXSMICON), GetSystemMetrics(SM_CYSMICON), LR_SHARED);
    return i != NULL ? i : LoadIconW(NULL, MAKEINTRESOURCEW(32512));
}

static void describe(NOTIFYICONDATAW *d) {
    memset(d, 0, sizeof(*d));
    d->cbSize = sizeof(*d);
    d->hWnd = hidden;
    d->uID = 1;
    d->uCallbackMessage = FROM_ICON;
    d->hIcon = own_icon();
    d->uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP | NIF_SHOWTIP;
    AcquireSRWLockShared(&lock);
    _snwprintf(d->szTip, 127, says[0] ? L"%ls: %ls" : L"%ls", title, says);
    ReleaseSRWLockShared(&lock);
}

static void tell(void);

static void show_icon(void) {
    NOTIFYICONDATAW d;
    describe(&d);
    if (!wants_icon) {
        if (has_icon) { Shell_NotifyIconW(NIM_DELETE, &d); }
        has_icon = FALSE;
        owes = FALSE;
        return;
    }
    if (has_icon && Shell_NotifyIconW(NIM_MODIFY, &d)) { return; }
    has_icon = Shell_NotifyIconW(NIM_ADD, &d);
    if (!has_icon) {
        /* The taskbar can be slow to come when the user has just signed in. */
        SetTimer(hidden, 1, 2000, NULL);
        return;
    }
    d.uVersion = NOTIFYICON_VERSION_4;
    Shell_NotifyIconW(NIM_SETVERSION, &d);
    if (owes) { tell(); }
}

static void show_menu(int x, int y) {
    HMENU m = CreatePopupMenu();
    if (m == NULL) { return; }
    wchar_t open[80], quit[80];
    _snwprintf(open, 79, L"Open %ls", title);
    _snwprintf(quit, 79, L"Quit %ls", title);
    open[79] = quit[79] = 0;
    AppendMenuW(m, MF_STRING, TRAY_OPEN, open);
    AppendMenuW(m, MF_SEPARATOR, 0, NULL);
    AppendMenuW(m, MF_STRING, TRAY_QUIT, quit);
    SetMenuDefaultItem(m, TRAY_OPEN, FALSE);
    /* Without this the menu stays when the owner clicks somewhere else. */
    SetForegroundWindow(hidden);
    int what = TrackPopupMenuEx(m, TPM_RETURNCMD | TPM_NONOTIFY | TPM_RIGHTBUTTON, x, y, hidden, NULL);
    PostMessageW(hidden, WM_NULL, 0, 0);
    DestroyMenu(m);
    if (what != 0) { tray_ask(what); }
}

/* A number in a circle, drawn eight times as large and made smaller, so that its edge is smooth. */
static HICON number(int n) {
    const int size = GetSystemMetrics(SM_CXSMICON), times = 8, big = size * times;
    BITMAPINFO about = { .bmiHeader = { .biSize = sizeof(BITMAPINFOHEADER), .biWidth = big, .biHeight = -big, .biPlanes = 1, .biBitCount = 32, .biCompression = BI_RGB } };
    uint32_t *from = NULL, *to = NULL;
    HDC dc = CreateCompatibleDC(NULL);
    HBITMAP large = CreateDIBSection(dc, &about, DIB_RGB_COLORS, (void **)&from, NULL, 0);
    about.bmiHeader.biWidth = size;
    about.bmiHeader.biHeight = -size;
    HBITMAP drawn = CreateDIBSection(dc, &about, DIB_RGB_COLORS, (void **)&to, NULL, 0);
    HBITMAP mask = CreateBitmap(size, size, 1, 1, NULL);
    HICON out = NULL;
    if (dc != NULL && large != NULL && drawn != NULL && mask != NULL) {
        wchar_t text[4];
        if (n > 99) { wcscpy(text, L"99"); } else { _snwprintf(text, 3, L"%d", n); }
        text[3] = 0;
        HGDIOBJ was = SelectObject(dc, large);
        HBRUSH red = CreateSolidBrush(RGB(0xc4, 0x2b, 0x1c));
        HGDIOBJ brush = SelectObject(dc, red), pen = SelectObject(dc, GetStockObject(NULL_PEN));
        memset(from, 0, (size_t)big * (size_t)big * 4);
        Ellipse(dc, 0, 0, big + 1, big + 1);
        HFONT font = CreateFontW(-(n > 9 ? big * 58 / 100 : big * 72 / 100), 0, 0, 0, FW_SEMIBOLD, 0, 0, 0, DEFAULT_CHARSET, 0, 0, ANTIALIASED_QUALITY, 0, L"Segoe UI");
        HGDIOBJ letters = SelectObject(dc, font);
        SetBkMode(dc, TRANSPARENT);
        SetTextColor(dc, RGB(255, 255, 255));
        RECT all = { 0, 0, big, big };
        DrawTextW(dc, text, -1, &all, DT_CENTER | DT_VCENTER | DT_SINGLELINE | DT_NOCLIP);
        GdiFlush();
        for (int y = 0; y < size; y++) {
            for (int x = 0; x < size; x++) {
                uint32_t r = 0, g = 0, b = 0, inside = 0;
                for (int j = 0; j < times; j++) {
                    for (int i = 0; i < times; i++) {
                        uint32_t p = from[(y * times + j) * big + x * times + i] & 0xffffffu;
                        if (p == 0) { continue; }
                        r += p >> 16;
                        g += p >> 8 & 0xff;
                        b += p & 0xff;
                        inside++;
                    }
                }
                to[y * size + x] = inside == 0 ? 0 : (inside * 255 / (uint32_t)(times * times)) << 24 | (r / inside) << 16 | (g / inside) << 8 | b / inside;
            }
        }
        SelectObject(dc, letters);
        SelectObject(dc, brush);
        SelectObject(dc, pen);
        SelectObject(dc, was);
        DeleteObject(font);
        DeleteObject(red);
        ICONINFO i = { .fIcon = TRUE, .hbmMask = mask, .hbmColor = drawn };
        out = CreateIconIndirect(&i);
    }
    if (mask != NULL) { DeleteObject(mask); }
    if (drawn != NULL) { DeleteObject(drawn); }
    if (large != NULL) { DeleteObject(large); }
    if (dc != NULL) { DeleteDC(dc); }
    return out;
}

static void show_count(int n) {
    HWND h = shown();
    if (h == NULL) { return; }
    ULONGLONG now = GetTickCount64();
    if (h != counted) {
        counted = h;
        counted_since = now;
        counted_as = 0;
    }
    /* A new window gets its button a little later, and what was said before that is lost. */
    if (n == counted_as && now - counted_since > 10000) { return; }
    if (bar == NULL) {
        if (FAILED(CoCreateInstance(&CLSID_TaskbarList, NULL, CLSCTX_INPROC_SERVER, &IID_ITaskbarList3, (void **)&bar))) { bar = NULL; return; }
        if (FAILED(ITaskbarList3_HrInit(bar))) { ITaskbarList3_Release(bar); bar = NULL; return; }
    }
    HICON i = n > 0 ? number(n) : NULL;
    wchar_t text[32];
    _snwprintf(text, 31, L"%d unread", n);
    text[31] = 0;
    if (SUCCEEDED(ITaskbarList3_SetOverlayIcon(bar, h, i, n > 0 ? text : NULL))) { counted_as = n; }
    if (i != NULL) { DestroyIcon(i); }
}

static void tell(void) {
    static wchar_t toast[4096];
    AcquireSRWLockShared(&lock);
    wcscpy(toast, tell_toast);
    ReleaseSRWLockShared(&lock);
    if (tray_show_toast(toast)) {
        owes = FALSE;
        return;
    }
    /* Just after the owner has signed in the icon can still be missing. It is told when that is there. */
    owes = !has_icon && wants_icon;
    if (!has_icon) { return; }
    NOTIFYICONDATAW d;
    describe(&d);
    d.uFlags = NIF_INFO;
    AcquireSRWLockShared(&lock);
    wcscpy(d.szInfoTitle, tell_title);
    wcscpy(d.szInfo, tell_text);
    ReleaseSRWLockShared(&lock);
    d.dwInfoFlags = NIIF_USER | NIIF_NOSOUND | NIIF_RESPECT_QUIET_TIME;
    Shell_NotifyIconW(NIM_MODIFY, &d);
}

static LRESULT CALLBACK hears(HWND h, UINT m, WPARAM w, LPARAM l) {
    if (m == taskbar_is_new && m != 0) {
        /* The taskbar was started again, and has forgotten everything. */
        has_icon = FALSE;
        counted = NULL;
        show_icon();
        return 0;
    }
    switch (m) {
        case FROM_ICON:
            switch (LOWORD(l)) {
                case NIN_SELECT:
                case NIN_KEYSELECT: tray_ask(TRAY_OPEN); break;
                case WM_CONTEXTMENU: show_menu((short)LOWORD(w), (short)HIWORD(w)); break;
                case NIN_BALLOONUSERCLICK: tray_ask(TRAY_OPEN | TRAY_MAIL); break;
            }
            return 0;
        case FROM_ANOTHER:
            /* The other one waits until this one is gone, and is the next. When this one goes on after all, it is heard then. */
            if (quits_since != 0 && GetTickCount64() - quits_since < ENDING) { return 0; }
            tray_ask(TRAY_OPEN);
            return HEARD;
        case SHOW_COUNT: show_count((int)w); return 0;
        case SHOW_ICON: wants_icon = w != 0; show_icon(); return 0;
        case TELL: tell(); return 0;
        case WM_TIMER:
            KillTimer(h, 1);
            show_icon();
            return 0;
        /* An installer, or whoever ends programs in an orderly way. */
        case WM_CLOSE: tray_ask(TRAY_QUIT); return 0;
        case WM_QUERYENDSESSION: return TRUE;
        case WM_ENDSESSION:
            /* When the computer is turned off, the program is stopped where it is. The store can take that, and what can still be taken back is not sent
               sooner because of it. An installer that wants the files is another matter. */
            if (w && l & ENDSESSION_CLOSEAPP) { tray_ask(TRAY_QUIT); }
            return 0;
        case END: DestroyWindow(h); return 0;
        case WM_DESTROY:
            wants_icon = FALSE;
            show_icon();
            PostQuitMessage(0);
            return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static DWORD WINAPI listen(LPVOID ready) {
    BOOL com = SUCCEEDED(CoInitializeEx(NULL, COINIT_APARTMENTTHREADED));
    WNDCLASSEXW c = { .cbSize = sizeof(c), .lpfnWndProc = hears, .hInstance = GetModuleHandleW(NULL), .lpszClassName = class_name };
    taskbar_is_new = RegisterWindowMessageW(L"TaskbarCreated");
    RegisterClassExW(&c);
    /* Not a window for messages alone: those do not hear that the taskbar is new, or that the session ends. */
    hidden = CreateWindowExW(WS_EX_TOOLWINDOW, class_name, title, WS_POPUP, 0, 0, 0, 0, NULL, NULL, c.hInstance, NULL);
    SetEvent((HANDLE)ready);
    /* One that was stopped can have left messages that nobody hears about. */
    tray_clear_toasts();
    if (hidden != NULL) {
        MSG m;
        while (GetMessageW(&m, NULL, 0, 0) > 0) {
            TranslateMessage(&m);
            DispatchMessageW(&m);
        }
    }
    tray_clear_toasts();
    if (bar != NULL) { ITaskbarList3_Release(bar); }
    bar = NULL;
    counted = NULL;
    UnregisterClassW(class_name, c.hInstance);
    if (com) { CoUninitialize(); }
    return 0;
}

static BOOL find(const wchar_t *name) {
    HWND h = FindWindowW(name, NULL);
    if (h == NULL) { return FALSE; }
    DWORD process = 0;
    DWORD_PTR said = 0;
    GetWindowThreadProcessId(h, &process);
    /* The owner has just started this program, so it may hand on the right to come to the front. */
    AllowSetForegroundWindow(process);
    return SendMessageTimeoutW(h, FROM_ANOTHER, 0, 0, SMTO_ABORTIFHUNG, 3000, &said) != 0 && said == HEARD;
}

int32_t mail_tray_find(const uint8_t *name, size_t length) {
    wchar_t wide[128];
    tray_wide(name, length, wide, 128);
    return find(wide) ? 1 : 0;
}

int32_t mail_tray_begin(const uint8_t *name, size_t length, const uint8_t *text, size_t text_length) {
    wchar_t local[140];
    if (hidden != NULL || taken != NULL) { return -1; }
    tray_wide(name, length, class_name, 128);
    tray_wide(text, text_length, title, 64);
    _snwprintf(local, 139, L"Local\\%ls", class_name);
    local[139] = 0;
    taken = CreateMutexW(NULL, FALSE, local);
    if (taken == NULL) { return -1; }
    ULONGLONG end = GetTickCount64() + 20000;
    for (;;) {
        DWORD r = WaitForSingleObject(taken, 50);
        if (r == WAIT_OBJECT_0 || r == WAIT_ABANDONED) { break; }
        if (find(class_name) || r == WAIT_FAILED || GetTickCount64() > end) {
            CloseHandle(taken);
            taken = NULL;
            return r == WAIT_TIMEOUT && GetTickCount64() <= end ? 2 : -1;
        }
    }
    quits_since = 0;
    asks = 0;
    asked = CreateEventW(NULL, FALSE, FALSE, NULL);
    HANDLE ready = CreateEventW(NULL, TRUE, FALSE, NULL);
    if (asked != NULL && ready != NULL) { thread = CreateThread(NULL, 0, listen, ready, 0, NULL); }
    if (thread != NULL) { WaitForSingleObject(ready, 10000); }
    if (ready != NULL) { CloseHandle(ready); }
    if (hidden != NULL) { return 1; }
    mail_tray_end();
    return -1;
}

void mail_tray_leave(void) {
    if (thread == NULL) { return; }
    if (hidden != NULL) { PostMessageW(hidden, END, 0, 0); }
    WaitForSingleObject(thread, 5000);
    CloseHandle(thread);
    thread = NULL;
    hidden = NULL;
}

void mail_tray_end(void) {
    mail_tray_leave();
    if (taken == NULL) { return; }
    ReleaseMutex(taken);
    CloseHandle(taken);
    taken = NULL;
}

void mail_tray_icon(int32_t on) { if (hidden != NULL) { PostMessageW(hidden, SHOW_ICON, on != 0, 0); } }

void mail_tray_says(const uint8_t *text, size_t length) {
    AcquireSRWLockExclusive(&lock);
    tray_wide(text, length, says, 96);
    ReleaseSRWLockExclusive(&lock);
}

int32_t mail_tray_wait(int32_t most) {
    if (hidden == NULL) {
        if (most > 0) { Sleep((DWORD)most); }
        return 0;
    }
    if (most > 0 && asks == 0) { WaitForSingleObject(asked, (DWORD)most); }
    /* A window that is gone can have left something for this thread. */
    MSG m;
    while (most > 0 && PeekMessageW(&m, NULL, 0, 0, PM_REMOVE)) {
        TranslateMessage(&m);
        DispatchMessageW(&m);
    }
    return (int32_t)InterlockedExchange(&asks, 0);
}

void mail_tray_tell(const uint8_t *head, size_t head_length, const uint8_t *text, size_t length, const uint8_t *toast, size_t toast_length) {
    if (hidden == NULL) { return; }
    AcquireSRWLockExclusive(&lock);
    tray_wide(head, head_length, tell_title, 64);
    /* Without text Windows shows nothing. */
    if (tray_wide(text, length, tell_text, 256) == 0) { wcscpy(tell_text, L" "); }
    /* One that is cut off could not be read. */
    if (toast_length > 4000) { toast_length = 0; }
    tray_wide(toast, toast_length, tell_toast, 4096);
    ReleaseSRWLockExclusive(&lock);
    PostMessageW(hidden, TELL, 0, 0);
}

void mail_tray_count(int32_t n) { if (hidden != NULL) { PostMessageW(hidden, SHOW_COUNT, (WPARAM)(n < 0 ? 0 : n), 0); } }

int32_t mail_tray_front(void) {
    DWORD process = 0;
    HWND h = GetForegroundWindow();
    if (h == NULL) { return 0; }
    GetWindowThreadProcessId(h, &process);
    return process == GetCurrentProcessId() && IsWindowVisible(h) && !IsIconic(h) ? 1 : 0;
}

int32_t mail_tray_unused(void) {
    LASTINPUTINFO i = { .cbSize = sizeof(i) };
    if (!GetLastInputInfo(&i)) { return 0; }
    return (int32_t)((GetTickCount() - i.dwTime) / 1000);
}

void mail_tray_rest(void) {
    HEAP_OPTIMIZE_RESOURCES_INFORMATION h = { .Version = HEAP_OPTIMIZE_RESOURCES_CURRENT_VERSION };
    HeapSetInformation(NULL, HeapOptimizeResources, &h, sizeof(h));
    SetProcessWorkingSetSize(GetCurrentProcess(), (SIZE_T)-1, (SIZE_T)-1);
}

#define RUN L"Software\\Microsoft\\Windows\\CurrentVersion\\Run"
#define ALLOWED L"Software\\Microsoft\\Windows\\CurrentVersion\\Explorer\\StartupApproved\\Run"

int32_t mail_tray_at_start(const uint8_t *name, size_t length, const uint8_t *command, size_t command_length, int32_t ask_for) {
    wchar_t key[64], wants[1024], has[1024];
    tray_wide(name, length, key, 64);
    /* A command that is cut off would start something else. */
    if (command_length > 1000) { return -1; }
    tray_wide(command, command_length, wants, 1024);
    if (ask_for == 2) {
        LSTATUS r = RegDeleteKeyValueW(HKEY_CURRENT_USER, RUN, key);
        if (r != ERROR_SUCCESS && r != ERROR_FILE_NOT_FOUND) { return -1; }
        RegDeleteKeyValueW(HKEY_CURRENT_USER, ALLOWED, key);
    }
    if (ask_for == 1) {
        if (RegSetKeyValueW(HKEY_CURRENT_USER, RUN, key, REG_SZ, wants, (DWORD)((wcslen(wants) + 1) * sizeof(wchar_t))) != ERROR_SUCCESS) { return -1; }
        /* The owner says yes here, so an earlier no in the settings of Windows is over. */
        RegDeleteKeyValueW(HKEY_CURRENT_USER, ALLOWED, key);
    }
    DWORD size = sizeof(has);
    LSTATUS r = RegGetValueW(HKEY_CURRENT_USER, RUN, key, RRF_RT_REG_SZ, NULL, has, &size);
    if (r == ERROR_FILE_NOT_FOUND) { return 0; }
    if (r == ERROR_MORE_DATA) { return 3; }
    if (r != ERROR_SUCCESS) { return -1; }
    if (wcscmp(has, wants) != 0) { return 3; }
    uint8_t allowed[64] = { 0 };
    size = sizeof(allowed);
    r = RegGetValueW(HKEY_CURRENT_USER, ALLOWED, key, RRF_RT_REG_BINARY, NULL, allowed, &size);
    return r == ERROR_SUCCESS && size > 0 && allowed[0] & 1 ? 2 : 1;
}

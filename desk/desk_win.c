/* The clipboard, dragging and dropping on Windows. Everything here is called by the thread that has the window. */
#include "desk.h"

#include <windows.h>
#include <ole2.h>
#include <shellapi.h>
#include <shlobj.h>
#include <stdlib.h>
#include <string.h>

/* The same as UTF-16 with a zero at the end, in memory from GlobalAlloc. Nothing when it did not work. */
static HGLOBAL wide_copy(const uint8_t *text, size_t length) {
    if (length > 0x3fffffff) return NULL;
    int n = length == 0 ? 0 : MultiByteToWideChar(CP_UTF8, 0, (const char *)text, (int)length, NULL, 0);
    if (length != 0 && n <= 0) return NULL;
    HGLOBAL g = GlobalAlloc(GMEM_MOVEABLE, ((size_t)n + 1) * sizeof(wchar_t));
    if (!g) return NULL;
    wchar_t *to = GlobalLock(g);
    if (!to) { GlobalFree(g); return NULL; }
    if (n > 0) MultiByteToWideChar(CP_UTF8, 0, (const char *)text, (int)length, to, n);
    to[n] = 0;
    GlobalUnlock(g);
    return g;
}

static HGLOBAL byte_copy(const uint8_t *bytes, size_t length) {
    HGLOBAL g = GlobalAlloc(GMEM_MOVEABLE, length + 1);
    if (!g) return NULL;
    uint8_t *to = GlobalLock(g);
    if (!to) { GlobalFree(g); return NULL; }
    memcpy(to, bytes, length);
    to[length] = 0;
    GlobalUnlock(g);
    return g;
}

int32_t mail_desk_clip(const uint8_t *text, size_t length, const uint8_t *html, size_t html_length) {
    UINT kind = RegisterClipboardFormatW(L"HTML Format");
    HGLOBAL plain = wide_copy(text, length);
    HGLOBAL rich = kind != 0 && html_length > 0 ? byte_copy(html, html_length) : NULL;
    int32_t done = -1;
    /* Without an owner nothing can be put there after it was emptied. */
    HWND owner = CreateWindowExW(0, L"STATIC", L"", 0, 0, 0, 0, 0, HWND_MESSAGE, NULL, NULL, NULL);
    if (plain && owner && OpenClipboard(owner)) {
        if (EmptyClipboard()) {
            /* What was taken belongs to the system. */
            if (SetClipboardData(CF_UNICODETEXT, plain)) { plain = NULL; done = 1; }
            if (done == 1 && rich && SetClipboardData(kind, rich)) rich = NULL;
        }
        CloseClipboard();
    }
    if (owner) DestroyWindow(owner);
    if (plain) GlobalFree(plain);
    if (rich) GlobalFree(rich);
    return done;
}

/* The dots as the clipboard wants them: from the bottom, blue first, and on white, because most programs do not look at how solid they are. */
static HGLOBAL bitmap_of(const uint8_t *dots, size_t length, uint32_t wide, uint32_t high) {
    if (wide == 0 || high == 0 || wide > 65535 || high > 65535 || (uint64_t)wide * high * 4 != length || length > 0x20000000) return NULL;
    HGLOBAL g = GlobalAlloc(GMEM_MOVEABLE, sizeof(BITMAPINFOHEADER) + length);
    if (!g) return NULL;
    uint8_t *to = GlobalLock(g);
    if (!to) { GlobalFree(g); return NULL; }
    BITMAPINFOHEADER head = {0};
    head.biSize = sizeof(head);
    head.biWidth = (LONG)wide;
    head.biHeight = (LONG)high;
    head.biPlanes = 1;
    head.biBitCount = 32;
    head.biCompression = BI_RGB;
    head.biSizeImage = (DWORD)length;
    memcpy(to, &head, sizeof(head));
    to += sizeof(head);
    for (uint32_t y = 0; y < high; y += 1) {
        const uint8_t *from = dots + (size_t)(high - 1 - y) * wide * 4;
        for (uint32_t x = 0; x < wide; x += 1, from += 4, to += 4) {
            uint32_t solid = from[3], rest = 255 - solid;
            to[0] = (uint8_t)((from[2] * solid + 255 * rest + 127) / 255);
            to[1] = (uint8_t)((from[1] * solid + 255 * rest + 127) / 255);
            to[2] = (uint8_t)((from[0] * solid + 255 * rest + 127) / 255);
            to[3] = 255;
        }
    }
    GlobalUnlock(g);
    return g;
}

int32_t mail_desk_picture(const uint8_t *png, size_t length, const uint8_t *dots, size_t dots_length, uint32_t wide, uint32_t high) {
    UINT kind = RegisterClipboardFormatW(L"PNG");
    HGLOBAL file = kind != 0 && length > 0 ? byte_copy(png, length) : NULL;
    HGLOBAL bitmap = bitmap_of(dots, dots_length, wide, high);
    int32_t done = -1;
    HWND owner = CreateWindowExW(0, L"STATIC", L"", 0, 0, 0, 0, 0, HWND_MESSAGE, NULL, NULL, NULL);
    if ((file || bitmap) && owner && OpenClipboard(owner)) {
        if (EmptyClipboard()) {
            if (file && SetClipboardData(kind, file)) { file = NULL; done = 1; }
            if (bitmap && SetClipboardData(CF_DIB, bitmap)) { bitmap = NULL; done = 1; }
        }
        CloseClipboard();
    }
    if (owner) DestroyWindow(owner);
    if (file) GlobalFree(file);
    if (bitmap) GlobalFree(bitmap);
    return done;
}

int32_t mail_desk_held(void) {
    int key = GetSystemMetrics(SM_SWAPBUTTON) ? VK_RBUTTON : VK_LBUTTON;
    return (GetAsyncKeyState(key) & 0x8000) != 0 ? 1 : 0;
}

/* The most files that are dragged at once. */
#define MOST 512

int32_t mail_desk_drag(const uint8_t *paths, size_t length) {
    if (length == 0 || length > 1u << 20) return -1;
    HRESULT ole = OleInitialize(NULL);
    if (FAILED(ole)) return -1;
    PIDLIST_ABSOLUTE all[MOST];
    PCUITEMID_CHILD names[MOST];
    PIDLIST_ABSOLUTE folder = NULL;
    UINT n = 0;
    int32_t out = -1;
    size_t from = 0;
    while (from < length && n < MOST) {
        size_t to = from;
        while (to < length && paths[to] != 0) to += 1;
        HGLOBAL g = wide_copy(paths + from, to - from);
        wchar_t *path = g ? GlobalLock(g) : NULL;
        PIDLIST_ABSOLUTE id = NULL;
        if (path) {
            for (wchar_t *c = path; *c; c += 1) if (*c == L'/') *c = L'\\';
            id = ILCreateFromPathW(path);
            GlobalUnlock(g);
        }
        if (g) GlobalFree(g);
        if (!id) break;
        all[n] = id;
        names[n] = ILFindLastID(id);
        n += 1;
        from = to + 1;
    }
    /* All of them, or none. They are in the same folder. */
    if (n > 0 && from >= length && (folder = ILClone(all[0])) != NULL && ILRemoveLastID(folder)) {
        IDataObject *data = NULL;
        if (SUCCEEDED(SHCreateDataObject(folder, n, names, NULL, &IID_IDataObject, (void **)&data)) && data) {
            DWORD effect = DROPEFFECT_NONE;
            HRESULT hr = SHDoDragDrop(NULL, data, NULL, DROPEFFECT_COPY, &effect);
            out = hr == DRAGDROP_S_DROP && effect != DROPEFFECT_NONE ? 1 : FAILED(hr) ? -1 : 0;
            data->lpVtbl->Release(data);
        }
    }
    if (folder) ILFree(folder);
    for (UINT i = 0; i < n; i += 1) ILFree(all[i]);
    OleUninitialize();
    return out;
}

static BOOL CALLBACK is_window(HWND h, LPARAM to) {
    /* One that can be seen, has a title bar and belongs to no other. A dialog of the system has an owner. */
    if (!IsWindowVisible(h) || GetWindow(h, GW_OWNER) != NULL || (GetWindowLongPtrW(h, GWL_STYLE) & WS_CAPTION) != WS_CAPTION) return TRUE;
    *(HWND *)to = h;
    return FALSE;
}

static HWND own_window(void) {
    HWND h = NULL;
    EnumThreadWindows(GetCurrentThreadId(), is_window, (LPARAM)&h);
    return h;
}

static int32_t seen[5];

int32_t mail_desk_at(void) {
    HWND h = own_window();
    WINDOWPLACEMENT p = {0};
    p.length = sizeof(p);
    if (!h || !GetWindowPlacement(h, &p)) return 0;
    seen[0] = p.rcNormalPosition.left;
    seen[1] = p.rcNormalPosition.top;
    seen[2] = p.rcNormalPosition.right;
    seen[3] = p.rcNormalPosition.bottom;
    /* One that is put away comes back as it was before that. */
    seen[4] = p.showCmd == SW_SHOWMAXIMIZED || (p.showCmd == SW_SHOWMINIMIZED && (p.flags & WPF_RESTORETOMAXIMIZED)) ? 1 : 0;
    return 1;
}

int32_t mail_desk_side(int32_t which) { return which >= 0 && which < 5 ? seen[which] : 0; }

int32_t mail_desk_put(int32_t left, int32_t top, int32_t right, int32_t bottom, int32_t whole) {
    HWND h = own_window();
    if (!h || right <= left || bottom <= top) return 0;
    /* The bar at the top has to be where it can be taken hold of, on a screen that is here now. */
    RECT bar = {left, top, right, top + 40}, both;
    HMONITOR screen = MonitorFromRect(&bar, MONITOR_DEFAULTTONULL);
    MONITORINFO about = {0};
    about.cbSize = sizeof(about);
    if (!screen || !GetMonitorInfoW(screen, &about)) return 0;
    if (!IntersectRect(&both, &bar, &about.rcMonitor) || both.right - both.left < 100 || both.bottom - both.top < 20) return 0;
    WINDOWPLACEMENT p = {0};
    p.length = sizeof(p);
    p.showCmd = SW_SHOWNORMAL;
    p.rcNormalPosition = (RECT){left, top, right, bottom};
    /* Twice: on a screen with another scale the system gives it another size on the way there. */
    if (!SetWindowPlacement(h, &p) || !SetWindowPlacement(h, &p)) return 0;
    if (whole) ShowWindow(h, SW_SHOWMAXIMIZED);
    return 1;
}

/* The one that is set under "Location" in the properties of the folder, which can be on another drive or in OneDrive. */
int64_t mail_desk_downloads(uint8_t *out, size_t room) {
    wchar_t *path = NULL;
    int64_t n = 0;
    if (room > 0 && room < 0x10000 && SUCCEEDED(SHGetKnownFolderPath(&FOLDERID_Downloads, 0, NULL, &path)) && path) {
        size_t length = wcslen(path);
        if (length > 0 && length < 0x8000) n = WideCharToMultiByte(CP_UTF8, 0, path, (int)length, (char *)out, (int)room, NULL, NULL);
    }
    CoTaskMemFree(path);
    return n > 0 ? n : 0;
}

/* Files that are dropped on the window. `ui` does not hear of them, so the window gets a step of our own in front of its. */
static WNDPROC before_drops = NULL;
static HWND drops_to = NULL;
/* What waits to be asked for. The first byte of `waiting_length` that is used is 0, and -1 says that it did not fit. */
static uint8_t waiting[1u << 16];
static int64_t waiting_length = 0;
/* The key that calls from any program, and whether it has. */
static int has_key = 0;
static int called = 0;

static void take_drop(HDROP drop) {
    UINT n = DragQueryFileW(drop, 0xFFFFFFFF, NULL, 0);
    size_t at = 0;
    int fits = n <= MOST;
    for (UINT i = 0; fits && i < n; i += 1) {
        wchar_t path[1024];
        UINT wide = DragQueryFileW(drop, i, NULL, 0);
        if (wide == 0 || wide >= 1024 || DragQueryFileW(drop, i, path, 1024) != wide) { fits = 0; break; }
        if (at > 0) {
            if (at >= sizeof(waiting)) { fits = 0; break; }
            waiting[at++] = '\n';
        }
        int bytes = WideCharToMultiByte(CP_UTF8, 0, path, (int)wide, (char *)waiting + at, (int)(sizeof(waiting) - at), NULL, NULL);
        if (bytes <= 0) { fits = 0; break; }
        at += (size_t)bytes;
    }
    waiting_length = fits ? (int64_t)at : -1;
}

static LRESULT CALLBACK with_drops(HWND window, UINT message, WPARAM w, LPARAM l) {
    if (message == WM_DROPFILES) {
        take_drop((HDROP)w);
        DragFinish((HDROP)w);
        /* So that the window has a turn now, and looks. */
        InvalidateRect(window, NULL, FALSE);
        return 0;
    }
    if (message == WM_HOTKEY && w == 1) {
        /* AltGr is Ctrl and Alt to the system, and somebody who types with it is not calling. */
        if (GetAsyncKeyState(VK_RMENU) & 0x8000) return 0;
        called = 1;
        if (IsIconic(window)) ShowWindow(window, SW_RESTORE);
        /* The system lets the one who got the key come to the front. */
        SetForegroundWindow(window);
        return 0;
    }
    return CallWindowProcW(before_drops, window, message, w, l);
}

static BOOL CALLBACK first_seen(HWND window, LPARAM out) {
    if (!IsWindowVisible(window) || GetWindow(window, GW_OWNER) != NULL) return TRUE;
    *(HWND *)out = window;
    return FALSE;
}

int32_t mail_desk_listen(void) {
    HWND window = NULL;
    EnumThreadWindows(GetCurrentThreadId(), first_seen, (LPARAM)&window);
    if (!window) return -1;
    if (window == drops_to) return 1;
    /* A target of the other kind would be asked first, and these messages would never come. */
    (void)RevokeDragDrop(window);
    before_drops = (WNDPROC)SetWindowLongPtrW(window, GWLP_WNDPROC, (LONG_PTR)with_drops);
    if (!before_drops) return -1;
    drops_to = window;
    has_key = 0;
    DragAcceptFiles(window, TRUE);
    return 1;
}

int64_t mail_desk_dropped(uint8_t *out, size_t length) {
    int64_t n = waiting_length;
    waiting_length = 0;
    if (n <= 0) return n;
    if ((size_t)n > length) return -1;
    memcpy(out, waiting, (size_t)n);
    return n;
}

int32_t mail_desk_anywhere(int32_t on) {
    if (!drops_to) return -1;
    if (!on) {
        if (has_key) UnregisterHotKey(drops_to, 1);
        has_key = 0;
        called = 0;
        return 1;
    }
    if (!has_key) has_key = RegisterHotKey(drops_to, 1, MOD_CONTROL | MOD_ALT | MOD_SHIFT | MOD_NOREPEAT, 'M') ? 1 : 0;
    return has_key ? 1 : -1;
}

int32_t mail_desk_called(void) {
    int32_t was = called;
    called = 0;
    return was;
}

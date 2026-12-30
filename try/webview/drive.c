/* What the trial does and measures, on a thread of its own. Everything about the views happens on the thread of the window: `on_ui` asks for it
 * there and waits. The pages, the folder and the log are in the environment, because this is a trial. */
#include <windows.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdarg.h>
#include <psapi.h>
#include <tlhelp32.h>
#include "view.h"

#define MOST 8
#define ASKED (WM_APP + 300)
#define BAND 40

typedef struct {
    mv_view *v;
    int want;                /* the program wants it on the screen */
    volatile long ready, loaded, valued, gone, menus, broken;
    char *volatile value;
    volatile long height;    /* what the page needs, in points */
} Slot;

static Slot slots[MOST];
static volatile long count;
static HWND window;
static WNDPROC before;
static FILE *out;
static LARGE_INTEGER hz, zero;
static int composed, cover_on, stays;
static volatile long cover, keys_ui;
static RECT cover_at;
static mv_view *held;
static volatile long swapped;
static char *pages[16];
static int page_count;

static double now(void) { LARGE_INTEGER t; QueryPerformanceCounter(&t); return (t.QuadPart - zero.QuadPart) * 1000.0 / hz.QuadPart; }
static void note(const char *key, const char *f, ...) {
    va_list a;
    va_start(a, f);
    fprintf(out, "%.0f|%s|", now(), key);
    vfprintf(out, f, a);
    fputc('\n', out);
    fflush(out);
    va_end(a);
}
static double scale(void) { return GetDpiForWindow(window) / 96.0; }

static void drain(void) {
    static char e[65536];
    for (int i = 0; i < count; i++) {
        Slot *s = &slots[i];
        while (s->v && mv_event(s->v, e, sizeof e)) {
            char *d = strchr(e, ' ');
            *d++ = 0;
            if (!strcmp(e, "value")) { s->value = _strdup(d); InterlockedIncrement(&s->valued); continue; }
            if (!strcmp(e, "ready")) s->ready = 1;
            if (!strcmp(e, "loaded")) InterlockedIncrement(&s->loaded);
            if (!strcmp(e, "gone")) s->gone = 1;
            if (!strcmp(e, "menu")) s->menus++;
            if (!strcmp(e, "error")) s->broken = 1;
            note(e, "%d %.900s", i, d);
        }
    }
}

typedef long (*Work)(void *);
static long ui_home(void *x) { (void)x; SetFocus(window); return 0; }
static LRESULT CALLBACK proc(HWND w, UINT m, WPARAM a, LPARAM b) {
    if (m == ASKED) { long r = ((Work)a)((void *)b); drain(); return r; }
    if (m == WM_KEYDOWN || m == WM_CHAR) InterlockedIncrement(&keys_ui);
    if (composed && ((m >= WM_MOUSEMOVE && m <= WM_MBUTTONDBLCLK) || m == WM_MOUSELEAVE)) {
        POINT p = {(short)LOWORD(b), (short)HIWORD(b)};
        static DWORD last;
        static POINT there;
        mv_view *hit = held;
        if (!hit && !(cover && PtInRect(&cover_at, p))) for (int i = 0; i < count; i++) if (slots[i].v && slots[i].want && wv_hits(slots[i].v, p)) hit = slots[i].v;
        if (hit && m != WM_MOUSELEAVE) {
            UINT kind = m;
            if (m == WM_LBUTTONDOWN) {
                held = hit;
                SetCapture(w);
                DWORD t = GetMessageTime();
                /* The class of this window hears no double clicks, and the browser wants to be told. */
                if (t - last < GetDoubleClickTime() && abs(p.x - there.x) < 5 && abs(p.y - there.y) < 5) kind = WM_LBUTTONDBLCLK;
                last = t;
                there = p;
                if (!stays) wv_focus(hit);
            }
            wv_mouse(hit, kind, a, p);
            if (m == WM_LBUTTONUP) { held = NULL; ReleaseCapture(); if (stays) PostMessageW(w, ASKED, (WPARAM)ui_home, 0); }
            return 0;
        }
    }
    if (composed && m == WM_SETCURSOR && LOWORD(b) == HTCLIENT) {
        POINT p;
        GetCursorPos(&p);
        ScreenToClient(w, &p);
        for (int i = 0; i < count; i++) if (slots[i].v && slots[i].want && wv_hits(slots[i].v, p)) { HCURSOR c = wv_cursor(slots[i].v); if (c) { SetCursor(c); return TRUE; } }
    }
    return CallWindowProcW(before, w, m, a, b);
}
static long on_ui(Work f, void *x) { return (long)SendMessageW(window, ASKED, (WPARAM)f, (LPARAM)x); }
static long nothing(void *x) { (void)x; return 0; }
static int wait_for(volatile long *flag, long least, int ms) {
    double end = now() + ms;
    while (*flag < least) { if (now() > end) return 0; on_ui(nothing, NULL); Sleep(2); }
    return 1;
}

/* What the program calls, on its own thread. */
int32_t try_slots(void) { return count; }
int32_t try_height(int32_t i) { return i < count ? slots[i].height : 0; }
/* When a page is given its place: 0 after the whole turn of the runner, 1 right before what `ui` drew is shown, 2 right after. */
int32_t try_order(void) { const char *o = getenv("TRY_ORDER"); return o ? atoi(o) : 0; }
int32_t try_cover(void) { return cover_on; }
void try_place(int32_t i, float x, float y, float w, float h, int32_t seen) {
    if (i == 100) {
        double s = scale();
        cover_at = (RECT){(LONG)(x * s), (LONG)(y * s), (LONG)((x + w) * s), (LONG)((y + h) * s)};
        cover = seen;
        return;
    }
    if (i < 0 || i >= count) return;
    if (swapped && i < 2) i = 1 - i;
    if (!slots[i].v) return;
    double s = scale();
    if (seen != slots[i].want) { slots[i].want = seen; wv_show(slots[i].v, seen); }
    if (seen) wv_place(slots[i].v, (int)lround(x * s), (int)lround(y * s), (int)lround(w * s), (int)lround(h * s));
}
int32_t try_order(void);
HRESULT WINAPI DwmFlush(void);
void try_placed(void) {
    static RECT was[2];
    RECT is[2] = {slots[0].v ? wv_at(slots[0].v) : was[0], slots[1].v ? wv_at(slots[1].v) : was[1]};
    if (!composed || !memcmp(was, is, sizeof was)) { if (composed) wv_commit(); return; }
    memcpy(was, is, sizeof was);
    if (try_order() == 3) DwmFlush(); /* what `ui` has drawn is on the screen only now */
    wv_commit();
}

/* On the thread of the window, for the other one. */
typedef struct { int i; const char *a, *b; int n; } Asked;
static char *whole(const char *path, int *len) {
    FILE *f = fopen(path, "rb");
    if (!f) { note("error", "no page %s", path); exit(3); }
    fseek(f, 0, SEEK_END);
    *len = ftell(f);
    rewind(f);
    char *b = malloc(*len + 1);
    *len = (int)fread(b, 1, *len, f);
    b[*len] = 0;
    fclose(f);
    return b;
}
static long ui_show(void *x) {
    Asked *q = x;
    int n;
    char *t = whole(q->a, &n), head[300];
    snprintf(head, sizeof head, "<!doctype html><meta charset=utf-8><style>html{overflow:hidden;background:#fff}body{margin:0}</style>"
             "<div style='height:%dpx;background:#00ff00'></div><div style='padding:12px'>", BAND);
    char *all = malloc(strlen(head) + n + 1);
    strcpy(all, head);
    memcpy(all + strlen(head), t, n);
    mv_show(slots[q->i].v, all, (int)strlen(head) + n);
    free(t);
    free(all);
    return 0;
}
static long ui_open(void *x) {
    Asked *q = x;
    slots[q->i].v = wv_open(window, getenv("TRY_PROFILE"), MV_ALL, getenv("TRY_MORE"), composed, 1);
    if (!slots[q->i].v) return 1;
    slots[q->i].want = -1;
    count = q->i + 1;
    return ui_show(x);
}
static long ui_eval(void *x) { Asked *q = x; mv_test_eval(slots[q->i].v, q->a); return 0; }
static long ui_tool(void *x) { Asked *q = x; wv_tool(slots[q->i].v, q->a, q->b); return 0; }
static long ui_thrift(void *x) { (void)x; for (int i = 0; i < count; i++) wv_thrift(slots[i].v); return 0; }
static long ui_choose(void *x) { Asked *q = x; wv_choose(slots[q->i].v, q->a); return 0; }
static long ui_close(void *x) { Asked *q = x; mv_close(slots[q->i].v); slots[q->i].v = NULL; return 0; }

static const char *eval(int i, const char *js) {
    long n = slots[i].valued;
    on_ui(ui_eval, &(Asked){.i = i, .a = js});
    return wait_for(&slots[i].valued, n + 1, 4000) ? slots[i].value : "no answer";
}
static void measure_page(int i) {
    slots[i].height = atoi(eval(i, "Math.ceil(document.body.getBoundingClientRect().height)"));
    note("height", "%d %ld", i, slots[i].height);
}

static void memory(const char *when) {
    static struct { DWORD pid; char name[64]; } tree[64];
    int n = 1, web = 0;
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    tree[0].pid = GetCurrentProcessId();
    for (int i = 0; i < n; i++) {
        PROCESSENTRY32 p = {.dwSize = sizeof p};
        for (BOOL ok = Process32First(snap, &p); ok; ok = Process32Next(snap, &p))
            if (p.th32ParentProcessID == tree[i].pid && n < 64) tree[n++].pid = p.th32ProcessID;
    }
    CloseHandle(snap);
    char rights[600] = "";
    double own_c = 0, own_w = 0, web_c = 0, web_w = 0;
    for (int i = 0; i < n; i++) {
        PROCESS_MEMORY_COUNTERS_EX2 m = {.cb = sizeof m};
        HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, tree[i].pid);
        if (h && GetProcessMemoryInfo(h, (PROCESS_MEMORY_COUNTERS *)&m, sizeof m)) {
            double c = m.PrivateUsage / 1048576.0, w = m.PrivateWorkingSetSize / 1048576.0;
            if (i) { web_c += c; web_w += w; web++; } else { own_c = c; own_w = w; }
        }
        HANDLE t = NULL;
        if (h && OpenProcessToken(h, TOKEN_QUERY, &t)) {
            BYTE b[200];
            DWORD n2 = 0, contained = 0;
            size_t used = strlen(rights);
            if (GetTokenInformation(t, TokenIntegrityLevel, b, sizeof b, &n2)) {
                PSID sid = ((TOKEN_MANDATORY_LABEL *)b)->Label.Sid;
                DWORD level = *GetSidSubAuthority(sid, *GetSidSubAuthorityCount(sid) - 1);
                GetTokenInformation(t, TokenIsAppContainer, &contained, sizeof contained, &n2);
                snprintf(rights + used, sizeof rights - used, " %s%s", level < 0x1000 ? "untrusted" : level < 0x2000 ? "low" : level < 0x3000 ? "medium" : "high", contained ? "+container" : "");
            }
            CloseHandle(t);
        }
        if (h) CloseHandle(h);
    }
    note("rights", "%s:%s", when, rights);
    note("memory", "%s: program %.0f MB (in RAM %.0f), browser %.0f MB (in RAM %.0f) in %d processes", when, own_c, own_w, web_c, web_w, web);
}

static void picture(const char *name) {
    RECT r;
    GetClientRect(window, &r);
    POINT p = {0, 0};
    ClientToScreen(window, &p);
    HDC screen = GetDC(NULL), dc = CreateCompatibleDC(screen);
    BITMAPINFO info = {{sizeof(BITMAPINFOHEADER), r.right, -r.bottom, 1, 32, BI_RGB, 0, 0, 0, 0, 0}, {{0}}};
    void *bits;
    HBITMAP b = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &bits, NULL, 0);
    HGDIOBJ old = SelectObject(dc, b);
    BOOL ok = BitBlt(dc, 0, 0, r.right, r.bottom, screen, p.x, p.y, SRCCOPY);
    GdiFlush();
    char path[512];
    snprintf(path, sizeof path, "%s\\%s-%s.bmp", getenv("TRY_OUT"), composed ? "composed" : "child", name);
    BITMAPFILEHEADER head = {0x4D42, 54 + r.right * r.bottom * 4, 0, 0, 54};
    FILE *f = fopen(path, "wb");
    if (f) { fwrite(&head, 14, 1, f); fwrite(&info.bmiHeader, 40, 1, f); fwrite(bits, 4, r.right * r.bottom, f); fclose(f); }
    note("picture", "%s %ldx%ld %s", name, r.right, r.bottom, ok ? "ok" : "failed");
    SelectObject(dc, old);
    DeleteObject(b);
    DeleteDC(dc);
    ReleaseDC(NULL, screen);
}

/* While it scrolls: how far the green band of the page is from the blue line that `ui` draws right over it. They belong together. */
static void follow(int x_pt, int turns) {
    RECT r;
    GetClientRect(window, &r);
    POINT p = {(LONG)(x_pt * scale()), 0};
    ClientToScreen(window, &p);
    HDC screen = GetDC(NULL), dc = CreateCompatibleDC(screen);
    BITMAPINFO info = {{sizeof(BITMAPINFOHEADER), 1, -r.bottom, 1, 32, BI_RGB, 0, 0, 0, 0, 0}, {{0}}};
    uint32_t *bits;
    HBITMAP b = CreateDIBSection(dc, &info, DIB_RGB_COLORS, (void **)&bits, NULL, 0);
    SelectObject(dc, b);
    int ahead = 0, behind = 0;
    int seen = 0, off = 0, worst = 0, moved = 0, last = -1, blank = 0, band = (int)lround(BAND * scale());
    double begun = now(), next = begun;
    POINT mouse = p;
    mouse.y += r.bottom / 2;
    SetCursorPos(mouse.x, mouse.y);
    for (int turn = 0; turn < turns;) {
        if (now() >= next) {
            /* The wheel of a real mouse, to whatever window is under it. */
            INPUT in = {.type = INPUT_MOUSE, .mi = {.dwFlags = MOUSEEVENTF_WHEEL, .mouseData = (DWORD)(turn < turns / 2 ? -WHEEL_DELTA : WHEEL_DELTA)}};
            SendInput(1, &in, sizeof in);
            next += 30;
            turn++;
        }
        BitBlt(dc, 0, 0, 1, r.bottom, screen, p.x, p.y, SRCCOPY);
        GdiFlush();
        int blue = -1, green = -1;
        for (int y = 0; y < r.bottom; y++) {
            uint32_t c = bits[y] & 0xffffff;
            if (c == 0x0000ff && blue < 0) blue = y;
            if (blue >= 0 && green < 0 && c == 0x00ff00) green = y;
            if (green >= 0 && c != 0x00ff00) { /* the end of the band is what counts: its start can be hidden under the line */
                int line = (int)lround(4 * scale()), d = y - (blue + line + band);
                if (blue > 0 && y < r.bottom - 1) { seen++; if (d) off++; if (blue < last ? d > 0 : d < 0) behind++; else if (d) ahead++; if (abs(d) > abs(worst)) worst = d; if (blue != last) moved++; last = blue; }
                break;
            }
        }
        if (blue >= 0 && green < 0 && blue + 60 < r.bottom) blank++;
    }
    note("follow", "%d pictures of the screen in %.0f ms, %d places, not together in %d, worst %d dots, page missing in %d; the page was behind in %d and ahead in %d", seen, now() - begun, moved, off, worst, blank, behind, ahead);
    DeleteObject(b);
    DeleteDC(dc);
    ReleaseDC(NULL, screen);
}

static void wheel_msg(int notches) {
    RECT r;
    GetClientRect(window, &r);
    POINT p = {r.right / 2, 20};
    ClientToScreen(window, &p);
    for (int i = 0; i < abs(notches); i++) { PostMessageW(window, WM_MOUSEWHEEL, MAKEWPARAM(0, notches < 0 ? -WHEEL_DELTA : WHEEL_DELTA), MAKELPARAM(p.x, p.y)); Sleep(16); }
    Sleep(700);
}
static void mouse(int x, int y, DWORD flags) {
    POINT p = {x, y};
    ClientToScreen(window, &p);
    SetCursorPos(p.x, p.y);
    INPUT in = {.type = INPUT_MOUSE, .mi = {.dwFlags = flags}};
    if (flags) SendInput(1, &in, sizeof in);
    Sleep(40);
}
static void key(WORD k, int ctrl) {
    INPUT in[4] = {0};
    int n = 0;
    for (int i = 0; i < 4; i++) in[i].type = INPUT_KEYBOARD;
    if (ctrl) in[n++].ki.wVk = VK_CONTROL;
    in[n++].ki.wVk = k;
    in[n].ki.wVk = k; in[n++].ki.dwFlags = KEYEVENTF_KEYUP;
    if (ctrl) { in[n].ki.wVk = VK_CONTROL; in[n++].ki.dwFlags = KEYEVENTF_KEYUP; }
    SendInput(n, in, sizeof *in);
    Sleep(300);
    on_ui(nothing, NULL);
}
static void whose_focus(const char *when) {
    GUITHREADINFO g = {.cbSize = sizeof g};
    char name[80] = "";
    HWND f = GetForegroundWindow();
    GetGUIThreadInfo(GetWindowThreadProcessId(f, NULL), &g);
    if (g.hwndFocus) GetClassNameA(g.hwndFocus, name, sizeof name);
    DWORD pid = 0, tid = GetWindowThreadProcessId(g.hwndFocus, &pid);
    note("focus", "%s: front=%d keys go to %s, in our process %d, on the thread of the window %d", when, f == window, g.hwndFocus == window ? "ui" : name, pid == GetCurrentProcessId(), tid == GetWindowThreadProcessId(window, NULL));
}
static void clipboard(const char *when) {
    char all[900] = "";
    if (!OpenClipboard(window)) { note("clipboard", "%s: busy", when); return; }
    for (UINT f = EnumClipboardFormats(0); f; f = EnumClipboardFormats(f)) {
        char name[100] = "";
        if (!GetClipboardFormatNameA(f, name, sizeof name)) snprintf(name, sizeof name, "%s", f == CF_UNICODETEXT ? "text" : f == CF_BITMAP ? "bitmap" : f == CF_DIB ? "dib" : "");
        HANDLE h = f == CF_BITMAP || f == CF_ENHMETAFILE || f == CF_PALETTE ? NULL : GetClipboardData(f);
        size_t used = strlen(all);
        if (*name) snprintf(all + used, sizeof all - used, " %s(%zu)", name, h ? GlobalSize(h) : 0);
        if (f == CF_UNICODETEXT && h) { const wchar_t *t = GlobalLock(h); if (t) { note("clipboard", "%s: text begins with %.60ls", when, t); GlobalUnlock(h); } }
        if (!strcmp(name, "HTML Format") && h) { const char *t = GlobalLock(h); const char *u = t ? strstr(t, "SourceURL:") : NULL; if (u) note("clipboard", "%s: %.60s", when, u); GlobalUnlock(h); }
    }
    CloseClipboard();
    note("clipboard", "%s:%s", when, *all ? all : " nothing");
}
static void clear_clipboard(void) { if (OpenClipboard(window)) { EmptyClipboard(); CloseClipboard(); } }

RECT try_where(int i);
static const char PAINTED[] = "(()=>{const p=performance.getEntriesByName('first-contentful-paint')[0];return p?p.startTime:0})()";
static double painted(int i) {
    for (int n = 0; n < 200; n++) { double t = atof(eval(i, PAINTED)); if (t > 0) return t; Sleep(5); }
    return -1;
}

/* How long until something else is seen in the message, by looking at the screen itself. */
typedef struct { HDC screen, dc; HBITMAP b; uint32_t *bits, *old; int high; POINT p; } Eye;
static Eye eye(int x_pt) {
    Eye e = {0};
    RECT r;
    GetClientRect(window, &r);
    e.high = r.bottom - 120;
    e.p = (POINT){(LONG)(x_pt * scale()), 120};
    ClientToScreen(window, &e.p);
    e.screen = GetDC(NULL);
    e.dc = CreateCompatibleDC(e.screen);
    BITMAPINFO info = {{sizeof(BITMAPINFOHEADER), 1, -e.high, 1, 32, BI_RGB, 0, 0, 0, 0, 0}, {{0}}};
    e.b = CreateDIBSection(e.dc, &info, DIB_RGB_COLORS, (void **)&e.bits, NULL, 0);
    SelectObject(e.dc, e.b);
    e.old = malloc(e.high * 4);
    return e;
}
static void look(Eye *e) { BitBlt(e->dc, 0, 0, 1, e->high, e->screen, e->p.x, e->p.y, SRCCOPY); GdiFlush(); }
static double until_seen(Eye *e, Work f, void *x) {
    look(e);
    memcpy(e->old, e->bits, e->high * 4);
    double t = now();
    on_ui(f, x);
    while (now() - t < 4000) { look(e); if (memcmp(e->old, e->bits, e->high * 4)) return now() - t; }
    return -1;
}
static long ui_swap(void *x) { (void)x; swapped = !swapped; PostMessageW(window, WM_NULL, 0, 0); return 0; }
/* The page is written into the one that is there, by us, instead of a new one that is asked for. */
static long ui_write(void *x) {
    Asked *q = x;
    int n;
    char *t = whole(q->a, &n), *js = malloc(n * 6 + 200), *p = js;
    p += sprintf(p, "document.body.lastElementChild.innerHTML=\"");
    for (int i = 0; i < n; i++) {
        unsigned char c = t[i];
        if (c < 32 || c == '"' || c == '\\' || c == '<') p += sprintf(p, "\\u%04x", c); else *p++ = c;
    }
    strcpy(p, "\";0");
    mv_test_eval(slots[q->i].v, js);
    free(js);
    free(t);
    return 0;
}
static void switches(const char *when) {
    Eye e = eye(640);
    char a[300] = "", b[300] = "", c[300] = "";
    for (int i = 0; i < 10; i++) {
        double t = until_seen(&e, ui_show, &(Asked){.i = 0, .a = pages[(i + 1) % page_count]});
        snprintf(a + strlen(a), sizeof a - strlen(a), " %.0f", t);
        Sleep(400);
    }
    for (int i = 0; i < 10; i++) {
        double t = until_seen(&e, ui_write, &(Asked){.i = 0, .a = pages[(i + 1) % page_count]});
        snprintf(b + strlen(b), sizeof b - strlen(b), " %.0f", t);
        Sleep(400);
    }
    for (int i = 0; i < 10; i++) {
        double t = until_seen(&e, ui_swap, NULL);
        snprintf(c + strlen(c), sizeof c - strlen(c), " %.0f", t);
        Sleep(400);
    }
    note("seen", "%s, a new page, ms:%s", when, a);
    note("seen", "%s, written into the page, ms:%s", when, b);
    note("seen", "%s, two views change places, ms:%s", when, c);
}

static BOOL CALLBACK find(HWND w, LPARAM x) {
    DWORD pid;
    GetWindowThreadProcessId(w, &pid);
    if (pid == GetCurrentProcessId() && IsWindowVisible(w) && !GetWindow(w, GW_OWNER)) { *(HWND *)x = w; return FALSE; }
    return TRUE;
}

static DWORD WINAPI drive(LPVOID x) {
    (void)x;
    while (!window) { EnumWindows(find, (LPARAM)&window); Sleep(5); }
    note("window", "seen");
    before = (WNDPROC)SetWindowLongPtrW(window, GWLP_WNDPROC, (LONG_PTR)proc);
    on_ui(nothing, NULL);
    SetWindowPos(window, HWND_TOPMOST, 0, 0, 1000, 740, SWP_SHOWWINDOW);
    SetForegroundWindow(window);
    Sleep(2500);
    whose_focus("at the start");
    note("scale", "%.2f", scale());
    memory("without a view");

    int most = atoi(getenv("TRY_VIEWS"));
    for (int i = 0; i < most; i++) {
        double t = now();
        if (on_ui(ui_open, &(Asked){.i = i, .a = pages[i % page_count]})) { note("error", "it did not open"); goto end; }
        double asked = now() - t;
        if (!wait_for(&slots[i].ready, 1, 30000)) { note("error", "not ready"); goto end; }
        double ready = now() - t;
        if (!wait_for(&slots[i].loaded, 1, 15000)) { note("error", "not loaded"); goto end; }
        double loaded = now() - t;
        measure_page(i);
        double p = painted(i);
        note("opened", "%d: the call held the window for %.0f ms, ready after %.0f, loaded after %.0f, painted %.0f ms after it was asked to show the page", i, asked, ready, loaded, p);
        Sleep(i < 2 ? 3000 : 1200);
        char w[40];
        snprintf(w, sizeof w, "%d view(s)", i + 1);
        measure_page(i);
        memory(w);
        if (slots[i].broken) goto end;
    }
    if (getenv("TRY_SHORT")) {
        for (int i = 0; i < 2; i++) { follow(600, 60); Sleep(600); }
        if (getenv("TRY_SWITCH")) {
            switches("views ready");
            memory("before a long one");
            Eye e = eye(640);
            double t = until_seen(&e, ui_show, &(Asked){.i = 0, .a = getenv("TRY_LONG")});
            Sleep(3000);
            measure_page(0);
            note("long", "%ld points high, seen after %.0f ms", slots[0].height, t);
            Sleep(3000);
            memory("with a long one");
            picture("9-long");
            follow(600, 60);
            on_ui(ui_home, NULL);
            eval(0, "getSelection().selectAllChildren(document.body)");
            clear_clipboard();
            note("copy", "asked for by us, with the keys in ui: %s", eval(0, "document.execCommand('copy')"));
            Sleep(500);
            clipboard("copied by us");
        }
        goto end;
    }
    Sleep(600);
    picture("1-top");
    wheel_msg(-9);
    picture("2-scrolled");
    wheel_msg(-14);
    picture("3-further");
    wheel_msg(60);
    follow(600, 60);
    Sleep(600);
    follow(600, 60);
    wheel_msg(80);

    /* A menu of ours over the page, and a click on it. */
    cover_on = 1;
    PostMessageW(window, WM_MOUSEMOVE, 0, MAKELPARAM(5, 5));
    Sleep(900);
    picture("4-menu-over");
    cover_on = 0;
    PostMessageW(window, WM_MOUSEMOVE, 0, MAKELPARAM(6, 6));
    Sleep(500);

    /* Marking with the mouse, first with the keyboard left in the program, then as a browser does. */
    double s = scale();
    char at[200];
    snprintf(at, sizeof at, "%s", eval(0, "(()=>{const w=document.createTreeWalker(document.querySelector('.safe-mail')||document.body,4);let n,a=[];"
             "while(n=w.nextNode()){if(n.data.trim().length<12)continue;const r=document.createRange();r.selectNodeContents(n);const b=r.getBoundingClientRect();"
             "if(b.width>60&&b.height>8)a.push(b)}const f=a[0],l=a[Math.min(3,a.length-1)];return [f.left+2,f.top+6,l.right-4,l.bottom-6].map(Math.round).join()})()"));
    note("text", "%s", at);
    float x1 = 0, y1 = 0, x2 = 0, y2 = 0;
    sscanf(at, "\"%f,%f,%f,%f", &x1, &y1, &x2, &y2);
    for (int way = 0; way < 2; way++) {
        if (!composed && way == 0) continue;
        stays = way == 0;
        const char *name = stays ? "keys stay in ui" : "keys go to the page";
        RECT r = try_where(0);
        clear_clipboard();
        long k = keys_ui;
        mouse(r.left + (int)(x1 * s), r.top + (int)(y1 * s), MOUSEEVENTF_LEFTDOWN);
        for (int i = 1; i <= 8; i++) mouse(r.left + (int)((x1 + (x2 - x1) * i / 8) * s), r.top + (int)((y1 + (y2 - y1) * i / 8) * s), 0);
        mouse(r.left + (int)(x2 * s), r.top + (int)(y2 * s), MOUSEEVENTF_LEFTUP);
        Sleep(300);
        note("marked", "%s: %.300s", name, eval(0, "(()=>{const g=getSelection();const d=document.createElement('div');for(let i=0;i<g.rangeCount;i++)d.append(g.getRangeAt(i).cloneContents());"
             "return g.toString().length+' letters, '+d.innerHTML.length+' of HTML: '+g.toString().replace(/\\s+/g,' ').slice(0,80)})()"));
        picture(stays ? "5-marked-keys-in-ui" : "6-marked");
        whose_focus(name);
        key('J', 0);
        note("keys", "%s: the letter J came to ui %ld times", name, keys_ui - k);
        key('C', 1);
        clipboard(name);
        long m = slots[0].menus;
        mouse(r.left + (int)((x1 + 8) * s), r.top + (int)((y1 + 2) * s), MOUSEEVENTF_RIGHTDOWN);
        mouse(r.left + (int)((x1 + 8) * s), r.top + (int)((y1 + 2) * s), MOUSEEVENTF_RIGHTUP);
        wait_for(&slots[0].menus, m + 1, 1500);
        /* A double click takes a word. */
        for (int i = 0; i < 2; i++) { mouse(r.left + (int)((x1 + 10) * s), r.top + (int)((y1 + 2) * s), MOUSEEVENTF_LEFTDOWN); mouse(r.left + (int)((x1 + 10) * s), r.top + (int)((y1 + 2) * s), MOUSEEVENTF_LEFTUP); }
        Sleep(200);
        note("word", "%s: %s", name, eval(0, "getSelection().toString()"));
        key('A', 1);
        note("all", "%s: %s letters", name, eval(0, "getSelection().toString().length"));
        on_ui(ui_home, NULL);
        k = keys_ui;
        key('J', 0);
        note("keys", "after the focus was taken back: J came to ui %ld times, still marked: %s letters", keys_ui - k, eval(0, "getSelection().toString().length"));
        eval(0, "getSelection().removeAllRanges()");
    }

    /* A picture and a link under the right button, and the browser's own way to copy a picture. */
    {
        long n = slots[0].loaded;
        on_ui(ui_show, &(Asked){.i = 0, .a = getenv("TRY_PICTURE")});
        wait_for(&slots[0].loaded, n + 1, 8000);
        note("bridge", "scripts in the page have a way to the program: %s", eval(0, "String(!!(window.chrome&&window.chrome.webview&&window.chrome.webview.postMessage))"));
        for (int way = 0; way < 4; way++) {
            if (way == 2) continue; /* the browser's own way to save opens a box and waits */
            char w[80];
            snprintf(w, sizeof w, "%s", eval(0, way == 3 ? "(()=>{const b=document.querySelector('a').getBoundingClientRect();return [b.left+5,b.top+5].map(Math.round).join()})()"
                                                         : "(()=>{const b=document.querySelector('img').getBoundingClientRect();return [b.left+9,b.top+9].map(Math.round).join()})()"));
            float x = 0, y = 0;
            sscanf(w, "\"%f,%f", &x, &y);
            RECT r = try_where(0);
            clear_clipboard();
            if (way == 1) on_ui(ui_choose, &(Asked){.i = 0, .a = "copyImage"});
            if (way == 2) on_ui(ui_choose, &(Asked){.i = 0, .a = "saveImageAs"});
            long m = slots[0].menus;
            mouse(r.left + (int)(x * s), r.top + (int)(y * s), MOUSEEVENTF_RIGHTDOWN);
            mouse(r.left + (int)(x * s), r.top + (int)(y * s), MOUSEEVENTF_RIGHTUP);
            wait_for(&slots[0].menus, m + 1, 1500);
            Sleep(700);
            on_ui(nothing, NULL);
            if (way == 1) clipboard("a picture was copied");
        }
        /* A link that is pressed must go nowhere by itself. */
        char w[80];
        snprintf(w, sizeof w, "%s", eval(0, "(()=>{const b=document.querySelector('a').getBoundingClientRect();return [b.left+5,b.top+5].map(Math.round).join()})()"));
        float x = 0, y = 0;
        sscanf(w, "\"%f,%f", &x, &y);
        RECT r = try_where(0);
        mouse(r.left + (int)(x * s), r.top + (int)(y * s), MOUSEEVENTF_LEFTDOWN);
        mouse(r.left + (int)(x * s), r.top + (int)(y * s), MOUSEEVENTF_LEFTUP);
        Sleep(500);
        on_ui(nothing, NULL);
        picture("8-picture-and-link");
        on_ui(ui_home, NULL);
    }

    /* The same view with another message, as when one goes down the list. */
    for (int i = 0; i < 6; i++) {
        long n = slots[0].loaded;
        double t = now();
        on_ui(ui_show, &(Asked){.i = 0, .a = pages[(i + 1) % page_count]});
        wait_for(&slots[0].loaded, n + 1, 15000);
        double l = now() - t;
        measure_page(0);
        note("next", "loaded after %.0f ms, painted %.0f ms after it was asked", l, painted(0));
    }
    memory("after six more messages");
    on_ui(ui_thrift, NULL);
    Sleep(4000);
    memory("told to use little memory");

    /* The process that shows the pages ends. */
    on_ui(ui_tool, &(Asked){.i = 0, .a = "Page.crash", .b = "{}"});
    wait_for(&slots[0].gone, 1, 5000);
    Sleep(500);
    note("crash", "told of it: %ld, the program is still here", slots[0].gone);
    picture("7-after-crash");
    long n = slots[0].loaded;
    double t = now();
    on_ui(ui_show, &(Asked){.i = 0, .a = pages[0]});
    int back = wait_for(&slots[0].loaded, n + 1, 8000);
    note("crash", "shown again: %s after %.0f ms", back ? "yes" : "no", now() - t);
    for (int i = count - 1; i >= 1; i--) on_ui(ui_close, &(Asked){.i = i});
    Sleep(3000);
    memory("one view left");
    on_ui(ui_close, &(Asked){.i = 0});
    Sleep(4000);
    memory("all closed");
end:
    on_ui(nothing, NULL);
    note("end", "done");
    fclose(out);
    TerminateProcess(GetCurrentProcess(), 0);
    return 0;
}

static RECT where_at[MOST];
static long ui_where(void *x) { for (int i = 0; i < count; i++) if (slots[i].v) where_at[i] = wv_at(slots[i].v); (void)x; return 0; }
RECT try_where(int i) { on_ui(ui_where, NULL); return where_at[i]; }

/* Before the window opens. */
void try_begin(void) {
    QueryPerformanceFrequency(&hz);
    QueryPerformanceCounter(&zero);
    composed = strcmp(getenv("TRY_WAY"), "child") != 0;
    char path[512];
    snprintf(path, sizeof path, "%s\\%s.txt", getenv("TRY_OUT"), getenv("TRY_NAME"));
    out = fopen(path, "w");
    if (!out) exit(4);
    for (char *p = strtok(_strdup(getenv("TRY_PAGES")), ";"); p && page_count < 16; p = strtok(NULL, ";")) pages[page_count++] = p;
    CloseHandle(CreateThread(NULL, 0, drive, NULL, 0, NULL));
}

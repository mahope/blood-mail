/* Test host: a window with one mailview, driven from the command line.
 *
 *   host test    FOLDER LAYERS LOG EXTRA_ARGS LIST      run every "name|flags|file-or-url" line in LIST
 *   host measure FOLDER LAYERS LOG EXTRA_ARGS A B       time mail A, then mail B, then memory
 *   host shot    FOLDER LAYERS LOG EXTRA_ARGS A BMP     show A and save a picture of this window
 *
 * LOG gets one "name|key|ms since start|value" line per observation. Uses only the C ABI in mailview.h.
 */
#include "mailview.h"

#include <windows.h>
#include <psapi.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <tlhelp32.h>

static mv_view *view;
static FILE *out;
static const char *current = "start";
static char value[8192];
static int have_value, loaded, broken;

static double now_ms(void) {
    FILETIME f;
    GetSystemTimePreciseAsFileTime(&f);
    return ((((unsigned long long)f.dwHighDateTime << 32) | f.dwLowDateTime) - 116444736000000000ULL) / 10000.0;
}

static double started_ms(void) {
    FILETIME c, e, k, u;
    GetProcessTimes(GetCurrentProcess(), &c, &e, &k, &u);
    return ((((unsigned long long)c.dwHighDateTime << 32) | c.dwLowDateTime) - 116444736000000000ULL) / 10000.0;
}

static void note(const char *key, const char *text) {
    fprintf(out, "%s|%s|%.0f|%s\n", current, key, now_ms() - started_ms(), text);
    fflush(out);
}

static void drain(void) {
    static char e[8192];
    while (mv_event(view, e, sizeof e)) {
        char *detail = strchr(e, ' ');
        if (!detail) continue;
        *detail++ = 0;
        if (!strcmp(e, "value")) {
            strcpy(value, detail);
            have_value = 1;
            continue;
        }
        if (!strcmp(e, "loaded")) loaded = 1;
        if (!strcmp(e, "error")) broken = 1;
        note(e, detail);
    }
}

/* Runs the message loop until *flag is set or the time is up. */
static void pump(int ms, const int *flag) {
    ULONGLONG end = GetTickCount64() + ms;
    for (;;) {
        MSG m;
        while (PeekMessageW(&m, NULL, 0, 0, PM_REMOVE)) {
            TranslateMessage(&m);
            DispatchMessageW(&m);
        }
        drain();
        ULONGLONG t = GetTickCount64();
        if ((flag && *flag) || broken || t >= end) return;
        DWORD left = (DWORD)(end - t);
        MsgWaitForMultipleObjects(0, NULL, FALSE, left < 5 ? left : 5, QS_ALLINPUT);
    }
}

static const char *eval(const char *js) {
    have_value = 0;
    strcpy(value, "no answer");
    mv_test_eval(view, js);
    pump(2000, &have_value);
    return value;
}

static char *read_file(const char *path, int *len) {
    FILE *f = fopen(path, "rb");
    if (!f) {
        note("error", "cannot read input");
        exit(2);
    }
    fseek(f, 0, SEEK_END);
    *len = ftell(f);
    rewind(f);
    char *b = malloc(*len + 1);
    *len = (int)fread(b, 1, *len, f);
    b[*len] = 0;
    fclose(f);
    return b;
}

/* An 8x8 PNG, attached to every mail as cid:logo. */
static const unsigned char logo[] = {
    0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A, 0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52, 0x00, 0x00,
    0x00, 0x08, 0x00, 0x00, 0x00, 0x08, 0x08, 0x02, 0x00, 0x00, 0x00, 0x4B, 0x6D, 0x29, 0xDC, 0x00, 0x00, 0x00,
    0x18, 0x49, 0x44, 0x41, 0x54, 0x78, 0xDA, 0x63, 0xF8, 0x8F, 0x03, 0x30, 0x10, 0x90, 0xB8, 0x11, 0xAE, 0x05,
    0x47, 0xB4, 0x92, 0x20, 0xC1, 0x55, 0x00, 0x83, 0x68, 0xA5, 0x01, 0x29, 0xE3, 0xCE, 0xFC, 0x00, 0x00, 0x00,
    0x00, 0x49, 0x45, 0x4E, 0x44, 0xAE, 0x42, 0x60, 0x82};

static void show(const char *path) {
    int len;
    char *html = read_file(path, &len);
    mv_add_part(view, "logo", "image/png", logo, sizeof logo);
    loaded = 0;
    mv_show(view, html, len);
    free(html);
}

static void run_tests(const char *list) {
    int n;
    char *text = read_file(list, &n);
    for (char *line = strtok(text, "\r\n"); line; line = strtok(NULL, "\r\n")) {
        char *flags = strchr(line, '|');
        char *path = flags ? strchr(flags + 1, '|') : NULL;
        if (!path) continue;
        *flags++ = 0;
        *path++ = 0;
        current = line;
        if (strstr(flags, "url")) {
            loaded = 0;
            mv_test_navigate(view, path);
        } else {
            show(path);
        }
        pump(5000, &loaded);
        pump(strstr(flags, "slow") ? 1500 : 300, NULL);
        note("ran", eval("document.documentElement.getAttribute('data-ran')"));
        note("cid", eval("[...document.images].filter(i=>i.src.startsWith('cid:')).map(i=>i.naturalWidth).join()"));
        if (strstr(flags, "click")) {
            mv_test_click(view, 60, 60);
            pump(400, NULL);
            note("ran", eval("document.documentElement.getAttribute('data-ran')"));
        }
        if (broken) break;
    }
    free(text);
}

/* First contentful paint as a wall-clock time, asked for until it exists. */
static double painted(void) {
    for (int i = 0; i < 200; i++) {
        double t = atof(eval("(()=>{const p=performance.getEntriesByName('first-contentful-paint')[0];"
                             "return p?performance.timeOrigin+p.startTime:0})()"));
        if (t > 0) return t;
        pump(10, NULL);
    }
    return 0;
}

/* Adds up this process and every process below it. */
static void memory(void) {
    static struct { DWORD pid; char name[64]; } tree[64];
    int count = 1;
    HANDLE snap = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
    tree[0].pid = GetCurrentProcessId();
    strcpy(tree[0].name, "host");
    for (int i = 0; i < count; i++) {
        PROCESSENTRY32 p = {sizeof p};
        for (BOOL ok = Process32First(snap, &p); ok; ok = Process32Next(snap, &p))
            if (p.th32ParentProcessID == tree[i].pid && count < 64) {
                tree[count].pid = p.th32ProcessID;
                snprintf(tree[count++].name, 64, "%s", p.szExeFile);
            }
    }
    CloseHandle(snap);
    double commit = 0, working = 0;
    int measured = 0;
    for (int i = 0; i < count; i++) {
        PROCESS_MEMORY_COUNTERS_EX2 m = {sizeof m};
        HANDLE h = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, FALSE, tree[i].pid);
        if (h && GetProcessMemoryInfo(h, (PROCESS_MEMORY_COUNTERS *)&m, sizeof m)) {
            char b[128];
            snprintf(b, sizeof b, "%s private=%.1f working=%.1f", tree[i].name, m.PrivateUsage / 1048576.0,
                     m.PrivateWorkingSetSize / 1048576.0);
            note("process", b);
            commit += m.PrivateUsage / 1048576.0;
            working += m.PrivateWorkingSetSize / 1048576.0;
            measured++;
        }
        if (h) CloseHandle(h);
    }
    char b[128];
    snprintf(b, sizeof b, "%.1f %.1f %d/%d", commit, working, measured, count);
    note("memory", b);
}

static void measure(const char *a, const char *b) {
    char t[64];
    current = "first";
    show(a);
    pump(20000, &loaded);
    snprintf(t, sizeof t, "%.1f", painted() - started_ms());
    note("ms", t);
    pump(1000, NULL);
    current = "second";
    double start = now_ms();
    show(b);
    pump(20000, &loaded);
    snprintf(t, sizeof t, "%.1f", painted() - start);
    note("ms", t);
    pump(5000, NULL);
    memory();
}

static void shot(HWND w, const char *path, const char *bmp) {
    current = "shot";
    show(path);
    pump(20000, &loaded);
    painted();
    pump(700, NULL);
    note("cid", eval("[...document.images].filter(i=>i.src.startsWith('cid:')).map(i=>i.naturalWidth).join()"));
    RECT r;
    GetWindowRect(w, &r);
    int width = r.right - r.left, height = r.bottom - r.top;
    HDC screen = GetDC(NULL), dc = CreateCompatibleDC(screen);
    BITMAPINFO info = {{sizeof(BITMAPINFOHEADER), width, -height, 1, 32, BI_RGB}};
    void *bits;
    HBITMAP bitmap = CreateDIBSection(dc, &info, DIB_RGB_COLORS, &bits, NULL, 0);
    SelectObject(dc, bitmap);
    BOOL ok = PrintWindow(w, dc, 2 /* PW_RENDERFULLCONTENT */);
    GdiFlush();
    BITMAPFILEHEADER head = {0x4D42, 54 + width * height * 4, 0, 0, 54};
    FILE *f = fopen(bmp, "wb");
    if (f) {
        fwrite(&head, 1, sizeof head, f);
        fwrite(&info.bmiHeader, 1, 40, f);
        fwrite(bits, 4, width * height, f);
        fclose(f);
    }
    note("picture", ok && f ? "saved" : "failed");
    ReleaseDC(NULL, screen);
}

static LRESULT CALLBACK proc(HWND w, UINT m, WPARAM a, LPARAM b) {
    if (m == WM_SIZE && view) mv_resize(view, LOWORD(b), HIWORD(b));
    return DefWindowProcW(w, m, a, b);
}

int main(int argc, char **argv) {
    if (argc < 7) return 2;
    out = fopen(argv[4], "w");
    if (!out) return 2;
    SetProcessDpiAwarenessContext(DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2);
    WNDCLASSW c = {0};
    c.lpfnWndProc = proc;
    c.hInstance = GetModuleHandleW(NULL);
    c.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    c.lpszClassName = L"mailview-spike";
    RegisterClassW(&c);
    HWND w = CreateWindowExW(WS_EX_NOACTIVATE, c.lpszClassName, L"HTML mail spike", WS_OVERLAPPEDWINDOW, 40, 40, 900,
                             900, NULL, NULL, c.hInstance, NULL);
    ShowWindow(w, SW_SHOWNOACTIVATE);
    view = mv_open(w, argv[2], atoi(argv[3]), argv[5]);
    if (!view) {
        note("error", "mv_open failed");
        return 1;
    }
    if (!strcmp(argv[1], "test")) run_tests(argv[6]);
    else if (!strcmp(argv[1], "measure") && argc > 7) measure(argv[6], argv[7]);
    else if (!strcmp(argv[1], "shot") && argc > 7) shot(w, argv[6], argv[7]);
    current = "end";
    note("done", broken ? "broken" : "ok");
    mv_close(view);
    view = NULL;
    DestroyWindow(w);
    fclose(out);
    return broken;
}

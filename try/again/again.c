#include <windows.h>
#include <psapi.h>
#include <stdint.h>

/* What the program holds now: private KB, KB in memory, handles, GDI objects and USER objects. */
int32_t again_holds(int32_t what) {
    PROCESS_MEMORY_COUNTERS_EX m = { .cb = sizeof(m) };
    GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS *)&m, sizeof(m));
    DWORD handles = 0;
    GetProcessHandleCount(GetCurrentProcess(), &handles);
    switch (what) {
        case 0: return (int32_t)(m.PrivateUsage / 1024);
        case 1: return (int32_t)(m.WorkingSetSize / 1024);
        case 2: return (int32_t)handles;
        case 3: return (int32_t)GetGuiResources(GetCurrentProcess(), GR_GDIOBJECTS);
        default: return (int32_t)GetGuiResources(GetCurrentProcess(), GR_USEROBJECTS);
    }
}

/* Gives back what is not used now. */
void again_rest(void) { SetProcessWorkingSetSize(GetCurrentProcess(), (SIZE_T)-1, (SIZE_T)-1); }

/* The window of this thread: 2 can be seen, 1 is there, 0 is none. */
int32_t again_seen(void) { HWND h = GetActiveWindow(); return h == NULL ? 0 : IsWindowVisible(h) ? 2 : 1; }

#include "own.h"
#define COBJMACROS
#include <windows.h>
#include <aclapi.h>
#include <appmodel.h>
#include <limits.h>
#include <dpapi.h>
#include <objbase.h>
#include <netlistmgr.h>
#include <propsys.h>
#include <shobjidl.h>

int32_t mail_own_no_dumps(void) { return 0; }
int32_t mail_own_has_no_dumps(void) { return -1; }
void mail_own_leave(void) { TerminateProcess(GetCurrentProcess(), 0); }

/* The job is kept open for as long as the process lives. It is inside the one that the window has made, which ends it with the window. */
int32_t mail_own_most_memory(uint64_t bytes) {
    JOBOBJECT_EXTENDED_LIMIT_INFORMATION most = {0};
    HANDLE job = CreateJobObjectW(NULL, NULL);
    if (job == NULL) { return -1; }
    most.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_PROCESS_MEMORY | JOB_OBJECT_LIMIT_ACTIVE_PROCESS;
    most.BasicLimitInformation.ActiveProcessLimit = 1;
    most.ProcessMemoryLimit = (SIZE_T)bytes;
    if (SetInformationJobObject(job, JobObjectExtendedLimitInformation, &most, sizeof(most)) && AssignProcessToJobObject(job, GetCurrentProcess())) { return 1; }
    CloseHandle(job);
    return -1;
}

/* The three that are let in: this user, SYSTEM and Administrators. */
typedef struct {
    union { TOKEN_USER user; BYTE room[sizeof(TOKEN_USER) + SECURITY_MAX_SID_SIZE]; } token;
    BYTE system[SECURITY_MAX_SID_SIZE];
    BYTE admins[SECURITY_MAX_SID_SIZE];
    PSID who[3];
} Friends;

static int friends(Friends *f) {
    HANDLE token;
    DWORD size = sizeof(f->token);
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token)) { return 0; }
    BOOL known = GetTokenInformation(token, TokenUser, &f->token, size, &size);
    CloseHandle(token);
    if (!known) { return 0; }
    size = sizeof(f->system);
    if (!CreateWellKnownSid(WinLocalSystemSid, NULL, f->system, &size)) { return 0; }
    size = sizeof(f->admins);
    if (!CreateWellKnownSid(WinBuiltinAdministratorsSid, NULL, f->admins, &size)) { return 0; }
    f->who[0] = f->token.user.User.Sid;
    f->who[1] = f->system;
    f->who[2] = f->admins;
    return 1;
}

static int is_friend(const Friends *f, PSID who) {
    for (int i = 0; i < 3; i++) { if (EqualSid(f->who[i], who)) { return 1; } }
    return 0;
}

/* An access list with full access for the three and nobody else. LocalFree gives it back. */
static PACL list_of(const Friends *f, int32_t folder) {
    EXPLICIT_ACCESSW all[3];
    PACL list = NULL;
    ZeroMemory(all, sizeof(all));
    for (int i = 0; i < 3; i++) {
        all[i].grfAccessPermissions = FILE_ALL_ACCESS;
        all[i].grfAccessMode = SET_ACCESS;
        all[i].grfInheritance = folder ? SUB_CONTAINERS_AND_OBJECTS_INHERIT : NO_INHERITANCE;
        all[i].Trustee.TrusteeForm = TRUSTEE_IS_SID;
        all[i].Trustee.TrusteeType = TRUSTEE_IS_UNKNOWN;
        all[i].Trustee.ptstrName = (LPWSTR)f->who[i];
    }
    return SetEntriesInAclW(3, all, NULL, &list) == ERROR_SUCCESS ? list : NULL;
}

/* A path as Windows wants it. HeapFree gives it back. */
static WCHAR *wide(const uint8_t *path, size_t length) {
    if (length == 0 || length > 32000) { return NULL; }
    for (size_t i = 0; i < length; i++) { if (path[i] == 0) { return NULL; } }
    int n = MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, (LPCCH)path, (int)length, NULL, 0);
    if (n <= 0) { return NULL; }
    WCHAR *out = HeapAlloc(GetProcessHeap(), HEAP_ZERO_MEMORY, ((size_t)n + 1) * sizeof(WCHAR));
    if (out == NULL) { return NULL; }
    if (MultiByteToWideChar(CP_UTF8, MB_ERR_INVALID_CHARS, (LPCCH)path, (int)length, out, n) == n) { return out; }
    HeapFree(GetProcessHeap(), 0, out);
    return NULL;
}

/* A link is opened itself, and not followed. It is not what we made, so it does not count. */
static HANDLE open_it(const WCHAR *path, DWORD access, int32_t folder) {
    HANDLE h = CreateFileW(path, access, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, NULL, OPEN_EXISTING,
                           FILE_FLAG_OPEN_REPARSE_POINT | FILE_FLAG_BACKUP_SEMANTICS, NULL);
    BY_HANDLE_FILE_INFORMATION info;
    if (h == INVALID_HANDLE_VALUE) { return h; }
    if (GetFileInformationByHandle(h, &info) && !(info.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)
        && !(info.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY) == !folder) { return h; }
    CloseHandle(h);
    return INVALID_HANDLE_VALUE;
}

static int32_t judge(const Friends *f, HANDLE h, int32_t folder) {
    PSID owner = NULL;
    PACL list = NULL;
    PSECURITY_DESCRIPTOR all = NULL;
    SECURITY_DESCRIPTOR_CONTROL control;
    DWORD revision;
    if (GetSecurityInfo(h, SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION, &owner, NULL, &list, NULL,
                        &all) != ERROR_SUCCESS) { return -1; }
    int32_t out = 1;
    if (owner == NULL || !is_friend(f, owner)) {
        out = 2;
    } else if (list == NULL || !GetSecurityDescriptorControl(all, &control, &revision)
               || (folder && !(control & SE_DACL_PROTECTED))) {
        out = 0; /* No list at all lets everyone in. */
    } else {
        for (DWORD i = 0; i < list->AceCount && out == 1; i++) {
            ACE_HEADER *ace;
            if (!GetAce(list, i, (LPVOID *)&ace)) { out = -1; break; }
            if (ace->AceType == ACCESS_DENIED_ACE_TYPE) { continue; }
            /* Other kinds that let someone in are never made here, so they are not read but refused. */
            if (ace->AceType != ACCESS_ALLOWED_ACE_TYPE || !is_friend(f, (PSID) & ((ACCESS_ALLOWED_ACE *)ace)->SidStart)) { out = 0; }
        }
    }
    LocalFree(all);
    return out;
}

int32_t mail_own_check_handle(uint64_t handle) {
    Friends f;
    return friends(&f) ? judge(&f, (HANDLE)(uintptr_t)handle, 0) : -1;
}

int32_t mail_own_check(const uint8_t *path, size_t length, int32_t folder) {
    Friends f;
    WCHAR *name = wide(path, length);
    if (name == NULL) { return -1; }
    int32_t out = -1;
    HANDLE h = open_it(name, READ_CONTROL, folder);
    HeapFree(GetProcessHeap(), 0, name);
    if (h == INVALID_HANDLE_VALUE) { return -1; }
    if (friends(&f)) { out = judge(&f, h, folder); }
    CloseHandle(h);
    return out;
}

int64_t mail_own_room(const uint8_t *path, size_t length) {
    WCHAR *name = wide(path, length);
    ULARGE_INTEGER mine;
    if (name == NULL) { return -1; }
    BOOL known = GetDiskFreeSpaceExW(name, &mine, NULL, NULL);
    if (!known) {
        /* It takes a folder, and says no to the name of a file. */
        WCHAR *end = NULL;
        for (WCHAR *at = name; *at != 0; at++) { if (*at == L'\\' || *at == L'/' || *at == L':') { end = at; } }
        if (end != NULL) { end[1] = 0; }
        known = GetDiskFreeSpaceExW(end != NULL ? name : L".", &mine, NULL, NULL);
    }
    HeapFree(GetProcessHeap(), 0, name);
    if (!known) { return -1; }
    return mine.QuadPart > INT64_MAX ? INT64_MAX : (int64_t)mine.QuadPart;
}

/* Others can still read it, and so can the system when it starts it. */
int64_t mail_own_hold(const uint8_t *path, size_t length) {
    WCHAR *name = wide(path, length);
    if (name == NULL) { return -1; }
    HANDLE h = CreateFileW(name, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT, NULL);
    HeapFree(GetProcessHeap(), 0, name);
    return h == INVALID_HANDLE_VALUE ? -1 : (int64_t)(intptr_t)h;
}

void mail_own_let_go(int64_t handle) { CloseHandle((HANDLE)(intptr_t)handle); }

/* A program started from here does not get this function, so it hears Ctrl+C as always. */
static BOOL WINAPI heard(DWORD what) { return what == CTRL_C_EVENT || what == CTRL_BREAK_EVENT; }

void mail_own_ignore_breaks(void) { SetConsoleCtrlHandler(heard, TRUE); }

/* The numbers are those in netlistmgr.h, written here so that no library has to have them. */
static const GUID LIST_MANAGER = {0xdcb00c01, 0x570f, 0x4a9b, {0x8d, 0x69, 0x19, 0x9f, 0xdb, 0xa5, 0x72, 0x3b}};
static const GUID COST_MANAGER = {0xdcb00008, 0x570f, 0x4a9b, {0x8d, 0x69, 0x19, 0x9f, 0xdb, 0xa5, 0x72, 0x3b}};

int64_t mail_own_package(uint8_t *out, size_t room) {
    WCHAR name[PACKAGE_FAMILY_NAME_MAX_LENGTH + 1];
    UINT32 length = PACKAGE_FAMILY_NAME_MAX_LENGTH + 1;
    LONG r = GetCurrentPackageFamilyName(&length, name);
    if (r == APPMODEL_ERROR_NO_PACKAGE) { return 0; }
    if (r != ERROR_SUCCESS || length < 2 || room > INT_MAX) { return -1; }
    /* The length has the zero at the end. */
    int n = WideCharToMultiByte(CP_UTF8, WC_ERR_INVALID_CHARS, name, (int)length - 1, (char *)out, (int)room, NULL, NULL);
    return n > 0 ? n : -1;
}

int32_t mail_own_costs(void) {
    INetworkCostManager *costs = NULL;
    DWORD cost = 0;
    int32_t out = -1;
    /* A thread that uses COM in another way already can go on with that, and then it is not ours to end. */
    HRESULT begun = CoInitializeEx(NULL, COINIT_MULTITHREADED);
    if (SUCCEEDED(CoCreateInstance(&LIST_MANAGER, NULL, CLSCTX_ALL, &COST_MANAGER, (void **)&costs))) {
        if (SUCCEEDED(INetworkCostManager_GetCost(costs, &cost, NULL)) && cost != NLM_CONNECTION_COST_UNKNOWN) {
            out = (cost & (NLM_CONNECTION_COST_FIXED | NLM_CONNECTION_COST_VARIABLE | NLM_CONNECTION_COST_OVERDATALIMIT | NLM_CONNECTION_COST_ROAMING)) != 0;
        }
        INetworkCostManager_Release(costs);
    }
    if (SUCCEEDED(begun)) { CoUninitialize(); }
    return out;
}

int64_t mail_own_memory(int32_t whole) {
    MEMORYSTATUSEX m = {0};
    m.dwLength = sizeof(m);
    if (!GlobalMemoryStatusEx(&m)) { return -1; }
    if (whole) { return (int64_t)m.ullTotalPhys; }
    /* When the page file is full too, no program gets what is free. */
    return (int64_t)(m.ullAvailPhys < m.ullAvailPageFile ? m.ullAvailPhys : m.ullAvailPageFile);
}

void mail_own_use_store(mail_own_store store) { (void)store; }

/* For this user, and never for the whole computer: then every user of it could open it. It never asks anyone anything. */
static int64_t through(int open, const uint8_t *in, size_t length, uint8_t *out, size_t room) {
    DATA_BLOB from = {(DWORD)length, (BYTE *)in}, to = {0, NULL};
    if (length == 0 || length > 65536) { return -1; }
    BOOL ok = open ? CryptUnprotectData(&from, NULL, NULL, NULL, NULL, CRYPTPROTECT_UI_FORBIDDEN, &to)
                   : CryptProtectData(&from, NULL, NULL, NULL, NULL, CRYPTPROTECT_UI_FORBIDDEN, &to);
    if (!ok || to.pbData == NULL) { return -1; }
    int64_t n = to.cbData > 0 && to.cbData <= room ? (int64_t)to.cbData : -1;
    if (n > 0) { memcpy(out, to.pbData, (size_t)n); }
    SecureZeroMemory(to.pbData, to.cbData);
    LocalFree(to.pbData);
    return n;
}

uint64_t mail_own_ask_apart(const uint8_t *asked, size_t length, uint64_t patience_ms) { (void)asked; (void)length; (void)patience_ms; return 0; }
int32_t mail_own_take_apart(uint8_t *out, size_t room) { (void)out; (void)room; return 0; }
int64_t mail_own_wrap(const uint8_t *plain, size_t length, uint8_t *out, size_t room) { return through(0, plain, length, out, room); }
int64_t mail_own_unwrap(const uint8_t *closed, size_t length, uint8_t *out, size_t room) { return through(1, closed, length, out, room); }
int32_t mail_own_keeps(const uint8_t *some, size_t length) {
    uint8_t closed[4096], again[4096];
    int64_t n = length <= 256 ? through(0, some, length, closed, sizeof(closed)) : -1;
    return n > 0 && through(1, closed, (size_t)n, again, sizeof(again)) == (int64_t)length && memcmp(some, again, length) == 0;
}

/* IID_IShellItem2. Not every set of Windows libraries has it. */
static const GUID SHELL_ITEM = {0x7e9fb0d3, 0x919f, 0x4307, {0xab, 0x2e, 0x9b, 0x18, 0x60, 0x31, 0x0c, 0x93}};

/* Explorer asks for this one to draw its padlock, and anyone may, while asking BitLocker itself takes an administrator. */
int32_t mail_own_disk(const uint8_t *path, size_t length) {
    WCHAR *name = wide(path, length), root[MAX_PATH + 1];
    if (name == NULL) { return -1; }
    BOOL found = GetVolumePathNameW(name, root, MAX_PATH + 1);
    HeapFree(GetProcessHeap(), 0, name);
    if (!found) { return -1; }
    int32_t out = -1;
    HRESULT begun = CoInitializeEx(NULL, COINIT_MULTITHREADED);
    IShellItem2 *disk = NULL;
    PROPERTYKEY key;
    int state = 0;
    if (SUCCEEDED(PSGetPropertyKeyFromName(L"System.Volume.BitLockerProtection", &key))
        && SUCCEEDED(SHCreateItemFromParsingName(root, NULL, &SHELL_ITEM, (void **)&disk))) {
        /* 1 is on, 3 is on its way in, 5 is that it is encrypted but the key lies open, and 2 is off. The rest is not known. */
        if (SUCCEEDED(IShellItem2_GetInt32(disk, &key, &state))) { out = state == 1 ? 1 : state == 2 || state == 3 || state == 5 ? 0 : -1; }
        IShellItem2_Release(disk);
    }
    if (SUCCEEDED(begun)) { CoUninitialize(); }
    return out;
}

int32_t mail_own_make(const uint8_t *path, size_t length, int32_t folder) {
    Friends f;
    SECURITY_DESCRIPTOR sd;
    SECURITY_ATTRIBUTES with = {sizeof(with), &sd, FALSE};
    WCHAR *name = wide(path, length);
    PACL list = friends(&f) ? list_of(&f, folder) : NULL;
    int32_t out = -1;
    /* It has the list from the first moment, so nobody can have opened it before. */
    if (name != NULL && list != NULL && InitializeSecurityDescriptor(&sd, SECURITY_DESCRIPTOR_REVISION)
        && SetSecurityDescriptorDacl(&sd, TRUE, list, FALSE)
        && SetSecurityDescriptorControl(&sd, SE_DACL_PROTECTED, SE_DACL_PROTECTED)) {
        BOOL made;
        if (folder) {
            made = CreateDirectoryW(name, &with);
        } else {
            HANDLE h = CreateFileW(name, GENERIC_WRITE, 0, &with, CREATE_NEW, FILE_ATTRIBUTE_NORMAL, NULL);
            made = h != INVALID_HANDLE_VALUE;
            if (made) { CloseHandle(h); }
        }
        if (made) {
            out = 1;
        } else {
            DWORD why = GetLastError();
            if (why == ERROR_FILE_EXISTS || why == ERROR_ALREADY_EXISTS) { out = 2; }
        }
    }
    if (list != NULL) { LocalFree(list); }
    if (name != NULL) { HeapFree(GetProcessHeap(), 0, name); }
    return out;
}

int32_t mail_own_close(const uint8_t *path, size_t length, int32_t folder) {
    Friends f;
    WCHAR *name = wide(path, length);
    if (name == NULL) { return -1; }
    HANDLE h = open_it(name, READ_CONTROL | WRITE_DAC, folder);
    HeapFree(GetProcessHeap(), 0, name);
    if (h == INVALID_HANDLE_VALUE) { return -1; }
    int32_t out = -1;
    if (friends(&f)) {
        int32_t now = judge(&f, h, folder);
        PACL list = now < 0 ? NULL : list_of(&f, folder);
        if (now == 2) {
            out = 0;
        } else if (list != NULL) {
            DWORD r = SetSecurityInfo(h, SE_FILE_OBJECT, DACL_SECURITY_INFORMATION | PROTECTED_DACL_SECURITY_INFORMATION, NULL,
                                      NULL, list, NULL);
            if (r == ERROR_SUCCESS && judge(&f, h, folder) == 1) { out = 1; }
        }
        if (list != NULL) { LocalFree(list); }
    }
    CloseHandle(h);
    return out;
}

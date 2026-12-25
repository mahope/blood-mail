#include "own.h"
#define COBJMACROS
#include <windows.h>
#include <aclapi.h>
#include <objbase.h>
#include <netlistmgr.h>

int32_t mail_own_no_dumps(void) { return 0; }
int32_t mail_own_has_no_dumps(void) { return -1; }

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

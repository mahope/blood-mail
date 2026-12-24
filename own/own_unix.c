#define _GNU_SOURCE
#include "own.h"
#include <sys/stat.h>
#include <unistd.h>
#ifdef __linux__
#include <sys/prctl.h>
#include <sys/resource.h>

/* The limit stops a core file. It does not count when the system gives the dump to a program, as systemd does, and then
   the mark on the process does. The mark also keeps other programs of the same user from reading its memory. */
int32_t mail_own_no_dumps(void) {
    struct rlimit none = {0, 0};
    if (setrlimit(RLIMIT_CORE, &none) != 0 || prctl(PR_SET_DUMPABLE, 0, 0, 0, 0) != 0) { return -1; }
    return 1;
}

int32_t mail_own_has_no_dumps(void) {
    struct rlimit now;
    if (getrlimit(RLIMIT_CORE, &now) != 0) { return -1; }
    return now.rlim_cur == 0 && now.rlim_max == 0 && prctl(PR_GET_DUMPABLE, 0, 0, 0, 0) == 0;
}
#else
int32_t mail_own_no_dumps(void) { return 0; }
int32_t mail_own_has_no_dumps(void) { return -1; }
#endif

/* Whoever owns a file can change its mode, so the owner counts first. */
int32_t mail_own_check_handle(uint64_t handle) {
    struct stat st;
    if (fstat((int)handle, &st) != 0) { return -1; }
    if (st.st_uid != geteuid()) { return 2; }
    return (st.st_mode & 077) == 0;
}

int32_t mail_own_make(const uint8_t *path, size_t length, int32_t folder) { (void)path; (void)length; (void)folder; return -1; }
int32_t mail_own_close(const uint8_t *path, size_t length, int32_t folder) { (void)path; (void)length; (void)folder; return -1; }
int32_t mail_own_check(const uint8_t *path, size_t length, int32_t folder) { (void)path; (void)length; (void)folder; return -1; }

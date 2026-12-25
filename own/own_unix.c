#ifndef _WIN32
#define _GNU_SOURCE
#include "own.h"
#include <signal.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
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

int64_t mail_own_room(const uint8_t *path, size_t length) {
    char name[4096];
    struct statvfs st;
    if (length == 0 || length >= sizeof(name) || memchr(path, 0, length) != NULL) { return -1; }
    memcpy(name, path, length);
    name[length] = 0;
    if (statvfs(name, &st) != 0) { return -1; }
    unsigned long long bytes = (unsigned long long)st.f_bavail * st.f_frsize;
    return bytes > INT64_MAX ? INT64_MAX : (int64_t)bytes;
}

/* Another program started from here gets these back as they were: only what is ignored is handed down, and this is not. */
static void heard(int number) { (void)number; }

void mail_own_ignore_breaks(void) {
    struct sigaction to;
    memset(&to, 0, sizeof(to));
    to.sa_handler = heard;
    to.sa_flags = SA_RESTART;
    sigaction(SIGINT, &to, NULL);
    sigaction(SIGQUIT, &to, NULL);
}

/* On Linux only a service on D-Bus knows, and not every computer has it. */
int32_t mail_own_costs(void) { return -1; }

int64_t mail_own_hold(const uint8_t *path, size_t length) { (void)path; (void)length; return 0; }
void mail_own_let_go(int64_t handle) { (void)handle; }

int32_t mail_own_make(const uint8_t *path, size_t length, int32_t folder) { (void)path; (void)length; (void)folder; return -1; }
int32_t mail_own_close(const uint8_t *path, size_t length, int32_t folder) { (void)path; (void)length; (void)folder; return -1; }
int32_t mail_own_check(const uint8_t *path, size_t length, int32_t folder) { (void)path; (void)length; (void)folder; return -1; }
#endif

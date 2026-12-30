#ifndef _WIN32
#define _GNU_SOURCE
#include "own.h"
#include <dirent.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <unistd.h>
#ifdef __APPLE__
#include <mach/mach.h>
#include <sys/sysctl.h>
#endif
#ifdef __linux__
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/sysmacros.h>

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

int32_t mail_own_most_memory(uint64_t bytes) {
    struct rlimit most;
    if (getrlimit(RLIMIT_DATA, &most) != 0) { return -1; }
    /* What the system allows already can be less, and nobody may ask for more than that. */
    if (most.rlim_max > bytes) { most.rlim_max = bytes; }
    if (most.rlim_cur > most.rlim_max) { most.rlim_cur = most.rlim_max; }
    return setrlimit(RLIMIT_DATA, &most) == 0 ? 1 : -1;
}
#elif defined(__APPLE__)
#include <errno.h>
#include <membership.h>
#include <sys/acl.h>
#include <sys/mount.h>
#include <sys/param.h>
#include <sys/resource.h>

/* A core file is the only dump of memory that macOS makes. The report of a crash has the registers and the calls, and not the memory. */
int32_t mail_own_no_dumps(void) {
    struct rlimit none = {0, 0};
    return setrlimit(RLIMIT_CORE, &none) == 0 ? 1 : -1;
}

int32_t mail_own_has_no_dumps(void) {
    struct rlimit now;
    if (getrlimit(RLIMIT_CORE, &now) != 0) { return -1; }
    return now.rlim_cur == 0 && now.rlim_max == 0;
}

int32_t mail_own_most_memory(uint64_t bytes) { (void)bytes; return 0; }

/* The mode does not say everything here. A file with 0600 can have an access list that lets others in, also one that it took over
   from its folder, and on a disk that ignores who owns what, everybody is the owner. 1 is that nobody else is let in that way, 0 is
   that somebody is, and -1 is that the system did not say. What only keeps others out is no harm: each home folder has such a line. */
static int32_t is_only_mine(int fd) {
    struct statfs disk;
    if (fstatfs(fd, &disk) != 0) { return -1; }
    if (disk.f_flags & MNT_IGNORE_OWNERSHIP) { return 0; }
    uuid_t me;
    if (mbr_uid_to_uuid(geteuid(), me) != 0) { return -1; }
    errno = 0;
    acl_t list = acl_get_fd_np(fd, ACL_TYPE_EXTENDED);
    /* A disk that knows no lists has none. */
    if (list == NULL) { return errno == ENOENT || errno == ENOTSUP ? 1 : -1; }
    int32_t out = 1;
    acl_entry_t line;
    for (int which = ACL_FIRST_ENTRY; out == 1 && acl_get_entry(list, which, &line) == 0; which = ACL_NEXT_ENTRY) {
        acl_tag_t kind;
        if (acl_get_tag_type(line, &kind) != 0) { out = -1; break; }
        if (kind == ACL_EXTENDED_DENY) { continue; }
        guid_t *who = acl_get_qualifier(line);
        if (who == NULL) { out = -1; break; }
        if (memcmp(who, me, sizeof(me)) != 0) { out = 0; }
        acl_free(who);
    }
    acl_free(list);
    return out;
}
#else
int32_t mail_own_no_dumps(void) { return 0; }
int32_t mail_own_has_no_dumps(void) { return -1; }
int32_t mail_own_most_memory(uint64_t bytes) { (void)bytes; return 0; }
#endif

void mail_own_leave(void) { _exit(0); }

/* Whoever owns a file can change its mode, so the owner counts first. */
int32_t mail_own_check_handle(uint64_t handle) {
    struct stat st;
    if (fstat((int)handle, &st) != 0) { return -1; }
    if (st.st_uid != geteuid()) { return 2; }
    if ((st.st_mode & 077) != 0) { return 0; }
#ifdef __APPLE__
    return is_only_mine((int)handle);
#else
    return 1;
#endif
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
int64_t mail_own_package(uint8_t *out, size_t room) { (void)out; (void)room; return 0; }

#ifdef __APPLE__
int64_t mail_own_memory(int32_t whole) {
    vm_statistics64_data_t v;
    mach_msg_type_number_t n = HOST_VM_INFO64_COUNT;
    vm_size_t page = 0;
    uint64_t all = 0;
    size_t size = sizeof(all);
    if (whole) { return sysctlbyname("hw.memsize", &all, &size, NULL, 0) == 0 ? (int64_t)all : -1; }
    mach_port_t host = mach_host_self();
    int64_t out = -1;
    if (host_page_size(host, &page) == KERN_SUCCESS && host_statistics64(host, HOST_VM_INFO64, (host_info64_t)&v, &n) == KERN_SUCCESS) {
        out = (int64_t)(((uint64_t)v.free_count + v.inactive_count + v.purgeable_count) * page);
    }
    mach_port_deallocate(mach_task_self(), host);
    return out;
}
#else
int64_t mail_own_memory(int32_t whole) {
    FILE *f = fopen("/proc/meminfo", "r");
    char line[128];
    long long kb = -1;
    if (f == NULL) { return -1; }
    while (fgets(line, sizeof(line), f) != NULL) {
        if (sscanf(line, whole ? "MemTotal: %lld kB" : "MemAvailable: %lld kB", &kb) == 1) { break; }
    }
    fclose(f);
    return kb < 0 ? -1 : (int64_t)kb * 1024;
}
#endif

static mail_own_store asked;
void mail_own_use_store(mail_own_store store) { asked = store; }
int64_t mail_own_wrap(const uint8_t *plain, size_t length, uint8_t *out, size_t room) { return asked ? asked(0, plain, length, out, room) : 0; }
int64_t mail_own_unwrap(const uint8_t *closed, size_t length, uint8_t *out, size_t room) { return asked ? asked(1, closed, length, out, room) : 0; }
int32_t mail_own_keeps(const uint8_t *some, size_t length) {
    uint8_t closed[512], again[512];
    if (asked == NULL) { return -1; }
    int64_t n = length > 0 && length <= 256 ? asked(2, some, length, closed, sizeof(closed)) : -1;
    return n > 0 && asked(3, closed, (size_t)n, again, sizeof(again)) == (int64_t)length && memcmp(some, again, length) == 0;
}

static mail_own_ask ask_there;
static mail_own_take take_there;
void mail_own_use_apart(mail_own_ask ask, mail_own_take take) { ask_there = ask; take_there = take; }
uint64_t mail_own_ask_apart(const uint8_t *asked_for, size_t length, uint64_t patience_ms) { return ask_there ? ask_there(asked_for, length, patience_ms) : 0; }
int32_t mail_own_take_apart(uint8_t *out, size_t room) { return take_there ? take_there(out, room) : 0; }

#if defined(__linux__) && !defined(__ANDROID__)
/* A disk can lie on others: a volume on an encrypted one is encrypted. All that it lies on have to be. */
/* The same family has kinds that only check what is read, and those hide nothing. */
static const char *const HIDES[] = {"CRYPT-LUKS", "CRYPT-PLAIN-", "CRYPT-TCRYPT-", "CRYPT-BITLK-", "CRYPT-FVAULT2-", "CRYPT-LOOPAES-"};

static int32_t is_encrypted(const char *disk, int deep) {
    char path[600], text[17] = {0};
    if (deep > 8) { return -1; }
    snprintf(path, sizeof(path), "%s/dm/uuid", disk);
    FILE *f = fopen(path, "r");
    if (f != NULL) {
        size_t n = fread(text, 1, 16, f);
        fclose(f);
        for (size_t i = 0; n > 0 && i < sizeof(HIDES) / sizeof(HIDES[0]); i++) {
            if (strncmp(text, HIDES[i], strlen(HIDES[i])) == 0) { return 1; }
        }
    }
    snprintf(path, sizeof(path), "%s/slaves", disk);
    DIR *d = opendir(path);
    /* A part of a disk has no such folder, and lies on nothing. */
    if (d == NULL) { return 0; }
    int32_t out = 0;
    struct dirent *e;
    while ((e = readdir(d)) != NULL) {
        if (e->d_name[0] == '.') { continue; }
        snprintf(path, sizeof(path), "/sys/class/block/%.250s", e->d_name);
        out = is_encrypted(path, deep + 1);
        if (out != 1) { break; }
    }
    closedir(d);
    return out;
}

int32_t mail_own_disk(const uint8_t *path, size_t length) {
    char name[4096];
    struct stat st;
    if (length == 0 || length >= sizeof(name) || memchr(path, 0, length) != NULL) { return -1; }
    memcpy(name, path, length);
    name[length] = 0;
    if (stat(name, &st) != 0) { return -1; }
    snprintf(name, sizeof(name), "/sys/dev/block/%u:%u", major(st.st_dev), minor(st.st_dev));
    /* What is not on one disk, as a folder of a container or over the network, is not known here. */
    return access(name, F_OK) == 0 ? is_encrypted(name, 0) : -1;
}
#else
int32_t mail_own_disk(const uint8_t *path, size_t length) { (void)path; (void)length; return -1; }
#endif

int64_t mail_own_hold(const uint8_t *path, size_t length) { (void)path; (void)length; return 0; }
void mail_own_let_go(int64_t handle) { (void)handle; }

int32_t mail_own_make(const uint8_t *path, size_t length, int32_t folder) { (void)path; (void)length; (void)folder; return -1; }
int32_t mail_own_close(const uint8_t *path, size_t length, int32_t folder) { (void)path; (void)length; (void)folder; return -1; }
int32_t mail_own_check(const uint8_t *path, size_t length, int32_t folder) { (void)path; (void)length; (void)folder; return -1; }
#endif

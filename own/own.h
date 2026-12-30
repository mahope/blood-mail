#pragma once
#include <stddef.h>
#include <stdint.h>

/* Keeps the memory of this process out of core dumps: 1 is done, 0 is that this system is not handled, -1 is failed. */
int32_t mail_own_no_dumps(void);
/* From now on this process gets no more memory than this, or than it may have already when that is less: 1 is done, 0 is that this system is not handled, -1 is failed. */
int32_t mail_own_most_memory(uint64_t bytes);
/* Ends this process at once with 0, without waiting for anything in it. */
void mail_own_leave(void);
/* Whether it is so now: 1 or 0, and -1 is that this system does not say. */
int32_t mail_own_has_no_dumps(void);

/* Only Windows does something in the rest. Paths are UTF-8 without a zero at the end. "Ours" is an access list that
   lets in only this user, SYSTEM and Administrators, and an owner who is one of them. */

/* Makes a new, empty file or a folder that is ours from the start: 1 is made, 2 is that there is one already, -1 is
   failed. */
int32_t mail_own_make(const uint8_t *path, size_t length, int32_t folder);
/* Gives a file or a folder that is there an access list of its own. What is in a folder follows. 1 is done, 0 is that
   somebody else owns it, -1 is failed. */
int32_t mail_own_close(const uint8_t *path, size_t length, int32_t folder);
/* 1 is ours, 0 is that others have access, 2 is that somebody else owns it, -1 is failed. A folder is only ours when
   it does not take over access from the folder it is in. */
int32_t mail_own_check(const uint8_t *path, size_t length, int32_t folder);
/* The same for a file that is open. */
int32_t mail_own_check_handle(uint64_t handle);

/* These do something everywhere, apart from the two in the middle. */

/* How many bytes this user can still write where a file or folder is, or -1. */
int64_t mail_own_room(const uint8_t *path, size_t length);
/* Opens a file so that nobody can change, replace or remove it until it is let go: a handle, 0 is that the system cannot,
   and -1 is failed. */
int64_t mail_own_hold(const uint8_t *path, size_t length);
void mail_own_let_go(int64_t handle);
/* This program goes on when Ctrl+C is pressed. The programs that it starts do not. */
void mail_own_ignore_breaks(void);
/* Whether the connection is one that Windows calls metered: 1 or 0, and -1 is that the system does not say. */
int32_t mail_own_costs(void);
/* How many bytes of memory the computer has when `whole` is 1, and otherwise how many programs can get now without anything
   else having to give way. -1 is that the system does not say. */
int64_t mail_own_memory(int32_t whole);

/* The family name of the package that Windows started this program from, as UTF-8 in `out`: how long it is, 0 is that it was not started from a
   package, and -1 is that the system could not say, or that there is no room. */
int64_t mail_own_package(uint8_t *out, size_t room);

/* The key store of the system, which can close some bytes so that only this user on this computer, or only this app on this
   phone, opens them again. How long what is in `out` is, 0 is that the system has none, and -1 is that it did not work or
   that there is no room. Whoever gets what was closed wipes it. */
int64_t mail_own_wrap(const uint8_t *plain, size_t length, uint8_t *out, size_t room);
int64_t mail_own_unwrap(const uint8_t *closed, size_t length, uint8_t *out, size_t room);

/* Whether the key store closes these bytes and opens them again now: 1 or 0, and -1 is that this system has none. Asking never
   makes, changes or takes away the key that `mail_own_wrap` uses. */
int32_t mail_own_keeps(const uint8_t *some, size_t length);

/* On Android the key store is on the side of Java, so what is over this library says how to get there. `what` is 0 to close
   and 1 to open, and 2 and 3 are the same two with a key that is only for asking whether it works. */
typedef int64_t (*mail_own_store)(int32_t what, const uint8_t *in, size_t length, uint8_t *out, size_t room);
void mail_own_use_store(mail_own_store store);

/* On Android a process without rights is also on the side of Java. `ask` takes a question there and says how long the answer is, or 0 when none came in
   so many thousandths of a second. The same thread then gets it with `take`, which says 1 when `out` was exactly that long. Nothing answers on the others. */
typedef uint64_t (*mail_own_ask)(const uint8_t *asked, size_t length, uint64_t patience_ms);
typedef int32_t (*mail_own_take)(uint8_t *out, size_t room);
void mail_own_use_apart(mail_own_ask ask, mail_own_take take);
uint64_t mail_own_ask_apart(const uint8_t *asked, size_t length, uint64_t patience_ms);
int32_t mail_own_take_apart(uint8_t *out, size_t room);

/* Whether the system says that the disk with a file or folder is encrypted: 1 or 0, and -1 is that it does not say. It only
   asks. */
int32_t mail_own_disk(const uint8_t *path, size_t length);

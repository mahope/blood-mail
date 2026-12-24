#pragma once
#include <stddef.h>
#include <stdint.h>

/* Keeps the memory of this process out of core dumps: 1 is done, 0 is that this system is not handled, -1 is failed. */
int32_t mail_own_no_dumps(void);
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

#pragma once
#include <stddef.h>
#include <stdint.h>

/* Puts the same thing on the clipboard as text and as HTML, both UTF-8. On Windows the HTML has the header that says where it begins and ends.
   1 is done, 0 is that this system cannot, and -1 is that it did not work now, as when another program has the clipboard. */
int32_t mail_desk_clip(const uint8_t *text, size_t length, const uint8_t *html, size_t html_length);

/* Puts a picture on the clipboard: as PNG, and as dots for programs that do not read that. `dots` has red, green, blue and how solid it is for
   each, from the top. The same answers. */
int32_t mail_desk_picture(const uint8_t *png, size_t length, const uint8_t *dots, size_t dots_length, uint32_t wide, uint32_t high);

/* Whether the left button of the mouse is down now. */
int32_t mail_desk_held(void);

/* Goes on with the drag that the owner has begun, now with these files. They have a zero between them, and are in the same folder. It comes
   back when the button is let go: 1 is that somebody took copies of them, 0 is that nobody did or that this system cannot, and -1 is failed. */
int32_t mail_desk_drag(const uint8_t *paths, size_t length);

/* The folder where the owner of this computer has what is fetched, in UTF-8: how long its path is, or 0 when the system does not say it. */
int64_t mail_desk_downloads(uint8_t *out, size_t room);

/* Where the window of this thread is on the screen. `mail_desk_at` looks, and gives 1 when there is one and the system says it, and 0 otherwise.
   Then `mail_desk_side` gives what was seen: 0 to 3 are left, top, right and bottom, as the system counts them, and 4 is 1 when it is as large as the
   screen now. The sides are those from before that. */
int32_t mail_desk_at(void);
int32_t mail_desk_side(int32_t which);

/* Puts the window there again. 0 is that this system cannot, or that no screen shows that place any more. Then it is left where it is. */
int32_t mail_desk_put(int32_t left, int32_t top, int32_t right, int32_t bottom, int32_t whole);

/* Takes files that are dropped on the window of the thread that asks. 1 is that it does from now on, 0 is that this system cannot, and -1 that
   there is no window yet. */
int32_t mail_desk_listen(void);

/* The files that were dropped since it was last asked, with a line break between them, and how many bytes that is. 0 is none. -1 is that they
   were too many, or their names too long for the room, and then none of them are given. */
int64_t mail_desk_dropped(uint8_t *out, size_t length);

/* Has Ctrl+Alt+Shift+M with the left Alt, pressed in any program, call for the window that `mail_desk_listen` took, or gives the key back. 1 is as asked, 0 is
   that this system cannot, and -1 that another program has the key. */
int32_t mail_desk_anywhere(int32_t on);

/* 1 when the key was pressed since it was last asked. The window is then in front already. */
int32_t mail_desk_called(void);

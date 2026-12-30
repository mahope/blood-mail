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

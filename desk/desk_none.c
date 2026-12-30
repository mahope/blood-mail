/* What is only done on Windows, and on a Mac in part. */
#include "desk.h"

int32_t mail_desk_clip(const uint8_t *text, size_t length, const uint8_t *html, size_t html_length) {
    (void)text;
    (void)length;
    (void)html;
    (void)html_length;
    return 0;
}

int32_t mail_desk_held(void) { return 0; }

int32_t mail_desk_drag(const uint8_t *paths, size_t length) {
    (void)paths;
    (void)length;
    return 0;
}

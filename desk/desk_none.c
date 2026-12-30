/* What is only done on Windows, and on a Mac in part. */
#include "desk.h"

int32_t mail_desk_clip(const uint8_t *text, size_t length, const uint8_t *html, size_t html_length) {
    (void)text;
    (void)length;
    (void)html;
    (void)html_length;
    return 0;
}

int32_t mail_desk_picture(const uint8_t *png, size_t length, const uint8_t *dots, size_t dots_length, uint32_t wide, uint32_t high) {
    (void)png;
    (void)length;
    (void)dots;
    (void)dots_length;
    (void)wide;
    (void)high;
    return 0;
}

int32_t mail_desk_held(void) { return 0; }

int32_t mail_desk_drag(const uint8_t *paths, size_t length) {
    (void)paths;
    (void)length;
    return 0;
}

int32_t mail_desk_listen(void) { return 0; }

int64_t mail_desk_dropped(uint8_t *out, size_t length) {
    (void)out;
    (void)length;
    return 0;
}

int32_t mail_desk_anywhere(int32_t on) {
    (void)on;
    return 0;
}

int32_t mail_desk_called(void) { return 0; }

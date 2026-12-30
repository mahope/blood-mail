#include "tray.h"

int32_t mail_tray_find(const uint8_t *name, size_t length) { (void)name; (void)length; return 0; }
int32_t mail_tray_begin(const uint8_t *name, size_t length, const uint8_t *title, size_t title_length) {
    (void)name; (void)length; (void)title; (void)title_length;
    return 0;
}
void mail_tray_leave(void) {}
void mail_tray_end(void) {}
void mail_tray_icon(int32_t on) { (void)on; }
void mail_tray_says(const uint8_t *text, size_t length) { (void)text; (void)length; }
int32_t mail_tray_wait(int32_t most) { (void)most; return 0; }
void mail_tray_tell(const uint8_t *title, size_t title_length, const uint8_t *text, size_t length) {
    (void)title; (void)title_length; (void)text; (void)length;
}
void mail_tray_count(int32_t n) { (void)n; }
void mail_tray_show(void) {}
int32_t mail_tray_front(void) { return 0; }
int32_t mail_tray_unused(void) { return 0; }
void mail_tray_rest(void) {}
int32_t mail_tray_at_start(const uint8_t *name, size_t length, const uint8_t *command, size_t command_length, int32_t ask) {
    (void)name; (void)length; (void)command; (void)command_length; (void)ask;
    return -1;
}

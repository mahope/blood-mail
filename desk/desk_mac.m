/* The clipboard of a Mac. Files cannot be dragged out here yet. */
#include "desk.h"

#import <AppKit/AppKit.h>

int32_t mail_desk_clip(const uint8_t *text, size_t length, const uint8_t *html, size_t html_length) {
    @autoreleasepool {
        NSString *plain = [[NSString alloc] initWithBytes:text length:length encoding:NSUTF8StringEncoding];
        if (!plain) return -1;
        NSPasteboard *board = [NSPasteboard generalPasteboard];
        [board clearContents];
        if (![board setString:plain forType:NSPasteboardTypeString]) return -1;
        if (html_length > 0) (void)[board setData:[NSData dataWithBytes:html length:html_length] forType:NSPasteboardTypeHTML];
        return 1;
    }
}

int32_t mail_desk_held(void) { return 0; }

int32_t mail_desk_drag(const uint8_t *paths, size_t length) {
    (void)paths;
    (void)length;
    return 0;
}

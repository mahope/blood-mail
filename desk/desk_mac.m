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

/* `ui` does this on a Mac. */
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

static NSWindow *own_window(void) {
    if (![NSThread isMainThread] || NSApp == nil) return nil;
    for (NSWindow *w in [NSApp windows]) if (w.visible && (w.styleMask & NSWindowStyleMaskTitled)) return w;
    return nil;
}

static int32_t seen[5];

int32_t mail_desk_at(void) {
    @autoreleasepool {
        NSWindow *w = own_window();
        if (!w || w.miniaturized || (w.styleMask & NSWindowStyleMaskFullScreen)) return 0;
        NSRect r = w.frame;
        seen[0] = (int32_t)NSMinX(r);
        seen[1] = (int32_t)NSMinY(r);
        seen[2] = (int32_t)NSMaxX(r);
        seen[3] = (int32_t)NSMaxY(r);
        seen[4] = 0;
        return 1;
    }
}

int32_t mail_desk_side(int32_t which) { return which >= 0 && which < 5 ? seen[which] : 0; }

int32_t mail_desk_put(int32_t left, int32_t top, int32_t right, int32_t bottom, int32_t whole) {
    (void)whole;
    @autoreleasepool {
        NSWindow *w = own_window();
        if (!w || right <= left || bottom <= top) return 0;
        NSRect to = NSMakeRect(left, top, (CGFloat)right - left, (CGFloat)bottom - top);
        for (NSScreen *s in [NSScreen screens]) {
            NSRect both = NSIntersectionRect(s.visibleFrame, to);
            if (both.size.width < 100 || both.size.height < 40) continue;
            [w setFrame:to display:YES];
            return 1;
        }
        return 0;
    }
}

int64_t mail_desk_downloads(uint8_t *out, size_t room) {
    @autoreleasepool {
        NSArray<NSString *> *all = NSSearchPathForDirectoriesInDomains(NSDownloadsDirectory, NSUserDomainMask, YES);
        NSData *path = [all.firstObject dataUsingEncoding:NSUTF8StringEncoding];
        if (!path || path.length == 0 || path.length > room) return 0;
        memcpy(out, path.bytes, path.length);
        return (int64_t)path.length;
    }
}

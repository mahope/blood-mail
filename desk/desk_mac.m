/* The clipboard of a Mac, and files that are dragged out of the window. */
#include "desk.h"

#import <AppKit/AppKit.h>

/* Puts both on this board. scripts/mac-test.m gives it one of its own, so that a test never touches what the owner has copied. */
static int32_t put_words(NSPasteboard *board, NSString *plain, NSData *html) {
    [board clearContents];
    if (![board setString:plain forType:NSPasteboardTypeString]) return -1;
    if (html.length > 0) (void)[board setData:html forType:NSPasteboardTypeHTML];
    return 1;
}

int32_t mail_desk_clip(const uint8_t *text, size_t length, const uint8_t *html, size_t html_length) {
    @autoreleasepool {
        NSString *plain = [[NSString alloc] initWithBytes:text length:length encoding:NSUTF8StringEncoding];
        if (!plain) return -1;
        return put_words(NSPasteboard.generalPasteboard, plain, [NSData dataWithBytes:html length:html_length]);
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

int32_t mail_desk_held(void) { return (NSEvent.pressedMouseButtons & 1) != 0 ? 1 : 0; }

/* Says that only copies are given, and hears when the button is let go. */
@interface MailDrag : NSObject <NSDraggingSource>
@property BOOL over;
@property NSDragOperation did;
@end

@implementation MailDrag
- (NSDragOperation)draggingSession:(NSDraggingSession *)session sourceOperationMaskForDraggingContext:(NSDraggingContext)context {
    (void)session;
    (void)context;
    return NSDragOperationCopy;
}
/* With a key held down it would be a link or a move, and what is dragged is taken away later. */
- (BOOL)ignoreModifierKeysForDraggingSession:(NSDraggingSession *)session {
    (void)session;
    return YES;
}
- (void)draggingSession:(NSDraggingSession *)session endedAtPoint:(NSPoint)point operation:(NSDragOperation)operation {
    (void)session;
    (void)point;
    self.did = operation;
    self.over = YES;
}
@end

/* The files between the zeros, or nothing when one of them is not a file that is there. */
static NSArray<NSURL *> *files_in(const uint8_t *paths, size_t length) {
    NSString *all = [[NSString alloc] initWithBytes:paths length:length encoding:NSUTF8StringEncoding];
    if (all.length == 0) return nil;
    NSMutableArray<NSURL *> *out = [NSMutableArray array];
    for (NSString *path in [all componentsSeparatedByString:@"\0"]) {
        BOOL folder = NO;
        if (!path.isAbsolutePath || ![NSFileManager.defaultManager fileExistsAtPath:path isDirectory:&folder] || folder) return nil;
        [out addObject:[NSURL fileURLWithPath:path isDirectory:NO]];
    }
    return out;
}

/* How long after the button was let go the system can be without a word before we go on. */
static const NSTimeInterval SILENT = 3.0;

int32_t mail_desk_drag(const uint8_t *paths, size_t length) {
    @autoreleasepool {
        NSArray<NSURL *> *files = files_in(paths, length);
        NSWindow *window = NSApp.keyWindow ?: NSApp.mainWindow;
        NSView *view = window.contentView;
        if (files == nil || view == nil || !NSThread.isMainThread) return -1;
        /* The files came after the owner began to move, so the last event can be another one. */
        NSPoint at = window.mouseLocationOutsideOfEventStream;
        NSEvent *moved = [NSEvent mouseEventWithType:NSEventTypeLeftMouseDragged location:at modifierFlags:0 timestamp:NSProcessInfo.processInfo.systemUptime
                                        windowNumber:window.windowNumber context:nil eventNumber:0 clickCount:1 pressure:1.0f];
        if (moved == nil) return -1;
        NSPoint here = [view convertPoint:at fromView:nil];
        NSMutableArray<NSDraggingItem *> *items = [NSMutableArray array];
        for (NSURL *file in files) {
            NSDraggingItem *item = [[NSDraggingItem alloc] initWithPasteboardWriter:file];
            CGFloat down = 4.0 * (CGFloat)MIN(items.count, 4u);
            [item setDraggingFrame:NSMakeRect(here.x - 16.0, here.y - 16.0 - down, 32.0, 32.0) contents:[NSWorkspace.sharedWorkspace iconForFile:file.path]];
            [items addObject:item];
        }
        MailDrag *source = [MailDrag new];
        NSDraggingSession *session = [view beginDraggingSessionWithItems:items event:moved source:source];
        if (session == nil) return -1;
        session.animatesToStartingPositionsOnCancelOrFail = YES;
        /* The drag goes on in the loop of this thread, which waits here until it is over. */
        NSDate *released = nil;
        while (!source.over) {
            @autoreleasepool {
                NSEvent *e = [NSApp nextEventMatchingMask:NSEventMaskAny untilDate:[NSDate dateWithTimeIntervalSinceNow:0.05] inMode:NSEventTrackingRunLoopMode dequeue:YES];
                if (e != nil) [NSApp sendEvent:e];
            }
            if (mail_desk_held()) {
                released = nil;
            } else if (released == nil) {
                released = [NSDate date];
            } else if (-released.timeIntervalSinceNow > SILENT) {
                return -1;
            }
        }
        return source.did == NSDragOperationNone ? 0 : 1;
    }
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

/* `ui` has the view that a drop would come to, and does not tell about it. */

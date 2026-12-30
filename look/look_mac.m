#include "look.h"

#import <AppKit/AppKit.h>

/* "Appearance" in the settings of macOS. It is the setting itself and not what the window has, because the window is told what to be. With "Auto"
   the system writes it here each time it changes. There is no value while everything is light. */
int32_t mail_look_dark(void) {
    @autoreleasepool {
        NSString *style = [[NSUserDefaults standardUserDefaults] stringForKey:@"AppleInterfaceStyle"];
        return style != nil && [style caseInsensitiveCompare:@"Dark"] == NSOrderedSame ? 1 : 0;
    }
}

/* "Reduce motion" under "Accessibility" in the settings of macOS. */
int32_t mail_look_still(void) {
    @autoreleasepool { return NSWorkspace.sharedWorkspace.accessibilityDisplayShouldReduceMotion ? 1 : 0; }
}

/* macOS has a size of text for some of its own programs, and does not tell others. */
int32_t mail_look_size(void) { return -1; }

/* A Mac has one device for each card in a program, and it is there at once. */
int32_t mail_look_warm(void) { return 0; }

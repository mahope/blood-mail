#include "sound.h"

#import <AppKit/AppKit.h>

int32_t mail_sound_can(void) { return 1; }

int32_t mail_sound_play(int32_t which) {
    @autoreleasepool {
        NSArray<NSString *> *names = @[ @"Glass", @"Pop", @"Ping", @"Sosumi" ];
        if (which < 1 || which > (int32_t)names.count) return 0;
        NSSound *sound = [NSSound soundNamed:names[(NSUInteger)(which - 1)]];
        return sound != nil && [sound play] ? 1 : 0;
    }
}

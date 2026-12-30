/* What scripts/mac-test.sh runs: the C of `own`, `look` and `desk` against the real system. It opens no window and does not touch the clipboard. */
#include "../own/own_unix.c"
#undef _GNU_SOURCE
#include "../desk/desk_mac.m"
#include "../look/look_mac.m"
#include <fcntl.h>

static int failed = 0;
static void is(const char *what, long got, long want) {
    if (got != want) { failed = 1; }
    printf("%s %s: %ld%s\n", got == want ? "ok   " : "WRONG", what, got, got == want ? "" : " (not what it should be)");
}

static long whose(const char *path) {
    int fd = open(path, O_RDONLY | O_NOFOLLOW);
    if (fd < 0) { return -9; }
    long out = mail_own_check_handle((uint64_t)fd);
    close(fd);
    return out;
}

/* The same file, whatever way its name is written. */
static BOOL is_file(NSURL *url, NSString *path) {
    struct stat a, b;
    return stat(url.fileSystemRepresentation, &a) == 0 && stat(path.fileSystemRepresentation, &b) == 0 && a.st_ino == b.st_ino && a.st_dev == b.st_dev;
}

/* mac-test rights FILE WANTED... | look DARK STILL | desk FOLDER */
int main(int argc, char **argv) {
    if (argc > 3 && strcmp(argv[1], "rights") == 0) {
        for (int i = 2; i + 1 < argc; i += 2) { is(argv[i], whose(argv[i]), atol(argv[i + 1])); }
    } else if (argc > 2 && strcmp(argv[1], "look") == 0) {
        is("dark", mail_look_dark(), atol(argv[2]));
        int32_t still = mail_look_still();
        is("still is answered", still == 0 || still == 1, 1);
        is("no size", mail_look_size(), -1);
    } else if (argc > 2 && strcmp(argv[1], "desk") == 0) {
        @autoreleasepool {
            NSPasteboard *board = [NSPasteboard pasteboardWithUniqueName];
            NSString *words = @"Rødgrød, 日本 & €";
            /* As desk.blood gives it. */
            NSData *html = [@"<meta charset=\"utf-8\"><b>Rødgrød</b>, 日本 &amp; €" dataUsingEncoding:NSUTF8StringEncoding];
            is("put", put_words(board, words, html), 1);
            is("the words", [[board stringForType:NSPasteboardTypeString] isEqualToString:words], 1);
            NSAttributedString *read = [[NSAttributedString alloc] initWithHTML:[board dataForType:NSPasteboardTypeHTML] documentAttributes:nil];
            is("the letters in the HTML, as another program reads them", [read.string isEqualToString:words], 1);
            is("only words", put_words(board, words, [NSData data]), 1);
            is("no HTML from before", [board dataForType:NSPasteboardTypeHTML] == nil, 1);

            NSString *folder = @(argv[2]), *one = [folder stringByAppendingPathComponent:@"Båd 1.txt"], *two = [folder stringByAppendingPathComponent:@"b.txt"];
            for (NSString *path in @[one, two]) { [@"x" writeToFile:path atomically:YES encoding:NSUTF8StringEncoding error:nil]; }
            NSData *both = [[NSString stringWithFormat:@"%@%C%@", one, (unichar)0, two] dataUsingEncoding:NSUTF8StringEncoding];
            NSArray<NSURL *> *files = files_in(both.bytes, both.length);
            is("two files", (long)files.count, 2);
            is("on the board", [board clearContents] > 0 && [board writeObjects:files], 1);
            NSArray<NSURL *> *back = [board readObjectsForClasses:@[NSURL.class] options:@{NSPasteboardURLReadingFileURLsOnlyKey: @YES}];
            is("and read by another program", back.count == 2 && is_file(back[0], one) && is_file(back[1], two), 1);
            for (NSString *bad in @[@"", @"b.txt", folder, [folder stringByAppendingPathComponent:@"none"], [one stringByAppendingString:@"\0"]]) {
                NSData *raw = [bad dataUsingEncoding:NSUTF8StringEncoding];
                is("refused", files_in(raw.bytes, raw.length) == nil, 1);
            }
            MailDrag *source = [MailDrag new];
            is("only a copy", (long)[source draggingSession:(NSDraggingSession *)board sourceOperationMaskForDraggingContext:NSDraggingContextOutsideApplication], NSDragOperationCopy);
            is("the button is not held", mail_desk_held(), 0);
            is("without a window nothing is dragged", mail_desk_drag(both.bytes, both.length), -1);
            [board releaseGlobally];
        }
    } else {
        return 64;
    }
    return failed;
}

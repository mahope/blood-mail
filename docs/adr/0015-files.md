# 15. Files are saved beside others and never over them, and only what is known to be harmless is opened

Date: 2026-12-25. Status: accepted.

## Context

A file in a message is the easiest way to harm somebody with mail: its name, its kind and what is in it are all chosen by
a stranger, and one press gives it to another program. But files are also half of what people use mail for, so it has to be easy.

## Decisions

**The ending of the name decides, and it is always seen.** The system opens a file by its ending, whatever the message
calls it, so that is also what we go by. `core.safe_filename` makes one name out of what the message says, and everything uses that one,
the window, the command line and agents. Folders, characters that Windows does not take, names that it keeps for itself, and characters
that nobody sees or that turn the direction of letters are taken out. A name that is shown shorter loses its middle and never its end.

**Only what is on a list is opened.** `core/files.blood` has the endings that we know, and says for each whether it is
harmless, a program, a script, a shortcut, a document that can have macros, or a web page. All but the first are only saved, with one sentence that
says why, and so is an ending that is not there. We considered a list of what is dangerous instead. It would be wrong the day
somebody finds a new kind, and nobody would notice. Old documents, `.doc` and `.xls`, can have macros without the name saying so, so they are only
saved too. That is a nuisance for some, and they can open the file from the folder.

**Nothing is written over.** The file is made with a call that fails when the name is taken, and then gets a number, so a file that comes in the same
moment is safe too. Half a file is taken away. On Windows it gets the mark `Zone.Identifier`, which says that it came from the internet and makes
other programs careful.

A file that is only opened is saved too, because another program has to find it. When the same file is there from the last time, byte for byte, that one
is opened. The folder is the one that the system says, also when the owner has moved it to another drive.

There is one exception, since 2026-12-30: the owner chose the name in the dialog of the system, which asks before a file is replaced. Then the new
file is written beside the old one first, and takes its place when all of it is there. All files of a message go in one folder that is chosen once, and
there nothing is written over.

**A file that is dragged out is a real file first.** It is put in a folder of this user alone, beside the store, with the mark that it came from the
internet, and what is there is taken away ten minutes later with the next one, and when the program starts. Only Windows can do it for now. A program can be dragged like any
other file, because it is not opened by that.

**The task that talks to the daemon reads and writes the files, not the window and not the daemon.** The daemon gives and takes bytes through the
catalog and never a path, so an agent cannot ask it to read a file of the owner's. The window does not wait for a slow disk.

**A draft has its own copy.** The bytes go in the store when the file is added, so what is sent is what was added, also when the
file on the disk is changed or gone. The list of files is a part of the draft with its version, so two that change it at once do not lose anything, and taking a
file out can be undone. A copy goes away with its draft.

**A photo says nothing about where it was taken.** What the owner adds from the window or the command line, and is a JPEG, PNG or WebP, loses
its Exif, XMP, IPTC, comments and whatever stands after the end of the picture, without touching the dots. Only how it is to be turned, and the
colour profile, stay. The owner can have it made medium (2048 dots on the longest side) or small (1024), and then it is turned first. The file on the
computer is never changed. A photo that cannot be read to its end is made again from its dots, and when that cannot be done either it is not added.
Other formats, such as HEIC, and what an agent attaches over MCP, go as they are.

**How large a message can be is known before it is sent.** JMAP says it when we sign in. With SMTP the server is asked for `SIZE` once each time the program starts, because it can change. The draft says about how large it will be,
and the window has a line as soon as that is more than the server takes.

**Pictures are decoded by Blood's own `image` package**, which has no C. Its size is read first, and one with more than 24 million dots or 12 MB is not decoded. At most
six in a message and 24 at a time are shown, 220 by 150 points at most. A picture that cannot be read is a line like any other file.

**All files are a table of their own**, with the kind, the size and the name of each. The number of a file is that of its message and its place in it, so the
newest come first without sorting. What a search says about the message is found by the search itself, and then its files are looked up. The kind and
the size have an index each, because one of them can fit very few files.

**A small picture that says nothing is marked when it comes in** and left out of the list: one of at most 4 kB, one of at most 100 kB that the HTML of its
message shows, and one of at most 100 kB that at least four messages in the same account have byte for byte. Other accounts do not count, or an agent that sees one of them would learn something about the others.

On 2026-12-25, on a virtual machine with 6 cores that did nothing else, with 100,000 messages:

| What | Typical | 95 of 100 |
|---|---|---|
| The newest 50 files, or the next 50 | 17 ms | 25 ms |
| Every key press of twelve searches for files | 28 ms | 50 ms |
| The same for the newest 50 messages, to compare | 24 ms | 82 ms |
| Every key press for files, with 300,000 files, measured before the last small changes | 23 ms | 95 ms |

A store from before reads its mail with files again, once: 1 to 3 seconds with 12,000 files, and 54 to 80 seconds with 300,000. They fill 44 MB with their indexes.

## What cannot be done with Blood 0.0.21

- Dropping files on the window on macOS and Linux: `ui` does not tell the program about it on any system. On Windows we ask the system ourselves.

## A message as a file

A message can be saved as it came, every byte of it, as an `.eml` file, and its source can be read in its place in the thread, as text only. Both
only read, so they work in an account that is read-only.

An `.eml` file can be opened: from the palette, by dropping it on the window on Windows, after the name of the program, or when it came with
another message. It is read by the same code as mail in the store (`actions/saved.blood`) and shown with the same safe view. Nothing of it goes in
the store, nobody hears of it, and no picture is fetched for it. It has one number that no message in the store can have, and the file is read again
for each thing that is asked, so a file that is changed or gone is seen as that. What needs an account cannot be done with it, and is not offered. Since 2026-12-30 `desk` hears of it by itself on Windows,
  by standing in front of the window's own handling of messages, and the window looks for it while a draft is open. It has not been tried on a
  computer. A Mac and Linux cannot yet.
- The system's dialog and pictures on the clipboard on Linux: `ui.desktop` has them only for Windows and macOS. There, and wherever
  they fail, the window asks for the path instead. That works everywhere, also with a path that was copied with quotes or as `file://`. What is saved goes in
  the folder for downloads there.

## What is left out

- What is inside an archive is not looked at.
- A message lists its first 127 files.
- The files of drafts that are written here are not in the list.
- Whether a file is harmful is not checked. That is for the system's own protection, which the mark on Windows helps.

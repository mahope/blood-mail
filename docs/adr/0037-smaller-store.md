# 37. A smaller store: files once, and the rest packed

Status: accepted. Date: 2026-12-30.

## Why

The bytes of each message are kept as they came. A file in a message is base64 there, a third larger than it is, and the same message or file is often in several accounts.

## What there is

**This is format 23 of the store**, in `store/packed.blood`. An older version says that the store is too new, and the way back is the copy from before the change ([ADR 11](0011-updates.md)).

- A file of 2 KB of base64 or more is taken out of the message and kept once, by its SHA-256, however many messages have it. It is written as base64 again when
  the message is read. Only base64 that comes out exactly as it was is taken out; anything else stays where it is.
- What is around the files, and each file, is packed with DEFLATE when that makes it smaller.
- A message comes out byte for byte as it came in.
- Messages from before stay as they were, and are read as before. The daemon packs twenty at a time when nobody has asked for anything for a moment. Each is read back
  and compared before the old bytes are taken away, all twenty or none.
- A file is taken away with the last message that had it.

## What it does not do

- The same message in two accounts still has two rows for what is around the files.
- The file on the disk does not get smaller by itself: the room is used again by new mail. Writing it anew needs as much room again, and is not done.
- Without the daemon, as when only the command line is used, mail from before is not packed. New mail is.
- The list of who sent mail was written to and a new search index unpack the message they read.

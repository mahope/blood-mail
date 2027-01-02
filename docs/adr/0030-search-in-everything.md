# 30. A second index beside the store, for all of the text and the files

Date: 2026-12-30. Status: accepted, and off until the owner switches it on, also while the program runs. Off, no file is made and nothing is read
for it, and a search looks through what the store has, as in 0.1.8. Switched off again, the process is stopped, searches are as before at once, and the
files are removed. The store is the same with and without it. What the owner chose is one row in a table that was there (`store/depth.blood`), because a
new table is a new format, which the versions before cannot open.

## Context

The store's own index has the subject, the names, and the first 256 KB of the text of each message. It is written with the message, so a search
finds new mail at once. It does not have the end of long messages, the words in attached files, or other ways to write a word: `soren` did not
find Søren. To read all of that when the mail comes would make fetching slow, and reading files is work that can go wrong.

## Decision

- **A file of its own**, `mail.db.search`. The store does not know that it is there, and its format is the same. The index can be deleted at any
  time, and a version of the program that knows nothing of it does no harm. When it is opened, the numbers and sums of the messages in the two
  are compared: what came is read, and what went is taken out. A file that cannot be used is made again.
- **The daemon fills it in the background**, the newest mail first, 16 messages or 2 MB at a time. It rests as long as it worked, and waits while
  less than 700 MB of memory or a tenth of it is to spare, whichever is less, or less than 10 GB on the disk. The store is only held while
  messages are taken out and words are put in.
- **Files are read in a process of their own**, see `aside`. When no process can be started, three files are tried, and then no more until the
  daemon starts again. What such messages have besides their files stays in the index, and a few at a time are tried again later.
- **It is in pieces** of at most 2048 messages or 8 MB of text. Now and then the engine puts all of a table with words in order at once, and
  everybody waits meanwhile. In pieces that is never long.
- **Words are put in for 10 milliseconds at a time**, and then whoever waits for the daemon comes first, also mail that is to be sent. A long
  message is cut into shares of 64 KB for that. It is searched as one, and counts as not read until its last share is there.
  A disk that has too much to do can hold one step for longer. After one of more than 200 milliseconds the index rests, twice as long each time
  and at most 30 seconds.
- **A search looks in both**, so nothing is lost while the index is being made, and what is new is found at once. Words are looked for as they
  were typed, and in the plain ways to write them. The index has those plain ways beside the text.
- **Only the daemon has it open.** A search from the command line without a daemon says that long texts and files were not looked through.
- **A search says what it did not look through**: mail that is not here, messages that are not read for the index yet, files that could not be
  read, and accounts that have stopped. It never says that there is nothing without that.
- **One key press costs only so much**, because everybody waits for it. The words around what was found are looked for in the first 256 KB of a
  message and in 1 MB for all that are on a page. After that a line only says that the message was found.
- **What is deleted** is not found any more at once, but its words stay in the file for a while: until an eighth of a piece is gone, and then the
  piece is made again. The engine cannot take single words out. Pages that are free now are not wiped, only used again.
- **What a search does not see and does not say:** a last word of one or two letters is only looked for in the first 256 KB of a message, and
  "soren moller" in quotes does not find "Søren Møller". Without quotes it does.
- **Words that are written wrong** are read as the nearest one among the subjects and names. Only words that are in two messages of one piece
  count, none from spam, and no more than 1500 of each length are compared. Only the owner gets that. An agent could
  otherwise learn words from accounts that it may not see.

## Numbers

30,000 generated messages with 52 MB in all, 2026-12-30, on a machine from GitHub with 4 cores, Linux, release build. `scripts/measure.sh` repeats it.
With pieces of 4096 messages, the longest time to put words in was 476 ms.

| What | Typical (p50) | p95 | Worst |
|---|---|---|---|
| Search, every key press, the newest 8 threads with why | 6 ms | 26 ms | 39 ms |
| Say what is missing, with 30,000 messages to fetch | 3 ms | 3 ms | 4 ms |
| Put the words of 16 messages in the index | 5 ms | 23 ms | 29 ms |

To make it took 14 seconds without a rest. It is 65 MB, a little more than the text of the mail, and needed 14 MB of memory more than the
store alone.

## A mailbox of some gigabytes

33,000 generated messages, 6.6 GB, with files of up to 20 MB, long messages and many rare words, 2026-12-30, on a machine from GitHub with 4 cores,
Linux, release build, asked through a daemon. `scripts/measure-large.py` repeats it.

| What | p95 | Worst |
|---|---|---|
| Every key press, the newest first | 64 ms | 96 ms |
| Every key press, the best first | 159 ms | 429 ms |
| A page of 200 | 269 ms | 450 ms |
| The smallest question, while the index is made | 28 ms | 474 ms |

All was in the index after 10 minutes. It is 1.7 GB, a quarter of the store, and the daemon had at most 151 MB of memory. The best first takes too
long at every key, so only the command line has it.

## Going back to an older version

Saved searches are in the store as earlier searches with numbers below 0. A version that does not know of that offers them as earlier ones, and
forgets them when the owner has it forget all, or after 200 others.

A version that knows nothing of the index leaves its files alone. That does the store no harm, but when an account is removed there, its words stay in
the index. So a version that makes no index removes the files that a later one left, before it answers anyone: see `store/leftover.blood`. For the
versions before that one, the README says which files to delete.

## Not chosen

- To put it all in the store. That needs a new format, makes a backup larger, and holds the store while files are read.
- To read files when somebody searches. Nobody waits that long.

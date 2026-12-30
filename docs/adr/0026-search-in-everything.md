# 26. A second index beside the store, for all of the text and the files

Date: 2026-12-30. Status: accepted.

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
- **Files are read in a process of their own**, see `aside`. When no process can be started, the message is read again the next time that the
  daemon starts.
- **It is in pieces** of at most 2048 messages or 8 MB of text. Now and then the engine puts all of a table with words in order at once, and
  everybody waits meanwhile. In pieces that is never long.
- **A search looks in both**, so nothing is lost while the index is being made, and what is new is found at once. Words are looked for as they
  were typed, and in the plain ways to write them. The index has those plain ways beside the text.
- **A search says what it did not look through**: mail that is not here, messages that are not read for the index yet, files that could not be
  read, and accounts that have stopped. It never says that there is nothing without that.
- **The server looks too** while there is mail that is not here: it is asked for the same words, and what it finds is fetched first. What the
  owner sees is still what is found here. When the server cannot do it, nothing is said, because the rest comes anyway.
- **Words that are written wrong** are read as the nearest one among the subjects and names. Only the owner gets that. An agent could
  otherwise learn words from accounts that it may not see.

## Numbers

30,000 generated messages with 52 MB in all, 2026-12-30, on a machine from GitHub with 4 cores, Linux, release build. `scripts/measure.sh` repeats it.
Pieces were 4096 messages then.

| What | Typical (p50) | p95 | Worst |
|---|---|---|---|
| Search, every key press, the newest 8 threads with why | 8 ms | 34 ms | 47 ms |
| Say what is missing, with 30,000 messages to fetch | 4 ms | 5 ms | 5 ms |
| Put the words of 16 messages in the index | 5 ms | 29 ms | 476 ms |

To make it took 18 seconds without a rest. It is 56 MB, about as large as the text of the mail, and needed 14 MB of memory more than the
store alone.

## Not chosen

- To put it all in the store. That needs a new format, makes a backup larger, and holds the store while files are read.
- To read files when somebody searches. Nobody waits that long.

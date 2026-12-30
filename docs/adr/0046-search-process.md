# 46. The second index has a process of its own

Date: 2026-12-30. Status: being tried. `daemon.READS_ALL` is `false` until it has been measured on Windows with a large mailbox.

## Context

The index of [ADR 30](0030-search-in-everything.md) was filled by the main loop of the daemon. On Windows the engine held that loop for up to two
seconds when it moved its log into the file, and for about a second when it put the parts of a table together. Neither can be done in smaller
steps. Everybody waits for the main loop, also the window.

## Decision

- **A process of its own** has `mail.db.search` open, and nobody else does. It is this same program with the word `--search-mail`. It makes the
  index, and it looks in it. What the engine does there holds nobody else.
- **The daemon sends it the mail**, one message at a time, on its standard input. Only the daemon opens `mail.db`, as before. The process first
  gets the number, account, sum and size of every message, and says itself which ones it wants. The price is that each message is read from the
  store by the main loop and copied through a pipe once.
- **The main loop never waits for it.** A task carries what is said in both directions. A search asks what it needs, and the main loop goes on. The
  answer, or the end of 200 milliseconds, has the search done.
- **A search is always done as a whole.** Words that are left out, threads and pages are only right when everything is known at once, so what the
  index finds is never added to a list that was made without it. When the answer is late, the search is answered from the store alone, and says
  that it did not look through everything. When the answer comes, those who watch are told, and the same search is done again. The list keeps its
  place and the line that is chosen, as with new mail.
- **Each answer proves that it is from the whole index.** It has the number of the last news that the process heard, and how many messages are in the
  index, counted in its file after the answer was found. Only when both are what the daemon knows, a search says that everything was looked through.
  Anything else is "still looking". What the process said at another time does not count: a process was killed and its index lost, and for a moment
  the next answer was that nothing was found, and that this was all. While the index is made, this is said of an account that is done, too.
- **Too much is an answer.** When so much fits that the engine cannot keep it, the search says so, and nobody asks again.
- **A damaged index is made again**, three times at most while the daemon runs. Anything else that goes wrong leaves the file as it is.
- **One lock.** The process holds `mail.db.search.lock` before it touches any file of the index. A second one ends, and is tried again later.
- **It ends with the daemon**, also when that is killed: then its input ends, and it goes at once, wherever it is. The engine takes back what was
  not finished.
- **Others come first**, for the processor and the disk: it asks the system for a lower place for both.
- **Files are read by a process that it starts itself**, see `aside`.
- **Where no process can be started**, as on a phone, there is no second index, and a search is as it was without one.

## Not chosen

- A copy of the store for the process to read. It would need as much room again, and be old at once.
- A task in the daemon with the index. It takes away the hold as well, but shares its memory, and cannot be given a lower place.

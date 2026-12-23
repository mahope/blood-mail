# 1. Mail is stored with bsqlite, in one file

Date: 2026-12-23. Status: accepted.

## Context

The store must hold 100,000 messages, survive a killed process, show a list at once and search within 50 ms
typically and 150 ms at p95. Blood's own library has two candidates: `bsqlite`, an SQLite engine with full-text
search, and `kv`, a key-value store. We may not bring in an engine written in another language.

## Decision

Use `bsqlite`. It met every requirement, so `kv` was not measured. With `kv` we would also have to write the
full-text index and the secondary indexes ourselves.

## Numbers

100,000 generated messages, 2026-12-23, on a virtual machine with 4 cores of an AMD EPYC and 7 GB of memory, Linux
6.8, Blood 0.0.19, release build. `scripts/measure.sh 100000` repeats it. Lists, searches and changes went through
the action catalog, so each one includes two writes to the audit log. The process was warm.

| What | Typical (p50) | p95 |
|---|---|---|
| Open the store and show the first 50 threads | 8 ms | 12 ms |
| First 50 threads of all inboxes | 4 ms | 8 ms |
| Search, every key press while typing 15 searches | 19 ms | 98 ms |
| Archive a message | 4 ms | 8 ms |
| Undo that | 3 ms | 8 ms |
| A thread as Markdown | 2 ms | 4 ms |

| What | Result |
|---|---|
| Adding messages | 950 to 1,300 per second; all of them took 105 seconds |
| Size on disk | 503 MB, for about 175 MB of messages |
| Open and check every page | 0.3 s |
| Most memory used | 89 MB |

Search as a whole is within the limit, but not every search is under 50 ms: a single letter that matches nearly
everything takes about 60 ms, and four common words about 95 ms. The worst of 366 took 166 ms.

**Killed while writing:** `scripts/kill-test.sh` killed a writing process with SIGKILL 160 times at random moments.
After each kill every page was checked, the counters were compared with what they count, and all 5,149 changes that
the process had confirmed were there. No step was saved in part.

**Not measured:** a power cut, a slow disk, a cold file cache, Windows, macOS, real mail, and messages with large
attachments.

## How it is used

- **Ids are dates.** A message id is `seconds received << 20 | number`. Every list and result is "newest first",
  and comes that way from the key, without sorting. A date in the future counts as now.
- **Two full-text tables.** `words` holds the text. It is slow for `s*`, which has to join the lists of every word
  that starts with "s" (550 ms). `marks` holds the first one and two letters of each word, plus one mark for the
  account and one for attachments, so these are each one lookup.
- **Danish.** Words are made lower case and composed before they are stored, and the index keeps accents apart: "Å"
  finds "å", "a" does not. Changing this means building the index again.
- **Searches are lists that are intersected in our code**, because the engine does not combine full-text search with
  joins. The total is therefore exact.
- **Opening** skips the check of every page. The file is our own, and a transaction that was cut short is rolled
  back either way. `Store.open_checked` does the check.
- **WAL and `synchronous=FULL`**: a change that was confirmed is on disk.

Two things in the engine cost time until we worked around them. A test with 100,000 messages finds them, one with
100 does not:

- `ORDER BY … LIMIT` on a `WITHOUT ROWID` table reads the whole range. `placed` and `labelled` are therefore plain
  tables with an index.
- `UPDATE` and `DELETE` with two conditions use only the first column of an index. Rows are found with `SELECT` and
  written by id.

## Consequences

- One process writes at a time. That fits the plan, where the daemon owns the data.
- The file is an ordinary SQLite database, so other tools can read it.
- The file is not encrypted. Until it is, it needs an encrypted disk.
- `bsqlite` is as young as Blood. Every message is kept as it was received, so the rest can be built again from it.

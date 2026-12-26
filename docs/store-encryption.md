# Encrypting the store: a plan

Not built. The key for passwords comes first, see [ADR 23](adr/0023-key-store.md). This page says what the next part has to answer.

## What it is for

Mail, drafts, files in mail, the search index, contacts and the log lie in one SQLite file and its `-wal`. Neither is encrypted. Disk encryption covers
a computer that is stolen while it is off. It does not cover a copy of the file, such as a backup. That is what this is for. It does not stop a program
that runs as the owner, and an agent with the owner's user is one.

## Three ways

| Way | Good | Bad |
|---|---|---|
| **SQLCipher** in place of `bsqlite` | Known and widely used. AES-256 and HMAC for every page, also in `-wal` | Another engine, in C, on every system. All we know about speed and about being killed is measured on `bsqlite` |
| **Pages encrypted in `bsqlite`** | Small and fast, and search keeps working as it is | We would write how pages are encrypted ourselves. That is what we do not want to do without somebody independent who reviews it |
| **Only texts and files encrypted, in the rows** | Fits the engine that we have | The search index has the words of every mail, so it leaks nearly everything, or search has to go |

**Start with SQLCipher**, as a trial beside the store that is there. If it is too slow or cannot be built for all systems, ask those who make `bsqlite` for a
place to put known page encryption in.

## What has to be measured first

On the store with 100,000 invented messages from `scripts/measure.sh`, before and after:

- **Search:** the slowest of the usual searches is at most a quarter slower. The index is encrypted too.
- **Speed:** opening the program, scrolling the list and taking in 1,000 messages are at most a quarter slower.
- **Size:** each page gets some bytes more. Expect a few percent.
- **Being killed:** `scripts/kill-test.sh` loses nothing in 160 kills, as now.

## Moving

1. The store is copied to a new, encrypted file with the program's own export. The old one is only read.
2. Every table is counted and summed in both, and `integrity_check` passes in the new one.
3. The new one gets the name in a single step. The old one stays until the owner says that it can go, as with the key.
4. It needs room for the store twice. That is checked first, and said.

## Copies and getting them back

The key in Windows and Android never leaves the computer. **A copy of an encrypted store can therefore not be opened on another one.** Mail comes back from the
server, but drafts, what is snoozed, signatures and settings do not. So before this is turned on, there must be one of these, and it must have been tried:

- A recovery code that the owner writes down when it is turned on. It opens the store on another computer.
- An export of what is only here, encrypted with a password of its own.

The first is the simplest to understand and to test. Without it, a broken computer loses drafts for good, and that is worse than what this protects against.

## The order

Trial and measurements, recovery code, moving, a trial of getting it back on an empty computer, an independent review, and only then a real store. Each can stop it.

# 44. Encrypting the store

Status: proposed, and not built. Date: 2026-12-30.

## What was looked at

[The plan](../store-encryption.md) starts with another engine. Two ways were looked at in the source of the released `bsqlite` 0.1.0, tag v0.0.23:

- **SQLite3 Multiple Ciphers in place of the sqlite that `bsqlite` builds.** It builds none. `bsqlite` is SQLite's file format written again in Blood ("Pure-Blood SQLite 3 reader,
  transaction engine and WAL writer"). The only C in it is `compat/`, which offers `bsqlite` to C programs, and not the other way round. There is nothing to put the C library in the
  place of. Using it instead of `bsqlite` means a new binding and a new engine under all of `store`, whose tests run on a file system in memory that C code cannot see,
  and what is known about speed and about being killed would be measured again.
- **A VFS with libsodium.** `bsqlite` has no VFS and no hook for pages. It reads and writes through the service `std.sys.Fs`, which has 71 operations, and maps the index of the log
  into memory. A program could put its own `Fs` in between, but that sees writes at any place and of any length, not pages. To encrypt there means to decide
  ourselves where nonces and tags are kept, and what a write that was cut off leaves behind. That is page encryption of our own, with libsodium only for the letters.
  Done wrong, mail is lost, and it was not built.

- **A copy of `bsqlite` in this repository, with that hook.** The licence (MIT) allows it. It is about 81,000 lines of Blood without its test tools, and the hook would have to
  be in every way that a page goes to or from the disk: the pager, the journals and the log. A mistake there loses mail, and each new version of Blood would have to be
  merged into the copy. That is not a part of a change to a mail program.
- **Encrypting only the bytes of the messages**, in `packed` and `pieces`. It is easy with libsodium, and it would not be encryption of the store: the search index holds the
  words of every message, and the subjects and addresses stand beside them. To call that encrypted would mislead, and it was not built.

## The better way

SQLite's format keeps room at the end of each page for this, and `bsqlite` preserves it. Ask those who make `bsqlite` for a hook in its pager that is given each page, of the
database, the journal and the log, before it is written and after it is read. With 40 bytes of each page kept, libsodium's XChaCha20-Poly1305 can seal each page with a nonce of
its own. It is then some hundred lines here, and worth an independent review. Until then the answer is the encryption of the disk, and `own` refusing files that others can read.

## What it would protect against, and what not

A copy of the file that leaves the computer: a backup, a disk that is thrown away. Not a program that runs as the owner, which can ask the daemon or read the key from where it
is kept, and not somebody at an unlocked window ([ADR 47](0047-window-lock.md) is only a lock on the window). Nobody independent has reviewed any of this.

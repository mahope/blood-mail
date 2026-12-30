# 47. A lock on the window

Status: accepted. Date: 2026-12-30. Not reviewed by anybody independent.

## What there is

The owner chooses a code of at least 4 letters or digits in Settings. The window then shows only a field for it when it opens, with `Ctrl+L`, from "Lock the window" in the
palette, and after a chosen time without a key or a click (15 minutes, or 1, 5, 60 or never). Off until a code is chosen.

- One place in `act` says what may happen while it is locked, and `draw` draws nothing else and binds no key. A draft is saved when it locks. The window can be closed, and when mail is on its
  way it asks as always, and says how many and not what.
- What is kept is a salt and an Argon2id hash, in `mail.db.lock` beside the store. A file that is there and cannot be read locks and opens for nothing.
- **A forgotten code:** close the program and delete `mail.db.lock`. Who can do that can read `mail.db` too, so it gives nothing away.

## What it protects against, and what not

It is for somebody who sits down at a computer that was left. It does not protect the mail: the file is not encrypted, the command line, agents and other windows ask the
daemon as before, and whoever can write the folder can delete the lock. Notices from the system are not affected. The time without a key or a click is counted in whole minutes,
and reading with only the wheel counts as none. A phone has no such lock; it has its own.

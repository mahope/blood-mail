# Working on blood-mail

A mail client in [Blood](https://github.com/anomalyco/blood) 0.0.19. [SPEC.md](SPEC.md) says what it should become
and [docs/adr](docs/adr) why things are as they are. The repository is public and in English.

## Commands

```sh
export PATH="$(scripts/install-blood.sh):$PATH"   # the pinned toolchain; needs Clang 16 or newer
blood check                                       # types, ownership and access, about a second
blood lint core gen store actions terminal bench program app
blood test core                                   # one package; add -k TEXT for some tests, --seeds N for more cases
blood build cli --dev -o build/mail
MAIL_UPDATE=1 blood test core -k snapshot         # rewrite the expected Markdown, then read the diff
scripts/patched-source.sh DIR                     # the source for the app and for Windows, see patches/README.md
scripts/measure.sh                                # speed, about a minute; not in CI
scripts/kill-test.sh                              # kills a writing process 160 times; run it after changing store/
```

Run one `blood` command at a time: two that use the same `.blood` folder stop each other.

## Where things are

| Folder | What it does | May use |
|---|---|---|
| `core` | Reads mail; writes text and Markdown; threads; search words | nothing outside itself |
| `gen` | Invented mail for tests and measurements | nothing outside itself |
| `store` | The database: messages, search, changes, undo, queue, audit log | files |
| `actions` | The catalog: every action, its access check and its log entry | the store |
| `cli` | The command line (package `terminal`) | actions, files, the terminal |
| `program` | The name of the program and where its store is | the environment, files |
| `app` | The window. Keys and clicks change `State`; the store is asked in `work.blood` | actions, `ui` |
| `bench` | Measurements and the kill test | the store and the catalog |

## Rules

- **Everything a user or an agent does goes through `actions.run`.** It checks access and writes the audit log
  before the action runs. A new action goes in `actions/catalog.blood`; the test that runs every action at every
  access level then covers it.
- **Mail is hostile.** The parser may not crash, hang or grow without limit on any input. Limits are in
  `core/limits.blood`. Text is cleaned of control characters in `core`, before anything shows or stores it.
- Text from a message is returned only inside `from_message` in JSON.
- The audit log never holds addresses, subjects or text.
- `core` stays pure: no files, no network, no clock. The time is passed in.
- No network code outside the one network module, when it exists. Do not use Blood's cryptography for anything
  that protects data until it has been reviewed.
- A released step in `store/schema.blood` is never edited. Add a new one.
- Test data is invented: only `example.com`, `example.org` and `example.test`.
- The program's name is in `program/program.blood` and nowhere else in the code.
- No code from GPL or AGPL projects, not even as a model.

## Blood, learned the hard way

- A slice of a `str` borrows it. Write `.clone()` when it is returned or kept.
- `try` wraps exactly one kind of failure in a `Result`. With more, it gives an `Option`.
- `let r = try f()` first, then `match r`. A linear value must be used up on every path, also when `?` leaves early.
- `priv fn Type.method` can be used only in its own file.
- In a test of `app`, send messages with `play_all`. It does the store's work after each, as the window does.
- `v.on_click` belongs to what was declared last. Write it first inside the row, never after it: then only the last
  word of the row can be clicked. `v.on_input` is the other way round: it belongs to what was closed last. Test both
  with `click` and `hand`, which press at a place in the window.
- `ui` draws at most 64 lines of one text and drops the rest without a word. Split long text, as `app/text.blood` does.
- `ui` does not build on Debian 13 (fixed upstream after 0.0.19). Ubuntu 24.04 works.
- In `bsqlite`, write rows by id, and do not use `WITHOUT ROWID` for something that is read with `LIMIT`. See
  [ADR 1](docs/adr/0001-storage.md). `query` takes only `SELECT`; use `returning` for `PRAGMA`.

# blood-mail

An AI-native mail client written in [Blood](https://github.com/anomalyco/blood): a desktop app, a headless
daemon, a command line and an MCP server on top of one core. *blood-mail* is a working title.

> [!WARNING]
> This is an early experiment. Blood is pre-alpha, and its TLS and cryptography have had no independent
> audit. Do not connect an account you care about.

The first part works, without a network: it reads `.eml` files into a local store, groups them in threads, searches
them, writes them as Markdown, and can archive, move, label, mark and undo. There is a command line, and an app that
reads, searches, archives and copies. Syncing with a server and the daemon come next, then writing mail. See [SPEC.md](SPEC.md) for the plan.

## Try it

Needs Linux or an Apple silicon Mac, and Clang 16 or newer. The script downloads Blood 0.0.19 and checks its
SHA-256. The program is called `mail` for now.

```sh
export PATH="$(scripts/install-blood.sh):$PATH"
blood pkg fetch                          # the packages in package.lock, once
blood build cli --release -o build/mail

build/mail import some-folder            # .eml files; the same message is added only once
build/mail list
build/mail search "from:anna invoice has:attachment after:2026-01-01"
build/mail read 1885266562394960
build/mail markdown --thread 1885266562394960
build/mail archive 1885266562394960
build/mail undo
build/mail actions                       # everything that can be done, and the access it needs
```

Add `--json` for one JSON object. What a message says is then always inside `from_message`, apart from everything
else. The store is `mail/mail.db` in your state folder (`~/.local/state` on Linux), or the file given with
`--store`. It is not encrypted. Your state folder is closed to other users of the computer. With `--store`, choose a
folder that is closed too: the files themselves can be read by everyone who can open the folder.

A search finds words by how they start. Put a word in quotes to find only that word, or several to find them in that
order. `from:`, `to:`, `subject:`, `has:attachment`, `is:unread`, `is:read`, `before:`, `after:` and `account:` narrow
it down. Dates are in UTC.

## The app

```sh
scripts/patched-source.sh build/source   # a copy with three fixes to Blood, see patches
(cd build/source && blood build app --release -o ../mail-app)
cp -r app/fonts build/fonts              # it looks for them beside itself
build/mail-app                           # or build/mail-app STORE
```

Without the copy, the last line of a paragraph can be missing, and keys do not scroll a message. One line per message, all inboxes together or one at a time. The keys:

| Key | Does |
|---|---|
| `J` `K` or the arrows | Move |
| `Enter`, `Esc` | Open, go back |
| `Space`, `Shift+Space` or `Page Down`, `Page Up` | Scroll the open message |
| `Home`, `End` | The start and the end of the open message |
| `O` | Unfold or fold the messages of a thread |
| `M`, `Shift+M` | Copy the message, or the thread, as Markdown |
| `E`, `Z` | Archive, undo |
| `U` | Mark as read or unread |
| `G` | All inboxes |
| `T` | Light or dark |
| `Ctrl+K` or `/` | Search, or find a command |

It is tried on Windows 11. On Linux only its tests have run, and it has not been tried on a Mac. It does not follow
the system's dark mode or reduced-motion setting yet, and HTML mail is shown as text.

## Speed

100,000 generated messages, 2026-12-23. The process was warm, and every action was written to the audit log. The
laptop runs Windows 11 on an AMD Ryzen AI 7 350, plugged in. The server is a virtual machine with 4 cores of an AMD
EPYC, 7 GB of memory and Linux 6.8. Each number is typical (p50), then p95.

| What | Windows laptop | Linux server | Limit in the plan |
|---|---|---|---|
| The newest 50 a search finds, every key press while typing 15 searches | 19 and 96 ms | not measured on a quiet machine | 50 and 150 ms |
| The same, and counting everything it finds | 33 and 198 ms | 19 and 98 ms | |
| First 50 threads of all inboxes | 4 and 6 ms | 4 and 8 ms | |
| Open the store and show them | 18 and 20 ms | 8 and 12 ms | |
| Archive a message | 4 and 5 ms | 4 and 8 ms | |

The app shows the newest without counting, and the command line counts. Four very common words take about 280 ms on
the laptop.

In the app on the laptop, from a key press until the next picture is drawn, a few runs of each: 1 to 6 ms to move, 7 to
10 ms to open, 15 to 20 ms to archive or undo. The limit is 50 ms. The window is there 0.4 to 0.7 seconds after the
start, where the plan says 0.5, and up to 2.4 seconds the first time after a new build. It uses 95 MB.

Adding all of them took 105 seconds on the server and 206 on the laptop, and they fill 503 MB. Killing the program
while it was writing, 160 times on Linux and 40 on Windows, lost nothing it had confirmed.

On Windows this needs a small change to Blood's database package, which `scripts/patched-source.sh` applies. Without
it a list takes 54 ms with only 20,000 messages. See [patches](patches).

Not measured: real mail, large attachments, a cold disk, a power cut, and macOS. More in
[the decision about storage](docs/adr/0001-storage.md). `scripts/measure.sh` and `scripts/kill-test.sh` repeat it on
Linux, and `scripts/kill-test.ps1` does both on Windows.

## What is here

| Path | What it is |
|---|---|
| [core](core) | Reads mail, writes text and Markdown, finds threads and search words |
| [store](store) | The database, search, undo, the queue of changes for the server, and the audit log |
| [actions](actions) | The catalog of actions: the one way to do anything, with access checks |
| [cli](cli) | The command line |
| [app](app) | The window |
| [gen](gen), [bench](bench) | Invented mail, and the measurements |
| [docs/adr](docs/adr) | Decisions, with numbers |
| [docs/research](docs/research) | Protocols, provider sign-in, safe HTML mail and prompt injection, with sources |
| [spikes/tls](spikes/tls) | Does Blood's own TLS reject bad certificates and talk to real mail servers? |
| [spikes/inbox](spikes/inbox) | A 10,000-message inbox in five visual directions, with speed measurements |
| [spikes/html](spikes/html) | Can Windows' web view show hostile HTML mail without scripts or network traffic? |
| [patches](patches) | Fixes to Blood that are reported upstream but not released yet |

Known limits: a message over the size limit in [core/limits.blood](core/limits.blood) is not added, only the common
Western character sets are decoded, and labels and folders cannot be renamed yet.

## License

[MIT](LICENSE)

It uses only Blood's standard library and its `bsqlite` and `ui` packages (and `md` in tests), which are MIT licensed.
The typeface is Instrument Sans, under the [SIL Open Font License](app/fonts/OFL.txt).

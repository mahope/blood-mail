# Working on Blood Mail

A mail client in [Blood](https://github.com/anomalyco/blood) 0.0.23. [SPEC.md](SPEC.md) says what it should become
and [docs/adr](docs/adr) why things are as they are. The repository is public and in English.

## Commands

```sh
export PATH="$(scripts/install-blood.sh):$PATH"   # the pinned toolchain; needs Clang 16 or newer
blood check                                       # types, ownership and access, about a second
blood lint core spell safe pdf seal extract aside drawn compose imap smtp gen store actions fake net jmap oauth sync own vault share hub devices update place keep movein upload daemon mcp terminal bench live program release look sound desk tray editor app phone
scripts/test.sh                                   # check, lint and all tests, side by side; also takes package names
ENGINE_FULL=1 blood test engine --release          # the engine with its real limits and long pages; do it after changing its rules or its
                                                  # drawing. Without it, that is tried with small limits; about a minute
scripts/mutants.sh                                # breaks the code in copies, and checks that the tests notice
scripts/mutants.sh --check                        # only whether the broken code builds; much faster, do it first with new lines
blood test core                                   # one package; add -k TEXT for some tests, --seeds N for more cases
blood build cli --dev -o build/mail
scripts/build-android.sh --try                    # the app for Android; needs an SDK with an NDK, and a JDK
MAIL_UPDATE=1 blood test core -k snapshot         # rewrite the expected Markdown, then read the diff
scripts/agent-test.py build/mail                  # an agent, a daemon and MCP over real pipes; a few seconds
scripts/search-test.py build/mail                 # a daemon, and what it finds with the second index or without it; some seconds
scripts/files-test.py build/mail                  # the process that reads attached files, and files that are made to stop it; some seconds
scripts/apart-test.py build/mail-app              # the process that draws messages, and what happens when it wants too much memory.
                                                  # Build it with `blood build app --dev -o build/mail-app`; some seconds
scripts/update-test.sh                            # real processes that update a small program, 160 of them killed; under a minute.
                                                  # Run it after changing place/
scripts/update-try.sh                             # the real program updates itself from a page on this computer; some minutes
scripts/mac-test.sh                               # on a Mac: who can read a file, the dark theme and the clipboard, against the real system; seconds
scripts/build-mac-app.sh SOURCE OUT --test        # the app for a Mac, from the patched source; some minutes
scripts/linux-window.sh DIR                       # what the window for Linux is built with, unpacked in a folder; prints the compiler to use
scripts/patched-source.sh DIR                     # the source for the app and for Windows, see patches/README.md
scripts/measure.sh                                # speed, about a minute; not in CI
scripts/kill-test.sh                              # kills a writing process 160 times; run it after changing store/
scripts/server-test.sh                            # against a real server; needs Docker; not in CI. Run `kill`,
                                                  # `send` and `later` several times, with other values of SEED, after
                                                  # changing sync/, jmap/ or store/
                                                  # Run `bin` after changing how mail is deleted or moved
OVER=imap scripts/server-test.sh                  # the same with IMAP, and SMTP for sending. Set LONGEST=1500 on a slow machine
BIN=DIR scripts/closed.sh SERVER send later       # the same without Docker and without root, in a room with no network (bubblewrap)
scripts/imap-test.sh                              # imap, smtp and compose against the same server; under a minute
```

Two `blood` commands in the same checkout share a cache, and stop each other. Run one at a time, or give each its own
folder with `--db`, as `scripts/test.sh` does. Such a folder grows to several GB. The scripts take away what they made, also
when they are stopped. Do the same with the ones you make yourself.

The two scripts also keep an eye on the disk while they run. `test.sh` takes away the database of a package that passed when
it is over `BLOOD_CACHE_MB` (1500), and the largest first when all of them are over `BLOOD_ALL_MB` (6000). What failed, and what
other runs left, stays until you remove it.
`mutants.sh` runs fewer copies at a time when they would be over `BLOOD_COPIES_MB` (6000) together. `scripts/disk-test.sh`
tests both in a few seconds, without building anything.

## Where things are

| Folder | What it does | May use |
|---|---|---|
| `core` | Reads mail; writes text and Markdown; threads; search words; domains with other letters (`domain.blood`). A time in words (`when.blood`), and whose turn it is after a message (`turn.blood`). What a message says about a delivery, an appointment or a code (`bounce`, `calendar`, `dates`, `code`, `tnef`) | nothing outside itself |
| `upload` | Puts a file that is too large to send on a server of the owner's own, over WebDAV, and gives the link to it | `net` |
| `spell` | Whether a word is Danish or English, and what was meant. The words are in it, see [spell/LICENSES.md](spell/LICENSES.md) | nothing outside itself |
| `safe` | Makes the HTML of a hostile mail safe to show, and that of a signature safe to send | nothing outside itself |
| `bloodpdf` | A library that reads and writes PDF, copied in at one commit. Do not change it: see `bloodpdf/FROM.md` | nothing outside itself |
| `pdf` | Opens a PDF within limits, draws its pages, and puts a picture of a signature in a copy. What is said to and by the process that does it (`wire.blood`). See [ADR 32](docs/adr/0032-pdf.md) | `bloodpdf` |
| `seal` | Reads what is signed or encrypted with S/MIME or OpenPGP, and the owner's own keys. Written from the standards. See [ADR 33](docs/adr/0033-signed-and-encrypted.md) | `core` |
| `extract` | The words in an attached file, for the search: PDF, office documents, text, web pages and calendars | `core` |
| `aside` | Has files read by `extract` in a process of their own, with a limit on time and memory. The process is the program itself with the word `--read-files` | `extract`, other programs |
| `compose` | Reads what the owner wrote, and makes the HTML, the text version, the Markdown that is stored and the lines on the screen from it. Writes the bytes of a message to send. Answers, forwards, and reads the lists of recipients | `core` |
| `imap` | IMAP without a connection: bytes in, events and bytes out. Folders, messages, flags, changes, IDLE | `core` |
| `smtp` | The same for SMTP: gives a message to a server, and says whether it was sent, not sent, or nobody knows | `core` |
| `engine` | Lays out and draws HTML and CSS. Made by others: `engine/OURS.md` says where it is from and what we changed. Not linted | nothing outside itself |
| `drawn` | A message drawn by the engine, in pieces, and where its words, links and pictures stand | `engine`, `safe` |
| `gen` | Invented mail for tests and measurements | nothing outside itself |
| `store` | The database: messages, search, changes, undo, queue, audit log. What is snoozed, sent later and waited for. What the owner has made, and what is said about threads and messages (`mine.blood`) | files |
| `actions` | The catalog: every action, its access check and its log entry | the store, `compose`, `safe` |
| `net` | The one network module: HTTP, TLS, event streams, the connection for IMAP and SMTP and the list of what may be said on it, limits, the read-only lock. `door.blood` is where others connect to `hub` | the network |
| `jmap` | JMAP: session, folders, messages, changes | `net` |
| `oauth` | Signing in at a provider with a browser: the port, the state, the tokens and the one keeper of them for each account. What is known about each provider is in `provider.blood` | `net`, randomness |
| `sync` | What to do next (`Progress`, has the store) and doing it (`Link`, has the network), over JMAP or IMAP. `wire`, `book`, `listen` and `places` are only for IMAP, `labels` for a server whose folders are labels, `token` for signing in without a password, and `post` for SMTP | the store, `net`, `jmap`, `imap`, `smtp`, `oauth` |
| `own` | Makes files and folders that only this user can use, says whether one is, turns off core dumps, asks what a connection costs, lets the key store of the system close and open a few bytes, and takes a question to the process without rights that Android keeps for the app. In C, one file for Windows and one for the rest | the system, files |
| `vault` | Passwords, encrypted in files of their own. `key.blood` is the key for them, and moves it so that a good copy is always left: see ADR 23 | `own`, files, randomness |
| `share` | What makes the devices of one owner alike, encrypted so that a server between them cannot read it: the account code, the keys to sign in with, pieces, devices, and a new key when one is taken out. The cryptography is libsodium, in C, in `share/sodium`: those files are never edited, and `scripts/sodium.sh` compares them with the release. See [ADR 20](docs/adr/0020-devices.md) | `core`, randomness |
| `hub` | The server between the devices: accounts, tokens, the list of devices, sealed pieces with numbers, and one new key at a time. A program of its own, that no other package uses. It opens nothing, because it has no key. See [ADR 20](docs/adr/0020-devices.md) | `share`, `net`, `own`, files, randomness |
| `devices` | What a device does to be like the others: it decides from the store what to ask the server (`Desk`), and asks without the store (`Job`). See [ADR 27](docs/adr/0027-devices-client.md) | `share`, the store, `vault`, `net` |
| `update` | What a release is, its signature, and the keys. Versions, and which one to use | `core` |
| `place` | The versions that stand beside the installed program: puts them there, chooses, tries, and goes back. The first thing that each program does. Run `scripts/update-test.sh` after changing it | `own`, `update`, files, other programs |
| `movein` | Reads the mail of other programs, to move it here: mbox files, Thunderbird folders and Outlook `.pst` files ([ADR 52](docs/adr/0052-moving-in.md)). It only reads | `core`, files |
| `keep` | The owner's files, for the command line and the window: saves without writing over anything, marks what came from the internet on Windows, opens only what may be opened, and reads what goes in a draft | `core`, files, other programs |
| `daemon` | Owns the store, runs one task per account, answers clients on a socket, or a port on Windows. `host.blood` runs it inside another program. `join.blood` tries and adds an account, for the command line and the window | all of the above |
| `mcp` | The Model Context Protocol without a connection: lines in, what to ask the daemon, lines out. The tools for the catalog's actions | `core`, `actions` |
| `cli` | The command line (package `terminal`), and `mcp.blood`, which joins `mcp` to the daemon | the daemon, `mcp`, actions, files, the terminal |
| `program` | The name of the program and where its store is, also when it came from Microsoft Store | `own`, the environment, files |
| `look` | Whether the system is dark, and without movement; opens the graphics card early. In C; Windows and a Mac answer | the system |
| `tray` | The icon beside the clock, one program for each store, messages about new mail, and what starts when the owner signs in. In C; only Windows has it. Run `scripts/background-try.py` on Windows after changing it. See [ADR 29](docs/adr/0029-background.md) | the system |
| `sound` | Plays a short sound that the system has, for new mail. In C; only Windows and Mac do it | the system |
| `desk` | HTML on the clipboard, and files that are dragged out of the window. In C; Windows and a Mac do all of it | the system |
| `editor` | Formatted text to write in: cursor, selection, undo, wrapping, lists, links. The field in `ui` cannot do it yet | `compose`, `ui` |
| `app` | The window, a client of the daemon. Keys and clicks change `State`; `errand.blood` asks, in another task, and `work.blood` takes in the answers. `join.blood` is the form for a new account, and `ours.blood` the page about the owner's own devices | actions, the daemon, `ui`, `vault` |
| `android` | The app for Android: what Java calls in `app`, and the Java. `app/phone.blood` and `app/pages.blood` are what is shown | `app`, Android |
| `release` | Describes and signs a release, for `scripts/release.sh` | `update`, files |
| `standin` | A small program in place of the real one, for `scripts/update-test.sh` | `place`, `fake` |
| `fake` | A scripted server that is wrong, slow, cut off or hostile, for JMAP, IMAP (also with labels) and SMTP, and a provider to sign in at with its browser; only for tests | the network |
| `live` | The programs behind `scripts/server-test.sh` and `scripts/imap-test.sh` | everything |
| `bench` | Measurements and the kill test | the store and the catalog |

## Rules

- **Everything a user or an agent does goes through `actions.run`.** It checks access and writes the audit log
  before the action runs. A new action goes in `actions/catalog.blood`; the test that runs every action at every
  access level then covers it.
- **Mail is hostile.** The parser may not crash, hang or grow without limit on any input. Limits are in
  `core/limits.blood`. Text is cleaned of control characters in `core`, before anything shows or stores it.
- Text from a message is returned only inside `from_message` in JSON.
- JSON for a program has what a person can see: `Output.json` goes through `as_seen` in `actions/seen.blood`. `whole_json`, for the window, does not. A long text is
  cleaned before it is cut in parts, and never after, because a joiner can be the first in a part. Drafts, messages with a chosen time and signatures
  go through `as_seen` as they are written, because that is what is sent. For an agent `mcp/results.blood` cleans them, apart from the owner's own signatures.
- A label is found by its exact name, and otherwise by the name that a person sees (`seen_as` in `store/labels.blood`). Two that look the same are refused.
- What the owner writes is read by `compose.read` and by nothing else. The screen and both versions of the mail are made from the lines it
  gives ([ADR 10](docs/adr/0010-writing.md)). A new kind of formatting goes there first, and in the random tests of `compose` and `editor`.
- Who is asking is decided by the connection, in `Hall.greet`, and nowhere else. No request may say it. An agent is read from the
  store again for each request ([ADR 8](docs/adr/0008-agents.md)).
- A task for an agent gives it nothing, and only the owner gives one. Its answer is an agent's text about a stranger's mail: nothing in it can be clicked ([ADR 46](docs/adr/0046-tasks-for-agents.md)).
- What an agent has no access to is "not found", in the same words as what does not exist. That is also so in lists, counts and errors.
- A code to sign in with is given to the owner alone. What an agent gets goes through `without_codes` in `actions/extra.blood`, and a new action that gives text of a message has to be there too ([ADR 50](docs/adr/0050-what-a-message-says.md)).
- A server for contacts is only asked by `net.Client.look`, which can only read, and never at another address than the one the password is for. Notes, groups and contacts are the owner's: an agent
  gets nothing of them, not even a name ([ADR 34](docs/adr/0034-people.md)).
- A new action is in a tool in `mcp/tools.blood`, or in the list there of those left out.
- HTML in a signature comes from `safe.clean_signature` and from nowhere else, and is cleaned again before it is shown or sent. Its pictures are fetched
  by the daemon in `net/gather.blood`, once, when the owner keeps it, and by nothing else ([ADR 19](docs/adr/0019-who-it-is-from.md)).
- The HTML of a message comes out of the program only through `get-html`, which gives what `safe.clean` has written, and for the engine what `safe.page` has written, and only when somebody asks for it.
  A picture for `cid:` is always a part of the same message ([ADR 4](docs/adr/0004-safe-html.md)).
- Which signature a message has is the number in `Draft.sign`, or that of its address. `Store.signature_of` says it, and `actions.place_of` and `signature_place` say the
  same in the window. Another From sets it back, in the store. Only the owner chooses ([ADR 19](docs/adr/0019-who-it-is-from.md)).
- A PDF is read by a process that has nothing (`app/pdf_apart.blood`), and by nothing else. What it says is checked in `pdf/wire.blood`, and its words are cleaned as those of a
  message are. A picture of a signature is never called a digital signature, and the PDF that came is never changed: a copy begins with all of it ([ADR 32](docs/adr/0032-pdf.md)).
- What was encrypted is opened only by `daemon/opening.blood`, for the owner, and is never written down, searched, quoted in an answer or given to an agent. It opens whole or not at all.
  A signature that fits says nothing about who somebody is: `Seal.text` in `actions/seals.blood` is the only place with the words for it ([ADR 33](docs/adr/0033-signed-and-encrypted.md)).
- **The second index is not made yet**: `daemon.READS_ALL` is `false`, and only tests set `Config.reads_all`. Nothing in the window, the command line or
  the documents may promise a search in files or in the end of long texts before it is `true`.
- The second index, `mail.db.search`, is only a help: the store never needs it, and nothing in the store says that it is there. A search says what it
  did not look through, with `Store.reach`. See [ADR 30](docs/adr/0030-search-in-everything.md).
- An attached file is read by `extract.read` only in the process of `aside`, never in the program itself, also not when no process can be started. Each byte that
  is looked at, unlocked or unpacked there is counted, so a new kind of file needs no clock to end. Run `scripts/files-test.py build/mail` after changing either.
  A PDF that is locked only against changes is opened with the empty password, as every reader does. No other password is ever tried. `extract/cipher.blood` is for
  that alone and protects nothing.
- No picture in a message is ever fetched. What shows something never fetches, and never waits for it.
- The audit log never holds addresses, subjects or text.
- A message is sent again only when it is certain that nobody got it, and each step is in the store before it is taken.
  That a server does not know of it is only believed when the server still knows of something older
  ([ADR 5](docs/adr/0005-sending.md), and [ADR 9](docs/adr/0009-smtp-sending.md) for SMTP). Do not trust a search on
  the server for something that was just put there.
- What looks like a mistake before sending is found in `compose/check.blood` and `actions/findings.blood`, never in the window or the command line. It
  never stops anybody, and says nothing that who asks cannot read ([ADR 16](docs/adr/0016-check-before-sending.md)).
- A field of a template is `[{name}](fill:)` in a draft, and is made by `compose/template.blood` and nothing else. `no_fields` in `actions/send.blood` refuses to
  send a message with one, every time and for everybody. Braces that somebody wrote are letters.
- A message with a chosen time is in the same queue, and nothing may hurry it: `posts.at` is looked at wherever `posts.due` is. 12 hours late is a draft again
  ([ADR 18](docs/adr/0018-later.md)).
- A rule, the spam filter and the answer while the owner is away are off until the owner switches them on, and only after a trial, a measurement or words of the owner's own. To an account that
  is read-only they say nothing. New mail and the trial of a rule are found by one function, `ids_between` ([ADR 49](docs/adr/0049-rules.md)).
- An article of a feed is a message in an account without a server or an inbox (`store/feeds.blood`). What a feed says is as hostile as mail, and it is fetched only by `net.feed_page`
  ([ADR 31](docs/adr/0031-feeds.md)).
- A time is read from words once, by `core.when`, and is a moment in UTC from then on. The clock and the zone are passed in. Only the daemon looks at the clock for it.
- A snooze is only on this computer: no server hears of it, and it works for an account that is read-only. New mail is never hidden by one, also not by undo.
- Who waits for whom is worked out from headers alone, by `core/turn.blood`. A message counts as the owner's own only when it is in the sent mail.
- With SMTP the dot that ends a message is a step of its own. `sending` is in the store before it is said, and nothing that has
  been `sending` is said again.
- `core`, `compose`, `imap` and `smtp` stay pure: no files, no network, no clock. The time, ids and names are passed in.
- `hub` says and logs nothing about anybody: no name, address, token, key or content, also not in an error. Whoever runs it is told that the database
  failed or that `X-Real-IP` is missing, and no more. Everything that comes in has a size, a number of values and a time before it is read, and a change of several rows is one transaction.
- No network code outside `net`, apart from the daemon's own socket and the test programs in `live`. No setting turns off a check of TLS.
- We have reviewed Blood's TLS client and cryptography ourselves, and nobody independent has. Say it like that. `vault` takes a
  password for a server on another computer only over TLS, and only on Linux, Windows and a Mac. Do not lift that for a system where the check
  of file permissions has not been tried: `scripts/mac-test.sh` does it for a Mac.
- On Android the same rules hold as on Linux, and it was tried there that a key others can read is refused. The program can be ended the moment the owner
  leaves it, so nothing that was written may wait for a timer then ([ADR 22](docs/adr/0022-android.md)).
- The home screen of a phone gets only what the owner chose for it: `app/widget.blood` leaves the rest out, and never Java. No part of it is open to other apps, each `PendingIntent` is immutable and names its
  target, and a press does nothing when what was shown is not what is there now ([ADR 53](docs/adr/0053-home-screen.md)).
- Released builds are never made with `--dev`.
- A file with a secret is made with `own.make_file` and read with `vault.read_private`, which looks at the file that was opened.
  Secrets are moved and not cloned, and their buffers wiped.
- Deleting is `move-to-bin`. Nothing in the program deletes a message forever or marks one as deleted for lack of a bin.
- Each thing in the window that can be pressed has one name, as a sentence, from `spoken` or `cap` in `app`. What a change says in the line at the bottom is
  announced from there too. `app/voice_tests.blood` listens. No text is smaller than `SMALLEST`, and no button lower than `LEAST_HIGH`.
- Nothing in a line of the list moves when the pointer comes. What shows then has a place of its own before.
- Only one process opens the store. Everything else asks the daemon, also the window.
- While a version is on trial the store refuses to write (`store/trial.blood`). An action that only reads but still writes something has to end the trial
  first, in `Hall.act`, or leave that for later.
- The window never waits for the store or the network, and an answer never replaces what the owner did after the question.
- Both ways to the daemon, the socket and the port, go through the same tests. Nothing is said on the port before both ends
  have proved that they know the key, and the key is never sent. The store is never held while the network works.
- Whether folders are labels is known by what the server says (`X-GM-EXT-1`), never by its name, and in the store by `servers.labels`. A folder is
  known by its mark and not by what it is called. Only differences between labels are sent ([ADR 13](docs/adr/0013-labels.md)).
- No client id of a provider is in the repository, not even as an example that works. A refresh token is in the vault and an access token only in
  memory. What a server for tokens says is never shown ([ADR 12](docs/adr/0012-provider-sign-in.md)).
- In the window a password is only in `Secret` (`app/join.blood`), is moved from there to `Post.secrets` and to `join`, and is wiped there. It is never in a `Do`, an `Errand`,
  an `Answer` or a call to the daemon, because those are copied. An account is tried with `NewAccount` in `daemon/join.blood` and in no other way.
- A password is never in an argument, a message, the log or the database. Nor is the token of an agent: the database has its hash.
- A released step in `store/schema.blood` is never edited. Add a new one.
- The search index is called `words` and `marks`, or `words_b` and `marks_b` after an account was removed. Ask with `Store.words()` and `Store.marks()`, also in a new step of the schema. What is
  left of a removed account is never said to be gone before `Store.clear_file` has ended ([ADR 26](docs/adr/0026-what-a-removed-account-leaves.md)).
- Test data is invented: only `example.com`, `example.org` and `example.test`.
- A version is put in place only by `daemon.renew`, and only when nobody has the store open. The copy of a store is never put back without looking at the
  store first ([ADR 11](docs/adr/0011-updates.md)).
- Never start a build of your own on the mail that somebody really uses. It can bring the store to a newer format, and then the released version cannot open it.
  Give `mail` a store for tests with `--store`, and give the window its path as the first word. The key for the passwords is outside the store and is still the real one,
  unless `XDG_CONFIG_HOME` says another folder on Linux. `scripts/agent-test.py` keeps both apart.
- What cannot be read now is not damaged. Only what is not what was signed is, and only a version that failed is bad.
- The keys in `update/keys.blood` are for tests. Those of our releases are in `update/release.keys` and are put in a copy when a release is built. No secret key is ever in the repository or on GitHub.
- The program's name is in `program/program.blood` and nowhere else in the code.
- From Microsoft Store the program never changes itself, and never opens the store of an ordinary installation. `own.package` says where it came from, and what others write in the registry
  stands in `packaging/msix/AppxManifest.xml` ([ADR 35](docs/adr/0035-installing.md)). `.github/workflows/try-msix.yml` installs it and uses it.
- The installer for Windows is `packaging/windows/setup.iss`. It never ends a program that runs, never chooses what opens mail, and leaves the mail when it uninstalls.
- A button in a message of the system is a word and a number from `app/press.blood`, and does what the same choice in the window does. Nothing from a mail stands in it unescaped.
- A text in the window stands in English in `s.tr("…")` or `s.fill("… {}", […])`, with its Danish in `app/danish.blood`. `python3 scripts/texts.py --sort` puts new lines in their place, and without `--sort` it
  says what is missing. A name, or anything from a message, is only ever put in where {} stands ([ADR 43](docs/adr/0043-languages.md)).
- An address loses its middle, never its start or its end, and `…` stands where something is left out. No domain may look like another whole one.
  Draw it with `app/address.blood`. After a change of font, run `scripts/letter-widths.py --print`.
- No code from GPL or AGPL projects, not even as a model.

## Blood, learned the hard way

- A slice of a `str` borrows it. Write `.clone()` when it is returned or kept.
- `try` wraps exactly one kind of failure in a `Result`. With more, it gives an `Option`.
- `let r = try f()` first, then `match r`. A linear value must be used up on every path, also when `?` leaves early.
- `priv fn Type.method` can be used only in its own file.
- A package that uses `own` through another one also needs `allow_ffi: true` on that one, in every `package.blood` on the way.
  Otherwise the error names a package that is right: "does not declare capability `.Ffi`".
- In a test of `app`, send messages with `play_all`. It answers from a store after each, as the daemon does.
- A test that stops with `heap_budget_exceeded` copies too much. Copy no text in a loop inside a loop, and draw one width in each turn of a test with
  `(seed: u64)`, as `app/measure_tests.blood` does.
- In a row, `ui` narrows and divides every `.Hug` text when the `.Fixed` ones take the room. A time or a number at the end is drawn with `last_for`, and
  what is before it keeps to what is left, as in `cells` in `app/view.blood`.
- `v.on_click` belongs to what was declared last. Write it first inside the row, never after it: then only the last
  word of the row can be clicked. `v.on_input` is the other way round: it belongs to what was closed last. Test both
  with `click` and `hand`, which press at a place in the window.
- `Scene.input_with` cannot press the mouse with a key held down. `ui.engine.dispatch_host_event_with` can; see `click_with` in
  `app/marks_tests.blood`.
- `Cmds.focus` on something new works only when it has been drawn and some of it can be seen. Set `State.aim`, and see
  `FIRST_SEEN` in `app/view.blood`.
- `ui` draws at most 64 lines of one text and drops the rest without a word. Split long text, as `app/text.blood` does.
- `ui` does not build on Ubuntu 24.04 when `libwayland-dev` is installed
  ([anomalyco/blood#229](https://github.com/anomalyco/blood/issues/229)). Then only `app` fails in `scripts/test.sh`.
- A button needs `on_keys` too, as `format_button` in `app/format.blood` has. Otherwise `Enter` does what it means in the window.
- A method cannot be called `copy`. The error says "not_built_yet: ownership".
- A clock in a test stands still. `blood test PACKAGE -k TEXT --release --slowest 3` says how long a test took.
- For a window on a Linux machine without a screen, see "Pictures" in [patches/README.md](patches/README.md).
- In `bsqlite`, write rows by id, and do not use `WITHOUT ROWID` for something that is read with `LIMIT`. See
  [ADR 1](docs/adr/0001-storage.md). `query` takes only `SELECT`; use `returning` for `PRAGMA`.
  A `JOIN` inside `EXISTS (...)` is refused when it runs, not when it is built. Write `p.folder IN (SELECT id FROM folders WHERE ...)`.

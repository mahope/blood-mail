# Specification

Status: approved by the owner on 2026-12-23. Built so far: the store, reading mail, search, Markdown, the action
catalog, the command line, JMAP, reading and changing mail over IMAP, Gmail with its labels and a sign-in in the browser (not tried with a real account yet), the daemon, and an app that reads, searches, archives, copies,
one thread or many, writes with formatting and sends through the daemon, and brings its own when there is none. The rest is not, apart from the prototypes in
`spikes/`.

## What it is

A fast, good-looking mail client for one person with many accounts, where everything a person can do, an agent
can do too. One core runs behind a desktop app, a command line, an MCP server and a headless daemon.

**What the first usable version looks like to its owner:** *"I open the app and see mail from all my accounts,
already grouped. I read, reply, archive, snooze and search without waiting. My agents sort the inbox, write
drafts and set up filters, folders, signatures and accounts for me, on my computer or on a server without a
screen. I can see everything they did, and undo it."*

**What matters most, in this order:** reading mail, copying a message or a whole thread as Markdown, and sending.
These three are built first and polished most. There is one inbox for all accounts, and one for each account.

### Goals

1. All common accounts: JMAP, IMAP/SMTP, Gmail and Microsoft 365.
2. Every feature is an action that the app, the command line and MCP share. No private paths.
3. Works offline. The local copy answers; the server is the truth.
4. Runs without a display on a Linux server.
5. Feels instant, and the speed is measured on every change.
6. Assumes every incoming message is hostile, to the reader and to the agent.

### Not in version 1

Calendar, chat, shared team inboxes, end-to-end encryption (PGP, S/MIME), a phone app, and a hosted service.
The last two come later, as phase 8.
Shared OAuth credentials: each user registers their own client id with Google or Microsoft.

## Architecture

```
 desktop app   command line   MCP server
      \             |             /
       local socket, one typed action per request
                    |
                  daemon ---- policy gate ---- audit log
                    |
   store + search index      sync engine      send queue
                                  |
                    JMAP   IMAP/SMTP   Graph   Gmail
                                  |
                      one network module (TLS 1.3)
```

- **The daemon owns the data.** Exactly one process writes to a profile. The app starts it when needed; on a
  server it is a service. The app can use a daemon on the same machine, or on a server through an SSH-forwarded
  or private-network socket. The daemon never listens on a public address.
- **One catalog of actions.** Each action states its name, input, output, required access, whether it can be
  undone and whether it leaves the machine. The app's buttons, the command line, the MCP tools and the
  documentation come from it. A test runs every action at every access level.
- **Optimistic changes.** An action updates the local store and the screen at once, and goes in a queue for the
  server. A refused change is rolled back and explained.
- **Store.** Messages as received plus an index of headers, threads, labels and text. Choosing the storage
  engine is the first task of phase 1. It must survive a killed process and search 100,000 messages within
  the budget below.
- **Network.** Only one module opens connections, and it has no option that skips certificate checks.

### Platforms

Windows desktop and a Linux daemon first. macOS next. Linux desktop when the graphics library it needs is
practical to ship. Phones later: the core is kept free of desktop assumptions.

## Actions

Undo: **yes**, **window** (can be withdrawn for a short time) or **no**.

| Group | Actions | Undo | Access |
|---|---|---|---|
| Read | list accounts, folders and threads; read; search; download an attachment | - | read |
| Copy | a message, a thread or several threads as Markdown, with sender, date, links and quoted text handled | - | read |
| Sort | archive, move, label, mark, pin, snooze, remind me, mute, spam | yes | sort |
| Senders | accept, block, priority, category | yes | sort |
| Trash | move to trash, restore | yes | sort |
| Write | create, edit and delete drafts, with formatting; snippets | yes | draft |
| Send | send, send later, unsubscribe | window | send |
| Organise | create, rename and merge folders and labels; filters, with a dry run before they apply | yes | organise |
| Settings | add and edit accounts, aliases, notifications | yes | manage |
| Owner | give access, approve, change the sending policy, change signatures and names, remove an account, delete forever | no | owner only |

A change to many messages is all or none. Archiving, marking and undoing can also be asked to do as many as can be done, and then
answer with those that were left as they were, and why. The audit log says for each account whether it was done, done in part or
not at all. Either way it is one change to undo. A message that the caller may not see is
reported as one that is not there.

Several threads are one document: a list with subject, people and dates, then each thread under a heading of its own, in the
order they were asked for, the oldest message first. Headings inside a message are moved below those of the document, and
text that is quoted from an earlier message in it is left out. It holds 4 MB with the list, made from at most 67 MB of mail, and long subjects and names are cut in the list. A thread
that does not fit is left out whole, and the document, the answer and the window all say so. The list names those that were
left out as far as there is room, and the document says how many they were.

Deleting forever is never offered to an agent. Deleting a folder moves its messages to trash. Where
folders are labels, as at Gmail, removing one leaves the messages where they are otherwise. There labels can be made, renamed and removed now
(`make-label`, `rename-label`, `remove-label`). Elsewhere folders cannot yet.

## Agents

The owner wants agents to do everything with mail, including accounts, filters and folders. So the
default for a trusted agent on an ordinary account is **manage**: every row above except *Send* and *Owner*.

Names, tokens, access for each account, sending, limits, the MCP server and undoing as a group are there
([ADR 8](docs/adr/0008-agents.md)). An agent can read signatures and never change them, because they go out with every message
([ADR 14](docs/adr/0014-signatures.md)). What is not there yet: adding agents and changing their access in the window, filters,
and everything under *Built-in help*. A new agent has access to nothing until the owner gives it some, also *manage*.

- **Identity.** An agent has a name and a token; only the token's hash is stored. The connection decides who is
  calling, never the request.
- **Per account.** Access is set for each agent and account. Accounts marked as private
  have no AI access at all, for agents and built-in features alike.
- **Sending is set for each account.** On accounts the owner opens for it, an agent that is allowed to sends on its own, to
  anyone, within limits that only the owner changes. On all other accounts the owner sends with one click, after seeing recipients, full text, links and
  attachments as they will be sent. That approval is tied to a hash of the exact message and can only be given in
  the app or by the owner at a terminal. A new account starts closed.
- **Every send can be taken back** during an undo window, whoever sent it, and the app shows at once that an agent
  is sending.
- **Passwords.** An agent that adds an account never sees the password back. It is typed by the owner or read
  from a secret the owner points to.
- **Audit.** Each action is logged before it runs: who, what, which account, outcome. The log never holds
  addresses, subjects or text. Everything an agent did can be listed and undone as a group.
- **Built-in help**: ask your mail, summaries with links to the source message, drafts in your own style,
  filters written in plain language, and a list of who is waiting for you. The model is configurable and can be
  local. The app says which provider text is sent to before it is switched on.

### Prompt injection

A message can contain text written to fool an agent. No filter catches all of it, so the design limits what a
fooled agent can do:

1. The model that reads untrusted mail has no tools and returns only fixed fields.
2. The policy gate is ordinary code. It decides from the action and the account, never from message text.
3. Text from messages is always returned in marked fields, never mixed with instructions.
4. Unless the account is open for sending, everything that leaves the machine needs the owner: sending,
   unsubscribing, forwarding filters, opening links and adding an outside alias.
5. Opening an account for sending is a real risk, and the app says so. What limits the damage there: an agent can
   only quote and attach mail from the account it sends from, there is a limit on sends per hour and on new
   recipients per day, and one switch stops all agents.
6. Filters that forward mail always need the owner, because they send later without anyone looking.
7. Many changes in a short time pause the agent and ask the owner.

The second, third and seventh are there, and the fourth and fifth for sending, which is the only way out for an agent now. The program that runs
the model decides about the first.

The testable list is in [docs/research/prompt-injection.md](docs/research/prompt-injection.md).

## Security

| Threat | Defence |
|---|---|
| Hostile HTML: scripts, tracking, credential leaks through remote paths | See [Showing HTML mail](#showing-html-mail) |
| A forged server | TLS 1.3 with full certificate and host checks and no bypass |
| Another local program | Socket limited to the user; agents need tokens; owner actions need proof |
| Another user of the computer | Files that only the owner can use, checked on the file that was opened; on Windows an access list of their own |
| A crash | On Linux no core dump of a process that can hold a password |
| A false or broken new version | A signature with a key that is not on GitHub, a trial before it is used, and the version before beside it. See [New versions](#new-versions) |
| A stolen disk | Credentials in the system's credential store, or in a file encrypted with a key kept outside the data folder on a server. The mail store itself relies on disk encryption in version 1 |
| A bug that loses mail | See below |
| Malformed messages | Limits on size, depth and count; parsers are fuzzed |
| Hidden recipients or links in a draft | The approval view shows what will actually be sent |

**What we are honest about.** Blood is still pre-alpha. We have reviewed its TLS client and cryptography ourselves
(version 0.0.19, and then what changed in them up to 0.0.23, which the program is built with). That is not an independent audit, and there has been none. Revoked
certificates are not detected, Certificate Transparency is not checked, and only x86-64 Linux was measured for constant time. Released builds are never made with
`--dev`. We report holes privately to the Blood project.

**Where a password may go.** To a server on another computer only over TLS, and for now only from Linux and Windows. A
Mac follows when the check of file permissions has been tried there. No setting changes it.

**Not losing mail.** Early versions connect only to test servers. Real accounts are then added one at a time and
start read-only. The client never deletes forever by itself. A send is never
retried when it may already have gone out. With SMTP nobody can always know that, and then the owner is asked
([ADR 9](docs/adr/0009-smtp-sending.md)). Before the first write to a real account, the same operations must
have passed a kill-the-process test on a test server.

### New versions

The program keeps itself up to date without a question, and never leaves its owner without a program that works
([decision](docs/adr/0011-updates.md)).

- **There now:** signed releases, the daily question, fetching in parts, putting a version in place when nobody notices, the trial, going back by itself and
  when asked, a copy of the store before it changes, and the choice between automatic, only telling and off. It works in the app, in the daemon and on the command line.
- **Not there yet:** the app in the release for Linux. A Mac.
- **Never:** a dialog, an administrator, a service, or an update that an agent can start, stop or see.

## Accounts

| Order | Type | Sign-in | Note |
|---|---|---|---|
| 1 | JMAP | Password or token | Fastest sync, and push |
| 2 | IMAP + SMTP | Password, one for each | Most hosting providers. Both are there: reading, changing and sending |
| 3 | Gmail, Google Workspace | App password, or OAuth with the user's own client id | Both are there, and labels are folders ([ADR 12](docs/adr/0012-provider-sign-in.md), [ADR 13](docs/adr/0013-labels.md)). Not tried with a real account yet. A client id in "testing" signs out after 7 days |
| 4 | Microsoft 365 | OAuth through Graph with the user's own client id | Work accounts often need an administrator's consent |

A server that cannot speak TLS 1.3 is refused with an explanation.

## Design

Minimal, precise and fast. The reference is direction 5, *Line*, in `spikes/inbox`.

- **One line per message** across the window: account mark, sender, subject, start of the text, time. Opening a
  message folds the list aside and lets the message in.
- **All inboxes first**, then one inbox per account. Each account has one colour, used only for its mark.
- **Groups**: Needs a reply, People, Updates, From your agent, Seen. Moving a message teaches it.
- **Copy as Markdown is always one key**: `M` for the message, `Shift+M` for the thread, and both for all marked threads.
- **Marks** are for doing one thing to many: `X`, `Shift` with a move or a click, `Ctrl` with a click, `Ctrl+A`. A mark belongs
  to the thread and not to its place, so the list can change under it. A box with a cross says so, and not only a colour.
  One row under the list says how many, with what can be done. It is there only while something is marked, and `Esc` lets
  go before it does anything else.
- **The agent is one quiet line** under the message until it is needed.
- **Keyboard for everything**, with a palette (`Ctrl+K`) that takes commands, searches and plain language.
- **What is written looks as it will be read.** Bold, lists, links, quotes and code are seen while writing, in the type and the
  distances of a message that is read, and no marks are. A letter that is typed is that letter. Each kind of formatting has a key, and
  buttons show while something is chosen. The signature stands under the text and is changed there
  ([decision](docs/adr/0010-writing.md)).
- **A signature belongs to an address**, with a short one or none for answers, and one key leaves it out of a message. One from an HTML
  file is there too: cleaned, shown in both versions first, and then sent as it is ([decision](docs/adr/0014-signatures.md)). Not there
  yet: drawing its table and colours in the window, choosing the file from a list, and trying it in other mail programs.
- **What looks like a mistake is said once, before a message is sent**, a line for each: a file that was forgotten, no subject or text, a mistyped
  address, the wrong account. Sending again sends it ([decision](docs/adr/0016-check-before-sending.md)).
- **Type**: Instrument Sans, two weights, upright and slanted. Dark and light are both designed, with WCAG AA contrast for text.
- **Motion** shows what changed: the list folds, archiving closes the gap, the reply grows out of its line. Under
  300 ms, can be interrupted, and never delays the next key press. Moving with the keyboard is not animated. The
  system's reduced-motion setting is respected.
- **Waiting, empty and failed** states say what is going on and what to do.

### Showing HTML mail

Most mail is read as text in the app's own typography. "Show original" opens the HTML version in the system's web
view.

- The sanitiser runs first and keeps only what is on its list. Scripts, frames, forms, `meta`, `base`, `link` and
  everything that loads by itself from another address are gone. Ordinary links stay, and open in the browser.
- The view then has five layers of its own: settings, every request answered by the app, a policy sent as a
  response header, cancelled navigation, and browser arguments that turn off name lookups and the network.
- Remote images are shown only on request. The app fetches them and hands them to the view, which stays offline.
- There is one view. It is created in the background when the first message with an HTML version is opened, while
  the text is already on screen, and then reused.
- The hostile set runs against every new version of the web view, because it updates itself.

The [prototype](spikes/html) let nothing out of 29 hostile mails on Windows without a sanitiser; 24 of them are
known to leak when unprotected. Its limits are listed there.

## Speed

Measured on an ordinary laptop with 100,000 messages in the store. A change that breaks a limit fails its check.

| What | Limit |
|---|---|
| Key press to changed screen (open, archive, move) | 50 ms typical, 100 ms at p95 |
| Search, first results | 50 ms typical, 150 ms at p95 |
| Scrolling | p95 within one 60 Hz frame plus 1 ms |
| Start to a usable inbox | 500 ms |
| New mail to screen, with push | 2 s |
| App memory with a plain-text message open, before the web view exists | 200 MB |
| Extra memory for the web view, once created | 200 MB |
| HTML original on screen, view already created | 300 ms |
| Daemon memory, five accounts | 150 MB |

The prototype scrolls 10,000 in-memory messages at 60 frames per second in 87 MB. The HTML
prototype used 163 MB and showed the next mail in 185 ms. The other limits are targets and have not been measured.

## Phases

Each phase ends with something the owner can use.

1. **Read and copy (test server).** Core, store, JMAP, daemon, command line, and the app with the real list, plain
   text, search and Markdown. *Done when:* 100,000 generated messages meet the speed limits; killing the daemon
   100 times during sync loses nothing; the app and the command line give the same answers.
2. **Write and act.** Drafts, sending with an undo window, archive, move, snooze, undo, folders, filters,
   IMAP/SMTP, safe HTML. *Done when:* every action is undone correctly on the test server; the hostile HTML set
   causes no network traffic; nothing is sent twice when the process is killed while sending.
3. **Real accounts.** The owner's own server first, then other IMAP accounts, one at a time. Each starts read-only
   until its counts and a sample of messages match the server. *Done when:* a week without differences.
4. **Agents.** MCP server, tokens, access per account, sending rules, audit, group undo, and the server daemon.
   *Done when:* every action passes the access test, and the injection set causes nothing to leave the machine from
   an account that is closed for sending.
5. **Gmail and Microsoft 365**, one account at a time. The code for Gmail is there, and tested against a scripted server only.
6. **Built-in AI.** Groups that learn, ask your mail, summaries, drafts in your style, plain-language filters.
7. **macOS**.
8. **Android**, and a server that keeps the accounts the same on all devices. Research and a specification of their own
   come first. They have to settle three things: how much of Blood runs on Android, what the server may know (it must not
   be able to read passwords or mail), and that you can run it yourself. The mail itself still comes from the mail server.

Our own review of TLS had to be finished before phase 3, and is. Each new version of Blood needs a look at what changed there.

## Next

Twenty things to build, chosen on 2026-12-24, in eight parts that each can be used alone. A line goes away from here when
it is built, and is then described where it belongs.

| Part | What |
|---|---|
| Files | 1. Drop files on the window. The rest of what files need is there ([decision](docs/adr/0015-files.md)), and this waits for `ui`. |
| Time | 4. Snooze a thread, with the time in plain words. |
| | 5. Send later. |
| | 6. Who is waiting for you, whom you are waiting for, and a reminder when nobody answers. |
| Senders | 7. Leave a newsletter with one key, and see which ones are never read. |
| | 8. Somebody new waits in a place of their own until you accept or block them. Off by default. |
| | 9. A warning when a sender is not who the name says. |
| Order | 10. Groups in the inbox that can say why a message is there, and learn when it is moved. |
| | 11. Filters, always with a dry run first, and undone as one change. |
| | 12. Saved searches beside the folders. |
| Original | 13. The HTML version as it was made, with pictures from the internet only when asked for. |
| Cards | 14. Invitations: what, when and where, and an answer with one key. |
| | 15. A sign-in code copied from the list. Agents do not get codes. |
| | 16. Everything about a person on one page. |
| Setup | 17. Add an account in the window with an address and a password, and settings on one page. |
| | 18. Notifications for each account, with quiet hours. |
| Text | 19. A folder of Markdown files that keeps itself up to date, and a backup of the mail itself. |
| | 20. Snippets with fields. A field without a value stops the sending. |

## Test seams

- **Action catalog** against a scripted server: catches wrong behaviour and access; not provider quirks.
- **Real test server** (JMAP and IMAP in a container): catches protocol mistakes; not Google or Microsoft.
- **Hostile sets** for HTML, malformed messages and injection.
- **Speed run** on generated mail.
- **Screenshots** of light and dark, looked at by a person.

## Risks

1. **Blood changes weekly.** We pin a version and upgrade on purpose. Our fixes live in `patches/` until they
   are released.
2. **Safe HTML** depends on the system's web view. The Windows prototype passed, but one layer relies on browser
   arguments that Microsoft advises against in production. The sanitiser must therefore be enough without it.
   macOS is not tested.
3. **Storage** is the largest unknown in the core, so phase 1 starts there. The first candidate is `bsqlite`, the
   SQLite engine in Blood's own library.
4. **Google and Microsoft rules** can block an account whatever we build.
5. **Windows builds** need a linking step on Windows today.

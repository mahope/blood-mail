# Specification

Status: draft, waiting for the owner's approval. Nothing here is built except the prototypes in `spikes/`.

## What it is

A fast, good-looking mail client for one person with many accounts, where everything a person can do, an agent
can do too. One core runs behind a desktop app, a command line, an MCP server and a headless daemon.

**What the first usable version looks like to its owner:** *"I open the app and see mail from all my accounts,
already grouped. I read, reply, archive, snooze and search without waiting. My agents sort the inbox, write
drafts and set up filters, folders, signatures and accounts for me, on my computer or on a server without a
screen. I can see everything they did, and undo it."*

### Goals

1. All common accounts: JMAP, IMAP/SMTP, Gmail and Microsoft 365.
2. Every feature is an action that the app, the command line and MCP share. No private paths.
3. Works offline. The local copy answers; the server is the truth.
4. Runs without a display on a Linux server.
5. Feels instant, and the speed is measured on every change.
6. Assumes every incoming message is hostile, to the reader and to the agent.

### Not in version 1

Calendar, chat, shared team inboxes, end-to-end encryption (PGP, S/MIME), a phone app, and a hosted service.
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
| Sort | archive, move, label, mark, pin, snooze, remind me, mute, spam | yes | sort |
| Senders | accept, block, priority, category | yes | sort |
| Trash | move to trash, restore | yes | sort |
| Write | create, edit and delete drafts; snippets | yes | draft |
| Send | send, send later, unsubscribe | window | send |
| Organise | create, rename and merge folders and labels; filters, with a dry run before they apply | yes | organise |
| Settings | add and edit accounts, signatures, aliases, notifications | yes | manage |
| Owner | give access, approve, change the sending policy, remove an account, delete forever | no | owner only |

Deleting forever is never offered to an agent. Deleting a folder moves its messages to trash.

## Agents

The owner wants agents to do everything with mail, including accounts, signatures, filters and folders. So the
default for a trusted agent on an ordinary account is **manage**: every row above except *Send* and *Owner*.

- **Identity.** An agent has a name and a token; only the token's hash is stored. The connection decides who is
  calling, never the request.
- **Per account.** Access is set for each agent and account. Accounts marked as holding customer data start
  with no AI access at all, for agents and built-in features alike.
- **Sending waits for the owner** by default. The owner sees recipients, full text, links and attachments as
  they will be sent. Approval is tied to a hash of that exact message, is given only in the app or by the owner
  at a terminal, and is followed by an undo window. *(Open question 1.)*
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
4. After an agent has read untrusted mail, actions that leave the machine need the owner: sending,
   unsubscribing, forwarding filters, opening links and adding an outside alias.
5. Filters that forward mail are treated as sending, because they send later without anyone looking.
6. Many changes in a short time pause the agent and ask the owner.

The testable list is in [docs/research/prompt-injection.md](docs/research/prompt-injection.md).

## Security

| Threat | Defence |
|---|---|
| Hostile HTML: scripts, tracking, credential leaks through remote paths | Sanitise, then show in an isolated view with scripts and all network off. Remote images only on request |
| A forged server | TLS 1.3 with full certificate and host checks and no bypass |
| Another local program | Socket limited to the user; agents need tokens; owner actions need proof |
| A stolen disk | Credentials in the system's credential store, or in a file encrypted with a key kept outside the data folder on a server. The mail store itself relies on disk encryption in version 1 |
| A bug that loses mail | See below |
| Malformed messages | Limits on size, depth and count; parsers are fuzzed |
| Hidden recipients or links in a draft | The approval view shows what will actually be sent |

**What we are honest about.** Blood is pre-alpha. Its TLS has had no independent audit; we review it ourselves
and say so. It does not check revocation. We report holes privately to the Blood project.

**Not losing mail.** Early versions connect only to test servers. A real account is added one at a time with
the owner's agreement, and starts read-only. The client never deletes forever by itself. A send is never
retried when it may already have gone out. Before the first write to a real account, the same operations must
have passed a kill-the-process test on a test server.

## Accounts

| Order | Type | Sign-in | Note |
|---|---|---|---|
| 1 | JMAP | Password or token | Fastest sync, and push |
| 2 | IMAP + SMTP | Password | Most hosting providers |
| 3 | Gmail, Google Workspace | App password over IMAP first, then OAuth with the user's own client id | A client id in "testing" signs out after 7 days |
| 4 | Microsoft 365 | OAuth through Graph with the user's own client id | Work accounts often need an administrator's consent |

A server that cannot speak TLS 1.3 is refused with an explanation.

## Design

Bright and quiet. The reference is direction 4, *Daylight*, in `spikes/inbox`: accounts on the left, new mail
grouped in cards, the message on the right, and the agent in its own card below it.

- **Groups**: Needs a reply, People, Updates, From your agent, Seen. A person can move a message to teach it.
- **Colour** means something: each account has one colour, on every message.
- **Type**: Instrument Sans, two weights. Light and dark are both designed, with WCAG AA contrast.
- **Motion** shows what changed. Archiving closes the gap, opening lifts the message, sending slides away and
  can be pulled back. Under 300 ms, can be interrupted, and never delays the next key press. Moving with the
  keyboard is not animated. The system's reduced-motion setting is respected.
- **Keyboard for everything**, with a command palette (`Ctrl+K`) that takes both commands and plain language.
- **Waiting, empty and failed** states say what is going on and what to do.

## Speed

Measured on an ordinary laptop with 100,000 messages in the store. A change that breaks a limit fails its check.

| What | Limit |
|---|---|
| Key press to changed screen (open, archive, move) | 50 ms typical, 100 ms at p95 |
| Search, first results | 50 ms typical, 150 ms at p95 |
| Scrolling | p95 within one 60 Hz frame plus 1 ms |
| Start to a usable inbox | 500 ms |
| New mail to screen, with push | 2 s |
| App memory with a plain-text message open | 200 MB |
| Daemon memory, five accounts | 150 MB |

The prototype scrolls 10,000 in-memory messages at 60 frames per second in 87 MB. The other limits are targets
and have not been measured.

## Phases

Each phase ends with something the owner can use.

1. **Read (test server).** Core, store, JMAP, daemon, command line, and the app with a real list, plain text
   and search. *Done when:* 100,000 generated messages meet the speed limits; killing the daemon 100 times
   during sync loses nothing; the app and the command line give the same answers.
2. **Act.** Archive, move, snooze, undo, folders, filters, drafts, sending with undo window, IMAP/SMTP, safe
   HTML. *Done when:* every action is undone correctly on the test server; the hostile HTML set causes no
   network traffic; nothing is sent twice when the process is killed while sending.
3. **First real account.** One account the owner names, read-only for a week, then with changes.
   *Done when:* a week without differences between client and server.
4. **Agents.** MCP server, tokens, access levels, approvals, audit, group undo, and the server daemon.
   *Done when:* every action passes the access test, and the injection set causes no action that leaves the
   machine without the owner.
5. **Built-in AI.** Groups that learn, ask your mail, summaries, drafts in your style, plain-language filters.
6. **Google and Microsoft**, then the remaining accounts, one at a time.
7. **macOS**, and a review of phones.

The TLS review runs alongside from phase 1, and must be finished before phase 3.

## Test seams

- **Action catalog** against a scripted server: catches wrong behaviour and access; not provider quirks.
- **Real test server** (JMAP and IMAP in a container): catches protocol mistakes; not Google or Microsoft.
- **Hostile sets** for HTML, malformed messages and injection.
- **Speed run** on generated mail.
- **Screenshots** of light and dark, looked at by a person.

## Risks

1. **Blood changes weekly.** We pin a version and upgrade on purpose. Our fixes live in `patches/` until they
   are released.
2. **Safe HTML** depends on the system's web view. It is being tested in a prototype before phase 2 is planned.
3. **Storage** is the largest unknown in the core, so phase 1 starts there.
4. **Google and Microsoft rules** can block an account whatever we build.
5. **Windows builds** need a linking step on Windows today.

## Open questions

1. May an agent send without the owner's click, and to whom?
2. The product's name.

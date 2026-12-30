# 7. An account on an IMAP server is kept in sync by the same steps as one on a JMAP server

Date: 2026-12-24. Status: accepted.

## Context

`sync` decides what to do from the store, and `Link` does it over the network ([ADR 2](0002-sync-and-daemon.md)). Until now
`Link` spoke only JMAP. `imap` could speak IMAP and had no connection ([ADR 6](0006-imap-and-smtp.md)). The two protocols see
mail differently. In JMAP a message has one id, wherever it is, and the account has one state. In IMAP a message has a number
in a folder, gets a new one when it is moved, and each folder has a state of its own.

## Decisions

**The jobs are the same.** `Job` and `Done` stay as they are, so the order of things, the owner's changes on top of the
server's state, the undo and the settling of lost answers are the same code for both. Only what is below `Link` is new.

### The connection

**It is in `net`, next to HTTP, and has the same checks.** `imaps://` checks the certificate and the name. `imap://` is only for
`127.0.0.1` and `::1`, written as numbers. There is one connection for each account. The bell and the stirring of the daemon
wake it at once, also while the server is listened to.

**What may be sent is a list inside `net`.** Each line that goes out is read there, and its command must be on the list for that
account:

| Account | Commands |
|---|---|
| Read-only | `CAPABILITY`, `AUTHENTICATE`, `LOGIN`, `ENABLE`, `LIST`, `EXAMINE`, `UNSELECT`, `NOOP`, `IDLE`, `LOGOUT`, `UID FETCH`, `UID SEARCH`, `GETQUOTAROOT` |
| Any other | The same, and `SELECT`, `CREATE`, `UID STORE`, `UID COPY`, `UID MOVE`, `UID EXPUNGE`, and `APPEND` since [ADR 9](0009-smtp-sending.md) |

So a read-only account cannot change anything, whatever the code above asks for, and no account can send `EXPUNGE`, `CLOSE`,
`DELETE` or `RENAME`. (Since [ADR 13](0013-labels.md) `RENAME` can be said, and `DELETE` to a server whose folders are labels, or once for a folder that the server has just said is empty.) A `FETCH` that would mark something as read is refused for everybody. Nothing with a literal
is sent: if the server says no to one, what we send as data is read as commands, and then a list of commands proves
nothing. The one exception is the message in an `APPEND`, which is let through only after the server has said yes. Names go in quotes, in UTF-8 where the server has agreed to that and else in the old coding.

What cannot be said without a literal is left out, and must not stop the rest:

- A folder whose name the server writes in raw UTF-8, or with a control character, without having agreed to UTF-8 is treated as one
  that cannot be opened. It is not shown here.
- A name or a password with letters outside ASCII works where the server has `AUTH=PLAIN`. Where it only has `LOGIN`, the owner is
  told that the password has letters that this server cannot be sent.

### What a message is called

**One id for each copy**: the folder, its UIDVALIDITY and the UID. The same mail in two folders is two messages here, each with
its own marks, because that is what the server has.

**No list shows the same mail twice.** A folder shows what is in it. Where a list goes across folders (a conversation, a search,
and how many messages a conversation has) copies of the same bytes in one account are shown as one, and the one in the inbox is
chosen, or else the one that came here first. So a mail that is in the inbox and in a folder with all mail is one line. We do not
join them into one message: the marks can differ, and moving one copy does not move the other.

**A message that is moved keeps its row here.** Undo, drafts and what is open in the window point at the row.

- When the server says where it went (COPYUID), the row gets the new id with the answer.
- When it does not, the change is treated as one whose answer was lost. The news shows that the old id is gone. A message that
  is gone is kept as *lost* until the news is read, and then looked for among the new ones by Message-ID, size and the time the
  server got it. It is the same only when exactly one lost message and one new one fit each other. Then the row gets that id, and
  nothing is fetched again. Otherwise it is gone, and the new one is a new message.

The same search finds mail that another program has moved, mail in a folder that was renamed, and mail in a folder with a new
UIDVALIDITY. A message without a Message-ID is never recognised.

### News

**Each folder has a moment that we know**: UIDVALIDITY, the next UID, the last change (MODSEQ) and how many messages there were.
All of them together are the account's state, which is saved with the news as in JMAP. A folder is opened with that:

| The server has | How we learn what changed |
|---|---|
| QRESYNC, and `caught_up` is true | It has told everything when the folder is open |
| CONDSTORE | It is asked for flags that changed since, and for what is new. If the number of messages does not add up, something is gone, and all UIDs are listed |
| Neither, or `caught_up` is false, or its last change is before ours | All flags are read and everything is compared |
| A new UIDVALIDITY | Everything known about that folder is lost, everything in it is new, and the search above joins what is certain |

**A message marked `\Deleted` counts as gone**, on every server. It is one that a program has removed and not cleaned up.

**IDLE is used on the inbox**, because that is where mail comes and there is one connection. The other folders are read every five
minutes. That is often enough for sent mail and for what other programs file, costs one question for each folder, and is much sooner
than the half hour after which a server may hang up on IDLE. They are also read when the owner asks for a sync, and after our own
changes to them. Without IDLE all of them are read every minute.

**When a message is lost, all folders are read before it counts as gone**, because it can be in any of them. That is when something
leaves the inbox, or a folder that was read, and we did not move it. It is one question for each folder, or all the marks in it on a
server without CONDSTORE. If more messages are lost meanwhile it is done again, and at most five times in a row, so somebody who deletes
a lot does not keep new mail away. The store decides this and not the news, because only the store knows whether a message that left a
folder is one that we moved ourselves.

### The first time

The state of each folder is noted. Then the newest 50 of the inbox are listed and fetched, then the rest of the inbox, and then the
other folders, each newest first. How far it has come is in the store, as for JMAP. What messages are (size, marks, envelope) is
asked for a group at a time. The small ones are fetched, and one of more than 1 MB is put last, so it does not hold up the others. It
is fetched in pieces of 4 MB, each with its own time limit.

### Folders

What a folder is for comes from SPECIAL-USE. Only when no folder of the server has a use, except the inbox, is it guessed from a
short list of names in English, Danish, German, French, Spanish, Swedish, Norwegian and Dutch, and only when exactly one folder
fits. **A guessed bin is not used as one**: it is an ordinary folder here, so nothing that deletes can choose it.

### Changes

**One group at a time**: marks with `UID STORE`, and only if nobody changed the message since we looked (UNCHANGEDSINCE) where the
server can do that. Then the move. If the connection is lost, all of them are settled by the news, as ADR 2 says.

**Moving uses the best way there is.** `UID MOVE`. Else copy, mark with `\Deleted`, and `UID EXPUNGE` those. Without that too, copy
and mark: here the message has moved, and other programs show it crossed out in the old folder until one of them cleans up. Plain
`EXPUNGE` would remove what others have marked, so it is never sent.

**A copy is not made twice.** If the program dies between copying and removing, the news shows a new message in the folder that the
change was going to. When exactly one fits, it is noted with the message, and the next try only removes the old one.

### Sending

This is not part of it. It is in [ADR 9](0009-smtp-sending.md).

## What the code taught us

- A message can come back. We moved one, the answer was lost, and somebody put it back before we looked. It has a new number in
  its old folder, so it looked like a move that never happened, and we did it again. A message that is found in the same folder under
  another number now counts as moved and put back, and stays there.
- The copy that we remember can point into a folder that has got new numbers since, or somebody can have removed it. A copy is
  forgotten as soon as the server does not have it. Otherwise the next try removes the last one there is.
- A refusal of what we wanted to say must be about one folder or one password, and not end the connection. At first one folder with
  an odd name kept a whole account from being read.
- We can know a message that the last news of a folder did not have: one that we moved there. When somebody deleted it before we read
  that folder again, no news told about it, because it was both new and gone. It stayed here for ever. The kill
  test found that, and only when the daemon lived longer between the kills. Now everything that we know with a number above the last
  known one is compared with what is there.
- When the store has another state than the one that was given last, it did not save the news. Then all folders are read again.

- At first only the folders that had to be read were read, so a message that another program moved out of the inbox was gone here,
  with its undo, until it came back as a new one within five minutes. The tests did not see it, because each of them began by reading
  all folders.

## Known limits

- A message without a Message-ID is never recognised. When the program dies between copying and removing it, or the answer to the
  copy is lost, the next try makes another copy. It is there twice, and never gone. On a server with MOVE this cannot happen. When
  such a message is moved and the answer is lost, it is a new message here: it is fetched again, and an undo does not reach it.
- A message that another program moves into the inbox is a new message here, when the inbox tells about it before the folder it came
  from has been read.
- When another program moves many messages while we look for them, a few can be new messages here, because we stop looking after five
  rounds.
- Two messages that look the same are not told apart. If both are moved while we do not look, both are new messages here.
- Without UIDPLUS and MOVE a message that was moved stays in the old folder with the mark `\Deleted`, until some program cleans up.
- Without CONDSTORE a mark that somebody else set after we last looked can be overwritten by a change of the same mark here.
- News from other folders than the inbox can take five minutes.
- Folders whose name cannot be sent, and passwords with letters outside ASCII on a server with only `LOGIN`: see above.
- `account add` tries an account in the same way as a sync does. For JMAP that also opens the stream of events, so it can take a
  little longer than before.
- The ways around a missing ability are tried only against the scripted server in `fake`. The real server in the tests can do
  everything.

## Numbers

Measured on 2026-12-24 against the test server in a container on the same computer: Linux x86_64, 4 cores, and busy with other work
all the time (a load of 28 to 65). So the times say little about a quiet computer, but both protocols were measured under the same
conditions. `OVER=imap scripts/server-test.sh` repeats it.

| What | IMAP | JMAP |
|---|---|---|
| First 50 threads can be shown, from the start of `account add` | 1.1 s | 1.1 and 1.3 s |
| 10,000 messages, 17.6 MB | 28 s, 351 per second | 28 and 32 s, 355 and 313 per second |
| Most memory in the daemon | 48 MB | 49 MB |
| Archived on the server, seen here (20 times) | typically 66 ms, at worst 225 ms | typically 234 ms, at worst 457 ms |
| Archived here, seen on the server (20 times) | typically 38 ms, at worst 140 ms | typically 39 ms, at worst 148 ms |

JMAP is as fast as it was: the program from before this, a moment earlier, took 1.3 s and 31 s, and 50 MB.

The kill test over IMAP, with the newest code, `KILLS=200` and `LONGEST=2600`. Both sides made changes meanwhile, and afterwards every
message was compared byte for byte, with folders and marks:

| `SEED` | Kills | With changes left to send | Messages compared | Changes confirmed | Differences |
|---|---|---|---|---|---|
| 1 | 200 | 199 | 15,303 | 1,573 | 0 |
| 2 | 200 | 190 | 16,181 | 1,783 | 0 |
| 3 | 200 | 185 | 15,237 | 2,389 | 0 |
| 4 | 200 | 189 | 14,651 | 2,561 | 0 |
| 5 | 200 | 194 | 11,802 | 1,644 | 0 |
| 6 | 200 | 194 | 11,669 | 1,564 | 0 |

With JMAP and `SEED=1` there was no difference either.

The same code was tried again on the same day on another computer (6 cores, a load of 3 to 7): 150 kills over IMAP with `SEED=7`, 20,252
messages and 2,287 confirmed changes, and 150 over JMAP with `SEED=2`, 20,836 messages and 4,200 confirmed changes. There was no
difference in either. While those two ran, 10,000 messages came over IMAP in 31 s, the first 50 threads could be shown after 0.8 s, and
the daemon used 48 MB at most.

In all of these runs every kill, with both protocols, came while there was still mail to fetch. So the test was changed: in the last
third of the kills the daemon has first come to rest, and in every second one of those only this side makes changes. On the second
computer, with `LONGEST=1500`, three runs at a time and a load of about 25:

| Protocol | `SEED` | Kills | With changes left to send | At rest first, and nothing to fetch | Messages compared | Changes confirmed | Differences |
|---|---|---|---|---|---|---|---|
| IMAP | 1 | 150 | 128 | 24 | 8,417 | 1,060 | 0 |
| IMAP | 2 | 150 | 138 | 22 | 8,361 | 956 | 0 |
| IMAP | 3 | 150 | 139 | 23 | 8,848 | 1,355 | 0 |
| JMAP | 1 | 100 | 82 | 24 | 7,134 | 711 | 0 |

These runs also have the search in all folders for a lost message. It costs a little when something is archived on the server: on that
computer it is typically seen here after 91 and 112 ms, and it was 68 and 77 ms before (20 times each, two runs of each).

# 13. On a server with labels, a message is one message in several folders

Date: 2026-12-24. Status: accepted. It has been tried only with our own scripted server, and not yet with a real Gmail account.

## Context

Gmail speaks IMAP, but a folder there is a label, and a message with three labels is one message that is seen in four folders:
All Mail and the three. [ADR 7](0007-imap-sync.md) gives each copy in each folder an id of its own. On Gmail that would fetch
everything two or three times, count unread mail wrongly, and make "archive" a move between folders, which is not what it is there.

Gmail says `X-GM-EXT-1` when it can tell more: the id of a message (`X-GM-MSGID`), its thread (`X-GM-THRID`) and its labels
(`X-GM-LABELS`), which can also be changed. The store has always been able to keep a message in several folders, because JMAP can
([ADR 2](0002-sync-and-daemon.md)). So the way out is to make this look like JMAP and not like IMAP.

## Decisions

**It is chosen by what the server says.** A server with `X-GM-EXT-1` is a *server with labels*, whatever its address. `Link` then
answers the same jobs in another way (`sync/labels.blood`), and the rest of `sync` does not know. The store knows by a mark on the
account, `servers.labels`, because what the owner does with a message means something else there.

### Reading

**Three folders have every message once**: the ones that the server marks as `\All`, `\Junk` and `\Trash`. Only those are read. The
names are never looked at, because they are translated. A message is called `gm/` and its id at the server, and keeps that
wherever it goes. So a message that is moved is never lost and looked for, as in ADR 7.

**All three must be there.** The owner can hide each from IMAP in the settings at Gmail. Then all the mail in it would look
deleted. So nothing is read and nothing is changed until they are shown, and the account says which setting it is. A label that is
hidden is another matter: the message is still in All Mail, and the label is not shown here. It is not touched, because only what
is different is sent. The setting that shows only the newest 1000, 2000, 5000 or 10,000 messages of a folder is seen by the number.
Then older messages that leave the folder stay here.

**What each number is** (which UID has which id) is read once when the program starts, for all three folders, and is kept in memory.
It is about 45 bytes for each message. With that, what leaves a folder is found by asking for the list of UIDs, which is short, and a
message is gone only when none of the three has it. Before that is believed, All Mail is looked at once more, because a message can
be moved back while the others are read.

**What is different** is asked for with `CHANGEDSINCE`. We do not know that a label always counts as a change, and Google does not
say it. So the labels of the newest messages (the last 500 UIDs, which are fewer messages when some have gone) are also read each time all folders would be read in ADR 7 (every five minutes),
and those of all messages every six hours, when a folder has come, gone or got another name, and when the server cannot say what has
changed. The server is listened to in All Mail, where every message comes that is not spam.

**Labels are folders**, with `/` between the levels. `[Gmail]/`, or what it is called, is left out of the names of the folders that
the server marks, and the folder for starred mail is not shown, because a star is a mark on the message. A message in All Mail is
in that folder and in those of its labels. One in the bin or in spam is only there. All Mail has the role of the archive.

### Changing

| What the owner does | What is sent |
|---|---|
| Archive | `\Inbox` is taken away, and nothing else |
| Move to a folder | The label is put on. `\Inbox` is taken away, and the label of the folder it is moved from when that is said |
| Move to the inbox | `\Inbox` is put on |
| Put a label on, or take it off | That label. One that is not there is made |
| Move to the bin, or to spam | The message is moved to that folder |
| Out of the bin or spam | It is moved to All Mail, and gets its labels |
| Read, star | `\Seen`, `\Flagged` |
| Important | A label like the others: `\Important` |

**Only the difference is sent**: `+X-GM-LABELS` and `-X-GM-LABELS`. A label that another program puts on meanwhile stays. The store
treats waiting changes in the same way: they are laid on top of what the server says as differences, and not as a list of folders.
When another program has thrown the message out meanwhile, or called it spam, it stays there, and only read and star are sent.
Doing one of them twice does no harm, so a lost answer is settled as with JMAP.

**Undo gives back the labels that were there.** For a message that comes out of the bin, those that are too many are taken off again.
Nobody can put a message in the folders for sent mail or drafts, or take it out of them. The server decides that.

**Labels can be made, given another name and removed** (`make-label`, `rename-label`, `remove-label`). It is only for the owner's own
labels. `net` has `DELETE` on its list only for a connection where the server has said `X-GM-EXT-1`. A label that is removed cannot be put
back with undo, and undo of something older then says that the folder is gone. An agent needs the level *organise* for all three.

**The same three do it to folders that are not labels** (since 2026-12-30), over IMAP and JMAP. There a folder has mail that is nowhere
else, and `DELETE` on an IMAP server deletes it. So:

- A folder is removed only when it is empty and has no folder in it. That is looked at here first, and what was moved out of it is sent before.
- Over IMAP the server is asked right before: the folder is opened, and there must be nothing in it, also not something that is marked as
  deleted. Only then `net` lets one `DELETE` through, and only as the very next line. A message that another program puts there between
  those two answers would be lost. IMAP has no way to say "only if it is empty", so that moment cannot be taken away.
- Over JMAP it can be said (`onDestroyRemoveEmails: false`), so there is no such moment.
- A folder is made only in one that is there. One that gets a new place waits until that place has its own new name.
- Over JMAP a folder keeps its id. Over IMAP the mail in a folder with a new name is found again by what it is, as in
  [ADR 7](0007-imap-sync.md), and not fetched again.
- An account without a server has it done here at once, and an account that is read-only not at all.

### Threads

The thread is the one the server says. It is kept in the same table as the ids of messages, under a word that no Message-ID can be,
and Message-ID, In-Reply-To and References are not used in that account. Other accounts are as before.

### Sent mail

Gmail puts what it sends in the folder for sent mail itself. We never add a copy. After sending we look for the Message-ID among the
newest in All Mail, as in [ADR 9](0009-smtp-sending.md). When it is not there after some tries, the owner is told that there is no
copy, and none is made.

### Limits

Google says 2500 MB a day down, 500 MB a day up over IMAP, and 15 connections at a time, for all programs together. We use one connection
for reading, and one for sending while something is sent. When 2000 MB have come within a day, no more messages are fetched until it
is over. News and changes go on. It is counted in memory, so a program that is started again begins at 0. When the server says that
there are too many connections or that a limit is reached, we wait 15 minutes, which is not the same as a wrong password, and the
account says so. Google gives no time in what it says; a limit for a day can take up to 24 hours to end.

## Considered and rejected

- **Reading each label as a folder**, and joining the copies. It fetches the same more than once, and has to guess which copies are one.
- **Google's own API.** It has a good list of changes, but needs another client, is not IMAP, and gives nothing for Microsoft.
- **Replacing the labels** (`X-GM-LABELS` without `+` or `-`). It would take away what another program had just put on.

## Consequences

- The first start on a large account reads the ids of everything, and so does each later start.
- A label that another program puts on an old message can take up to six hours to come here, if the server does not count it as a change.
- A message can be in the inbox and in spam for the server for a moment. Here it is in the folder that was read last.

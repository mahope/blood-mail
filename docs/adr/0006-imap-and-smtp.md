# 6. IMAP, SMTP and new messages are bytes in and bytes out

Date: 2026-12-24. Status: accepted.

## Context

JMAP is spoken by few servers. Everybody else's mail is read with IMAP and sent with SMTP, and a message must be written
before it can be sent. Both protocols are old, servers differ, and what comes from the other end is hostile until the
opposite is shown. The network, the clock and the store have their own places ([ADR 2](0002-sync-and-daemon.md)).

## Decisions

**Three pure packages.** `imap` and `smtp` are state machines: `feed` takes bytes, `next` gives what has happened, and
`take_out` gives what to send. `compose` turns fields into the bytes of a message. None of them has a socket, a clock,
randomness or a file. Time, ids and host names are passed in. So a whole conversation is a test without a server, and it
can be cut at every byte: the tests do that and demand the same result.

**What a server lacks is a value, not a surprise.** `Session.missing` lists it. A command that needs it is refused
before anything is sent, and says which ability is missing. Where there is another way, the package takes it or names
it: `move_way` says whether to move, to copy and remove, or to copy and only mark.

### IMAP

**One command at a time.** Sending several at once is faster, but then an answer can be about either. With one,
everything that comes belongs to a known question, or is news.

**An answer that was not asked for ends the connection.** That is a finished command that was not sent, or a go-ahead
for nothing. News about the folder is always taken. Bytes of a message are kept only for a UID that was asked for.

**A line that cannot be read is passed over, unless it has a literal in it.** If a literal lies about its size, what
follows may be a piece of somebody's mail that looks like an answer. Nothing after that can be believed, so the
connection ends.

**Memory follows what has come, not what is promised.** A literal of 100 MB is a number until the bytes are there.
Lines, literals, levels, parts, people and ranges have limits in `imap/limits.blood`. Ranges are never written out, so
`1:4294967295` is two numbers.

**Text from outside is quoted, sent as a literal, or refused.** Nothing is ever put in a command as it is. A folder name
that the server gave is sent back byte for byte, also when it cannot be read. A name that a person gives may not have
control characters.

**A new UIDVALIDITY makes everything known worthless.** If it comes while the folder is open, the folder counts as
closed. If it comes when the folder is opened, `caught_up` is false, and what the server tells about old UIDs is thrown
away.

**`caught_up` is true only when nothing can be missing.** The server must name the same UIDVALIDITY, and a last change
that is not before ours: a folder that was restored can remember less than we do, or nothing. Anything that was thrown
away or could not be read while the folder was opened also makes it false. Comparing once too often costs time. Once too
seldom leaves mail that is gone.

**Nothing is removed that was not named.** Without UIDPLUS there is only a command that removes whatever anybody has
marked. It is not used.

**A large message waits for the server's yes**, also where it takes literals without being asked. Otherwise all of it is
sent before the server can say that the mailbox is full.

**Only encrypted from the first byte.** There is no STARTTLS for IMAP here. Port 993 is there wherever it matters.

### SMTP

**A message has three fates: sent, not sent, and unknown.** The last line of a message, the single dot, is a piece of
its own from `take_out`. Until it has been handed out, the server cannot have the message, and a lost connection means
that it is not sent. From then on only a real answer tells. If the connection is lost, the server hangs up with 421, or
it says something that is not an answer, the fate is unknown. An unknown message is never sent again by itself: twice is
worse than asking.

**Each recipient has an answer.** The message goes to those who are accepted, and the others are named. The caller can
ask for all or nobody.

**With STARTTLS, nothing said in the open counts.** Before encryption we send only our greeting and the wish to encrypt.
If more bytes than the answer have come before encryption begins, somebody may have put them there, and the connection
ends. What the server can do is asked again afterwards. If it does not offer encryption, nothing is sent.

**MAIL and RCPT go together where the server allows it, and DATA never does.** Then the text is not sent when all
recipients were refused. An answer that comes before its question ends the connection.

**A message that a server could read as two is not sent.** Every line must end with CR LF, with no such byte alone, no
0, and at most 998 bytes. Dots at the start of a line are doubled here, and nowhere else.

### Writing a message

**Always 7 bits.** `compose` does not write bytes above 127, so the same message can go to any server, and nothing on
the way changes it. `smtp` still handles 8 bits, for a message that comes from somewhere else.

**The hidden recipients are not in the message at all.** `Mail` has no such field. They are given to `smtp`, beside the
bytes, so no mistake here can show them.

**No field can make a header.** Subjects and names are cleaned and encoded, addresses and ids are checked, and file
names lose their control characters. Tests put line breaks in all of them, and read the result back.

**The text is the message, and HTML is made of it.** Plain text is always there, as `format=flowed`. The HTML version
knows bold, italic, links, lists, code and quotes. All else is text, so HTML in it is shown and not run. Links lead only
to `http`, `https` and `mailto`. Pictures are shown only when they come with the message: one from the network would
tell the sender when it is read.

**An answer to one person goes to one person.** Many lists set Reply-To to the list. When Reply-To is the address in
List-Post, "reply" goes to the author, "reply to all" also to the list, and there is a third choice for the list alone.
Any other Reply-To is respected. None of the owner's addresses is a recipient, unless there is nobody else.

## What a real server taught us

`scripts/imap-test.sh` runs the three packages against a server in a container. It found three things that invented
conversations had not:

- The server refuses `EHLO localhost`. An address in brackets, `[127.0.0.1]`, is accepted, and says as little.
- It never finds a message by Message-ID, and answers that there is none. So a search that finds nothing is no proof. To
  learn whether a message is there, read the envelopes of the new UIDs.
- It gives a file name with special letters twice under the same name: once in ASCII, and once in full. The full one is
  used.

## Known limits

- How the rest of the program uses `imap` is in [ADR 7](0007-imap-sync.md), and `smtp` in [ADR 9](0009-smtp-sending.md).
  There a message to add to a folder always waits for the server's yes, also a small one.
- OBJECTID is not read. Gmail's own words for messages, threads and labels are, since [ADR 13](0013-labels.md).
- What a folder is for comes here only from a server with SPECIAL-USE. When there is none, `sync` guesses from the name.
- Folders can be made. They are renamed and removed only where they are labels ([ADR 13](0013-labels.md)).
- Compression, and signing in with SCRAM or certificates, are not there. Passwords go as they are, inside the
  encryption.
- `compose` refuses an address with letters outside ASCII. `smtp` can send to one, where the server has SMTPUTF8.
- The real server can do everything, so ways around a missing ability are tried only in invented conversations.

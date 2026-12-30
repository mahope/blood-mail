# 18. A time is a moment that was chosen once, and nothing happens because a clock was wrong

Date: 2026-12-25. Status: accepted.

## Context

Snoozing a thread and sending a message later both mean: do this at a time that a person said in words. Between the words and that time a
computer sleeps, a program is closed, a clock is set, and summer time starts or ends. For a snoozed thread a mistake is a nuisance. For a
message it is a letter that leaves on the wrong day, or never, or twice.

## Decisions

### Words become a moment once, and the moment is what is kept

`core.when` reads the words. It gets the time now, and a way to ask how far the clock on the wall is from UTC at a given moment. It has no clock
and no list of time zones of its own. What it gives is a number of seconds since 1970 in UTC, and that number is what the store has. So
moving to another time zone afterwards changes nothing: what was to happen at nine in Copenhagen happens at that moment, whatever the clock
on the wall says where the computer is then.

**What was understood is said in words before it is used**, always with the weekday, the date and the hour: "Friday 8 January 2027 at
09:00". What is not understood is refused, and so is a time that has gone. These are the rules, so that nothing is a guess:

| Words | Means |
|---|---|
| A day without an hour | 08:00 that day |
| A weekday | The first one whose hour has not gone, today included |
| A day and a month without a year | This year. When that has gone, next year, but only if that is less than half a year away |
| `3/4` | The day first, always |
| "next friday" | Refused: people do not agree on which one that is |
| "9" alone | Refused: it can be a day or an hour |
| "in 2 hours" | That much from now. "in 2 days" is a day, so 08:00 |

**When summer time starts, an hour is missing.** A time in it is refused, with the reason. **When it ends, an hour comes twice.** Then it is
the first of them.

The words and the use of them are two steps for a program too. `read-time` takes the words and how many minutes from UTC the reader is, and
answers with a moment and what it understood. The actions that need a time take only the moment, a number. An agent does not see
the clock on the owner's wall, so it says itself which one it means.

`read-time` has one offset and not a whole zone. When summer time starts or ends between now and the time, the caller has to give the offset
that will be right then. The window and the command line ask the system for it at each moment, and have no such fault.

### Who looks at the clock

The daemon does, and nobody else. It looks at the clock on the wall at least every 30 seconds while something waits for a time. It never
sleeps until the time itself: a clock that counts how long the program has run stands still while a computer sleeps, so an
hour that was left at noon would still be left at five.

| What happened | A snoozed thread | A message to be sent |
|---|---|---|
| The computer slept, or the program was closed | It is back when the program looks again | It leaves if it is less than 12 hours late. Otherwise it is a draft again, with a notice |
| The clock was set back | What is back stays back. What sleeps waits for the same moment | It waits for the same moment. What has begun to leave goes on |
| The clock was set forward | It comes back too early | It leaves too early, but never when the clock jumped more than 12 hours past it |
| Summer time started or ended | Nothing: the moment is in UTC | Nothing |

The last line but one is a fault that we cannot find: a program cannot know that the clock of its computer is wrong.

### Snoozing is a note beside the thread

A snoozed thread is a row in `snoozes`: the thread, the moment, and why it is or is not away. No message is moved and no flag is set, and the
queue of changes for the server has nothing in it. So it works for an account that is read-only, and other programs do not see it.

- **The list leaves the thread out** as long as the row says it is asleep. When its time has come, or a message comes in that is not the owner's
  own, the row says that instead, with a place at the top of the list. The message keeps its own date. Search and the folders outside
  the inbox show the thread all the time.
- **Archiving a thread that came back** ends it. The row goes when nothing of the thread is in an inbox any more.
- **Undo puts the row back as it was**, only when nobody has changed it since. When somebody else has written in the thread after the change, undo leaves it in the
  inbox: putting it away again would hide a message that nobody has seen. So does an unread message that had come to its server before the change and was fetched after
  it, while this computer was without a connection, when nobody else has written anything newer in the thread. Such a message also brings a snoozed thread back. Which is newer
  is told by the dates that the senders gave, so one whose clock is hours slow can stay away until the time that was chosen; it is counted under Snoozed and found by the search. An agent's snoozes count as changes, and so does putting threads back: they can be undone as
  a group, and too many pause it.
- **A message in the inbox that says it is from the owner does not bring a thread back.** A list, and some servers, give the owner a copy of what the owner wrote. This is not how the
  lists of who waits do it, further down, where such a message would take a thread off a list for good. Here somebody who uses the owner's address can only be overlooked until the time that was chosen, and the message can be seen in the
  list of what is snoozed and in a search meanwhile.

What this costs: a thread that is snoozed here is in the inbox everywhere else. A keyword on the server could tell other computers with this
program, and is left for later.

### A message that leaves later is an ordinary message with a time

There is one queue for what is sent ([ADR 5](0005-sending.md)), and this is a column in it: `posts.at`, the moment that was chosen, or 0. Every rule there
holds, because it is the same code: each step is in the store before it is taken, only the approved version leaves, and nothing that a server may have sent is
sent again.

- **The message is made when it is approved**, byte for byte, with the chosen time as its date. What the draft says after that changes nothing, because there is no draft
  to write in until it is taken back.
- **It stands still until its time.** Nothing of it is on the server before that, not even as a draft. The account counts as up to date meanwhile.
- **Taking it back** is the undo that there is, at any time until the server is asked to send it. Opening it does the same. At the moment that it leaves
  either the undo or the sending is first in the store, and the other one hears about it.
- **12 hours is the most that it can be late**, whatever the reason: the program was closed, or the server was away. Then it is a draft again with a notice.
  This is not done with one that a server has been asked to send. What becomes of that is found out first.
- **The server is never asked to hold it**, though some can (FUTURERELEASE, in JMAP and in SMTP). Then it could not be taken back in the same way
  everywhere, and the owner would have to know which kind of server it is.
- **It needs what sending needs.** For an agent that is both permissions of [ADR 8](0008-agents.md) and its limits.

What this costs: something has to run at that time. The window says so before the time is chosen, and the command line after.

`scripts/server-test.sh later` sends 300 messages through a real server, about two minutes ahead, and kills the program from before the first one leaves until all have.
On 2026-12-25, when it was one minute:

| Over | Kills | Before the first left | Came once to both people | Came twice | Came too early | Nobody can know |
|---|---|---|---|---|---|---|
| JMAP | 206 | 17 | 300 | 0 | 0 | 0 |
| IMAP and SMTP | 195 | 18 | 281 | 0 | 0 | 19, of which 9 came |

The last column is the short moment in SMTP that [ADR 9](0009-smtp-sending.md) is about. The owner is told about each of them.

### Who waits for whom is worked out when a message comes in, from its headers

Each message that a person wrote gets a row when it is stored, in `letters`: it is from the owner, it asks the owner, or it is from somebody else to others. The newest row in a thread
says who is to write next. No server is told and nothing is fetched for it. The text is only read for thanks, and for what goes first.

- **What a machine sent gets no row**, so it changes nothing: a newsletter does not ask, and "I am away until Monday" is not an answer. It is a machine when it says so
  (`List-Id`, `List-Unsubscribe`, `Auto-Submitted`, `Precedence`, an empty `Return-Path`, a report about delivery), when the subject starts as automatic answers do, or when
  nobody reads the address it is from.
- **Other signs count only in a message that answers nothing**, from somebody the owner has never written to: the address of a desk (`orders@`, `billing@`, `faktura@`, but not
  `info@` or `support@`), a field that a service for shops writes, and a page of four tables or more with a picture from the net. A person at such a desk who answers is a
  person. In doubt it is a person: one that is missing is worse than one too many (`core/machine.blood`).
- **An answer that only says thanks** asks for nothing.
- **An answer from another account of the owner is an answer.** It names the message that it answers, and that name is looked up in the other accounts. Who sees only some accounts
  is told only what those say.
- **What asks for something is first**, by a question mark or words such as "let me know" and "kan du". It is a guess, so nothing is hidden by it.
- **When these rules change, the mail from the last 60 days is looked at again**, a little at a time. What the owner has said about a thread stays.
- **It asks the owner** when an address of the account is in `To`, with at most four others. A copy does not ask.
- **Only what is in the sent mail is from the owner.** Anybody can write the owner's address in `From`.
- **What the owner has put away is not on the lists**: a snoozed thread, one in the trash, and one with an answer that waits to be sent. Junk was never there. After 60 days nobody
  waits any more.
- **"Needs no answer"** is about the messages that are there. The next one begins again. It is one change to undo.
- **To be told when nobody answers** is a part of the draft, so it is still there when a message is taken back. When the message is sent it becomes a row with a moment. It
  goes away when a person writes in the thread after that, or when the thread needs no answer. The letter that the owner has just answered is not an answer. One that is dated up to ten
  minutes before the message, because a clock is wrong, is an answer only when it names the message. Otherwise there is one notice, which names no person and no subject. **It is not given before the account has
  been fetched after that moment**: the answer can have come while the program was closed. An agent cannot set it.

What this costs: it is wrong when the headers do not say enough. `gen/talks.blood` invents 1000 threads of 21 kinds, and for each it is known who is to write next. A test counts the wrong ones:

| Kind | Of 1000 | Wrong | What it says |
|---|---|---|---|
| An automatic answer that does not say it is one | 10 | 10 | You owe an answer, and they do |
| A person writes to an address of the owner that the program does not know | 10 | 10 | Nothing |
| The 19 other kinds | 980 | 0 | |

So 300 of the 310 threads under "You owe an answer" belong there, and 10 are missing. Before the signs above it was 300 of 370. All 180 under "They owe you" do, and 10 are missing. We chose the kinds and how many
there are of each, so this says which mistakes are made and not how often they are in a real mailbox.

To work out both lists takes 4.5 ms (half of the runs, 6.3 ms at most in 95 of 100) in a store with 31,000 messages, 1,000 threads of them from the last weeks.

# 5. Nothing is sent twice, and nobody is told that something was sent when it was not

Date: 2026-12-24. Status: accepted.

## Context

To send a message, a program asks a server and waits for the answer. When the answer is lost, or the program dies, it cannot
know whether the message was sent. A client that then tries again sends some messages twice. One that does not try again
loses some without a word. Both are worse than any other fault a mail client can have, so this had to be right from the start.

## Decisions

**What the owner approved is what is sent.** The bytes of the message are made once, in the moment the owner sends the draft,
and kept in the store. The draft goes away in the same step, so a message is a draft or on its way, never both.

**It waits for ten seconds first**, and can be taken back. The owner can choose 5, 20 or 30 instead in the window. An agent cannot. `undo` puts the draft back as it was. **When the window is
closed before that**, it asks: send it now, keep it as a draft, or do not close. It asks the store what is on its way, so a message from another window or from the command line
is in the question too. It says how many seconds are left, and closes by itself when they are gone. Sent now, it has at most
20 seconds. What does not get away is sent the next time. **When the system ends the program without asking**, nothing is hurried. When the program starts after the message was to leave, it is a
draft again, and a notice says so: nobody would see it go days later. A message that had already been tried, or that the owner said could go, is still sent. What an agent sent is a draft again in the same way, and all of it is in the log.
What was sent from the command line while no daemon ran leaves with the next daemon, and can be taken back for ten seconds from then.
What an agent sent becomes a draft instead ([ADR 8](0008-agents.md)).

**The message is put on the server as a draft, and then the server is asked to send that draft.** The first can be done over
again, because the copy can be found: it has a `Message-ID` that no other message has. The second is asked for once. Each
step is written in the store before it is taken, so a program that dies knows afterwards what it does not know:

| Step | When the answer is lost |
|---|---|
| Put the copy there | Look for it, and put it there only if it is missing |
| Send it | Ask the server what became of it |
| Move the copy to sent mail | Look at it, and move it if it has not been moved |

**A message is sent again only when it is certain that nobody got it.** If the server says that it was never asked, it can
still be busy with it, so it is asked four times over 15 seconds. Then the copy is deleted, so that it can never be sent
from there, and the server is asked for another 15 seconds, because it can have read the copy just before. Only after that
does the message go back in line, and only if that answer can be believed. The answers are counted, and not the time on the clock, because a clock can be set. When
the server cannot say, the draft comes back, and the owner is told what is known. The program does not guess, and it never says that a
message was not sent because it is not in sent mail.

**That a server does not know of a message is no proof when it forgets.** RFC 8621 lets a server forget what it has sent, at once or
after some time, and then it says the same as one that was never asked. So when it says so after the copy is gone, it is also asked for the oldest that it
remembers sending, whatever that was. It is believed only when one of those is `final`, has a `sendAt` from before this message can have left, and waits for
nobody. A server may only forget a message when it is done with it, and `final` alone does not say that: it says that somebody has got it, and one that still
waits for somebody else is kept for as long as that takes. A server that forgets in the order that it was done with them, and still has something
that was done before this message was sent, would have this one too. What is about to leave, was canceled, is newer, or has a time that cannot
be read, is no proof. Neither is one that says nothing about those it was for. Without a proof the message is not sent again. The draft comes back, and the
owner is told that it can have been sent although it is not in sent mail, because the copy was taken away. Only the last answer counts, so a
program that dies has nothing to remember.

This message can have left when the owner sent it, or, when a time was chosen, at that time. The later of the two counts, because it is held here
until then. So what was sent in between is a proof too.

Those that can be a proof are asked for by status and time. A server that cannot choose, or that finds none, is asked for the ten oldest of all,
once. With more than ten that prove nothing before the first that does, the owner has to decide.

The price is paid by an account that has not sent anything before, or whose server keeps nothing, never says who has got a message, or says `queued` for
ever: when just that answer is lost, the owner has to decide, also when the message was not sent.

**A question that never gets an answer does not hold a message for ever.** A server can fail, or say that we must wait, each time it is
asked what it did. When that has gone wrong 13 times in a row, which takes more than twenty minutes, it is given up to find out. Before
the copy is taken away, the lost answer to sending is the first of the 13, unless the program died before it could write that down.
Nothing is sent or deleted because it is given up, and what the owner hears depends on how far it came:

- The copy has not been taken away: the draft comes back, and the owner is told to look in sent mail. That it is
  not there proves nothing, and the copy can be left among the drafts on the server. The owner is told both.
- The server has said yes to sending it: that is believed, and it counts as sent.
- The copy could not be taken away: the draft comes back, and the owner is told that it can still be sent from there, and to
  delete that copy.
- The copy is gone, because we took it away or somebody else did: the draft comes back, and the owner is told that it can have been sent although it is not in sent mail.

When the copy is to be taken away, or is gone, and the server says that it could not do that or could not answer, it is given up the
ninth time. The times are counted in the store, so a new program goes on from there. A server that cannot be reached is not counted, and
neither is a program that is told to stop.

**Told to stop is not a lost answer.** When the program is told to stop before a single byte of the question was sent, that is written down,
and the next one asks the server to send it without finding out anything first.

A server that only fails, and can be believed, gets five such rounds with more and more time between them, about five minutes in all. Then the draft
comes back too.

**Yes is written down.** When a server says yes, that is saved before anything else, and the message is never sent
again unless the server says that nobody got it. A server is allowed to forget what it has sent.

**What is sent is never less than what was shown.** A message that is passed on takes its files and its text from the
original, and so does an answer that quotes. If the original is deleted before the draft is sent, the draft is a new version, and the version that the owner saw
can no longer be sent. The window shows the draft without them, and the owner decides. If the window is closed by then, the
owner is told the next time it opens.

**One message never holds up the others.** Each has its own time for the next try, and one that keeps failing goes last. So
does one that the server says it has no time for, because that can be about the size of that message.

**Yes to sending is not yes to everybody.** A server can take a message and refuse each person it is for in the same answer.
Stalwart does that when more than 25 messages an hour go to one person. So the program always reads what the server
says about each of them:

- Nobody got it, and the server says "later": it is tried again every five minutes. The account says why, and it can be
  taken back meanwhile.
- Nobody got it, and the server says "no": the draft comes back, with what the server said.
- Some of them got it: it is not sent again. The owner is told who did not.
- The server lists more tries than it says something about: somebody can have got it, so it is not sent again. The owner is told who
  the server said no to, and that it is not sure.

The owner is told in different words that a message was not sent, that it was sent but not to everybody, and that nobody
knows. The first words decide whether the owner sends it again.

**A draft that can have been sent says so itself**, and not only the notice, which goes away when it has been read. When nobody knows, the
draft is marked. It says so in the list of drafts and where it is open, and in JSON it has `"sent":"unknown"`, which agents read too. Nobody sends such
a draft without choosing it: `send-draft`, `send-later` and a yes to `answer-request` are refused until the call has `again`. The check is in `actions.run`, so it is the same for
the window, the command line and agents. The log says `refused`, and nothing about the message. In the window it is a button and
a key of its own ([ADR 16](0016-check-before-sending.md)), and on the command line `--again`. For an agent the choice comes after everything that [ADR 8](0008-agents.md)
asks for, and gives it nothing more.

The mark stays as long as the draft does:

- Changing the text, the recipients or the account does not take it away, because the first message can have arrived all the same.
- Sending it once more and taking that back, or hearing no from the server, does not either. That says nothing about the first time.
- A draft that is deleted has it still when it is put back. After 30 days both are gone.
- When it is known to be sent, the draft is gone, and the mark with it.
- There is no way to copy a draft. Somebody who writes the same text in a new draft has a new message without the mark.

It is a row among what was done with the draft, with the action `sent-unknown`, done already and without any text. The number of the newest one is `sent_number` in
JSON, so that the window can say which time a choice is about. So the store has no new format. An older
version finds nothing in the row that it uses, and sends the draft as it always did.

The version of the protocol stays at 6. The finding `maybe-sent`, `sent_number` and `again` in a call are new in it, and a program that speaks 6 without them would
not understand all of it. But no version that has been released speaks 6: 0.1.3 speaks 5, and two programs with different numbers say so at once instead of going on.

**An account that is made read-only sends nothing more.** What waited there is a draft again. What the server had already been
asked to send is still asked about, because that changes nothing. When there is a copy that has to be taken away first, that is
not possible any more, so the draft comes back, and the owner is told about the copy. An account cannot be removed while a message waits in it.

**Recipients that are hidden stay hidden.** Those in `Bcc` are only told to the server beside the message. They are not in the
message, also not in the copy in sent mail. The draft here had them, and the store forgets that when the message is sent.

**The time is written in UTC**, so the time zone does not say where the owner is.

**An agent sends by the same way**, when the owner has opened the account for it, and within limits
([ADR 8](0008-agents.md)).

## What we learned

- The first version looked for its copy with a search for the `Message-ID`. Stalwart did not find a message that had
  just been put there, not even after five seconds, so some messages were in sent mail twice. Now the newest
  messages in the folder are read, which takes a few milliseconds. The search is only used when it is not among them. What it finds is
  read too, and it is ours only when the `Message-ID` is. That it finds nothing is no proof, so a copy can still be there twice when
  many others came to the folder meanwhile and the server is behind. The same goes when the step has failed four times, because then the server is not asked to
  search any more: one copy too many is better than a message that never leaves.
- The first version kept in memory how long it had waited. A program that was killed every second then waited forever.
  That time is in the store now.
- Our scripted server did none of this. A test against a real server that kills the program over and over found all three.
- A review found what neither of them did, because both were written by those who wrote the code. The wait after a lost
  answer was counted from before the question, which can itself take a minute, so there was no wait at all. A server that
  forgets got the message over and over. A server that said no to moving a copy was believed to have moved it.
- What was done about the server that forgets was only enough when it had said yes, or had moved the copy to sent mail. When the answer
  was lost, and the copy was still a draft, everybody got the message once more in each round.

## How it is tested

`sync/outward_tests.blood` has a server where a third of all requests go wrong, in different ways, and a program that dies
at any moment. Another forgets what it sends, and there the program is killed at each step in turn. `scripts/server-test.sh send` sends 200 messages through a real server while the program is killed
again and again, and counts what each of two people got, one of them hidden, and what is in sent mail.

## What is left out

- A draft that came back before drafts were marked has no mark, and neither has one that comes back because the owner goes to an older version. What
  waited to be sent in the copy has only a notice. What was still a draft in it, and was sent since, has nothing: `mail update back copy` says so before
  anything is changed.
- A server that keeps no list of what it was asked to send cannot say what became of a lost answer. Then the owner has to look.
- One hole cannot be closed from here: a server that remembers older messages and has lost just this one, after a crash or when it was set
  back to a copy from before. If it had sent the message, and the answer was lost too, everybody gets it twice. The same goes for a server
  that answers wrongly when it is asked about one message.
- The time of the proof is compared with the clock of this computer. If that was ahead when the owner sent the message, or when
  a message with a chosen time left the queue, something newer can count as older. It matters only for a server that forgets after a time, and only when the program was away for about that long.
- A server can count the time from when it was done with a message, and does not say when that was. Something older that took days to reach its last
  recipient can then be remembered longer than this message, although nobody waits for it any more. That takes a lost answer, and a program that was away for
  about as long as the server remembers.
- Some things have no limit. A server that does not accept the password, or says that it is not allowed (401 and 403), is asked again for
  as long as it says that. The account says so, and a message that can have been sent cannot be taken back meanwhile. A message that
  certainly was not sent waits for as long as the server fails to take it, and can be taken back.
- The mark does not know who the message was for. When the recipient is changed, the new one has certainly not got it, and it has to be chosen all the same. That is
  one press too many, and not one message too many.
- A message can be refused later, by the server of the person it is for. That comes back as mail, like everywhere else.
- Sending at a time that was chosen came afterwards, with the same queue ([ADR 18](0018-later.md)). Files are in [ADR 15](0015-files.md).

## Send and archive

The thread is archived after the message is in the queue, as a change of its own. The window remembers which two numbers go together, so that taking
the message back also undoes the archiving. That is remembered only while the window is open. From the command line they are two changes.

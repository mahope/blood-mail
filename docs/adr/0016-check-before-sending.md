# 16. A message is looked over once before it is sent, and nobody is stopped

Date: 2026-12-25. Status: accepted.

## Context

Most mistakes in mail are small and seen a second too late: the file that was forgotten, the address with a letter too many, the answer
from the wrong account. A program can see them. But a question that comes every time is answered without reading it, and then it is
worse than none.

## Decisions

**Ordinary code looks, and it says only what it is fairly sure of.** Eight things: words about a file when there is none, an empty
subject, an empty text, an address that is nearly one that the owner often writes to, an answer that goes from another account
than the one that the message came to, an address that says itself that nobody reads it, a new message that shows at least ten people each other's
addresses when five of them are from other places than the owner, and a new message to somebody that the owner has often written to from another account and
never from this one.

**The same check for everybody.** It is in the store's process, in `actions/findings.blood`, and the parts that need only the message are in
`compose/check.blood`. `read-draft`, `send-draft` and `request-send` have `findings` in their answers, so the command line and agents get what the window gets.
An agent is told only about people and accounts that it can read.

**The window says it once.** `Ctrl+Enter` saves the draft and asks for the check in the same errand that sends it. When something is found, the
message is not sent, its sheet is there again, and the lines under the text say why, one for each thing. `Ctrl+Enter` again sends it. All that is found is said
at once, so there is never a third time, unless the owner has changed something or there were more than four. What was said about a draft is remembered until the window closes,
also when the draft is closed and opened again. What the owner has done something about goes away from the line.

**The command line and agents are told, and not stopped.** A program that calls `send-draft` has decided. The message waits ten
seconds, and can be taken back.

**One thing does stop.** A draft that can have been sent before is no mistake in the message, but it is found in the same place, as `maybe-sent`, and is
said first. Without `again` in the call it is not sent, by anybody ([ADR 5](0005-sending.md)). In the window that choice
is a button of its own, "Send again", and a key of its own, `Ctrl+Shift+Y`. Both are there only after "Send" has said why it did not send. The line is not
taken away by writing.

- **"Send" and `Ctrl+Enter` are never that choice, however often they come.** At first the second press was. But the sheet is there again after a few hundredths of
  a second, with the button in the same place, so a double click sent the message a second time before anybody could have read why not. A key that is held
  down did the same. A waiting time would not have been enough for somebody who
  clicks slowly, and `ui` does not say whether a key is held down, so the key is another one. To send an ordinary message is as quick as before.
- **The button is right under the bar, on the left.** At first it was under the text with the other findings, and there it fell out of a low window when
  Cc, Bcc and a file were there too. Now it is always in the window. "Send" is higher and on the right, and the times to choose between in "Send this message later"
  are lower, so a double click on one of those does not press it. While it is there, that line does not say who wrote the draft.
- **On a phone it is under the row at the top, on the left**, and does not scroll away. The first of the times and actions to choose between would be there, so
  while a draft or a request is open those begin a row lower. The page says that nobody knows before anything is pressed, as the window does.
  With the keyboard up on a low screen only the button is there, in the same place, so that the field that is written in can be seen.
- **What lies over the draft or the request takes the choice away.** The palette and the lists are closed by a click beside them, and the second click of two would
  land on the button. So "Send" has to be pressed once more after they have been open.
- **It is about one time.** The mark in the draft has a number, and the choice names the one that the owner has read about. If the draft was sent from somewhere else
  meanwhile, and nobody knows what came of that either, the choice does not count, and it has to be made again.
- **When the choice did not send it**, because of that or because something new was found, there is no button in the line until "Send" has been pressed once
  more. So two clicks on "Send again" are not two choices either.
- **When the window is closing** it is not sent unless that was chosen before, and the owner is told the next time.
- What an agent asks to send works in the same way. The yes is about one version of the draft, and a draft that has been sent and is back is another version.

The other findings are still sent by the second `Ctrl+Enter`. They are about a slip that can be put right in a new message, the message can be taken back
for ten seconds, and it is sent once.

**Words about a file are a list**, one line for each language, now English and Danish. Only the owner's own words count: not what is quoted, code,
the signature or the address of a page.

**Nearly the same is one slip of a finger**: a letter that is missing, too many or another one, or two that changed places. The address must be
one that the owner has neither written to nor heard from, and the other one must have got at least three messages from the owner. Two addresses that
differ only in digits are two people, and so are two with names of up to four letters, which are often initials.

With 100,000 messages and 901 people known, the whole check takes 21 ms (p50) and 35 ms (p95), measured on a virtual machine with six cores that
did other work too.

**A field of a template that is not filled in stops the message, every time.** It is found with the rest and shown in the same line, but sending again does not send it:
"Hello {first name}" is never what anybody meant to say. The stop is in `letter` in `actions/send.blood`, where every message is made, so it holds for
the window, the command line, agents, a message with a chosen time and a yes to what an agent asked. Only what a template put there is a field. It is written as
`[{first name}](fill:)` in the draft, so braces in code, in a quote or in ordinary text stop nothing. One that has lost a brace is still one.

## What is left out

- Two mistakes in one address, and an address that is right but belongs to somebody else.
- When the window is closing, nobody can answer, so what waits is sent without this check, except a draft that can have been sent before.
- What was said is forgotten when the window closes, so it can be said once more after that.
- For a message to more than 50 people, addresses are not compared.
- The sheet closes and opens again when something is found, because the check is a part of sending. That takes a few hundredths of a second.
  The list is there meanwhile. A press that is meant for the list in the moment when the sheet comes back lands on the sheet, and can be on "Send again".
- The window does not show the other findings when an agent asks the owner to send something. They are in the answer to `read-request`.

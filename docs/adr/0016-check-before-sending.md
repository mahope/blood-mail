# 16. A message is looked over once before it is sent, and nobody is stopped

Date: 2026-12-25. Status: accepted.

## Context

Most mistakes in mail are small and seen a second too late: the file that was forgotten, the address with a letter too many, the answer
from the wrong account. A program can see them. But a question that comes every time is answered without reading it, and then it is
worse than none.

## Decisions

**Ordinary code looks, and it says only what it is fairly sure of.** Five things: words about a file when there is none, an empty
subject, an empty text, an address that is nearly one that the owner often writes to, and an answer that goes from another account
than the one that the message came to.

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
said first. Without `again` in the call it is not sent, by anybody ([ADR 5](0005-sending.md)). In the window the second `Ctrl+Enter` is that choice. It
counts for one time: if nobody knows what came of that either, it is asked for again. It is not taken off the line by writing. When the window is
closing it is not sent, and the owner is told the next time. What an agent asks to send takes two presses in the same way.

**Words about a file are a list**, one line for each language, now English and Danish. Only the owner's own words count: not what is quoted, code,
the signature or the address of a page.

**Nearly the same is one slip of a finger**: a letter that is missing, too many or another one, or two that changed places. The address must be
one that the owner has neither written to nor heard from, and the other one must have got at least three messages from the owner. Two addresses that
differ only in digits are two people, and so are two with names of up to four letters, which are often initials.

With 100,000 messages and 901 people known, the whole check takes 21 ms (p50) and 35 ms (p95), measured on a virtual machine with six cores that
did other work too.

## What is left out

- Two mistakes in one address, and an address that is right but belongs to somebody else.
- When the window is closing, nobody can answer, so what waits is sent without this check, except a draft that can have been sent before.
- What was said is forgotten when the window closes, so it can be said once more after that.
- For a message to more than 50 people, addresses are not compared.
- The sheet closes and opens again when something is found, because the check is a part of sending. That takes a few hundredths of a second.
- The window does not show the other findings when an agent asks the owner to send something. They are in the answer to `read-request`.

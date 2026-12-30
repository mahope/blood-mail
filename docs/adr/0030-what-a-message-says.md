# 30. What a message says, and what is made of it

Status: accepted. Date: 2026-12-30.

## Why

A failed delivery, an invitation, a code to sign in with and a time in a text are things to do something about. Before this they were only text, or a file
that could not be read.

## What was decided

- **They are found by ordinary code on this computer,** when a message comes: `core/bounce.blood`, `calendar.blood`, `code.blood` and
  `dates.blood`. Each has a limit on how much it reads. Mail that was here before is not read again for this.
- **What is found is a guess, so it is only offered.** Answers to invitations and messages that go once more are drafts, and the owner sends them. Neither is
  offered in an account that only reads.
- **A failed delivery is believed only about a message that the owner sent, and only for somebody it was sent to.** Anybody can write such an answer.
- **A code is for the owner alone.** An agent gets `[code left out]` in its place, in rows, texts and Markdown. It does not find the message by its digits,
  cannot count its way to them, and cannot answer it, pass it on, read its HTML or make an appointment of it. A code is offered for a day. Files are not looked through for codes.
- **"Answered" and "forwarded" are notes about a message, and no change that can be undone.** They are set when the message has left. The server is told once,
  with `$answered` or `\Answered`, and never for an account that only reads.
- **One conversation in several accounts is one thread for the owner.** The accounts are joined when it is shown, by `Message-ID` and `In-Reply-To`. Nothing is moved
  in the store or on a server. An agent sees only the part in its own accounts.
- **An appointment is a file.** The calendar of the system opens it, and no calendar service is asked. The times of the calendar are for its own zone, or for that of the reader
  where it has none.
- **"Waiting" has a dot in the morning and no number,** because what is there is a guess. A line goes when the owner is done with it, or after 14 days.

## What it costs

- A message that comes is parsed for these too, once.
- A zone that a calendar names and does not describe is shown by its name, because the program has no list of zones.

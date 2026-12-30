# 53. The home screen of a phone shows only what the owner chose for it

Date: 2026-12-30. Status: accepted. Tested without a phone, and not yet seen on one.

## Context

The owner wants the newest mail on the home screen of a phone, with a button that archives it. The home screen is drawn by another program, and is seen by everybody
who sees the phone: beside the owner, over a shoulder, and when the screen is shown to others.

## Decisions

### There is none until the owner puts it there, and it asks first what others may see

Android asks for the answer before the field stands there, and without one it does not. The choices are only how many are unread, who wrote, and who wrote with the
subject. The one that shows the least comes first, and is also what is shown when no answer is known. The owner can change it by holding the field.

What was not chosen is left out in `app/widget.blood`, so neither Java nor the program that draws the home screen ever has it. The text of a message is in none of them.
Android 16 puts such fields on the locked screen too, and this one says that it does not want that.

### It shows what the list of all inboxes has, and less

It asks for the same list as the app does, so a thread that is snoozed, is held back because of who it is from, or is in an account kept apart is not there. Also left out is each account that is
marked as private: the mark says that others get nothing of it, and here others look. Where there can be a code to sign in with, it says so and does not show the subject.

A sender writes the name and the subject. They are cut to a line and cleaned as in the notification, and a name that has another address in it is not shown: the address is.

### Only the daemon opens the store

It asks the daemon in the same program, as the owner, over the same connection as every other client. It asks for no mail from a server. But for the store to answer,
Android has to start the program, and that then syncs as it always does.

Each question is written in the log, so it is not asked for every change. It is asked when the owner has left the app, after the look for new mail about every
fifteen minutes, and after a press. Between those it can be old.

### A press is about what was shown

**Archive** goes through `actions.run` as everywhere else. It carries the number of the message and a seal made of what the line stood for: the account, the date, who, what, and
every message of the thread that would be archived. The list is read again first, and when nothing there has that number and that seal, nothing is done. So a press on
an old picture of the screen does nothing to an account that was removed, to one that is private since, or to a thread that got one more message.

An account that is read-only archives here, and its server is not told, as in the app. What was archived is offered to be undone the next time the app is open, also when
Android ended the program in between.

A press on the line opens that mail. A draft that is open then is saved and closed, as when a line of the list is pressed.

### Other apps cannot use it

All four parts are closed to other apps, and Android itself can still reach them. Each press is a message to a named part of the app that cannot be changed on its way. That is why
the lines are not a list that can be scrolled: Android gives each line of such a list its content by changing one shared message. There are as many lines as there is room for, and eight at most.

### It is never why something was not saved

It has a thread of its own and never touches what the owner is writing. It does not end the program, and the number that undoes something is on the disk before anything else is done.

## What this costs

The program that draws the home screen has the names and subjects that the owner chose to show, and what it does with them is not ours to say. What stands there can be up to
fifteen minutes old, and longer when the phone lies still.

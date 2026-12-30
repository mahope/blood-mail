# 22. On a phone it is the same program, with pages of its own

Date: 2026-12-25. Status: accepted. Tried in an emulator only.

## Context

The owner wants the same mail on a phone. Blood 0.0.23 compiles for `android-arm64`, and its package `ui.android` draws in a view of an
Android app. There are three ways to a phone: another program that knows the same servers, a page from a server of our own, or this program.

## Decisions

### All of it runs on the phone

The store, the syncing, the catalog and its access checks are the same code as on a computer, in one library. The phone talks to the mail server itself,
and mail is on the phone. No server of ours is between them, so there is none that can read mail, and it works without a connection.

What this costs: only 64-bit ARM, Android 9 or newer. That is nearly every phone in use, but not an emulator on a computer with an Intel processor.

### The state is shared, and the pages are not

`State` and `Msg` are those of the window, so whatever answers a click there answers a finger here, and the tests of one are tests of the other.
`app/phone.blood` and `app/pages.blood` draw it: one thing at a time, what is done most at the bottom, and each thing that is pressed at least
44 points high. **Back** closes what lies on top, one step at a time, and leaves the app only from the first page. Commands that are only for keys are not shown,
and neither is what is done to a message when none is open or marked, because no line looks chosen on a phone.

### A swipe says what it does before it does it

A short pull across a line of the list puts the thread away, as the button in it does. A long one snoozes it until tomorrow morning. It is the same to the
left and to the right, because which side is which has to be learned and is forgotten. While the finger is there, the line says "Stays", "Archive" or "Snooze" with
until when. Nothing happens before it lets go, and both can be undone in the line at the bottom.

A finger that goes more up or down than across scrolls the list: Android's host decides that. One that begins across and is aslant scrolls too, as soon as that is
seen, so it can never put anything away. Up to 8 points a finger only shakes, and that is a press. `ui` makes no press of one on what can be pulled, so
`app/swipe.blood` does it. No swipe deletes. Where a line cannot be put away it cannot be pulled, and an account that is read-only does it here and its server
is not told. A screen reader has the same two in the thread and its menu.

### Three threads go into Blood

| Thread | Does |
|---|---|
| mail | Owns the store. Syncs, and answers what the pages ask |
| news | Waits until there is something new to draw, and says so to Android |
| drawing | Android's own, for touches and frames. Never waits for the store or the network |

They share one box, as the window and the daemon do on a computer. Java has no mail in it, and does only what Android lets nobody else do: the keyboard, the
chooser for files, the clipboard, links, the colour of the bars, and Back.

### What the owner writes outlives the window

Android takes a window away when it likes, and ends a program without a word once the owner has left it. So what the pages show belongs to the program and
not to the window, and the next window goes on in it. When the owner leaves, the draft is saved at once and not after the usual pause, also when the window
is gone before the store has answered. A window in a program that was started later opens the same draft again. Files that were picked wait until their
draft is open, and when it is not coming, the owner is told that they were not added.

When the thread that has the store ends, nothing can start it again in the same program. The owner is told that nothing is saved any more, can copy
what was written, and starts the program again with one press.

### Files go where the owner says

Nobody can see the folders of an app on a phone. So a file that is saved, and every file that is not opened because it could do harm, is given a place by the
owner in the system's own chooser: a name for one file, a folder for several. The app gets to see nothing else there. Copies that were made to open or
save something are removed when the program starts, after a day.

### What Android lets others see

- The app asks for the network, for being started when there is one and after the phone was, and for showing notifications. Files come through the system's
  chooser, so it needs none for files.
- The store and the key are in a folder of their own in the folder of the app. Android lets other apps go through the outer one, and
  `vault` keeps nothing where others can go. Other apps cannot open the inner one. **Backup is off**, because a copy of that folder has both.
- Nothing without encryption, except to the phone itself, as everywhere else.
- A file is given to another app through a provider that is closed to all others, for that file alone.
- A picture of the screen can be taken, and the list of open apps shows the last page, as with most mail apps. A setting that stops both is not made yet.
- The inbox can stand on the home screen, with only what the owner chose for it, see [53](0053-home-screen.md).

The key for the passwords is closed by the Android Keystore, see [23](0023-key-store.md). The store with the mail is not encrypted: only the walls around the
app and the encryption of the phone protect it.

### Android starts it now and then

While the app is open it hears of new mail at once. When it is closed, Android starts it about every fifteen minutes if there is a network: that is the shortest time
that Android gives, and it waits longer when the phone lies still. The app then asks the servers, waits a minute at most, and says what is new. To hear of it at once
there would have to be a notification that never goes away, or a service of somebody else that is told about each message. Neither is made.

What is new is found by looking at which messages were in the inboxes the last time. The number of a message follows its date, so one that was delayed on its way
has a low number and would be missed otherwise. Only the first fifty threads are looked at, and one that is so late that it comes under those is not told of. Nothing is said about what an account had when it was added, about a message that was read elsewhere, or about old ones
that come up in the list because others were archived. What was read on a computer meanwhile goes away from the notification too.
A thread that was put away and comes back is told of when it has not been read.

It shows who wrote and what it is about. On a locked screen that hides what is private there is only how many. Android asks the owner whether it may until there is an
answer, and not before there is an account. Without a yes mail is still fetched. Java keeps the mark between two times and shows the notification. It takes no part in what is new.

### The demo is another app, not another mode

Whoever wants to look around should not have to give away an account first. A switch in the app could be turned on by mistake, or in the wrong app. So the
demo has an identity of its own, and its invented mail comes from a class that is only built into it. Its manifest asks for no permission, so not for
the network either, and then Android refuses that to the whole program, whatever it tries. What is said about sending is what the program always says of an account without a server.

## What has been tried

On Android 15 in an ARM emulator, against a test server that cannot reach the internet, with invented mail:

- Adding the first account in an app that was just installed: a wrong password, and then the right one. Over JMAP, and over IMAP and SMTP with TLS and
  ports of their own, where the key on the keyboard goes through all the fields. What was sent then came to another account on that server.
- Over JMAP: signing in, fetching, reading, searching, answering, choosing a file, sending to another account on that server and finding message and file there.
- Over IMAP and SMTP, both with TLS 1.3: fetching and sending. With an issuer that the phone does not know the server is refused, and with the same one added to those of the
  system it is taken.
- A recipient that the server refuses: the message is a draft again, with what the server said.
- Losing the server, light and dark, and starting again.

Not on a real phone, and not against a mail server on the internet.

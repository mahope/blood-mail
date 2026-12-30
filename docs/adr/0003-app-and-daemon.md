# 3. The window is a client, and brings a daemon when there is none

Date: 2026-12-23. Status: accepted.

## Context

[ADR 2](0002-sync-and-daemon.md) gave the store to one process. The window opened the store itself, so it could not be
open while the daemon ran, and it did not sync. It also waited for the store in the middle of drawing. On Windows there
was no daemon at all: Blood 0.0.19 has no Unix sockets there (`std.sys.Unix` answers "not supported").

## Decisions

**The window is always a client.** It connects to the daemon for its store. When there is none, it runs the same daemon
as a task in its own program, and connects to that in the same way. So there is one way to everything, and the command
line and other programs can use the store while the window is open. The daemon in the window takes no signals, since those
are the window's.

**Whoever has the lock is the daemon.** Nobody is chosen. When a connection is lost, the window tries to connect, and
tries to take the store, until one of them works. If the other daemon was killed, the system has let go of its lock, and
the window goes on with its own. If another program has the store and does not answer, the window says so after five
seconds, and goes on by itself when that program is closed.

**A change is never asked for twice.** When the connection is lost before the answer has come, reading is done again, and
a change is not. The owner is told that it may or may not have been done, and the list is read again. That is the only
honest answer: the daemon can have done it just before it died. Opening a thread also marks it as read. If only the
answer to that is lost, the thread is shown, nothing is said, and the list that is read again tells whether it was done.

**The window never waits.** A second task talks to the daemon. The window gives it one errand at a time, in the order the
owner asked, and takes the answer when it comes. Each wakes the other through a pair of sockets, so nothing is asked
again and again. What the owner did since the errand began is put on top of the answer: a thread that is being archived does
not come back because a list was read a moment too early. An answer about a list that is not shown any more is thrown away.

**News changes as little as possible.** The daemon says only that something is different. Then the first page is read, and
the page that can be seen, and they are put in the place of the same lines. The selected line is still selected, what can
be seen stays where it is, and an open thread is not changed: a line above it says that there is a new message. Lines
further down are read again when they are about to be seen. News is read at most every 300 ms.

**Closing the window ends the daemon in it**, unless the owner has chosen that it goes on: see [ADR 29](0029-background.md). The changes that the owner has made are given to the daemon first, for up to
ten seconds. They are in the store then. What has not reached the server is sent the next time a daemon runs. The program can stay for
ten seconds more after the window is gone, when a new refresh token is on its way. See [ADR 12](0012-provider-sign-in.md).

### The connection

**A Unix socket where there is one.** The system says who is at the other end, and the folder is closed to others. That
is better than anything we can make, so nothing is changed there.

**On Windows, a port on `127.0.0.1`.** Named pipes would be the usual choice, but Blood has no way to them without giving
a module access to all of the system's functions. The system picks the port, so no other program can count on it. Every
program on the computer can connect to a port, also those of other users, so both ends must prove who they are:

1. The daemon makes 32 new random bytes each time it starts. It writes them and the port in a file in the folder beside the
   store, before it answers anyone. Then it reads the file back the way a client does, which refuses one that others can
   read. In that case the file is removed, and the daemon does not start.
2. The client sends 32 random bytes. The daemon answers with 32 of its own, and an HMAC-SHA-256 with the key over the port,
   both numbers and the word for its own end. The client checks it, and answers with the same for its end.
3. Only then does either of them send anything else.

The key is never sent. A proof cannot be used again, because both numbers are new each time, nor be sent back to the one
that made it, because the ends have different words. When a daemon has died and another program has got its port, that
program cannot prove anything, and hears nothing. Proofs are compared in constant time. Whoever is wrong is cut off without
a word, so a web page that makes a browser send a request there learns nothing: a request does not begin like a greeting,
and it is cut off at the first byte that is different.

A daemon that was killed leaves the file behind, with a port where nobody listens. Windows takes two seconds to say so, and
the window was empty that long. A daemon that runs is connected to by the system at once, however busy it is, so nobody
waits for more than 0.3 seconds for that, and the window does not try the old port again while its own daemon starts. A
program that has got the port and says nothing costs three seconds, and is then left alone.

**On Windows the files have an access list of their own.** We first wrote here that the folder protects the key. That was
wrong: on a real Windows 11 computer the default folder handed down the right to read to one more local group, so another account in that
group could read the key and give orders to the daemon. The same went for the store. Now the folder of the store, and each file
the program makes, has a list with only the owner, SYSTEM and Administrators, and takes nothing over from the folder
above. A new file has it from the moment it is made. The folder and the files of an earlier version get it the next time they are opened. One that belongs to
somebody else is not used. The package `own` asks Windows for this directly, in C, and starts no other program.

The files are made before the database opens them, but not `-shm` on Windows. The database never makes that one there, and one that is
there means to it that another program is at work, so it would not open the store.
A store that was copied from Linux with its `-shm` is refused for that reason, until that file is deleted.

At most 32 connections can be waiting to prove themselves, each for at most ten seconds, and the oldest gives way to a new
one. They do not count among the 64 clients.

**Both kinds run on Linux.** The kind of connection is a parameter, and every test of the daemon runs over both.
`mail daemon --loopback` uses the port on any system. The checks for Windows alone are few, but they can only be tried there.

## What this costs

On 2026-12-23, on the 4-core server from the README, with 100,000 generated messages. Each is what the window asks for,
also the accounts and folders that it reads again after a change. `bench through STORE` repeats it. Typical, then p95.

| What | The store itself | Through a socket | Through a port | Limit |
|---|---|---|---|---|
| The smallest question | 3.0 and 6.6 ms | 2.7 and 4.0 ms | 3.1 and 4.3 ms | |
| Open a thread and mark it as read | 15 and 28 ms | 14 and 20 ms | 15 and 22 ms | 50 ms |
| Archive | 12 and 23 ms | 11 and 16 ms | 11 and 16 ms | 50 ms |
| Undo | 12 and 29 ms | 12 and 18 ms | 12 and 20 ms | 50 ms |
| The newest 50 found, every key press of six searches | 16 and 140 ms | 15 and 145 ms | 15 and 141 ms | 50 and 150 ms |

The way there and back is smaller than the difference from one run to the next. The time is the store's, most of it the
audit log, which is on disk before and after every action. A search for one or two letters takes longer than 50 ms, with
and without a daemon. The window goes on meanwhile, and shows what is typed.

A daemon without accounts used 10 ms of processor time in a minute with the socket, and 50 ms with the port. There it asks
four times a second whether it should stop, because a signal cannot be waited for together with a connection on Windows.

## Known limits

- A program on the same computer can connect to the port again and again, and so keep others from getting in. It learns
  nothing, and can do nothing else.
- The access lists on Windows were tried by hand, on one Windows 11 computer on 2026-12-24: a new store, one from before,
  one in a folder that others can read, the file of the port, the passwords and their key. All were closed to others, and a key or a
  port file that was opened to others afterwards was refused. No test repeats this, because the tests do not run on Windows.
- With `--store`, only the files get an access list of their own, and the folder keeps the one it has. The database can make a file
  again while it runs, and that one gets what the folder hands down. So choose a folder that others cannot read.
- The proof uses Blood's SHA-256, which only we have reviewed. It is checked against the published examples for
  HMAC-SHA-256 (RFC 4231). It protects a connection inside one computer, and nothing that leaves it.
- On Windows the window looks for answers every 8 ms while it waits for one, and otherwise four times a second, because
  Blood's window cannot be woken by a connection there. So new mail can be seen up to 250 ms later.
- The window sends one errand at a time. While a slow search runs, the next errand waits, but the window does not.
- Without a connection there is nobody to give a change to. If the window is closed while it says that there is none,
  changes that have not been given to a daemon are lost without a word.
- When the computer stops during a change, the window cannot say whether it was done. The list can.

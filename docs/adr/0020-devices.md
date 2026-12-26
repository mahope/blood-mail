# 20. One account for all your devices, and a server that has what makes them alike but cannot read it

Date: 2026-12-25, changed 2026-12-26. Status: accepted, apart from what is last here. Nothing of it is built.

## Context

With a computer, a phone and an agent on a server, each account has to be set up three times, and so have signatures and settings. A server between
them can help. It can also become the one place where all mail and all passwords can be stolen.

## Decisions

### You sign in to one account, in the window, on the command line and on a phone

A **Blood Mail account** is on a server that runs our program: your own, or one that somebody runs for you. It is not a mail account. On a new
device you give the address of the server, your name there, your password and the **account code**. Then your mail accounts, signatures and settings come,
and the device begins to fetch mail by itself. It is the same code in the daemon for all three, so what works in one works in the others:

| Step | In the window and on a phone | On the command line |
|---|---|---|
| Make an account | "Use it on more devices" in Settings | a command that asks for the password, never as an argument |
| Sign in on a new device | the first page, beside "Add an account" | the same, and it can read the password from a pipe |
| See the devices, and take one out | Settings | a list, also as JSON |
| Sign out | Settings. It asks if the mail here goes too | the same choice, said in words |

**The account code** is long and random. It is made on the first device, and any device that is signed in can show it, also as a square to
scan with a phone. It is what makes a stolen server useless: whoever has all of its files can guess passwords, and not that code. It is
never sent to the server. The owner is told to keep it somewhere, because **without a device, the password and the code nobody can get in, also not who runs the server**.
What is lost then is only what the server had. The mail is still where it was.

### Each device fetches its own mail

From the mail server, as now. **The server between them never has mail**, no subject and no address of a person that was written to. A device that is lost or new fetches
again. A phone keeps the last months, and asks the mail server for what is older.

### What the server has

| What | How |
|---|---|
| Accounts: name, address, servers, read-only or not | Encrypted on the device |
| Signatures, names, settings | Encrypted on the device |
| Passwords | Encrypted on the device, apart from the rest, and only if the owner turns it on |
| Snoozed threads, reminders, what is marked as needing no answer | Encrypted on the device, by message id |

**The keys.** A random key for the account is made on the first device, and everything is encrypted with it. The password goes through Argon2id
together with a salt, and what comes out is mixed with the account code. From that come two keys that say nothing about each other: one opens
the key for the account, and one proves to the server who you are. The server has the locked key and a hash of the proof. It never gets the password. After
signing in, each device has a token of its own, so that one can be taken out without the others.

When a device is taken out, the others make a new key, and the owner is told which mail passwords that device had. Only a new password at
the mail server shuts it out from the mail.

**Two devices that change something at once.** Each account, signature and setting is a piece of its own, with a number that the server counts up. A
device says which number it changed. If another came first, it gets that, puts its own change on top, field by field, and tries
again. What was removed leaves a mark, so an old device does not bring it back. A device remembers the highest number that it has seen, and says so if the
server later has less: then the server was set back, by a fault or on purpose.

**What never comes from the server:** that an agent may read or send, that a program may send by itself, and the servers that a password goes to
without being shown. When the server for an account changes on one device, the others show the new name before they send a password there.

Signing in with Google is done on each device: what Google gives belongs to one program in one place, and can then be taken back for that one alone.

### A message that leaves later belongs to one device

It is in the queue of the device where it was approved, and leaves from there. If two devices had it, both could send it, and [ADR 18](0018-later.md)
says that nothing is sent twice. The other devices show that it waits, and where. Somebody who wants it to leave while the computer is off approves it on a device that is
always on.

### An agent is a device

A daemon on a server, for agents, is let in as a device, with only the accounts that the owner chose for it. It has mail for those and no others. What it may do is
decided there, by the tokens of [ADR 8](0008-agents.md): being let in as a device gives no agent any access.

### Without the server

Everything works as now. The server is a program that anybody can run, and no device needs it to read or send.

## The order

1. The pieces and their encryption, as a package without network and files, with tests for what is damaged, old or from somebody else.
2. The server: accounts, tokens, pieces and numbers, with limits for how much and how often. It is tested against a client that lies.
3. The daemon and the command line. Two daemons and one server on one computer show that an account and a signature made in one come to the other.
4. The window, and then the phone, with the same errand.

## What is still to be decided

- Which devices get the password of a mail account: all of them, or only those that are chosen. The plan is that the owner is asked once, when signing up, and
  that the answer is no until then. Without passwords, a new device asks for each.
- The cryptography. Blood's own has not been reviewed from outside, and [ADR 23](0023-key-store.md) uses it only for this computer. Before
  passwords for mail go to a server on the internet, the owner has to have said yes to that, or it has to be reviewed.

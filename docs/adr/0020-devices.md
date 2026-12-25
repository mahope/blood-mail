# 20. Mail is on each device, and a server of your own has only what makes them alike

Date: 2026-12-25. Status: proposed. Nothing of it is built.

## Context

With a computer, a phone and an agent on a server, each account has to be set up three times, and so have signatures and settings. A server between
them can help. It can also become the one place where all mail and all passwords can be stolen.

## Decisions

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

The key is made on the first device and never sent. **A new device is let in from one that is in already**, by a code that is read from one screen into the other.
So who runs the server can delete what is there, or keep it back, but not read it. When a device is taken out, the others make a new key, and the owner is told which
passwords that device had.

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

## What is still to be decided

- What wins when two devices changed the same setting while apart. The latest change of each setting is probably enough.
- Which devices have the password of an account by default: all, or those that are chosen.
- The cryptography. It has to be looked at from outside before it protects more than a file on the owner's own computer.

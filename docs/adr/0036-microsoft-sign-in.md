# 36. Signing in at Microsoft, and signing in from the window

Date: 2026-12-30. Status: accepted.

## Context

Outlook.com and Microsoft 365 take no password from a program. [ADR 12](0012-provider-sign-in.md) has how an account signs in with a browser, for
Google and from the command line. This is the same for Microsoft, and from the window.
[The research](../research/provider-sign-in.md) has the sources for what Microsoft asks for.

## Decisions

### Microsoft is one more entry

`oauth/provider.blood` has it as `microsoft`, and an account of that kind is `outlook` on the command line. It is IMAP and SMTP with `XOAUTH2`, as for Google,
so nothing else knows which provider it is. What differs is in the entry:

| | Google | Microsoft |
|---|---|---|
| The client id has a secret | yes | no. A program on a computer cannot keep one |
| The address that the browser comes back to | `http://127.0.0.1:PORT/` | `http://localhost:PORT/`, because only there the port may be another one each time |
| Asked for | `https://mail.google.com/` | `IMAP.AccessAsUser.All`, `SMTP.Send` and `offline_access` |
| Who can sign in | any Google account | any organisation, and accounts that people have themselves (`common`) |

The port is on `127.0.0.1` in both cases, and only the name in the address is another. The answer is taken only when it asks for the host by that name.

`offline_access` asks for a refresh token and is no access, so nobody misses it in the answer. Names of access are compared in small letters.

Microsoft gives a new refresh token each time. The keeper in ADR 12 saves it before anything else is done.

### The client id is the owner's here too

There is none in the repository, in a build or in an example. The README has the steps for making one.

### Sending can be closed when reading works

An organisation can turn off SMTP for an account. A new account that is to send is not added then, and the form says to turn on "Only read". An account that
is here already goes on reading, and is told that it cannot send.

### The window does what the command line does

What both do is in `daemon/proof.blood`: finding the client id, trying the tokens where the mail is, and saving them. `app/consent.blood` has the form and
the waiting. Three things are only so in the window:

- **The browser can be open for minutes.** The task beside the window looks at the port twenty times a second and does everything else meanwhile. "Stop" closes the
  port at once, and so does closing the program.
- **The secret of a client id goes the way of a password**: from its field to the task, and to the vault. It is in no errand and no message. What was written as a password
  is wiped when the owner chooses the browser, and the other way round, so neither can be saved as the other.
- **An account that signs in with a browser can be opened for sending there**, and signed in again.

### Not on a phone

There the program can be ended as soon as the browser is in front, and then nobody listens at the port. The form says that it cannot be done, as before.

## How it is tested

Against `fake/signin.blood`, the scripted provider of ADR 12: the whole way with a finger in the window, with a client id that is refused, an account that is added, opened for sending
and stopped halfway, and a program that is closed while the browser is open. The entry for Microsoft is tested for its addresses, its answer and its name for this computer.

**It has not been tried with a real account at Microsoft.** Nor is it known which organisations let a client id of one's own in: with Microsoft's own settings an administrator has to
allow it first.

# Security

This is an early experiment in a language that is still pre-alpha. We have reviewed the TLS client and the cryptography
of Blood ourselves. There has been no independent audit. Do not connect an account you care about.

## Report a hole

Report it privately with **Security → Report a vulnerability** on GitHub, not in an issue. Say which version it is,
the steps, and what somebody could do with it. Use invented mail in the example, never a real message.

If the hole is in Blood itself, report it to [Blood](https://github.com/anomalyco/blood/security/advisories/new).
Tell us as well if this program makes it worse.

One person looks after this project, so there is no promise of an answer within a certain time. Only the newest version
is fixed.

## What counts

- A message, a file or a server that makes the program crash, hang, grow without limit, run something or write outside
  its own folder.
- Text from a message that is not marked as such in the JSON for programs.
- An action that is done without the access it needs, or that is missing from the audit log.
- An agent that gets to know anything about an account that it has no access to, sends from an account that is closed, passes a
  limit, or is taken for the owner or for another agent.
- A yes from the owner that sends something else than what was shown.
- A signature from an HTML file or a server that is sent with something in it that runs, asks or is hidden, or one that is changed by
  an agent.
- Addresses, subjects or text from mail in the audit log. Passwords anywhere but in the encrypted files.
- A connection to the wrong server, or one without encryption to another computer.
- A new version that is used without the right signature, or that is older than the one that is there. An update that loses mail, sends a message twice, or
  leaves no program that works.
- Another user of the same computer who gets to the daemon, the mail or the passwords.

## What is known

- The review of Blood's TLS client and cryptography was our own, of version 0.0.19 and then of what changed in them up to
  0.0.23, which the program is built with. How the compiler changed was not reviewed.
- A certificate that has been revoked is not detected.
- Certificate Transparency is not checked.
- That the cryptography takes the same time whatever the secret is was only measured on x86-64 Linux.
- Passwords for a server on another computer are only taken on Linux and Windows, and only over TLS. With `smtp://` the
  connection begins in the open, and nothing but a greeting and the wish to encrypt is said before it is encrypted. A server
  that does not offer that is refused ([ADR 9](docs/adr/0009-smtp-sending.md)).
- The check of signatures on new versions is Blood's own. We compared it with RFC 8032 ourselves, and nobody independent has
  ([ADR 11](docs/adr/0011-updates.md)). The keys in the repository are for tests, and a program with them does not ask the internet.
- An account that signs in at a provider has its refresh token, and the secret of the owner's own client id, in the encrypted files with the passwords.
  Whoever can read those files and the key can read the mail until the owner takes the access back at the provider ([ADR 12](docs/adr/0012-provider-sign-in.md)).
- Whoever has the key for releases, or gets bad code into the repository before a release is signed, can put it on every computer that updates. Whoever
  controls the network can keep a new version away.
- With SMTP, nobody can know whether a message was sent when the last answer of the server is lost. It is not sent again by
  itself, and the owner is told.
- Only Linux keeps passwords out of core dumps.
- `ui` has no field for a password. The window draws dots and wipes what it had itself, but what is typed or pasted goes through `ui` and the keyboard
  of the system first, and they can leave copies in memory. A keyboard on a screen of a
  computer is not told that it is a password, so it can remember it. On a phone it is told, and the text goes through a field of Android, which
  keeps copies that the program cannot wipe while the form is shown, and so can what was in the field before the last letter.
- Whoever can write in the folder with the passwords can put an older file back
  ([ADR 2](docs/adr/0002-sync-and-daemon.md)).
- The key to the passwords can be closed by Windows, for this user, and by the Android Keystore, for this app. On Linux it is a file that only this user
  can read. On all of them, a program that runs as the owner can use it. On Windows, the key that closes it lies among the files of the user, closed with the
  password for Windows: whoever has a copy of all of them can guess at that password, and in a domain its administrators can open it. The store with the mail is not encrypted by this program
  ([ADR 23](docs/adr/0023-key-store.md)). Nobody has tried it on a real phone.
- The access lists on Windows were tried by hand on one computer, and no test repeats it
  ([ADR 3](docs/adr/0003-app-and-daemon.md)).

- A program that runs as you can do what you can, also without a token. The token of an agent is a limit for a program that is
  given it, and not a wall around one that can run commands as you ([ADR 8](docs/adr/0008-agents.md)).
- How to run an agent as another user of the computer is written in ADR 8. It was tried by hand on Ubuntu 24.04, and no test repeats it.
- An agent that can read one account and send from another can carry text between them. Nothing follows where words came from.
- An agent can see from the numbers of messages that there are more than it is shown, and perhaps from how long an answer takes.

Released builds are never made with `--dev`.

The store is not encrypted. Its files are closed to other users; on Windows, SYSTEM and Administrators can open them, and
on Linux root can. Programs that run as you can do what you can.
The limits of the sync are at the end of [ADR 2](docs/adr/0002-sync-and-daemon.md), and the plan for the rest is in
[SPEC.md](SPEC.md).

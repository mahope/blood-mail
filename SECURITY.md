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
- Addresses, subjects or text from mail in the audit log. Passwords anywhere but in the encrypted files.
- A connection to the wrong server, or one without encryption to another computer.
- Another user of the same computer who gets to the daemon, the mail or the passwords.

## What is known

- The review of Blood's TLS client and cryptography was our own, of version 0.0.19 and then of what changed in them up to
  0.0.21, which the program is built with. How the compiler changed was not reviewed.
- A certificate that has been revoked is not detected.
- Certificate Transparency is not checked.
- That the cryptography takes the same time whatever the secret is was only measured on x86-64 Linux.
- Passwords for a server on another computer are only taken on Linux and Windows, and only over TLS. With `smtp://` the
  connection begins in the open, and nothing but a greeting and the wish to encrypt is said before it is encrypted. A server
  that does not offer that is refused ([ADR 9](docs/adr/0009-smtp-sending.md)).
- With SMTP, nobody can know whether a message was sent when the last answer of the server is lost. It is not sent again by
  itself, and the owner is told.
- Only Linux keeps passwords out of core dumps.
- Whoever can write in the folder with the passwords can put an older file back
  ([ADR 2](docs/adr/0002-sync-and-daemon.md)).
- The access lists on Windows were tried by hand on one computer, and no test repeats it
  ([ADR 3](docs/adr/0003-app-and-daemon.md)).

Released builds are never made with `--dev`.

The store is not encrypted. Its files are closed to other users; on Windows, SYSTEM and Administrators can open them, and
on Linux root can. Programs that run as you can do what you can.
The limits of the sync are at the end of [ADR 2](docs/adr/0002-sync-and-daemon.md), and the plan for the rest is in
[SPEC.md](SPEC.md).

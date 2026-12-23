# Security

This is an early experiment in a language that is pre-alpha. The TLS and the cryptography of Blood have had no
independent audit. Do not connect an account you care about.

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

The store is not encrypted, and whoever can open its folder can read it. Programs that run as you can do what you can.
The limits of the sync are at the end of [ADR 2](docs/adr/0002-sync-and-daemon.md), and the plan for the rest is in
[SPEC.md](SPEC.md).

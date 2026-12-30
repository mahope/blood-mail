# 24. The app finds the servers of an address

Status: accepted. Date: 2026-12-26.

## Why

Most people know their address and their password, and not the names of two servers. Until now the app guessed `imap.` and `smtp.` before
the domain. That is wrong for everybody whose mail is with somebody else, which is most domains.

## What is asked, and in which order

When the owner goes on from the address to the password, these are tried until one gives an answer:

1. **Domains that belong to a mail company**, such as gmail.com. Nobody is asked.
2. **Who takes mail for the domain** (MX). When all of it goes to a company whose servers we know, those are used. The table is in
   `daemon/find.blood`, and has only what the companies write in their own help.
3. **What the domain says about itself** (SRV, [RFC 6186](https://www.rfc-editor.org/rfc/rfc6186), [RFC 8314](https://www.rfc-editor.org/rfc/rfc8314)
   and [RFC 8620](https://www.rfc-editor.org/rfc/rfc8620)): JMAP first, then IMAP and SMTP that are encrypted from the first byte.
4. **A file with settings** at `autoconfig.` before the domain, or under `/.well-known/autoconfig/` on it, over HTTPS.
5. **A guess**: `imap.` and `smtp.`, or `mail.` when only that is there. The form says that it is a guess.

A domain can say where mail is read and not where it is sent. Then the same server is taken for sending, and that is a guess too. The form
names which server is the guess, also over the fields for the servers and when an account that only read may begin to send. A
server that the owner wrote is not called a guess. One that was shown before the domain answered is, unless the domain names the same.

All of it can take nine seconds. That is without the system's own search for the one that is asked, which cannot be stopped.
What the owner writes in a field always comes before what was found, and from the first letter in one of them nothing that is found changes
the others. An account that is handed in meanwhile does not wait for the rest of the questions.

## What is said to whom

- **Only the domain, never the address.** The format for settings wants the whole address in the question. We leave it out. A server that has
  to know it is then not found this way, and that is worth it.
- **Nothing while the domain is being written.** One that is half written can belong to somebody else.
- **Questions about names go over HTTPS to `cloudflare-dns.com`.** The system could be asked instead, but it can only be asked for addresses
  and not for MX or SRV in the same way on all systems, and mostly in the open. Cloudflare learns that somebody at this internet address asks about this
  domain. So does where the file with settings is. [PRIVACY.md](../../PRIVACY.md) says so.
- Names that nobody has on the internet, such as `.test` and `.local`, are not asked about.

## Where the password goes

An answer about a name can be false, also when the way to it is encrypted. So:

- The form shows the name of the server before the password can be sent. Who presses the button before that is told to look, and to press again.
- A domain with letters such as "ø" is looked up, and its servers are named, as it is written on the internet, with `xn--`. The form
  shows the letters, apart from those that can be taken for others.
- Only encrypted servers are used, and their certificate has to be for that name. The password is sent after that.
- A name in an answer has to look like the name of a computer. A number address is not used, and neither is a file with settings that leads to
  this computer or the network beside it.

## What does not work yet

- **Microsoft** lets programs in only when the owner signs in with a browser. The form does that ([ADR 36](0036-microsoft-sign-in.md)), and
  has no field for a password, so that nobody goes on trying the right one. The same goes for who writes the server of Microsoft by hand. On a phone it cannot be
  done, and the form says so.
- **Google, Apple, Fastmail, Yahoo and AOL** take only a password that is made for apps. The form says so and has a button to
  the page where one is made.
- With letters such as "ø" in it, only the domain of the own address works. A recipient, and a server that is written by hand, have to be
  written with `xn--`, and nothing before the "@" can have such letters. The account is kept with the address as servers know it, and that is
  also the name it signs in with, until the owner writes another.

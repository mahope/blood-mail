# 12. Signing in at a provider, with a client id that belongs to the owner

Date: 2026-12-24. Status: accepted.

## Context

Google lets a program read mail over IMAP in two ways: with an app password, which not every account can have, or with a token
that Google gives after the owner has said yes in a browser. Microsoft only has the second way. The words for it are OAuth 2.0
for installed programs (RFC 8252) with PKCE (RFC 7636), and XOAUTH2 in IMAP and SMTP.
[The research](../research/provider-sign-in.md) has what the providers ask for.

The access that IMAP needs, `https://mail.google.com/`, is a restricted one. A program that brings one client id for everybody has to be
checked by Google each year, and Google's terms do not let a client id stand in open source. So there is none here.

## Decisions

### The owner brings the client id

`mail provider set google --client-id ID` keeps the id in the store, and its secret, which is read from the terminal or from standard
input, in the vault. Neither is in the repository, in an example, or in a build. The README has the steps for making them.

Google calls what a desktop program gets a secret and says that it is not one. It is treated as one all the same.

### Only what is known about a provider is different

`oauth/provider.blood` has one entry for each: where the browser goes, where tokens come from, what is asked for, and the addresses of
the servers for mail. The rest of the code never asks which provider it is. Google and Microsoft are there. The addresses are fixed in the
code: a client id cannot be sent to another place by a setting.

### Signing in

`mail account add NAME gmail ADDRESS --sign-in` and `mail account sign-in ACCOUNT` do this, in the command line and not in the daemon. The form in the window does the same
([ADR 36](0036-microsoft-sign-in.md), which also has Microsoft):

1. A port on `127.0.0.1` is opened. The system chooses the number. No other computer can reach it.
2. A `state` and a verifier are made, each from 32 random bytes. The address for the browser has the state and the SHA-256 of the verifier (S256).
3. On Windows and a Mac the browser is opened. The address is always shown too, because on Linux and without a screen that is all
   there is.
4. The port takes **one** answer, and is closed before anything else is done.
5. The code is changed for tokens, together with the verifier, at the provider's own address.
6. The program signs in to the server for mail and to the one for sending with the address that the owner typed. Only when both let it in is
   anything saved. (An account that is here already, and gets its way to send only now, is the exception, see below.)

It is given up after five minutes, counted on a clock that only goes forward, so it does not matter if the clock on the wall is wrong
or is changed.

**What counts as the answer.** Browsers ask for more than they are told to, such as `/favicon.ico`, and any page on the web can make a
browser ask a port on this computer for something. So a request that does not have the right `state` is answered with "not found" and
cannot sign in. The state is compared in constant time. At most 100 such requests are
heard, and each has five seconds and 16 KB. After that the port is closed, so a page that finds it can stop a sign-in, but not get
anything from it. The owner is told that this is what happened. A request must be a `GET` for `/`, name `127.0.0.1` and the port as its host, and not
be one that a script on another site made (`Sec-Fetch-Mode` other than `navigate`). The first with the right state is the answer, whether it has a code
or says that the owner said no. The state is then used up.

**Another user of the same computer** can see the address that the browser is started with, because it is an argument of a program,
and so the state. With it that user could finish the sign-in with an account of their own, and get the owner to read and write in it. It does not work: the token
is used together with the address that the owner typed, and the server refuses a token that belongs to another. The code itself, which would be worth
something, never comes near an argument.

**The page the browser ends on** is ours. It is one small text that says how it went and that it can be closed. It has no scripts, no pictures and
nothing from the request in it, and its headers forbid all of that, and forbid that it is kept or that the address is sent on.

### Tokens

| | Where it is | How long |
|---|---|---|
| Refresh token | In the vault, in a file of its own that is bound to the account, the client id and the address for tokens | Until the provider ends it |
| Access token | In the memory of the task that uses it | About an hour |

Both are wiped after use, and so are the bytes of the answer that they came in. The values that the JSON is read into on the way are not wiped: they
are let go of at once, but can be left in memory that nobody has written over yet. The tokens are never in an argument, the log, an error, an address or `--json`. What the server for tokens
says is never shown as it is: only its short word for the fault is read, and matched with the ones we know.

A refresh token is sent to one place, the address for tokens. That is what the vault binds it to, so it cannot be mistaken for a password and sent to
a server for mail.

A provider can give a new refresh token when the old one is used (Microsoft does). Then the old one can stop working, so the new one is saved
before the next thing is done. Saving it and removing the account wait for each other in the daemon, so nothing is saved for an account after it was removed.

A connection can be ended while that happens: the owner changes how the account sends, or closes the program. Until the old token has begun to be
sent, that stops as everything else does: at once, or when the attempt to connect is over. After that the answer is waited for, for at most
ten seconds, because the old token can be worth nothing by then and the new one is given only once. It is saved, unless the account is gone or
the owner has signed in again meanwhile, and then the connection ends. Nothing more is asked for. When no answer comes in that time, nobody
knows which token is good, and the owner may have to sign in again. The same is so when the computer loses its power, or the system ends the
program.

**There is one keeper of tokens for each account.** Reading and sending both ask it. It holds a lock while it asks the provider, so when two need a new
token at the same moment one asks, and the other waits and gets the same. It asks a minute before the old one ends. How long it lasts is
counted from the moment that it was asked for, on the clock that only goes forward. An answer that says nothing about it, or
something impossible, counts as five minutes.

A server for mail can refuse a token that should still be good. Then that token, and no newer one, is thrown away, and a new one is tried once. If that is
refused too, the server does not want us, and it is a failure like a wrong password.

### An account that was read-only

It is added without an address for sending. When it is not read-only any more, the next sign-in tries the provider's server for sending and
notes its address, unless the owner has chosen another one. When that server does not let it in, the account still reads mail, and the owner is told that it cannot send. Until then the account says that it cannot send, and what to do.

### When the provider says no for good

`invalid_grant` means that the refresh token is worth nothing any more: the owner has taken the access back, changed the password, or has
a project in "testing", where it ends after seven days. Asking again never helps. So:

- The account says "sign in again" as its problem, with the command that does it. That is once, and nothing else is shown for it.
- The task rests. It does not ask again until the owner signs in, asks for news, or starts the daemon again.
- The mail stays, and so do the changes and messages that wait. They go on after `mail account sign-in`.

A client id that is not accepted (`invalid_client`, `unauthorized_client`, `deleted_client`) is treated the same way, with words of its own. Everything else, such as no
network, 500 or 429, says nothing about the token. It is tried again later, after as long as the server asks for.

### XOAUTH2

`imap` and `smtp` say it. A server that refuses first sends a line with the reason, and wants an empty line back before it gives the
real answer. The reason is JSON with a number in it. 400 and 401 mean that the token is not good any more, so a new one is tried. The rest of it is not used
and not shown.

A connection that is signed in stays that way when its token ends. When the server hangs up because of it, the next connection asks the keeper first.

### An app password is still possible

`mail account add NAME gmail ADDRESS` asks for one. It is kept and used like any password. The addresses of the servers are known, so nobody types them.
Google shows it with spaces between the letters, and they are taken out.

### No other way in

Google does not let a program get access to mail with a code that is typed on another device, and has closed the way where a code is copied from a page. So on a computer
without a browser the address has to be opened on the same computer, or its port has to be brought to where the browser is, as with `ssh -L`.

## How it is tested

`fake/signin.blood` is a scripted provider and a browser: a wrong state, two answers, a slow browser, no refresh token, a page on
another site that calls the port, an answer that is too large, and a clock that is wrong. The tests for the keeper count how often the provider is asked.

**It has not been tried with a real account at Google.** What is here comes from Google's documentation, which was read on 24 December 2026,
and from what its servers say before anybody signs in.

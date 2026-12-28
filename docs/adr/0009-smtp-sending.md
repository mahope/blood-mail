# 9. An account on an IMAP server sends with SMTP, and says when nobody can know

Date: 2026-12-24. Status: accepted.

## Context

[ADR 5](0005-sending.md) promises that nothing is sent twice, and that nobody is told that something was sent when it was
not. With JMAP the message is on the server before it is sent, and the server can be asked afterwards what became of it.

SMTP has neither. The message and the wish to send it are the same thing: the server has them when it has got a line with a
single dot. Its answer to that line is said once. If the answer is lost, there is nobody to ask.
[ADR 6](0006-imap-and-smtp.md) has the words (`smtp`), and [ADR 7](0007-imap-sync.md) the rest of an account on an IMAP
server.

## What can be promised

| | JMAP | SMTP |
|---|---|---|
| A message that somebody may have got is never sent again by itself | yes | yes |
| "Sent" is said only when the server has said yes | yes | yes, or when the message is in sent mail |
| What became of a lost answer is found out | nearly always | only if the server puts a copy in sent mail itself |

So with SMTP there is a moment where a lost connection, or a program that is killed, leaves a message that **may have been
sent**. The program does not guess, and does not send it again. The draft comes back, and the owner is told what was
done to find out, and to ask somebody it is for before it is sent again. Sending twice is worse than asking, and losing one without a word is worse still.

What can be done is to make that moment short.

## Decisions

### The last dot is a step of its own

Connecting, encrypting, signing in, naming the recipients and handing over the text can take a minute. During all of it the
server does not have the message, because the dot has not been said. So it is two steps, and the store knows which:

| Stage in the store | What is done | When it is cut off there |
|---|---|---|
| `placing` | Everything up to the dot. The connection is kept | Certainly not sent. It is done again from the beginning |
| `placed` | Nothing: the server waits for the dot | The same |
| `sending` | The dot, and its answer | **Nobody knows** |
| `filing` | The copy in sent mail | Look for the copy, and put it there if it is missing |

`sending` is written before the dot is said. If the connection was lost before that, or the server has already said something
else, the dot is not said, and the message goes back in line.

The server may take ten minutes to answer the dot (RFC 5321, 4.5.3.2.6), and is given them. A client that gives up sooner
makes the uncertain moment itself. The account does nothing else meanwhile.

### When nobody knows

First sent mail is looked through for the `Message-ID`, because some servers put a copy there themselves. That is done four
times over 15 seconds, because such a copy can come a little later. If it is there, the message was sent. If it is not, the
draft comes back with the notice `sent-unknown`. That there is no copy proves nothing: many servers
never make one, and we only do after a yes. So nobody is told that it was not sent, and the owner hears what was really done:

- It was looked for and is not there: it can have arrived all the same, and the safest is to ask somebody it is for.
- Sent mail could not be looked through, nine times in a row, or the server did not search when it was asked to: the same, and the owner is asked to look there.
  Nothing is said about what we have seen.
- The account has no folder for sent mail, or the server says that it is gone: it could not be looked for anywhere, and it can have arrived.

The draft says it too, and is sent again only by somebody who chooses to ([ADR 5](0005-sending.md)).

Those who were refused before the dot are written down together with `placed`, so the owner hears about them also when the
answer was lost and the copy was found.

### Each recipient has an answer

The rules are those of ADR 5, and so are the words:

- All are refused, each with a number from 400 to 499: nobody got it, and it is tried again every five minutes.
- All are refused, and one of them for good: nobody got it, and the draft comes back with what the server said.
- Some are refused: the others get it, once, and the owner is told who did not (`sent-partly`). It is not tried again for
  those who were only asked to wait. The owner can send it to them.
- The server refuses the whole message, before or after the text: from 400 to 499 it is tried again. Otherwise the draft
  comes back.

What the server says that it cannot take is found before the message is begun: one over its `SIZE`, and letters outside ASCII
without `SMTPUTF8` or `8BITMIME`. `compose` writes only ASCII, so the last two are for messages from elsewhere.

### The copy in sent mail

After yes, the message is put in the folder for sent mail with `APPEND`, marked as read. Before every try the newest 200
messages there are looked through for the `Message-ID`: a program that died in between has put it there, or the server did. Only
when it is not among them does the server search for it, because a server can say that nothing was found when it is there (ADR 6). What it
finds is read before it counts. After four tries that failed it is not asked to search, and the copy is put there if it is not among
the newest. The first look is five seconds
after yes, because a server that makes its own copy can be a little behind, and then there would be two.

`Bcc` is not in the copy, as it is not in what is sent. The store forgets it when the message is sent.

A copy that cannot be made is tried eight times. Then the owner is told (`sent-no-copy`) that the message was sent, and is
not in sent mail. It never counts as not sent. An account without a folder for sent mail can send, and hears the same.

### Where to send

An account has an address for sending beside the one for reading:

- `smtps://host` is encrypted from the first byte, on port 465.
- `smtp://host` begins in the open, on port 587, and must change to TLS with `STARTTLS`. Until then only `EHLO` and `STARTTLS`
  can be said. If the server does not offer it, or has said more before the encryption begins, the connection ends. What it
  said in the open is forgotten, and asked again.
- `smtp://127.0.0.1` and `smtp://[::1]` are not encrypted, like `imap://`. A name does not count, also not `localhost`: it
  can point anywhere, so there `STARTTLS` is needed.

Everything else is what `net` does for all: TLS 1.3, the certificate and the name are checked, and no setting turns that off.

It can have its own name and password. The password is in the vault, in a file of its own that is bound to this address, so
it opens for no other. It is asked for on its own also when it is the same one: a password for one server is not sent to
another because of a guess.

The address is tried when it is given: the program signs in there, and sends nothing. An account without one says that it
cannot send. It can be given or changed later. An account on a JMAP server sends through that server, and takes no such
address.

### `net` decides what may be said

As for IMAP, a list in `net` has what may be said, and all else is refused before the first byte:

- **An account that is read-only never opens a connection for sending.** It fails before the name of the server is looked up.
- Before encryption: `EHLO` and `STARTTLS`. After it: `EHLO`, `AUTH`, `MAIL FROM`, `RCPT TO`, `DATA`, `RSET` and `QUIT`.
- The text of a message only after the server has answered `DATA` with 354. Otherwise it would read the text as commands. A
  line with only a dot is refused in the text, so it cannot end before we say so, and so is a line that ends in another way
  than CR LF.

ADR 7 said that nothing with a literal is sent to an IMAP server, because one that says no reads the data as commands.
`APPEND` cannot be said without one. So `net` knows it: only `APPEND` may end in a literal, and only for an account that is
not read-only. Then exactly that many bytes are let through, and only after the server has said "+". If it says anything
else about it, nothing is. A literal that does not wait for an answer (`{n+}`) is still refused.

### What goes wrong with sending does not stop reading

They are two servers, or two doors to one. A password that is refused, a certificate that has expired, or a server that does
not answer is shown as the problem of the account, and the messages wait. New mail still comes. After a wrong password it is
tried again after five minutes, once for all that waits, so that the account is not locked. `mail sync`, or a new address or
password for sending, tries at once.

### The addresses that the owner can send from

IMAP and SMTP do not tell. The account's own address is used, and the owner can add others with
`mail account from ACCOUNT ADDRESS`. A draft says which one it uses (`--from`), and an answer to a message that came to one
of them uses that one. The server can still refuse it. Then the draft comes back with what it said. When an address is taken
away while a message from it waits, that draft comes back too.

## How it is tested

- `fake` speaks SMTP. It refuses at every step, now or for good, for each recipient, hangs up after any byte, answers slowly,
  never, or without end, and takes a message without anybody hearing the answer. It can put a copy in sent mail itself.
- `sync/smtp_tests.blood` sends through it while much goes wrong and the program dies at any moment. Everybody gets each
  message at most once. What the owner was told was sent, was sent. What came back as a draft was not, unless the owner was
  told that nobody knows.
- `scripts/mutants.txt` takes away the checks one at a time, and the tests must notice.
- `OVER=imap scripts/server-test.sh send` does it with a real server and a program that is killed again and again.

## What the code taught us

- A password that was missing when the daemon started was never read again, so the messages waited until the next start. Now
  `mail sync` makes the daemon look for it.
- A server that does not take the copy now, and one that never will, were told apart in the code and in no test. Taking the checks
  away one at a time showed that, and also that nobody had tried a copy that comes late, or an address that is taken away while a
  message waits. Those tests are there now.
- A message whose end could not be said waited for the next try and could not be taken back, because `sending` had closed its
  change. The line that opens it again had been taken out, since no test missed it. The test was missing, not the reason.
- One check could be taken away without any difference: that the server is quiet between its yes to `STARTTLS` and the encryption.
  What was put there in the open is refused by the beginning of TLS as well. It stays, because it gives the reason.

## What a real server said

`OVER=imap scripts/server-test.sh send` with 200 messages to two people, one of them hidden, while the daemon was killed again and
again:

| `SEED` | Kills | Came once to both | Nobody can know | Of those, came once | Twice, or missing without a word |
|---|---|---|---|---|---|
| 1 | 162 | 184 | 16 | 6 | 0 |
| 2 | 138 | 181 | 19 | 3 | 0 |
| 3 | 151 | 185 | 15 | 4 | 0 |
| 1, later the same day | 138 | 185 | 15 | 2 | 0 |
| 2, later the same day | 130 | 184 | 16 | 1 | 0 |
| 3, later the same day | 147 | 185 | 15 | 3 | 0 |

A message that nobody can know about has been through a kill between the moment when the store was told `sending` and the moment
when it was told the answer. About one in five of those had left, and nothing on this side can prove which. A program that is not killed
in that moment, and keeps its connection, has none.

## What is left out

- The name beside the address of the owner. IMAP and SMTP do not tell it, and there is nothing to set it with, so the address stands
  alone.
- `reply` and `forward` have no `--from`. They choose by themselves, and `write DRAFT --from` changes it.
- The change to encryption is tested in two halves: `net` with a server that has a certificate of its own, and `smtp` with an
  invented conversation. There is deliberately no way to tell the program to trust another issuer, so no test joins them. It was
  tried once by hand, in a container that trusted an issuer made for that: a message was sent, and the password was said only
  after the encryption. A server without `STARTTLS`, one with the name of another, one without TLS 1.3, one whose issuer is not
  trusted, and one that said more before the encryption were all refused before that.

- A message whose answer was lost, on a server that makes no copy, is a question for the owner. With SMTP it cannot be better.
- Signing in with a token, SCRAM or a certificate. `smtp` knows how to use a token, but nothing here gets one.
- A message that is refused later, by the server of the person it is for, comes back as mail.
- A server that makes its own copy much later than five seconds after its answer gives two copies in sent mail. Nobody gets
  two messages.

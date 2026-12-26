# 14. A signature belongs to an address, and one from another program is cleaned and then left alone

Date: 2026-12-25. Status: accepted. It replaces what [ADR 10](0010-writing.md) says about signatures belonging to an account.

## Context

There was one signature for each account, in Markdown. An account can send from several addresses, and many people have a signature
that was made elsewhere: a table with a picture, colours and spacing, in HTML. That HTML goes out with every message in the owner's
name, so a fault in it is worse than one in a mail that is read once. It also has to look right in programs that take out style
sheets and change colours in the dark.

## Decisions

**A signature is written at an address.** Others can use the same one, and one message can have any of them, since [ADR 19](0019-who-it-is-from.md). The account's own address has the empty name in the tables, so it follows when that address is
changed. Another address has its own, that of the account, or none, and none is a choice: the signature is kept for another time. For
each address, answers and forwards get the same, a short one, or none, or what the account's own address says. Writing a
signature is choosing it. A short one that is kept for the address itself is used for its answers, also when its long one is that of the
account, and after that the short one of the account. When there is none, the long one is used. An address that is to have none is not
given a short one: that is refused, and never kept without being used.

**It is still not in the draft.** It is put in when a message is shown and when it is sent, by the same code. So a change of sender
changes it, and an agent's message has the owner's. Every change to a signature or a name gives each draft in the account a new
version: a yes from the owner, or a send, is for what was seen. That is also so for drafts from other addresses, which is more
than is needed and easier to be sure of. So do the drafts in other accounts that have it.

**One message can go without it.** That is a field of the draft, so it lasts when the draft is opened, taken back, or changed by an
agent. Only the owner can change it, since it is about who is said to have written the message. It is taken back when the message is to go
from another address.

**HTML is cleaned by the same code as a stranger's mail** ([ADR 4](0004-safe-html.md)), with the same list of what is allowed. The
differences are in one place, `safe/sign.blood`:

| | Mail that is shown | A signature that is sent |
|---|---|---|
| Style sheets | Read and limited to the message | Left out, and so are classes and ids |
| Pictures by address | Left out until the reader asks | The address stays, `https` only |
| Pictures in the file | PNG, JPEG, GIF and WebP | The same, up to 32,768 characters each |
| Hidden text | Hidden | Left out: the owner does not see it, so it is not sent |
| Size | Up to the limits of a mail | 256 KB in the file, 64 KB when it is clean. Above that it is refused, and never cut |

The owner is told in words what was left out. Cleaning it twice gives the same as once, and a random test checks that. It is
cleaned when it is brought in, and again each time it is shown or sent, so a mistake in the store does not go out.

**Both versions are shown before it is kept.** Bringing in a file says what it would be, and only `keep` uses it. What the window
sends back is the HTML that was shown, and not the name of the file, which can be another file by then.

**What is clean is sent as it is.** Nothing is moved, joined or given another colour, so tables and spacing hold. Many programs
take out style sheets, so all styles are on the tags already. A page that says it is ready for dark gets a dark page behind it
in some programs, with the colours in it left alone. Dark letters from another program would then be gone. So a message
whose signature has a colour does not say that it is ready, and the program that shows it does what it does with any other mail.

**The program never fetches a picture from a message.** The one who gets the mail does. The pictures of the owner's own signatures are fetched once by the daemon, to
show them, since [ADR 19](0019-who-it-is-from.md). A picture that is not here is a frame of the size that the HTML says, with the
alternative text in it. The text version is made without the pictures, unless there is nothing else.

**The text version has the line `-- ` before the signature**, as mail programs know it (RFC 3676), and one that was written there by hand
is not doubled. The HTML version is in an element with `id="signature"`. `core/trim` knows both. What is in our own element is
left out of Markdown up to 10,000 bytes, on any number of lines, and what else is taken for a signature has the lower limits
that it had. A long text that only says it is a signature is kept, so nobody can hide much in one.

**The signature of a server is an offer.** A JMAP identity can have one, in text and in HTML. It is somebody else's until it is cleaned. It
is offered as long as the owner has not said what the address has, and it is not used before that. Its text is letters and not
Markdown. "No" is an answer, and it is not asked again. Nothing about it is ever changed on the server.

**The name before the address is set in the same place**, also for IMAP, where the server has none to give. Without one, the name of the
identity is used.

**Reading takes read access, and changing is for the owner.** An agent sees the signature with each draft, and in `list-signatures` and
`show-signature`, which are the tool `read_signatures` over MCP. It can change none of it at any level, because a signature goes out with every message, also those that
the owner writes.

**The version of the protocol between the daemon and its clients went up to 5**, and to 6 with ADR 19. An older window would not know that a draft goes without its
signature, or that there is HTML in it.

## The store

One new step makes `signs` and `sign_uses`, copies what was in `signatures`, and adds four columns with a value of their own. Nothing is
taken away: the old table stays and is not read. A program from before the step refuses a store with it, as after any step.

## What it does not do

- The window draws a signature in HTML since [ADR 19](0019-who-it-is-from.md). It does not draw the HTML of mail.
- The window reads a file by its whole path, which is written or pasted. There is no list of files to choose from, and `~` is not understood.
- In the window, a file becomes the short signature only when the draft has a short one already. `mail signature file 1 FILE --short` always can.
- What the palette says about signatures is there while a message is being written, since it is about the address that it is sent from.
- A signature that has a colour and is meant for dark mode cannot say so.
- It was not tried in other mail programs. The tests look at the bytes that are sent.

# 19. Who a message is from, and the signature under it as it will be seen

Date: 2026-12-25. Status: accepted.

## Context

Somebody with many accounts, and many addresses in one of them, has to see at a glance who a message is from, and change it without
losing what is written. The address stood in the row of actions above the message, and was changed in the palette in the middle of the
window. A new message went from the first account, whatever was used last. An answer went from another address of the account only when
the owner had added it by hand, and never when the server had named it.

## Decisions

**From is a line, above To, with a list right under it.** All of the line opens the list, and so does `Ctrl+Shift+E`. The list is
one piece of code, `app/lists.blood`, that is given its lines and knows nothing about the sheet, so it can lie by any line of a new layout.
It has a field that narrows it, takes the keys while it is open, and gives the cursor back to where it was. It lies over the sheet and
changes nothing in it, so nothing that is written can be lost.

`docs/window.md` gives From `Ctrl+Shift+F`. That key adds a file now. A key that already does something else in the same place is not
moved without the owner, so From has another until the new layout decides over all of them.

**The five addresses used last come first**, then all of them by account. When an address was used is not kept anywhere: it is read from the
40 newest messages in each folder with sent mail, and from what waits to be sent. So it is right from the first day, and counts
what was sent from a telephone. What an agent has waiting is not the owner's use. Its messages in the folder cannot be told from the owner's.

**What cannot be used is not offered, and what is closed says why.** An address that the server does not take is not in the list, also when
it is the account's own. An account that is read-only is there, says so, and cannot be chosen, because somebody who
looks for it would otherwise think that it is gone. `list-signatures` says all this, as `sends`, `read_only` and `last_sent`, so
the command line and agents know the same.

**An answer goes from the address that the message came to.** That is the first of our addresses in To, and then in Cc. The account's own
address is one of them, and does not go before the others. It gets no copy of an answer that goes from another. When none is there, and the message was written by one of our addresses, it is that
one. A message that is passed on goes by the same rule. Only addresses that are written in full count. A server can say that
every address at a domain can be used, and then a colleague at that domain who got the same message would look like us.

**A new message goes from the account that is open**, from its own address, or its first when the server does not take that. In all
other places it goes from the address used last. A read-only account is never the start of a new message when there is another.

**A signature in HTML is drawn, and not described.** `safe/card.blood` places what `safe/sign.blood` lets through: tables in tables, cells with
their width, space, borders, ground and place up and down, blocks, lists, pictures, and letters with their size, weight and colour. It is
pure. The one who asks says how wide words are, so all of it is tested without a window. `app/cards.blood` measures the words, and puts the marks on
the screen. This is not a browser, and is not meant to grow into one for mail. What it does not know it passes over: `float`, `opacity`, space between
letters and capitals of two sizes. Every font is that of the window, or one with letters of the same width when that is what is asked for.

There are limits: 3,000 elements, 48 of them inside each other, 600 cells in one table, 3,000 marks, and 4,000 pixels on the longest side. Above one of
these, or when the signature is more than twice as wide as the room, its words are shown, as they were before. One that is
a little too wide is made smaller, with everything in it. One that is high has a place of its own that rolls, so the text above keeps three lines.

**In the dark window, a signature with a colour stands on a light card.** It was made for a light page, and most of those who get it see it
on one. The colours in it are not changed, since then it would not be what is sent. One without any colour has the letters of the window.

**It is a picture.** Nothing in it can be written in, and no link in it opens. A screen reader says its text version.

**The window asks for the HTML once for each version of a signature.** The list of signatures has a mark for each, the beginning of the SHA-256
of its HTML, and the words are shown until the HTML is there.

**The daemon fetches the pictures of a signature, once.** The program still never fetches a picture from a message. A signature is the
owner's own HTML, which goes out with every message, so whoever has its picture hears from everybody who reads those. When a signature
is kept, the daemon asks for each `https` picture in it and puts it in the store. Those that were there before get theirs the first time that the
daemon runs. What a server offers, and a file that is only looked at, ask for nothing. A picture inside the file is used as it is.

What the one who has the picture learns: the internet address of this computer, when it asked, and that a program which calls itself `mail` did. The name in the
address is also seen by the server for names and by the network, as with any page. Nothing says who asks, there are no cookies, and every program
like this says the same words. It happens once and not when something is written, read or sent, so it says nothing about that.

| | |
|---|---|
| Asked | `https` only, with all checks of the certificate. At most three times to where the server points, and each place by the same rules |
| Never asked | This computer, a local network, and all other ranges that are not given out on the internet. The name is looked up once, every address behind it is looked at, and the connection goes to one of those. One address on the inside is enough to refuse |
| Kept | At most 1 MB, by its first bytes PNG, JPEG, GIF or WebP, whatever the server calls it. 8 for one signature and 64 in all. When there is no room for all of one, those that fit are fetched and the others are drawn as missing |
| Time | 20 seconds for one, one after the other, in a task of its own that no account waits for |
| Tried | Once. That it is begun is in the store before anything is said. When the program ended meanwhile, it is begun again, at most three times in all |

One that failed is not tried again before the owner asks, with `fetch-signature-pictures` in the catalog. A picture that is here stays until another has come. One that
no signature has any more is thrown away. An agent can do none of this, and what it writes in a draft is not a signature. The log says that a picture was fetched, or was not, and not from where.

Showing never waits for it. There is a frame with the words of the picture until it is here, and the window reads the signature again when the mark says that
something has come. What is sent has the address, as before, and a test holds that it does not change by a byte.

**Any signature can stand under one message.** Under the signature is a line, "Signature: NAME", that opens the list of all of them, with the first words
of each and how many addresses have it. So do a click on a drawn one, and `Ctrl+Shift+G`. `docs/window.md` gives that `Ctrl+Shift+S`, which leaves the
signature out now, and is not moved for the same reason as above. The choice is a field of the draft, beside the one that says that it goes without.
So it lasts when the draft is closed, is what is looked over before sending, and is what is sent. It is the number of the signature and not a copy of it: a
signature that is changed is changed in the drafts that have it, and each of those gets a new version. When it is removed, the draft has that of its address.

**Another From takes the signature of that address again**, whatever was chosen before, also "None", and the window says "Signature now: NAME". The store
does this and not the window, so it is the same for the command line and for an agent. Otherwise a message could go out for one business with the logo of
another. Who wants the other one after all chooses it again. When both are said at once, both are done. The address that the
message goes from already is not another one, so choosing it once more changes nothing.

**Several addresses can have one signature, and none of them has a copy.** A signature is still written at one address, and has a number that is never used again. Another address
can say that it uses that number, in the same account or another. A change to it is a change for all, and the window says for how many while it is changed.
Changing the words does not say who uses it. Writing one for an address does, as before. Taking the signature of an address away takes away its own when it has one,
and otherwise only stops it from using the other. When an account goes away, a signature of it that an address of another account uses moves to that address.
When every address that uses it has one of its own too, it goes away with the account, and they have their own again.

**A signature has a name**, for lists. It is the address it was written at, until the owner says another one. It is never sent.

**Only the owner chooses.** An agent can write a draft from any address of an account that it may write in, and gets the signature of that address. It cannot choose, change, name or
leave out one. A number is refused in the same words whether there is such a signature or not. What it reads in a draft is the words that go out, and not
which signature they are: that can belong to an account that it does not see. When it gives a draft another address, what the owner chose falls away, also when it
gives the first one back. The draft has a new version then, so it is not sent before the owner has seen it. For the same reason `list-signatures` leaves out the number and the
name of a signature that is written in such an account.

**A yes is for the signature that was shown.** What the owner agrees to is sealed with the text and the HTML of the signature, so another choice, or a change
to the one that was chosen, needs a new yes.

The version of the protocol between the daemon and its clients went up to 6: an older window would show, and save, a draft without what was chosen for it.

## What it does not do

- A computer on the same network can have an address that is given out on the internet, as is usual with IPv6. That cannot be known from the address, so it would be
  asked, and so would this one at such an address of its own, with `https` and a certificate that has to be right for its name.
- A picture that failed because the computer was not on the internet is not tried again by itself.
- An address has at most one long signature of its own and one short one. All others belong to no address: they are written on the page "Signatures" in the settings, or with
  `write-signature`, and any address can use them, also for answers. They are in the same table with account 0. One that is deleted is gone for all that have it.
- The list under a draft does not show the signatures drawn, only their words. The page in the settings draws them.
- A message that came through a list, or as a hidden copy, names none of our addresses. Its answer goes from the account's own, or from its first when the server does not take that. The
  headers that some servers add about the delivery are not read.
- The drawing was compared with that of one browser, by eye and with a few signatures that were made for it. Letters are a little wider or narrower than there.
- A signature is drawn in the draft and before it is kept. In a message that has come, HTML is shown as before.
- The window shows the account's own address in an answer for the moment until the store has made the draft.

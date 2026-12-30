# 31. Feeds: what is new on a page comes as mail

## Context

The owner reads some sites and wants what is new there beside the mail, without another program and without a server that knows what is read. Nobody has to have a
mail account for it.

## Decision

- **An article is a message.** It is written as one, with the text of the feed as its HTML, and goes in the store as mail does. So reading, searching, marking, moving and
  undoing need nothing new, and its HTML goes through the same cleaning. No picture in it is ever fetched.
- **They have an account of their own** with a folder for each feed, and no server, address or inbox. It is made with the first feed. No article is counted with the
  mail, none can be answered, and nobody can send from there.
- **The sender is `no-reply@feed.invalid`.** No real address can end like that, so an article is never taken for mail from somebody.
- **An article is known by the address of its feed and the name that it has there.** It comes once, also when its title is changed or it was moved or binned here.
- **Only `https`, and the same guard as for the pictures of signatures** ([ADR 19](0019-who-it-is-from.md)): no address on this computer or the network at home, a limit
  on time, size and how often it is sent on to another page, and no cookie. It asks once an hour, and after a failure in a quarter of an hour.
- **An address of a page is enough** when the page says where its feed is. That is looked for once, and kept.
- **A feed is as hostile as mail.** It is read in time that grows with its length, at most 4 MB and 100 articles of it, and one that is broken gives what could be read.
  A folder takes no more when it holds 5,000 articles, because a feed can give the same ones a new name each hour.
- **Following is a thing of the owner** ([ADR 45](0045-things.md)), can be undone and is not for agents. When it ends, the articles stay.

## Consequences

A site sees the internet address of this device once an hour, as from any reader of feeds. A page that needs a sign-in cannot be followed. Each device asks for
itself, and what is read on one is not read on another. JSON Feed is not read. Of the articles that are there when a feed is new, 10 are unread.

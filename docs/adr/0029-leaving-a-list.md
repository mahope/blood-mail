# 29. Leaving a list

Status: accepted. Date: 2026-12-30.

## Why

A newsletter says in its headers how to get off it. Most people look for a small link at the bottom instead, and open a page that a stranger has made. The program can say who will be told,
and tell them, without opening anything.

## What a message can say

`core/leave_list.blood` reads `List-Unsubscribe` (RFC 2369) and `List-Unsubscribe-Post` (RFC 8058). Whoever sent the message wrote both, so they are an offer and nothing more.

| The message has | What the owner is offered |
|---|---|
| An `https` address, and the word that one request is enough | The program sends that request after a yes |
| Only an address to write to | A draft with the subject and the text that the list wants. The owner reads and sends it. An account that only reads cannot send it, and is told so |
| Only an `https` address | It opens in the browser after a yes. The program never fetches the page |

- **Two of the same header are none**, because nobody can say which one is meant.
- **A `mailto:` address gives one recipient, a subject and a text.** `cc`, `bcc`, other fields and line breaks in the subject are left out.
- **In spam and for mail without the header there is no button.** Asking tells a stranger that somebody reads mail at the address.

## The request

`net/leave.blood` sends `POST` with `List-Unsubscribe=One-Click`, and no cookie, no language and nothing about who asks, apart from what is in the address.

- **The address is a stranger's**, so it goes the same way as that of a picture ([ADR 4](0004-safe-html.md)): only `https`, only to computers on the internet, and to the very address that was looked up.
- **It is not followed to another page, and not tried again.** The answer is not read. A code from 200 to 299 means that the server heard, and the program says "Asked", not "You are off the list".
- **This is a request on the network that has nothing to do with the owner's mail server.** So an account that only reads can use it. Its own server still hears nothing.

## Who can ask

- **Only the owner**, through the action `unsubscribe`. An agent has no tool for it, and is refused when it tries.
- **Nothing asks by itself.** Reading, showing and searching a message never sends it.
- **The question comes first**, with staying as the first choice. It says who the message is from, which computer is told, and whether the owner's mail server has written that the message
  really is from there (the first `Authentication-Results`). Without that word it says so.
- **Two clicks are one request.** The daemon writes `asking` about the message in the store before it sends, and what came of it afterwards ([ADR 28](0028-things.md)). One that was asked is not asked
  again. When the program was ended before the answer, it says that nobody knows, and the owner can ask again: being taken off twice does no harm.

## What comes after

- **The rest from the same sender** in the inbox is offered to be archived, as one change that can be undone.
- **`list-newsletters` finds those that are never read:** three or more messages in the last 180 days, none of them opened, and with a way to leave. It is worked out when somebody asks. A list that was asked to
  stop is not there, until it sends again.

## Not done

Nothing is left automatically, and several lists are not left at once. A signature with DKIM is not checked by the program itself.

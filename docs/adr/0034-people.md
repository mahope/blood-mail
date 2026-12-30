# 34. What the owner knows about people

Status: accepted. Date: 2026-12-30.

## Why

The program knows who the owner has written with from the mail alone. What it cannot know is that somebody would rather have a call, when their birthday is, who is on
the board, and the people that have never written. That is in the owner's head, or in the contacts on a phone or a server.

## What was decided

- **It is about an address, and not about an account.** A note, a birthday and a name are things ([ADR 28](0028-things.md)) of the kind `person`, in `store/known.blood`. No server is
  told, it is only on this device, and an agent sees none of it: who is offered as a recipient to an agent has the name that the mail gives.
- **The note stands by the open message**, where it is of use, and the birthday on the day itself. Both are written on the card about somebody and in the settings.
- **A group of recipients is a name and addresses.** Its name is offered after the people while a recipient is typed, and is never chosen beforehand. What goes in the field is the
  addresses, so that the owner sees who will have the message, and everything that is checked before sending sees them too. A group that is changed later changes no draft.
- **Contacts are brought in once, when the owner asks.** They are not kept alike with where they came from, and nothing is changed there. Contacts with the same title take the place of those
  before, in one step that can be undone. What the owner wrote goes before what the contacts say.
- **A file is read by `core/vcard.blood`**: a name, addresses, a birthday and a note, in the versions 2.1, 3 and 4. Pictures and links are passed over, and nothing is fetched.
- **A server is asked with CardDAV**, by `daemon/contacts.blood` through `net`. It is found from `/.well-known/carddav`, or is the address of one book. The connection can only read:
  `net.Client.look` sends PROPFIND and REPORT and nothing else. Every address that the server gives has to be on the same server, also after a redirect, because the password goes with it. If not,
  the other address is said and nobody is asked.
- **The window asks the server of an account** with the password that is in the vault, after the owner has pressed the button for that account. The command line can ask any server: it asks
  for the password each time and does not keep it.

## What it does not do

- It does not sign in for contacts at a provider that is signed in to with a browser. That needs a permission that the owner has not given.
- It writes no contacts anywhere, and does not look for new ones by itself.
- It has been tried against a scripted server only.

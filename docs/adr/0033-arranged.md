# 33. How the owner has arranged accounts and folders

Status: accepted. Date: 2026-12-30.

## Why

With several accounts the owner wants to call them something, tell them apart by colour, choose what is in the list of all inboxes, and have the folders that are used
most at the top. Servers are also wrong about which folder has the sent mail, and then Waiting lists people who have had their answer.

## What was decided

- **It is kept as things** ([ADR 28](0028-things.md)) of the kinds `account`, `folder` and `inbox-group`, in `store/looks.blood`. No server is told, so all of it works for an
  account that is read-only, and it is only on this device.
- **A colour is kept by its name.** The window decides what it looks like. Without a choice an account has the colour of when it was added, so another order changes no colour.
- **The name that the owner gives stands beside the one from before.** An account is found by both, and no two accounts can have the same.
- **What the owner says that a folder is for goes before the server**, also each time that the server is asked again. What the server said is kept with the choice, and comes back
  when it is taken away. Only sent, archive and spam can be chosen, one folder for each. An inbox, the bin and the drafts are not something else. Where folders are labels
  the server knows them by a mark, so nothing can be chosen there.
- **Waiting needs nothing more.** It is worked out from the folders each time it is shown.
- **The same mail in two accounts is one line in All inboxes and in a group.** It has to have the same Message-ID, date, sender and subject. It is shown in the first account
  that can be changed, and hidden in the other only when the first copy is in the inbox or was read, and not when it was taken for spam. Mail is hostile: somebody who copies a Message-ID hides
  nothing with it, unless the rest is the same too. In the inbox of each account it is always there.
- **The number of unread counts each copy**, as the numbers of the accounts do.
- **An agent sees none of it.** Its list of all inboxes is every message in what it has access to.
- **What was opened last is a fact about each message**, at most 500 of them. The owner can turn it off and forget it, and it is not in the audit log which message it was.

# 28. One place for what the owner makes, and for what is said about mail

Status: accepted. Date: 2026-12-30.

## Why

Templates, rules, groups, notes, pinned and muted threads, and whether a machine wrote a message all have to be kept. With a table for each, the format of the store would
change with each of them. An older version cannot open a newer format, and the store is copied before each change ([ADR 11](0011-updates.md)). So the format changes once.

## What there is

**This is format 22 of the store**, in `store/mine.blood`:

| Table | What it holds | Can be undone | Goes with |
|---|---|---|---|
| `things` | What the owner made: a random name, a kind, an account or 0, a place among its kind, and JSON | yes | its account |
| `thread_facts` | What is said about a thread: at most one text of each kind | yes | the last message of the thread |
| `message_facts` | What the program found out about a message | no, it can be worked out again | the message |

- **The store does not know what a kind means.** One that this version has never heard of stays as it is, so a later version finds it again.
- **Everything else refers to a thing by its name**, never by its number in the table. The name is the same on another device, and the number is not.
- **Undo is the same one as for mail.** It puts back exactly what was there, with its time, and refuses when something else was said since. Things are put back all or none.
- **When threads turn out to be one**, what was said about any of them is said about the whole, and where two do not agree, what was said last. This is not as for a snoozed
  thread, which comes back unless all of them were away.
- **No server is told.** So all of it works for an account that is read-only.
- **Nothing of this is shared with other devices yet.** The names are made so that it can be later, and `devices` ([ADR 27](0027-devices-client.md)) does not read these tables.
- **An index on the Message-ID** finds the same conversation in several accounts. Each account still has its own threads.

## Going back

A version from before this says that the store is too new, and the way back is the copy from before the change, as in ADR 11. What was made since is not in that copy.

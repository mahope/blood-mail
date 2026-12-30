# 45. One place for what the owner makes, and for what is said about mail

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
- **After a month** it cannot be undone any more, and the text from before goes, as for a deleted draft. A text that is written in small pieces is one change while it goes on (`grows`).
- **When threads turn out to be one**, what was said about any of them is said about the whole, and where two do not agree, what was said last. This is not as for a snoozed
  thread, which comes back unless all of them were away.
- **Undo after threads became one goes by what the change itself saw.** Say that b was muted, then a and b were muted together, and then they became one thread. Undoing the last
  change takes the mute from the whole thread, also the one that b had before, because the change did nothing to b and so kept nothing about it.
- **So the owner's own words are never the value of a fact.** They are a thing, and the thread gets a fact with a kind of its own for each: `note:NAME`, `folder:NAME`, `remind:NAME`. Two notes are both
  there when their threads become one. The JSON of the thing has the Message-ID, so it can be tied to the mail again when that was gone. `thread_facts` gives all that is said about a thread.
- **A task for an agent is the exception**: all of it is in the fact `task:NAME`, because a summary has to go with the mail ([ADR 46](0046-tasks-for-agents.md)). So it can be 64 KB.
- **A value never has the number of an account in it.** `things.account` is the only place, because only that is looked after. On another device the same account has another number, so when things are shared
  one day, the account has to be named by its piece and given its number there.
- **The owner's changes go through `actions.run`, and nothing else calls `keep_things`, `drop_things` or `set_thread_facts`.** So a change ends the trial of a new version before it is made, as every other change
  does, and the copy from before is not put back over it by itself. It is in the audit log too. Facts about messages are the program's own and need no line.
- **A value about a message or a thread has at most 1 KB**, apart from a task, because it is in an index or there is one for each. Only a thing holds a text, up to 256 KB.
- **No server is told.** So all of it works for an account that is read-only.
- **Nothing of this is shared with other devices yet.** The names are made so that it can be later, and `devices` ([ADR 27](0027-devices-client.md)) does not read these tables.
- **An index on the Message-ID** finds the same conversation in several accounts. Each account still has its own threads.

## Marks and folders of the owner's own

The nine marks and the folders that are only here are both a fact about a thread: `mark:N` and `folder:N`, in `store/own_places.blood`.

- **They are not copies.** A folder that kept its own copy would be a second place to delete from, and the owner would have to know which one was meant. So a thread is in a folder as long as it is
  in the store at all, and is not shown while it is in the bin or in spam.
- **The number is what counts.** A mark can be called something else, and what has it still has it. A folder has a random number, so two devices do not give two folders the same one. The name is in a thing, because
  it is the owner's own words.
- **Removing a folder removes the thing and not the facts.** Then undo is one step and brings back everything that was in it. The number is never used again, so nobody sees those facts.
- **An agent hears of a folder only when something in it is in an account that it may see**, and counts nothing else. A name can say something about the rest. A mark that the owner has named has its first name for an agent until then.
- **Two folders can have one name**, when one is brought back after another was made with it. Refusing the undo would keep mail out of its folder. So the second is shown as "Case (2)" until it gets a name.
- **The marks have names from the start**, so that the first press of a key means something. They are only suggestions: nothing in the program acts on what a mark is called.

## New senders

- **Who is new is found out once, when a message comes**, and is the fact `new-from` about the message, with the address. To work it out for a whole inbox each time would be slow, and somebody who writes twice would not be new the
  second time. Mail that came before the choice says that its sender is known. Spam and the bin do not.
- **What counts is when a message came to its server**, and not its `Date`: a sender writes that, and an old one would let everything after it in too. Only imported mail, which has no server, goes by its date.
- **Each account decides by itself**: who has written to it, whom the owner has written to from it, and what the owner said. An agent can see one account and not another, and would otherwise learn from the first who the owner knows in
  the second. So a friend who writes to another address of the owner is new there. The answer is kept with the number of the account in its name, so it has to get another name if it is shared with other devices one day.
- **An address that nobody reads is not in the list of people.** The fact `known-from` is on its messages instead, and on the newest of each when this is turned on. To look for it in all mail would take longer with each message, and
  anybody can have a new such address in each of theirs.
- **Who is kept out is worked out in five questions about all of them together**, and again only after something was written. Strangers decide how many there are.
  `bench` measures it with 10,000 of them on top of 30,000 other messages. On a shared computer that was busy with other work it took 0.13 seconds to find them, 0.34 to list the first 50 threads that are
  left, where it takes 0.04 without them, and 0.21 to count the unread mail of all folders.
- **The answer is a thing about the address**, so it can be undone, and one answer is about everything from there to that account. There is room for 5000. It goes with the account.
- **The lists of the inbox leave such threads out as they do a snoozed one**, and the numbers of unread mail with them. A thread with one message from somebody known, or from the owner, is always in the inbox.
- **An address can be forged**, so this is about quiet and not about safety. Nothing trusts a sender more because it was let in.
- **"No" deletes nothing and moves nothing.** Mail that the owner cannot find is worse than mail in the wrong place, so it has a place too.

## Going back

A version from before this says that the store is too new, and the way back is the copy from before the change, as in ADR 11. What was made since is not in that copy.

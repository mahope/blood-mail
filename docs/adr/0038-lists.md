# 38. A list with people and machines apart, and other ways to have it

Status: accepted. Date: 2026-12-30.

## Why

Most mail is from machines: newsletters, receipts, alerts. It hides what people wrote. The owner should be able to look at one or the other, at only what is unread or has a
star, have some of it first, or have it in another order. A page of a list was made by reading threads one by one until the page was full. With a filter that leaves out nine
of ten, a page is either short or takes ten times as long, and nobody can say how many there are.

## What was decided

**The whole list is laid out in memory from a few columns of each message**, and only the lines of the page are read as a whole (`store/arranged.blood`). So a page is short only
when it is the last one, no thread is on two pages, and the numbers beside the groups are counted in the same list as the lines. It is not measured yet.

- **Who a person is.** What the owner said about an address comes first. Then it is what [ADR 18](0018-later.md) says for who waits for an answer: a mailing list, an automatic
  answer or an address that nobody reads is a machine. It is noted on the message when it comes, and for older mail a little at a time while nobody waits. **A message
  that nobody has looked at yet counts as one from a person**, so that a mistake never hides a letter.
- **A thread that a person has written in is with the people**, whatever a machine adds to it.
- **Nothing is moved, and no server hears of it.** The groups are only a way to look, so they work for an account that is read-only. `All` is always there.
- **The parts of a list by date** are what is pinned, unread mail from those who always come first, all that is unread when the owner chose that, and the rest. A thread is in
  the first of them that fits. The one that is open stays where it is while it is read (`hold`).
- **Pinned, muted and followed** are kept for the thread ([ADR 45](0045-things.md)). A muted thread is never lifted to the top and never told about. It is still in its place.
- **What is said about a sender** is a thing of the kind `sender`. Its name is made from the address and is not random as those of other things, so that two devices that say
  something about the same person speak of the same thing.
- **All that is found is changed where it is found.** `change-all` takes the words of the search or the list, never a long list of messages from who asks. The owner first
  sees how many messages it is, and the change is refused when that number is not the same any more. It is one change with one undo.
- **An agent** gets the same lists, can change only in accounts where it may, and is paused when it changes too much, as with everything else. It cannot see or change what the
  owner said about senders.
- **What is archived by a day takes whole threads**, so a thread in which something is newer than the day is left alone (`unless` in `change-all`).
- **What was archived can stay, faint, for a week.** It is read from the steps that can be undone, and its button undoes the step it came from, with all that was in it.
- **Between the hours for mail the inbox is not read at all.** A page that only covered the list would leave keys that archive what cannot be seen. A phone has no such hours yet.
- **Whether something new is told of** is asked in one place (`app/heed.blood`): never for a muted thread, and first for who comes first and for what is followed. Everything that tells of new mail uses it: the message of the system, the phone and the
  sound. A followed thread, and who comes first, are told of also from an account that is left out, at a quiet time and when only people are told of; with messages switched off
  nothing is told. A sound is only played for an account that has one chosen. The number by the icon is without the unread of muted threads (`Folder.hushed`).

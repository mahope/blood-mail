# 26. What a removed account leaves

Status: accepted. Date: 2026-12-26.

## Why

Removing an account took its rows, its drafts and its passwords away, and said that they were off the device. The text of the mail could still
be read in `mail.db`, for two reasons:

- SQLite does not wipe a row that is deleted. Its bytes stay in pages that nothing uses, until something else is written there.
- The search index has no copy of the text (`content=''`, `contentless_delete=1`). Deleting a message only marks its number as deleted there. The words and
  their places stay in the index until the engine happens to merge that part of it. Writing the file anew does not help, because the engine sees the index as in use.

## Removing an account is not deleting mail, unless it has no server

- **Deleting a message** moves it to the trash, here and on the server, and can be undone.
- **Removing an account** takes the copy on this device away. Nothing goes to the trash, nothing is sent or put in the queue, and nothing is changed on the server.
  The mail comes back when the account is added again. What was only here does not: sent mail that the server has no copy of yet, changes that it has not got yet, drafts,
  signatures that no other account uses, what is snoozed, reminders and the settings of the account. Nor does what was said about its mail: marks, places in folders of the owner's own, tasks for agents with
  their answers, and which new senders were let in or kept out. The folders themselves stay, because they belong to no account. The catalog, the window and the command line say this.
- **Mail that still waits to be sent** stops the removal, unless the account is read-only: then it is a draft again, and goes with the drafts. Sent mail whose copy has not reached the server does not: that server can be gone for good, and then the account could
  never be removed. So it is said instead, near the button.
- **An account without a server**, such as one with imported mail, has its mail only here. Removing it deletes that mail, and it can be the only copy. When it is not known
  whether there is a server, the same is said.

Every place where an account can be removed says so.

## What is done

1. The rows go in one transaction, as before, and the same transaction writes down in the table `remains` that something is left. From then on the account is gone for everybody.
2. The search index is made again from the mail that is still here, at most 50 messages at a time and fewer when they are large, in a second pair of tables. The first pair is searched until the
   second has everything. New mail goes in both. Then the first pair is dropped, in the transaction that says that the second is used. Before that the second must have
   exactly the messages that are here. That is looked at in one piece, by the numbers of all messages, so with much mail this last part takes longer than the others. If not, it is made again from the beginning. A message that is gone or damaged is found by its subject and sender only. When one
   cannot be read for another reason, the part is not done, and is tried again later.
3. The file is written anew with `VACUUM`, and the log is emptied. Only then is the note removed.

The daemon does this. Step 2 goes on between the questions of the window and other programs. Nobody is answered during step 3, so it waits until
nobody has asked for anything for five seconds, and a second more for each 10 MB that is in use. After a day it waits no longer for that, because a program can ask for
something all the time. The day is counted from when step 2 ended, again from the start of the daemon, and again from when step 3 went wrong. So where it says below that step 3 is tried again after an hour, it waits for a quiet moment then too, for a day at most. Without a daemon `mail account remove` does all of it before it ends. While that command or `mail sync` clears away without a daemon,
it has the store, so another command or a daemon that starts then can be told that the store is in use, and for a version on trial that does not count as a start.

The two pairs are `words` and `marks`, and `words_b` and `marks_b`, because such a table cannot be given another name safely. A later step in the schema has to ask which
pair is used.

**This is format 20 of the store.** The table alone would not need a new number. But a version that knows only `words` would write new mail in an index that is not used, or find none
at all. With the number it says that the store is too new, the table is made in a copy that then takes the place of the store, and the way back is the store as it was ([ADR 11](0011-updates.md)).
How far the clearing has come is in the store itself. So when a version is given up and the old store comes back, what it says is about itself.

## When it does not work

The account is removed in any case. The window, the phone and `mail status` say that something can still be read, and why, until step 3 has ended. The audit log has `clear-store` with
`ok` or `failed`, once for the same trouble, also when the room that it needs has changed since. An agent is not told.

| What happens | Then |
|---|---|
| The program is closed or killed, or the power goes | It goes on from there at the next start. Without a daemon, at the next `mail sync`, when it is time |
| The disk is too full. Each part of step 2 needs 64 MB, and step 3 twice what is in use and 64 MB | That is looked at before each part, and the file is as it was. It is tried again after an hour. When that is, is in the store, so starting again does not try sooner, and neither does `mail sync`. Removing another account begins anew, at once |
| Writing fails all the same | The engine gives up the file, and nothing can be read. So the file is opened again at once, for this user only as always, the owner goes on reading, and it is tried again after an hour. Opening it is tried twice. When it still cannot be opened, the daemon ends, as it does whenever it cannot read the store, and the system or the app starts it again. `mail account remove` says that something can be left when it cannot see it |
| The clock is set back | It does not wait longer for that |
| A backup is being made, or something else reads the file | The same, or as soon as the backup has ended |
| More than about 1 GB is in use. The engine takes at most 262,144 pages in one piece | The words are out of the index, but the text can be in pages that are not used. It is tried again, and works when there is less mail |
| A message is damaged in the file. Step 2 goes on without its text, but step 3 reads the same pages | The engine refuses a message that is cut short, as the tests show. The reason is said, and it is tried again after an hour. Other damage may go unnoticed, and then we do not know whether the rest of that message is still there. The rest of the mail can be read and searched, and the words of the account are out of the index. But its text can be in pages that nothing uses for as long as the message is damaged. We do not take the damaged message away to get done: it is the owner's, and can be the only copy |
| A new version is on trial | Nothing is done before it has worked, and the store itself refuses it too. When the trial cannot be ended, it is still said that something is left |
| A store waits for its copy from before an update | It is not opened before that has come, so nothing is done in it |

## What still has the account

- **The small copies** in `mail.db.small` ([how they are made](../backup.md#the-small-copy-of-each-day)) have its drafts, signatures and settings, and its mail if it had no server. They go when there are seven newer ones, so not
  while there is no account at all.
- **The copies from before an update**, beside the store ([ADR 11](0011-updates.md)). They have all of the mail that was there when they were made. They are the only way back from a version that turns out
  to be bad, for the other accounts too, so removing an account neither removes nor changes them. Going back to one brings the account back. `mail update back copy` does that without its password and only for reading.

  | File | From | Goes |
  |---|---|---|
  | `mail.db.before` | A new version that is on trial | It is `mail.db.kept` when the version has worked. It is put back, or removed, when the version has not. One that was never noted goes after seven days, and one beside a store that nothing can read stays until the owner has done something |
  | `mail.db.kept` | The same, after the trial | Seven days after the new version had worked |
  | `mail.db.next`, and the same with `-wal` or `-shm` | The copy that a new version changes, when that was cut off. Otherwise it is the store itself afterwards | When a new version is chosen or tried, or when the program is used and no version is on trial. The versions until 0.1.3 do not know it, so with those it can stay until the next update |
  | `mail.db.original-` and 16 numbers and letters | The second copy of a trial, and the only one when a version was installed by hand | Seven days after a version that works has first seen it. That is counted again when another new version has changed the store and worked |
  | `mail.db.replaced-1`, or a higher number, and the same with `-wal` | A store that a version had changed, when its copy was put back | The same |
  | `mail.db.original.new`, `mail.db.before.new` | A copy that was cut off | The first as the other second copies. **The other not after a while:** when a new version is chosen or is tried and copies the store, or when there is no room for its copies |
  | `mail.db.damaged`, and the same with `-wal` | A program that was installed as 0.1.3 or older, which put a copy in the place of a store that it could not read | **Never by itself.** The owner has to remove it |

  A change that is cut off right before its last step leaves a store that has the name `mail.db.before` or `mail.db.before.new` too. That is one file with two names, and not a copy. When the version before clears away then, both names show the cleared store. The second copy is always a file of its own, and is not touched.

  Seven days means the first start after that, or the first day while the program runs. It is only done by a program that knows where its versions are: a daemon or an app from our releases, or a command that opens the
  store itself. **Two never do it:**
  - *The app on Android.* It makes one `mail.db.original-…` each time an update changes the store, and nothing takes that away. The owner cannot reach the file, only clear the data of the app or uninstall it, which takes every account.
  - *An app or a daemon that somebody built without our keys.* The files can be removed by hand, or go when a command is used while no daemon runs.
- **Copies that the owner has made** with `mail backup`. The program does not know where they are, and never changes them. One that is made before step 3 has ended can have the remains too.
- **Files that the owner has saved or opened from a message.** They are in the folder for downloads, or where the owner said.
- **The disk itself.** A file system does not wipe what a file no longer uses, and neither do most disks. Only encrypting the disk helps against somebody who takes it.
- **The audit log**, which has numbers and names of actions, and never addresses, subjects or text.

The window, the phone and the command line say the first two before or when the account is removed. When the store has been cleared, `mail status` says nothing more, also when there are copies.

## Mail that disappears for good

When the trash is emptied on the server, the message is deleted here too, and leaves the same remains. They are not cleared away on their own: it would mean making the whole index and the
whole file again for each message. They go along the next time an account is removed. Nothing says that they are gone.

## Accounts that were removed before this

Versions before format 20 did not clear anything away, and did not note it. This version does not look for that. It goes the next time an account is removed.

## What we did not choose

- **`secure_delete`**, which wipes a row when it is deleted. Blood's `bsqlite` 0.0.23 does not have it.
- **`optimize` or `rebuild` of the index.** It has neither, and `rebuild` could not work without a copy of the text in the index.
- **A database for each account.** Then a file could simply be deleted. Searching, threads and the numbers of messages go across accounts, so that is another store.
- **Wiping the free pages ourselves.** That writes in the file behind the engine's back.
- **Waiting for it in the window.** With much mail it takes long, and the account is out of the app at once either way.

How long step 3 takes with much mail has not been measured.

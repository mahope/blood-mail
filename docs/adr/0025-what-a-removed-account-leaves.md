# 25. What a removed account leaves

Status: accepted. Date: 2026-12-26.

## Why

Removing an account took its rows, its drafts and its passwords away, and said that they were off the device. The text of the mail could still
be read in `mail.db`, for two reasons:

- SQLite does not wipe a row that is deleted. Its bytes stay in pages that nothing uses, until something else is written there.
- The search index has no copy of the text (`content=''`, `contentless_delete=1`). Deleting a message only marks its number as deleted there. The words and
  their places stay in the index until the engine happens to merge that part of it. Writing the file anew does not help, because the engine sees the index as in use.

## Removing an account is not deleting mail

- **Deleting a message** moves it to the trash, here and on the server, and can be undone.
- **Removing an account** takes the copy on this device away. Nothing goes to the trash, nothing is sent or put in the queue, and nothing is changed on the server.
  Changes that still waited for the server are dropped with it. The mail comes back when the account is added again, but drafts that were only here do not.

Every place where an account can be removed says so.

## What is done

1. The rows go in one transaction, as before, and the same transaction writes down that something is left. From then on the account is gone for everybody.
2. The search index is made again from the mail that is still here, 50 messages at a time, in a second pair of tables. The first pair is searched until the
   second has everything. New mail goes in both. Then the first pair is dropped, in the transaction that says that the second is used.
3. The file is written anew with `VACUUM`, and the log is emptied. Only then is the note removed.

The daemon does this. Step 2 goes on between the questions of the window and other programs. Nobody is answered during step 3, so it waits until
nobody has asked for anything for five seconds, and a second more for each 10 MB. Without a daemon `mail account remove` does all of it before it ends.
An account that never had mail is not in the index, and only needs step 3.

The note is a row in `draft_count`, a table for small numbers that is there already, so the format of the store is the same. The two pairs are `words` and `marks`,
and `words_b` and `marks_b`, because such a table cannot be given another name safely. A later step in the schema has to ask which pair is used.

## When it does not work

The account is removed in any case. `mail status` says that something can still be read, and why, until step 3 has ended. The audit log has `clear-store` with
`ok` or `failed`. An agent is not told.

| What happens | Then |
|---|---|
| The program is closed or killed, or the power goes | It goes on from there at the next start. Without a daemon, at the next `mail sync` |
| The disk is too full. It needs twice the size of the file, and 64 MB | The file is as it was. It is tried again after an hour, and at the next start |
| A backup is being made, or something else reads the file | The same, or as soon as the backup has ended |
| More than about 1 GB is in use. The engine takes at most 262,144 pages in one piece | The words are out of the index, but the text can be in pages that are not used. It is tried again, and works when there is less mail |
| A new version is on trial | Nothing is done before it has worked |

## What still has the account

- **The copy from before an update**, `mail.db.kept`, for up to seven days after it was made ([ADR 11](0011-updates.md)), and `mail.db.before` while a version is on trial. It is
  the only way back from a version that turns out to be bad, for the other accounts too, so removing an account does not remove it. Going back to it brings the account back, without its password and only for reading.
- **Copies that the owner has made** with `mail backup`. The program does not know where they are, and never changes them. One that is made before step 3 has ended can have the remains too.
- **The disk itself.** A file system does not wipe what a file no longer uses, and neither do most disks. Only encrypting the disk helps against somebody who takes it.
- **The audit log**, which has numbers and names of actions, and never addresses, subjects or text.

The window and the command line say the first two before or when the account is removed.

## Mail that disappears for good

When the trash is emptied on the server, the message is deleted here too, and leaves the same remains. They are not cleared away on their own: it would mean making the whole index and the
whole file again for each message. They go along the next time an account is removed. Nothing says that they are gone.

## What we did not choose

- **`secure_delete`**, which wipes a row when it is deleted. Blood's `bsqlite` 0.0.23 does not have it.
- **`optimize` or `rebuild` of the index.** It has neither, and `rebuild` could not work without a copy of the text in the index.
- **A database for each account.** Then a file could simply be deleted. Searching, threads and the numbers of messages go across accounts, so that is another store.
- **Wiping the free pages ourselves.** That writes in the file behind the engine's back.
- **Waiting for it in the window.** With much mail it takes long, and the account is out of the app at once either way.

How long step 3 takes with much mail has not been measured.

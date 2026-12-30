# A copy of your mail, and moving it to another computer

Mail that is on a server comes again by itself. What exists only here is drafts, messages that wait to be sent, files that you
have imported, signatures, rules, settings, and the rights of your agents. That is what a copy is for.

```sh
mail backup FOLDER          # a new whole copy in FOLDER, also while the daemon runs
mail backup check FOLDER    # reads the newest copy there, or that one copy, and changes nothing
```

**The key for the passwords is not in the copy.** The passwords are, encrypted. On this computer the key stays where it was, and one that
the system has closed stays closed. For another computer you bring the key yourself, or write the passwords again there.
The mail is **not** encrypted: whoever has the copy can read it.

## What a copy is

Each copy is a folder of its own, such as `mail-2026-12-26-053645`, with the time in UTC. In it are

| | |
|---|---|
| `mail.db` | The mail, drafts, settings, rules, the rights of agents, and what waits to be sent |
| `mail.db.passwords` | The encrypted passwords, if there are any |
| `COPY` | A list of these files, with the length and SHA-256 of each, and how many messages there are |

Until all of it has been written and read again, the name ends with `.unfinished`. A copy with that name is never a good one, and
`mail backup check` refuses it. Remove it when no copy is being made. When something goes wrong, such as a full disk, the command
says so, takes away what it had made, and ends with an error.

Copies that are there already are never changed or removed, so an earlier one is as good as it was when a new one fails. They also take room until you
delete them. `FOLDER` cannot be a copy, a folder in one, or a folder with a file named `COPY` in it.
Keep the name of a copy: a folder inside one that was given another name is not known as such.

`check` finds a file that is missing, cut off, changed, or that does not belong there. It only reads, so it can
be stopped at any moment and works where nothing can be written, such as on a disk that is read-only. The store was opened, and its messages counted, when the
copy was made. It ends with an error when the copy is not whole, so a script can use it. The list shows damage, not
whether somebody who could write to the folder made a new list too. It is not signed.

Only you can make or check a copy. An agent cannot, whatever it may do with your accounts.

On Linux only you can read the folder. A memory stick often does not keep files to one user, and then the command says so.

While the copy is made, mail comes and goes as always. The daemon stops moving changes into `mail.db` and keeps them in `mail.db-wal`, so the file does not
change while it is read. The copy is the mail as it was when the command began. The log can grow in the meantime, and is used up again afterwards.
The passwords are copied last. An account that you add or remove while a copy is made can be in it without its password, or the password without the account.

## When you remove an account

Its mail, drafts and passwords go from this computer. **A copy that was made earlier is not changed**, so it can still have them. There are two kinds.

**Copies that an update made.** They are beside the store, in `~/.local/state/mail` on Linux and `%LOCALAPPDATA%\mail` on Windows, or where the file given
with `--store` is. Each has all the mail that was in the store at the time, and no passwords:

| | |
|---|---|
| `mail.db.kept` | The store before an update changed it. `mail update back copy` uses it |
| `mail.db.original-` and 16 numbers and letters | A second copy of the same |
| `mail.db.replaced-` and a number | A store that made way when a copy was put back. It can have a log beside it, which ends in `-wal` |

The program removes these by itself, about seven days after a new version has worked. When none has worked since, one can stay longer. To see which there are:

```sh
ls -l ~/.local/state/mail/mail.db.*          # Linux
dir $env:LOCALAPPDATA\mail\mail.db.*         # Windows, in PowerShell
```

The other files in that list, such as `mail.db.passwords` and `mail.db.search`, are in use and not copies. Leave them.

**Copies that you made**, with `mail backup` or by copying the folder. They are where you put them, and the program does not keep a list. Look for folders with a
name such as `mail-2026-12-26-053645`. They have the encrypted passwords too, and stay until you delete them.

Removing an account deletes none of these. A copy is one file with the mail of every account, so whoever deletes it also loses what the others had only there,
and the way back from that update.

## Copying the key too

`mail key` says whether the key is open, or closed by the system. An **open** key is a folder, `~/.config/mail` on Linux and `%APPDATA%\mail` on Windows.
Copy the whole folder so that only you can read it (on Linux, `cp -a` keeps that), and keep it in another place than the copy of the mail: whoever has
both can read the passwords. Without it you lose no mail, but every password has to be written again.

## Putting it back

For the same user on the same computer:

1. `mail backup check FOLDER`.
2. Stop every program that uses the store: the window, the daemon and what agents have started.
3. Give the folder that is there, `~/.local/state/mail` or `%LOCALAPPDATA%\mail`, another name. Do not copy into it: an old `mail.db-wal` beside
   another `mail.db` damages it.
4. Copy what is in the copy to a new folder with that name. On Linux:

   ```sh
   mkdir -m 700 ~/.local/state/mail
   cp -a FOLDER/mail-2026-12-26-053645/. ~/.local/state/mail/
   chmod -R go= ~/.local/state/mail
   ```

   `COPY` may stay there. Nothing reads it.
5. Look at `mail status` and `mail scheduled`.

The key is still where it was, so the passwords open as before, also when the system has closed it.

Do not let two copies of the same store run at once, and look at `mail scheduled` before you connect: a message that waited to be sent when the copy
was made, and has been sent since, waits again in the copy.

## On another computer, or as another user

A key that is **open** can be copied. On Linux it always is. On Windows it is closed from the start in a new installation, and one
that had a key before that was so has an open one until `mail key close`. `mail key` says which it is: do not guess.

A key that is **closed** opens only for you on the computer where it was closed. Open it before you copy:

1. On the old computer: `mail key open`. The key, and every older one that was set aside and still opens, is now a file that anyone who has it can use, so guard the copy on the way.
2. `mail backup FOLDER`, and copy the folder with the key too, as above.
3. On the new computer: put both in place, as under "Putting it back". Files that come from Windows, or over a memory stick, can often be read by others on Linux, and then the program does not
   use them. Take that away with `chmod -R go= ~/.config/mail ~/.local/state/mail`. Run `mail status`, and look that every account can be read.
4. Where the system can close it, on the new computer: `mail key close`, restart, look that mail comes, and then `mail key close --remove-old`. Do the same on the old one if you
   go on using it.
5. Delete the copy that had the open key. It can still be on the disk it was on. If that disk was not yours alone, change the passwords.

**The old computer is gone, and the key was closed?** Then the passwords cannot be opened, by you or by anybody else. Everything else in the copy is
there. Each account says that it needs its password. Write it again with `mail account password ACCOUNT`, or sign in again with
`mail account sign-in ACCOUNT`.

Nothing here removes a key that the program cannot open. If the old computer comes back, the old files still work there.

## What has been tried

Putting back the key and the passwords is a test that runs on every change, on Linux, with a key store that is made up: for the same user, for another one, with the
key open and closed, and with the key missing. With the real key store of Windows it has not been tried yet. See
[ADR 23](adr/0023-key-store.md).

`mail backup` is tested on every change, on Linux: while the daemon writes, ended before and after each step, with the power cut there, with a disk that is full
or fails, with files that are missing, cut off, changed or too many, and put back in an empty folder where every message is read. `check` is
tested ended at each step too, and with a disk where nothing can be written or read. The disks that fail are made up.
It has not been tried on Windows, on a memory stick, or with a store of many GB.

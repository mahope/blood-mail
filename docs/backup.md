# A copy of your mail, and moving it to another computer

Mail that is on a server comes again by itself. What exists only here is drafts, messages that wait to be sent, files that you
have imported, signatures, rules, settings, and the rights of your agents. That is what a copy is for.

There is no command that makes one yet. You copy two folders.

## What to copy

| | Linux | Windows |
|---|---|---|
| The mail and the encrypted passwords | `~/.local/state/mail` | `%LOCALAPPDATA%\mail` |
| The key for the passwords | `~/.config/mail` | `%APPDATA%\mail` |

Copy whole folders, not single files: the newest mail can lie in `mail.db-wal`, beside `mail.db`. `mail.db.run` is only for
programs that are running. It may be left out.

1. **Stop every program that uses the store**: the window, the daemon and what agents have started. A copy of a store that is in use
   can be damaged.
2. Copy both folders so that only you can read the copy. On Linux, `cp -a` keeps that.
3. Keep the two copies in two places, if you can. With both, whoever finds them can read the passwords when the key is
   open. The mail itself is **not** encrypted, and can be read from the first folder alone.

`mail key` says whether the key is open, or closed by the system.

## Putting it back

For the same user on the same computer: stop the programs, move the folders that are there to another name, and put the
copy in their place. A key that the system has closed opens as before.

Do not let two copies of the same store run at once, and look at `mail scheduled` before you connect: a message that waited to be sent when the copy
was made, and has been sent since, waits again in the copy.

## On another computer, or as another user

A key that is **open** goes with the copy. On Linux it always is. On Windows it is closed from the start in a new installation, and one
that had a key before that was so has an open one until `mail key close`. `mail key` says which it is: do not guess.

A key that is **closed** opens only for you on the computer where it was closed. Open it before you copy:

1. On the old computer: `mail key open`. The key, and every older one that was set aside and still opens, is now a file that anyone who has it can use, so guard the copy on the way.
2. Stop the programs, and copy both folders.
3. On the new computer: put them in place. Files that come from Windows, or over a memory stick, can often be read by others on Linux, and then the program does not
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

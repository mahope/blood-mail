# 28. What is marked in an account that only reads

An account only reads until its owner says otherwise. Until now that also meant that its mail could not be marked as read here, so the
numbers never fell, and the inbox could not be emptied.

**Read, flagged and archived can be kept here.** Nothing else can: the bin, moving and labels mean something on the server, and are refused
as before.

**It is a row in `changes`, and its `state` begins with `local`.** What is sent is read in one place, `open_changes`, which has only
`waiting` and `sending`. It is not changed, so nothing that sends can see these rows, and neither can the versions before this one. The
format of the store is the same as before, so one can go back to them.

| `state` | Meaning |
|---|---|
| `local` | It counts, on top of what the server says |
| `local over` | It does not count any more |
| `local under N` | The change with undo number N, which is for the server, took its place. It counts again when that one is undone or refused |

**There is no way from `local` to `waiting`.** When the account may change mail later, the marks stay here. The form that opens the account
says so. To have something on the server too, the owner does it again. Undoing a mark is done here, whatever the account may do by then.
Undoing a change for the server gives the server what it had, without what was marked here before.

**The server is right when it says something new.** `base` on the row is what the server said when the mark was made. When the server has
another value for the same thing later, somebody has changed it there, and the mark is over. The other marks of the message stay.

**Another device must not get them** as if they were from the server. `messages.seen`, `messages.flagged` and `placed` are what is shown
here, with the marks. What the server says is `held.base`.

An older version shows the marks until its server says something about the message. Then it shows what the server says. A newer version
shows them again the next time the server says something about it.

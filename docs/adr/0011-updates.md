# 11. The program that was installed is never changed, and starts the newest version that has proved itself

Date: 2026-12-24. Status: accepted.

## Context

A mail client reads what strangers write, so a hole in it has to be closed soon, on computers that nobody looks after. An
update also is the most dangerous thing the program does: it runs new code as the owner, without asking. And it can leave the
owner without mail, when the new version does not start or has spoilt the store. Both must be hard, also for those who
have a lot of power over the way from us to the owner.

## Threats

| Who or what | What stops it |
|---|---|
| Somebody who controls the network | HTTPS with full checks, and the signature, which does not depend on it |
| Somebody who controls the release page, the repository or the machines that build | The signature. The key is not there. But see *What this does not stop* |
| An old version given as a new one | A version that is not newer than this one, or is older than the newest seen, is dropped |
| Another system's file, or a name that points out of the folder | The signed text says which file is for which system. Names are checked against a short list of what a name can be |
| A file that is cut off, too long or endless | Its size and SHA-256 are signed. Nothing longer than that is read, and each part has a time limit |
| A new version that does not start, or that breaks the store | It is tried first, and the one before is put back when it fails twice. The store is copied before its format changes |
| Two that update at once | A lock on a file, which the system lets go of when a program ends |
| A kill or a power cut at any moment | The choice of version is one small file that is replaced in one step, after everything it names is on the disk |
| Another user of the computer | The versions stand in a folder that only the owner can open, checked each time |
| A program of the same user that changes files before they are used | Partly. The program is checked from the file that is opened and started, so a change before that is found. A program that runs as the owner can do anything the owner can, and nothing stops that |

## Decisions

**The program that was installed is never changed.** An update puts the whole new version in `versions/0.1.4` beside
it. When the installed program is started, it looks in `versions/state` for which version to use, checks it, and becomes
that one. So there is always one that has worked, no moment without a program, and a kill between any two steps leaves either the
old choice or the new one. App, command line, daemon and MCP server are in one release and change with that one file, so they
change together.

We considered writing over the files. On Windows a running program cannot be written over, but it can be renamed, and between the
two renames there is no program with that name. A kill just then leaves the owner without one, and there are several files, so
there would also be a mix of two versions. A separate small starter would have done the same as this, with one more program to sign and
to explain. What it costs: the installed program does this work at each start, a fault in that part of an installed
program is only corrected by installing again, and on Windows the installed program stays there and waits while the other one runs.

**A release is signed with a key that is not on GitHub.** A release has one file for each system and one small signed
text. The first line of that is an Ed25519 signature (RFC 8032), the rest is JSON. What is signed is `mail release 1`, a line end, and
then the exact bytes of the JSON. The words in front keep a signature for this from being good for anything else that is signed with the
same key, and the other way round. Nothing in the JSON is read before the signature has been checked.

**There are two public keys in the program.** One is in use. The other is a spare that is kept somewhere else, so that a key that is lost
can be replaced: the spare signs a release that has a new key beside it. If a key is stolen, the thief can sign until every program has a
version without it. No list of withdrawn keys is fetched, because whoever can hold back a release can hold that back too.

**0.1.4 has a new key, and the spare signed it.** The tool that signed 0.1.0 to 0.1.3 was built on a computer that more people could reach, and it
read the key where it could also reach the network. Nothing says that the key was taken, and nothing can show that it was not. So the key was
replaced. Those versions take 0.1.4 because they know the spare. Two things follow from how versions stand beside each other:

- *Going back.* When the version before came as an update, its description is signed with the old key, and it is looked at again before the owner goes back
  to it. The program does not know the old key any more. It knows the SHA-256 of the four descriptions that were published with it, and goes back to
  exactly those. Whoever has the old key cannot make another one that it takes. A 0.1.3 that is used again after that knows the old key, as it always did.
- *The program that was installed is never changed*, and it looks at the signature of the version that is used at every start, with the keys that it was
  built with. One that was installed as 0.1.3 or older therefore only starts what one of the first two keys signed, however new the version it uses is.
  So **no release may be signed with the new key alone** before there can be two signatures. Until then the spare signs, and the tool refuses the other.
  Otherwise the version in use would take such a release and try it, and the installed program would call it damaged at the next start. When
  it had changed the store by then, the owner would be left with an old program that cannot read it, until a newer one is installed by hand.

*How the spare can go.* Both of the first keys were made by the same tool, so the spare is to be replaced too. Names in the description that a
version does not know are left alone. So a later version can ask for a second signature inside the description, by the new key, over all the rest of
it, while the first line is still signed with the spare. The programs that are installed go on starting what they know, somebody who skips versions
still gets the newest one, and a stolen spare is no longer enough for a version that asks for both. This is a plan, and not made yet.

**The keys in the repository are for tests**, and everybody can sign with them. A program with such a key never asks the internet
about updates, and says so. It only takes one from this computer, for tests. The public keys of our releases are in
`update/release.keys`. They are put in a copy of the source when a release is built or signed, so the tests can go on signing, and what
you build yourself is never replaced by what we build.

**What the check of the signature does.** Blood 0.0.21 has `std.crypto.ed25519_verify_bytes`. What we have written down about our
review of its cryptography does not say that this was part of it, so we read it for this decision. Compared with RFC 8032:

- `S` must be below `L` (section 5.1.7), so a signature cannot be changed into another good one by adding `L`.
- The key and `R` must be written in the one right way: `y` below `p`, and no sign on an `x` that is 0.
- The key must be a point of the full prime order. The eight points of small order, and keys with a small part mixed in, are refused. The
  RFC does not ask for this. It means that no key makes one signature good for many texts.
- The equation is multiplied by an odd number below `L` before it is worked out. It is then right exactly when the RFC's equation
  without the factor 8 is.

Our tests repeat the examples in section 7.1 of the RFC, and signatures and keys that are wrong in each of these ways, made with an
implementation of our own from the text of the RFC. The review is our own. Nobody independent has done one, of this or of the rest of Blood's cryptography.

**Nothing about the owner is sent.** The request has no cookie, no number and no version, and its user agent is the same for everybody.
Whoever answers sees the address on the network, as for every connection. A release can be for a share of the users first. A
random number from 1 to 100 that is made here and stays here decides which.

**Only names that are in the code are asked.** The first is `github.com`. It points to another name of GitHub where the
files are. Any other name, and every address without encryption, is refused.

**It is not in the way.** It is fetched in small parts with pauses, so it takes at most about a quarter of the speed. It is put
in place when the program closes, or when nobody has used it for 15 minutes and nothing is being written, sent or changed. There is
never a question. One line says it afterwards.

**A connection that costs money** is asked about before a file is fetched. Then the file waits until the connection is another one, or until the owner
asks for the version. Only Windows is asked, in one call. On Linux the answer is with NetworkManager, on the D-Bus. This program does not speak that protocol, many
servers do not have the service, and a client for it would be more code than all of this is worth. So on Linux only the limit on the speed
holds back. The small question once a day is asked over any connection.

**Nobody loses their window.** A release for Linux has only the command line now, because `ui` needs libraries there that the program would
have to bring with it. Where a program with a window was installed, such a release is not taken, and the program says why.

**Programs of two versions can meet**, for a moment or for longer, when somebody started a daemon by hand. They speak the same protocol as long as its number is the
same, and otherwise refuse each other. The window says it in one line, the command line and the MCP server on standard error.

**A daemon on a server does nothing by itself.** It says that there is a new version. Whoever runs a server decides when it changes,
with `mail update auto on`.

**Only the owner can do any of it, or see it.** An agent has no tool for it, and is refused as it is for everything that only the owner can do.

## Trying a version

A new version is *on trial* from when it is chosen until it has opened the store, answered, and, when it is the app, drawn its window with the answer in it.

- The program that chose it, the app or the command line with its daemon, is the one that tries it. The other goes on with the old one
  meanwhile.
- Each try is written down before it begins. The installed program stays and waits for it. After two tries that ended before the
  trial was over, the version before is chosen again, this one is never tried again, and the owner gets one line.
- A command that ends before it came to the store has not failed, and does not count.
- When the owner ends it, with Ctrl+C or by closing a window that has not shown the mail yet, it counts, because it may be one that never
  gets there. After two of those the version before is used again, but this one is not called bad, and can be chosen again.
- A version that the system cannot read or start is tried five times in a second. If that does not help, the version before is used this
  once, and nothing else is decided: it may work the next time. If the version is on trial, that was one of its two tries. After those the version before
  is used again, but this one is not called bad, and can be chosen again.
- A version whose files are not what was signed is not started. The version before is used, when it can use the store, and this one can be fetched again. If the
  version before cannot, the choice stays as it is, and the installed program says that the store is too new.
- **During the trial nothing is written or sent.** No server is connected to, agents are asked to wait, and the first thing the
  owner changes ends the trial first. When the trial cannot be ended, that change is refused and nothing of it is written. When it is the window that has worked, the daemon tries again every second
  to write down that the trial has ended, and until then nothing is written or sent. So when the new version
  has changed the store and fails two times, the copy that is put back lacks nothing that the owner wrote, and nothing in it was sent by the new version. A store that nothing can read is another matter,
  see below. The next point says what is done when that happens while the new version still runs. What is to be logged about looking at mail waits in memory, see [the store](#the-store-and-when-it-is-possible-to-go-back).
- **A version can be given up while it runs**, when the owner starts the program again and that is one start too many. A trial ends only when the version is still on trial, and both are decided under
  the same lock. So a version that finds that it was given up has not worked: it writes and sends nothing, lets go of the store, and the window says that it is to be closed, and the program that was installed is to be
  started. Then the copy is put back. A daemon that is started later in the same window does not open the store, neither before nor after that.
- **A changed store that waits for its copy is not opened** by a version that knows this, also not by the command line or by a newer version that was installed by hand. The versions until 0.1.3 do not know
  it, but cannot use a store that was changed either. The same holds for a store that was not changed, when the program that opens it would change it: until the copy is cleared away, a later start could
  put it back, and what was sent meanwhile would be sent once more. The next start of the program clears it away as soon as nobody else has the store. So the program that was installed asks to be
  closed and started again, and a version beside it asks for the installed one. Two things are left. When the system cannot read which
  version is used, a program that is not on trial opens the store. And a store that was noted without its whole path is only known by its file name and its copy from another folder, so one that has got
  another name, as through a link, is opened.
- **A trial ends when a program that is as new, or newer, is installed by hand**, before that program opens a store (since 0.1.5). Before, the trial stayed in the state while the store was used. When the owner
  installed an older program later, that one gave the trial up and put the old copy over all that came since, and what had been sent was sent again. The installed program can use the store as it is, and one
  from before this was done can have used it already. So nothing is put back: the copy gets the name of one that is kept, and only then the trial is taken out of the state. When it stops between the two, the next
  start does the rest, and there is no copy under the name that is put back. A store that another program has, or that nothing can read, keeps its copy and the trial, and is not opened. The same holds when
  the disk is too full to write it down, and when the installed program would change a store while a newer version is still on trial with a copy of it. Only the part that began the trial, the window or the
  command line, can bring that to its end. So the owner is told which one it was, and that installing that version or a newer one by hand ends it too.
  - The copy from such a trial can only be put back by hand, and not with `mail update back copy`: the state names no version to go back to any more. When it cannot get the name of
    one that is kept, as when a file with that name cannot be removed, it is removed itself, as after a trial that went well. The store is one that can be read then. So the copy is not always there afterwards.
  - **The installed programs until 0.1.4 cannot be changed.** When the owner goes back to one of them after this, it finds no trial and puts nothing back. When it is too old for the store, it says so. That helps them too.
    But one of them that is itself installed over an older version on trial leaves that trial as it is, and uses the store. When a still older one is installed right after it, the old copy goes over the store,
    and what was sent since is sent again. If a program that knows this is started once between the two, that cannot happen.
  - A copy that was noted in another folder without its whole path is not to be seen, and is forgotten. It stays beside its store, and is removed when the file is seven days old and that store is used.
- **A store is noted with its whole path**, because the next start can be from another folder. The socket keeps the path as it was written, because the path of a socket can only be short, and a daemon that
  runs already has to be found. The versions until 0.1.4 noted the path as it was written. When a version that has to change the store cannot say where it is, it copies nothing and asks for the whole path,
  and that start does not count. A daemon that was started with such a path ends then, and does not run again before it is started with the whole path.
- **A store that was noted without its whole path** can be in another folder than the one where the program is started. When its copy is not seen from there, a trial goes on, and a store that is to get its
  copy back waits for a start from its own folder. Until then no new version can be chosen, and the reason names the path. A store with the same file name and a copy beside it is taken for the one that
  waits: it is not opened when it was changed, or would be changed now, and nothing is put back in it from there. When the store itself is seen, has no copy and was not changed, there is nothing to put
  back, and it is forgotten. That can be another store with the same name. Then the one that waited keeps its copy beside it, and nothing puts that back by itself. When the store was changed and its copy
  is gone, the owner is told what to do, so that it is forgotten. When a version beside the installed program is used, that is to install the newest one by hand: a program does not look at what was chosen
  before it was installed. Otherwise it is to remove `versions/state`. Without that file the installed program is used, and nobody knows any more which versions did not work or which stores wait for a
  copy. So it is not to be removed when the installed program can be too old for the store. An installed program until 0.1.4 does not know any of this, and forgets such a store at once.
- **A version on trial that somebody starts from its own folder does not open the store.** The trial would not see what it writes and sends. It says that the program that was installed is to be started. When the
  version has worked, it can be started in that way again.
- **What stops the end of a trial is said in the window**, where it says what is wrong with an account: that no mail is fetched or sent yet, and why.
- **An agent does not end the trial.** It is asked to wait, also when it only wants to read. A program that asks for mail every few seconds would otherwise
  end the trial before the window has been drawn, and then a version with a window that does not work could not go back by itself. Nothing is done
  for the agent, so no line about it is lost.

## The store, and when it is possible to go back

A release says which format of the store it uses. When that is the same, going back changes nothing about the store, and is
always possible: by itself during the trial, and with `mail update back` later.

When the format changes, the store itself is not written in. The new version changes a copy of it, `mail.db.next`, with the store locked, and puts that in the place of
the store in one step, so there is nothing that the store from before does not have. The old version looks first if there is room for it, and waits and says so if there is not. The new one looks again
before it copies, because the old one can be from before this was done. Then:

- **During the trial** going back is possible. The new version has written and sent nothing since it changed the store, and no other version
  can use a store that is changed. So nothing is lost and nothing can be sent twice. What is lost is the lines in the audit log about what was looked at.
- **When the new version was killed before it changed the store**, the version before may have gone on with it for days. So the format of the
  store is looked at before anything is put back. If it is not newer than what the version before uses, the store stays and the copy is removed.
  If it is newer, that is written down first, because it cannot be seen any more when the work is half done.
- **A store that gets its copy back is moved, and not removed** (since 0.1.4), to `mail.db.replaced-1`, or the first number that is free, and its log beside it. Nothing is written over, so what is in it can
  be found if it was more than the copy has. The window tells the owner its name. It is removed as the second copy below, seven days after a version that works has first seen it.
  The new name is written to the state before anything is moved, so that this program can tell it also when the computer stopped halfway. It is noted as one more
  `copy` line, because the programs from before read those and would refuse a state with a line that they do not know. A log goes to the store with the name that was
  noted. When an older program stopped between the store and its log and noted no name, the log gets a number of its own, and the owner is not told where the store is.
  This program removes neither of them then.
  - It cannot be promised when a program from before 0.1.4 is started after such a stop and does the rest. That one does not tell the name, and when the log was not moved
    yet, it removes the log, and what was changed last goes with it. The store that was moved stays where it is.
  - When it was stopped before the store was moved, a program from before 0.1.4 puts the copy over the store. The changed store and its log are gone then, and there is no name to tell.
- **When nothing can read the store**, nothing is done with it since 0.1.4. The version before can have fetched mail after the copy was made, so the copy can be older. The store, its log and the copy stay as they
  are, the program says what the owner can do, and the copy comes in its place only when the owner has moved the store away. The new version looks for this at the start of each trial and then gives up, so that
  the program that was installed has nothing noted to put back. While another program has the store, nobody can say what it is. A program that was killed can have it for a moment
  more, so the new version looks again for up to five seconds, and after that the start does not count (since 0.1.5). When the store cannot be looked at for another reason, as a disk that
  fails, the start counts as any other that fails.
  - The programs that were installed until 0.1.3 do it in the old way when the store becomes unreadable after the last start on trial has ended: they put the copy in its place, and move the store to
    `mail.db.damaged` and its log to `mail.db.damaged-wal`. An older file with that name is written over. We cannot change those programs. What came since the copy is then not shown, and what waited
    to be sent when it was made waits again.
- **After the trial** nothing goes back by itself. The copy gets another name before the first change is written, so it cannot be put back
  by mistake. What was written since would be gone, and what was sent since would be waiting to be sent once more. A fault that is found later is corrected
  with a newer version, or by the owner as below.

**The copy is kept for seven days** as `mail.db.kept` (since 0.1.4), in the same folder and only for the owner, as the store. A new version is put in place by itself, so the
owner has to have a way back that does not wait for us. `mail update back` still refuses when the store has changed, and says that there is a copy.
`mail update back copy` says what is lost, and does it only with the day of the copy after it, when no window or daemon has the store:

- **Lost** is what is only on this computer and came since: drafts, messages that wait for their time, signatures, accounts and choices, what was put off, and changes that
  no server has yet. There is no copy of the store as it was just before going back. `mail backup` makes one, and the text says so first.
- **Not lost** is mail on the servers. It comes again.
- **Nothing in the copy may happen by itself.** What waited to be sent then can have been sent since, so all of it is made drafts again, and the owner is told. A copy of such a
  message on the server is left alone, because it can be the one that was sent. A draft from then that was sent since is a draft again. Changes that waited for a server, as a message to be
  moved or a label to be removed, are taken back, because they can have been done since, and a second time can undo what the owner did later. Agents are paused and their requests are over,
  because the owner can have stopped them since. An account that is read-only or gone today is read-only in the copy. One is the same only when its number and its user are.
- **What was sent is not lost without a word.** While a message is being sent, or was sent and is not among the sent mail on the server yet, going back is refused. When the server has refused such a
  copy three times, it holds nobody up. When the server cannot be reached, the owner can make a backup and close the account for sending. Then the message is only in the backup, and the text says so.
- **The new version is not called bad.** New versions are only told about from then on, so it does not come back by itself, and `mail update` takes it again. `mail update auto on` lets them
  come by themselves again, and the text says so.
- **Only the two versions that the copy is from use it.** `mail.db.kept.from` says which they are and when the copy was made. When a later version has come, or has come and failed, the version
  before is another one, which can be too old for the copy. Then going back is refused before anything is done to the copy.
- **The installed program puts the copy in place**, in the same way as after a trial that failed. It can be an older one, so the file that says which version is used has nothing
  new in it. A kill before that is written down leaves the copy, and one after it is brought to an end by the next start.
- When the system has closed the key for the passwords, versions before 0.1.4 cannot read them. Then it says to open the key first.

The copy has everything that was in the store then, also mail and accounts that the owner has removed since ([ADR 26](0026-what-a-removed-account-leaves.md)), and takes as much room. It goes at the first start or the first day after
the seven days, counted from when the new version had worked and not from when it was last looked at. Copies from before 0.1.3 are kept and removed in the same way, but cannot be gone back to: what waits in them
has another form, and that has not been tried. A backup that the new version made cannot be read by the version before.

A copy that a killed version had not noted yet is removed when the next version is chosen, or after seven days. It never takes the place of the one that is kept. When the disk is too full to write
down what a copy is from, the trial cannot end. A command has then failed, and the copy is put back as after any other trial that failed. After two of those the version is called bad, also when the
disk has room again, and the next version is taken instead. A window tries again every second, and the trial ends by itself when there is room again. One that is closed before that was ended by
the owner, and one that takes longer than a trial may has failed.

When the copy cannot have its new name on Windows, because another program holds it for more than a second, it is removed. A copy with its old name could be put back by itself. Then there is no
copy, and `mail update back copy` says so.

One way to a copy that is too new is left: the program that was installed is older than the copy, today 0.1.0, 0.1.1 or 0.1.2, and the files of the version that is used are damaged in the moment when the next one is on trial. The installed program
then forgets which version was used, and this one cannot see that. It takes the copy, and says that the store is too new. Nothing more is lost, and a newer version that is installed by hand can use it.

**The change is made beside the store.** Versions until 0.1.4 changed `mail.db` where it was. When it was stopped then, the log beside it had
parts of the new format. The programs that were installed until 0.1.3 put the copy back and only try to remove that log. On Windows they cannot while a virus scanner or a backup has it open, and then the copy got a log that
was not its own, and could not be opened. We cannot change those programs, so the new version leaves no such log. In this order:

1. The log of the store is emptied, and the database is closed. The lock on the store is kept until the end.
2. The second copy is made, see below, and then `mail.db.next`. Both are read again and have to be the same.
3. `mail.db.next` is changed. Its log is emptied and removed, its format is looked at, and it is written to the disk.
4. The store gets one more name, `mail.db.before`. That is a hard link, so it takes no room. A disk that cannot do that gets one more copy, and the room for it is asked for before anything is made. The name is noted.
5. `mail.db.next` gets the name `mail.db`. That is one step of the system: the name is never without a store. What was the store has the name `mail.db.before` left.
6. The changed store gets an empty log that is closed to others. The database would make one by itself at the first change, with the rights of the folder. An empty log is no part of any store, so it does no harm beside a copy that is put back.

Wherever this stops, `mail.db` is the whole store from before or the whole changed one, and there is nothing of the new version in a log. When the program is ended, a store that is changed always has a noted copy too. A test stops it at every step, by ending
the program and by a loss of power, and then does what the old programs do.

After a loss of power that is not promised everywhere. The name of the copy and the note that there is one are written to the disk before the store is changed, but Windows does not let us write the names in a folder
to the disk, so there the order can be another one. It is the same when the program and the mail are on two disks, and one of them keeps what it was told to write in its own memory. Then the changed store can be there
without a noted copy, and the version before cannot use it and says so. The mail is whole then, and the second copy has another name, so nothing is lost, but nothing goes back by itself: the new version has to be
used, or the second copy by hand. The test has one disk, which does what it is told.

What is left of `mail.db.next` goes at the next start of a trial, before it is seen how much room there is, when a version is chosen, and when the program is used and no version is on trial. The
versions until 0.1.3 do not know that name, so with those it can stay until the next update.

**From then until the trial has ended nothing is written in the store**, so there is nothing in the log beside it that the copy could get. The store itself refuses to write,
whatever asks for it:

- The access check and the lines in the audit log come before the action as always, but the lines are kept in memory. Right after the trial has ended, and before anything else is written, they are written in their order and with
  the times they had. When that fails before anything is written, as when another program has the store, the change that ended the trial is refused, the lines are kept, and the daemon tries again every second. Until it has
  worked, the owner can only look at mail.
- When the write itself fails, as on a full disk, the engine gives the file up, and then nothing can be read either until the store is opened again. So the daemon ends, and the window starts another, which opens it. That one reads
  first whether the trial has ended, and then works as always. When it cannot be read for three seconds, it does not start, and the next one tries at once. Those lines can be lost. No mail is, and the version stays the one that is used.
- When the program is killed or closed before they are written, those lines are lost. They say only what the owner looked at, or was refused.
- There is room for 1,000 lines. After that the owner cannot look at more until the trial has ended. It does not end by itself then, because a window that works
  has ended it long before.
- "Sync now" and the start of a backup write in the store too, so they end the trial first, as a change does.
- A thread that was put away comes back when the trial has ended. What a removed account left is cleared away from then on ([ADR 26](0026-what-a-removed-account-leaves.md)). A request from an agent that is out of date is marked as that the next time it is opened.

**A store that is a link to a file in another place is not used.** The changed file would take the place of the link, and the mail would move to another disk without a word. The engine does not open such a file either, but only says that
it could not. So a version on trial says why and is not tried again, and one that is installed by hand says the same. A link to the whole folder works.

**A second copy is made at the same time**, as `mail.db.original-` and the start of its SHA-256. The installed program puts the first copy back, and nobody updates that program: it does it in the way
of the day it was installed. The ones until 0.1.3 do not look whether the log of the changed store could be removed, and on Windows it cannot while another program holds it. The copy would then get a log that is
not its own, and be spoiled. No program that was installed knows the second name, so none of them moves, changes or removes that file, however often it starts. It is not a hard link: that is the same file, and
the version before would write in it. Two stores that are different have different names, so a second copy is never written over by another one.

- It stays for seven days from the day a version that works has first seen it, which the time of an empty file beside it says, `mail.db.original-….seen`. That is counted again when a new version has worked. So for a week there
  are two copies. We first removed the second one at once, by comparing the times of the files, and a clock that was set back could then take the wrong one.
- When no new version works, it stays. Versions until 0.1.3 do not know it, so then the owner has to remove it.
- Only a name with exactly 16 of those characters is removed. The owner can have made a file with almost the same name.
- It needs as much room again. With the copy that is changed that is twice the store, and a fifth of it and 67 MB more. Where a file cannot have two names it is three times the store, and a fifth and 67 MB more. When there is less, nothing is changed. A version until 0.1.3 asks only for one copy before it starts the trial. The new one
  then goes back before it copies anything or opens a window, and leaves a text with how much is missing, which the version before shows. It is not tried again, so the disk is not kept busy. The next version is, and it can be installed by hand when there
  is room. Windows says how much is free for a folder and not for a file, and until 0.1.3 we asked for the file, so those versions never saw that a disk was too full.
- A version that is installed by hand is not on trial. It makes only the copy with `original` in its name, and does not change the store without it. The change is made beside the store there too, so it needs twice the store, and a fifth of it and 67 MB more, on every disk: there is no `mail.db.before` then. When the store cannot be
  changed after that, the window waits twenty times as long as it took before it tries again, so the disk is not kept busy with copies.
- The installed program ends a trial after 15 minutes. When the second copy has been read again, that is written in `mail.db.original.sum` with its SHA-256, and the next start uses it and only makes the one that is changed. That one is
  read from the store itself, and has to be the same, so when the version before has fetched mail meanwhile there is one more second copy. A copy that is only half there has another name, and is removed first. A change
  that is not done when the time is up is not gone on with, and starts from a new copy.

It is only needed when the mail is gone or cannot be opened after a trial that failed. As long as the version from before shows the mail, that store is the newest. To use the copy by hand with that version: close the window and stop the daemon, and turn off the network. Move `mail.db` and `mail.db-wal` to another
folder, because a log that is left there would be read as a part of the copy. Then copy the file with `original` in its name, the newest when there are more, to `mail.db`. The right one ends in 16 numbers and letters, and not in `.seen` or `.new`. Copy it, and do not open that file itself. **What waited to be sent when the
copy was made waits in it again.** If you have used your mail since, look at what waits and remove what has been sent, before you turn on the network. `mail update back copy` does that by itself, and this does not.

**A version that could not try** does not open the store itself, because that would change it without a copy. It goes through the daemon that has the
store, or says that the same command is to be given once more.

**The files with passwords are not copied and not put back.** During the trial nothing connects to a server, so no token is renewed.
A password that the owner saves meanwhile stays, and does no harm to the version before.

SQLite has two ways to copy a database that is in use: its backup functions and `VACUUM INTO`. Blood's `bsqlite` 0.0.21 has neither. The
copy is therefore made in the third way that SQLite describes as safe: the lock makes this the only program that has the file open,
all of the log is moved into the file, and then the file is copied. Then all of the
copy is read again and has to be the same, by its SHA-256, before anything is changed. We first let the engine look at every page and index of the
copy too. With 7 GB of mail that took 13 minutes on a laptop, and a store that is used every day and copied exactly needs no such look.
When it has its name it is opened once more, to see that it is there, as long as it was, and of the right format. When any of this
fails, also only the name, nothing is changed in the store. A copy from an earlier start of the same trial is not written over when
the store has a newer format than it: a version that changed the store itself was cut off between two steps then, and only that copy fits the version before.

SQLite locks 512 bytes at 1 GiB in the file, and never has anything in the page where they are. On Windows nobody can read bytes that are locked, so the
copy leaves them out. Without that no store of more than 1 GiB could be copied there.

The database has a second file beside a store, `-shm`, on Linux and macOS and never on Windows. An empty one that is there on Windows stops the first
change of the store, as if another program were using it. So none is made there for the copy that is changed, and one that is left and cannot be removed is said.

## What this does not stop

- **Whoever controls the repository can put bad code in the program before it is built.** The signature says that the owner of the key
  signed these files, and not that the code is good. The files are built on GitHub's machines, and nothing here proves that they are from the
  code that they are said to be from. Whoever signs has to look at what changed.
- **Whoever controls the network or the page can keep a new version away.** The program then does not know that there is one. A failed
  check is written in the log, and `mail update` says when the last good answer came.
- **A program that runs as the owner** can change the installed program, the choice of version, and everything else that is the owner's.
- **A stolen key** can sign a bad version until all have one without that key.
- **A version that works during the trial and fails later** stays, if it has changed the store, until the owner goes back to the copy.
- **The installed program is as old as the day it was installed**, and starts the others. If the store has a newer format than it knows, and the versions
  beside it are gone or damaged, it says so and does not touch the store. Installing the newest version again helps, and no mail is lost.

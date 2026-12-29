# What stops a case, a machine, or all three

Whatever is here makes the whole trial red. Only `result.py` says GREEN, and only when all three machines held, in at most 360 minutes. Nothing is tried a second
time by itself. `rehearse/stops.sh` tries both ways to stop, and `rehearse.sh` what the guest does.

## One case is red, and the others go on

The case ends there. Cases that need it (`needs:` in `cases.txt`) are skipped and count as not shown. The next one begins after a cold start, with programs and
stores that were compared with their sums. The job of the machine does not fail, so the other machines go on.

| What | Word | Number |
|---|---|---|
| The program did something wrong, or the count on the host finds another content | FAIL | 10 |
| The case went wrong itself, also when it has used up its own room, or the host could not read a store because of its own disk | BROKEN | 20 |
| It was not done in its minutes | LATE | 30 |
| The machine stood still, or was off in the middle of it. It is not tried again | STOOD STILL, LATE | 30 |
| Something was not decided, a step was not hit, or a point is missing | UNSURE | 40 |
| A program did not answer in its time. That can be the machine or the program, and nobody can see which, so the case ends there too | UNSURE | 40 |
| Something outside of the program took room on the disk after it was measured, or nothing shows that a file that was held was in the way | UNSURE | 40 |
| The known fault P3 was not seen where it has to be | missing | 40 |

A power cut that is asked for (`cut`) is no fault. Such a case has two starts. In the second one the host counts the store as the cut left it, and the installed program goes on by
itself. Nothing is put back for it. One state is UNSURE and not FAIL, because the notes of 0.1.6 have it (`docs/adr/0011-updates.md` as it is in 0.1.6, under "After a loss of power"): the changed store
is there with its format 18, no copy is noted, and the version before refuses it with those words. The mail has to be whole then too, and only the host can see that, so a store that is not whole is
FAIL there as well. Whatever else is not as it has to be after a cut is FAIL, also when there is a whole second copy.

The cases with the large store share one disk. A second copy that a red case has left there is removed before the next one only when a case of this run has noted it as its
own, and its name, its size and its sum are still those. An empty file with the whole name of that copy and `.lock` goes with it. Nothing is ever removed by a pattern. When there is any other copy, or a file that nobody knows, nothing on that
disk is touched, and `large-40` and `large-kill` are UNSURE and not begun. Cases that do not use the disk go on. The other files of the store, such as `mail.db.kept`,
have fixed names in `large.ps1` and go by these. A program that is ended while it writes a small file can leave one such as `.mail.db.kept.from.blood-tmp-` with two numbers.
Nothing says which copy that belongs to, so it is a file that nobody knows, and the same goes for `mail.db.before.sum`, which no version in this trial writes.

`large-40` has to show that a second start goes on from the copy of the first, so the first may not be enough. It is enough only when the memory of Windows saves more than about
18 % of all that is read and written:

- A start gets 900 s. At 40 MB/s that is 900 x 0.04 = 36.0 GB.
- 0.1.6 makes two whole copies of a store of 7.36 GB. For each it reads the store, writes the copy, and reads the copy again. That is 2 x 3 x 7.36 = 44.2 GB, without the change itself.
- 1 - 36.0 / 44.2 = 0.18.

Nobody has measured this with 0.1.6 in Windows. 0.1.4 made its first copy at 40 MB/s in 578 s, which is 23.1 GB, and three times 7.36 GB are 22.1 GB. So the memory saved nothing there, and that
is what is expected here too. But it can be another way. Then nobody has seen a second start, `second-start` is UNSURE, and all of the trial is red. It says nothing about the program.

In `large-kill` the program can be ended between its second copy and the note of it. That state stays as it is. When the program refuses to go on in it, the case is UNSURE,
with the known fault P3 as the reason. That needs proof: before the start, the store from before and one whole copy of it with their right sums, and no note of the copy;
after it, a refusal that names the room, and as much of it as two copies need, and the copy with the same sum as before. If it does not go on for any other reason, the case is FAIL.

When 0.1.6 refuses because of too little room, no byte of the store may be another than it has to be, for each old version. When it is installed by hand, it writes the log
of the version before in the store first, and 0.1.0 and 0.1.1 leave one. Who sees what then:

- The guest sees that it was refused, that the format is the old one and that the log is empty. Without a log before, it also sees that the bytes are the same.
- With a log before, only the host can say which bytes are right. The guest gives it the store and the log from right before. The host lets SQLite write that log in that store,
  and compares each byte with the store after the refusal. So a fault there is found when the machine is off, as `FAIL CASE counted hand-refused: BYTES`, with the pages.
- With room it works, and then the second copy has to be exactly that too: the store with the log in it. The guest sees that there is one, that its name is that of its sum,
  and, without a log, that it is the store. The host compares each byte, as `hand-copy`.
- After an update by the installed version the second copy is looked at in the same way, in `direct-1`, for the versions that leave a log.
- The host does the same without a log, and compares all that is in the store in both cases. The refused command may not have left a line.

## One machine ends, and the other two go on

No clean state of this machine is known any more. What it has not tried counts as not shown.

- Windows could not be installed.
- Nothing comes from Windows for 15 minutes after a start.
- It stood still two times in one start.
- Two starts in a row ended, and no case was begun in them.
- Something of this machine is wrong between two cases (`BROKEN machine`): a program of ours still runs, the small disk is not empty, a disk is not there, a store that
  was made here is not what its sum says, or a file cannot be read or removed.
- What a case left behind could not be moved away whole.
- The disk with the stores or the one with the large store cannot be opened or closed, or the guest cannot be told which cases have a fault.
- It could not be prepared: the source, a public release, Python, Windows or a package could not be fetched, a release could not be unpacked, or a disk or a store
  could not be made. Then it gives no results, and that is red too.
- Its time is over: 272 minutes, or what is left of the 6 hours. Or it began so late that too little is left.

## All three end at once

Only what can be wrong for all of them, because they have it in common, or a breach of what this trial may do. The job of the machine fails, and `fail-fast` in the
workflow ends the other two. A doubt counts as much as the thing itself. Nothing of that machine is kept, because that would take time first; it is in its log.

- The guest has a network: QEMU says so, has a network of the computer open, or the guest finds one.
- A file that all three were given is not what its sum says: a program of ours, a script, the runtime, a release, the draft, Python or Windows. In the guest that is
  `BROKEN everything`, also in the start after all cases, which counts for nothing else.
- What the guest says could not be looked at, so that something could be shown that may not be.
- Something else was pushed to the branch, or a tag of the version on trial was made. It is asked without a key, before each start and every five minutes while one runs.
  No answer once stops nothing. No answer three times in a row and for ten minutes does, because nobody knows it any more then. It is not asked while the stores are counted,
  which takes at most 15 minutes, and then the next start or the job `nothing was published` sees it.
- `run.sh` ended in a way that nobody knows, or its number and its last line do not say the same. It can have been one of the things above, and nobody would know.
- Another step before or after the trial fails: the latest release or the draft is another or cannot be read, GitHub does not take the key back, a script for Windows
  cannot be read, a guest still runs, or there is something in what is to be kept that may not be there.
- It is a second attempt of the same run.

The draft can only be read with a key, and each machine gives its key back before anything is installed. So a draft that was changed is seen when a machine
fetches it, and by the job `nothing was published` at the end. In between only a published version is seen, by its tag.

## It runs out on 30 January 2027

The invented mail is from 1 December 2026, and the program looks for who waits for an answer only in mail of the last 60 days. After 30 January 2027 that would look like a
fault of the program. So the trial does not begin at 18:00 UTC on 29 January or later, and says why: the clock of the guest can be 8 hours ahead, and the trial takes 6 hours.
The mail in `stores.sh` needs another day then, and `clock.sh` and the workflow another limit.

## What is left of a case that was red

Everybody can read what is kept, so no store, no program and no disk is. What there is later is text:

- In the log, before anything else is stopped: each file that the case has left in its folders with mail, with its size and its sum. The sums of the stores that it began
  with are in the log too, where they are made.
- After the machine was turned off: for each of its stores, also the copies, each field that is another than it was, with the table and how many rows. That is a line
  `SEEN CASE left`. A list of all stores that were given to the host, with their sums, is in `sums.txt`.

This is lost: the files themselves; what is in a field that is another, because only the name of the field and the number of rows are said; which bytes are another in a
file that SQLite cannot read; what programs said that is not in `public.txt`; and what was not read when the five minutes for this were over. When the machine stood
still, its case is told after the next start, and when there is none, not at all. When all three are ended at once, the machine that did it is turned off at that moment. Its
log has the files and the sums of cases that were over, but the stores of the last start are not compared any more, and nothing is kept of it. The other two machines
have no time to say more than what is in their logs either.

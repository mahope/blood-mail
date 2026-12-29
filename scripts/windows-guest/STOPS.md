# What stops a case, a machine, or all three

Whatever is here makes the whole trial red. Only `result.py` says GREEN, and only when all three machines held, in at most 360 minutes. Nothing is tried a second
time by itself. `rehearse/stops.sh` tries both ways to stop, and `rehearse.sh` what the guest does.

## One case is red, and the others go on

The case ends there. Cases that need it (`needs:` in `cases.txt`) are skipped and count as not shown. The next one begins after a cold start, with programs and
stores that were compared with their sums. The job of the machine does not fail, so the other machines go on.

| What | Word | Number |
|---|---|---|
| The program did something wrong, or the count on the host finds another content | FAIL | 10 |
| The case went wrong itself, also when it has used up its own room | BROKEN | 20 |
| It was not done in its minutes | LATE | 30 |
| The machine stood still, or was off in the middle of it. It is not tried again | STOOD STILL, LATE | 30 |
| Something was not decided, a step was not hit, or a point is missing | UNSURE | 40 |
| The known fault P3 was not seen where it has to be | missing | 40 |

A power cut that is asked for (`cut`) is no fault. Such a case has two starts.

## One machine ends, and the other two go on

No clean state of this machine is known any more. What it has not tried counts as not shown.

- Windows could not be installed.
- Nothing comes from Windows for 15 minutes after a start.
- It stood still two times in one start.
- Two starts ended, and no case was begun in them.
- The disk with the stores cannot be opened or closed, or the guest cannot be told which cases have a fault.
- Its time is over: 272 minutes, or what is left of the 6 hours.

## All three end at once

The job of the machine fails, and `fail-fast` in the workflow ends the other two. A doubt counts as much as the thing itself. Nothing of that machine is kept,
because that would take time first; it is in its log.

- The guest has a network: QEMU says so, has a network of the computer open, or the guest finds one.
- Something is wrong between two cases: a program of ours still runs, the small disk is not empty, or a file is not what its sum says.
- What a case left behind could not be moved away whole.
- What the guest says could not be looked at, so that something could be shown that may not be.
- Something else was pushed to the branch, or a tag of the version on trial was made. It is asked before each start, without a key.
- `run.sh` ended in a way that nobody knows, or its number and its last line do not say the same.
- A step before or after the trial fails: a sum of a file, the release, the draft, the key that GitHub has to take back, the disks, the stores, a guest that still
  runs, or something in what is to be kept that may not be there.
- It is a second attempt of the same run, or the machine began too late.

The draft can only be read with a key, and each machine gives its key back before anything is installed. So a draft that was changed is seen when a machine
fetches it, and by the job `nothing was published` at the end. In between only a published version is seen, by its tag.

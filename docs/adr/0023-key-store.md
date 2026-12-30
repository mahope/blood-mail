# 23. The key for the passwords is closed by the system

Status: accepted, being built. Date: 2026-12-25.

## Why

Each password is in a file of its own, encrypted. The key for them is 32 random bytes in another file, and that file is not
encrypted. Who gets a copy of everything this user has, such as a stolen disk or a backup of the whole folder, has both.

Windows and Android can close a few bytes so that only this user on this computer, or only this app on this phone, opens them again.
We let them close the key. The files with the passwords stay as they are, so there is one small thing to move.

## What closes it

| System | With | Who can open it |
|---|---|---|
| Windows | `CryptProtectData`, for this user and not for the computer | Every program that runs as this user, also an agent |
| Android | A key made in the Android Keystore, AES-256-GCM, in hardware where the phone has it | Only this app on this phone |
| Linux | Nothing. The key is a file that only this user can read, as before | Every program that runs as this user, and who has the disk |

A server that starts without a person has to reach its key alone, so a file is what there is without a TPM. There the walls are the disk
encryption and a user of its own for each agent.

No cryptography of our own is added, and nothing asks for a finger or a code each time. Then mail could not be fetched while the
phone is in a pocket.

**On Windows it is as good as the password for Windows.** What `CryptProtectData` closes with lies in `%APPDATA%\Microsoft\Protect`, closed with that password. Whoever has a
copy of the files of Blood Mail alone can do nothing. Whoever has the whole folder of the user can guess at the password, with a computer and
as long as they like. In a domain, its administrators have a key for it. Disk encryption is what keeps a stolen computer closed.

**This does not stop a program that runs as the owner.** An agent that can start programs as the same user can ask Windows to open the
key, exactly as Blood Mail does. The rights of its token are a rule in Blood Mail and not a wall around the agent. An agent that must not be
able to reach the passwords runs as another user.

**macOS: not closed for now.** Its keychain gives a key to the program that made it, and knows that program by its signature. Ours has none with a name, so
each new version is another program to it: it would ask the owner, or refuse where nobody can answer, as in the daemon. That would break the rule that an update never
closes a key. So the key is in a file that only this user can read, as on Linux without a key store. This is what Apple's documents say, and was not tried here. It is
to be looked at again when releases for a Mac are signed with a name.

## The files

`key` is what there was: 32 bytes. `key.closed` is new, and `key.closed2` is the same key closed once more. Each has `mailkey2`, the SHA-256 of the
rest, and what the system gave. The sum tells a file that is damaged from a key that is lost: when one of the two can still be read and opened, nobody
has to write a password again.

| There is | It means | Used |
|---|---|---|
| Only `key` | As before, and on Linux always | `key` |
| Closed ones and `key` | It has been closed, and the old one is still there | A closed one. A password that it does not open is tried with `key` |
| Only closed ones | Done | The first, and the second when that is damaged or missing |
| Nothing | A new installation | A new key. Where the system can close it, `key` is never written |

## Moving the key of an installation that has one

It is never done by an update. The owner says so, twice, with a restart between:

1. `mail key close` makes the closed ones from `key`, under the lock that making a key takes too. What the system gives is opened again before it is
   written. Each file is written beside, brought to the disk and then given its name. Then it is read again, opened, and compared with `key`, **before the
   other one is touched**. One that is good already is left alone. `key` stays. A closed one that is another key, or that cannot be opened now, is not written
   over but gets another name. Reading again can be answered from the memory of the system, so it shows what was written and not that the disk
   has it. That is why there is a restart before the next step.
2. `mail key close --remove-old`, after the computer was started again, reads and compares once more. Only when both are the same, `key` is removed.
   So is every other key that lies open. An older version can have made one, and the first command closes that too, twice, under names of their own. So is what
   a program left that was stopped while it wrote. The second command closes nothing itself. Until then
   `mail key` says that an open one is there. The second command says whether no key lay open, all of them are gone, or one is left. When one is left and none is in use, or
   the one in use is lost or damaged, the system has nothing to close: a password that is written again makes a key, and then the first command closes both.

The bytes are the same, so everything that `key` opens is opened by the closed ones. No file with a password is written.

**Stopped anywhere, no password is lost.** Before a new file has its name there is `key`. After it there are both. Only the second command removes one, and
by then the others have been proved. When `key` is another one than the closed ones, because an older version has made it, it is closed too, twice, as
`key.old-` and a number, a restart before it goes. A password that the key in use does not open is tried with every such key. A file that was half written has another name and is never read.

**The way back** is `mail key open`: it writes `key`, reads it back, compares, and removes the closed ones last. It removes only those that have been opened and
are the same key. Every key that was set aside and still opens lies open afterwards too, or a copy for another computer would not have it. This is done in one go: each file is brought to the disk and read again
before the closed one goes, but there is no restart in between. A disk that says that it has written and has not can lose the key when the power goes just then. Take
a copy first if that matters. When the key store does not answer it changes nothing, and one that is lost gets another name. It is needed before a version that does not
know them. Such a version says that a password cannot be read, and it changes nothing by reading.

A deleted file can still be on the disk, and in a backup. Who wants to be sure changes the passwords afterwards. The command says so.

## When it does not open

The system says little about why. So Blood Mail asks it to close and open some random bytes, there and then. A key is only called lost when that works both before and
after one more try. On Android that is with a key of its
own, `trial`, so that the question never makes a new key in place of the one that matters. A key there that has stopped working while the store itself works is
left where it is, and a new one beside it closes from then on. The new one gets a name that was never used, because Android can say that there
is no key when it only failed to look, and a key that is made with the same name takes the place of the old one:

- **That fails too.** The key store does not work now, as when somebody is signed in over SSH with a key and Windows has nothing to open with. Nothing
  is made, removed or asked for. The daemon tries again each minute, and the reason is shown.
- **A file cannot be read,** as when another program holds it. The other copy is used. When there is none, it says nothing about the key: nothing is made, and it is tried again
  each minute too. The same goes for a folder that does not say what is in it.
- **That works.** Then this user on this computer cannot open the key: another computer, another user, a phone that was reset, a key that was
  deleted, or a password for Windows that an administrator reset. The passwords have to be written again.

When only one of the two closed files is good, `mail key` says so. The other is written again by `mail key close`, and also when a password is written.

In the last case the accounts stay, with all mail, drafts and signatures, and each says what is needed. The first password that is written again
makes a new key. The old files are not removed but get another name, `key.old-` and a number, because Windows can sometimes open them again when the old
password is back. Then the passwords that were not written again are read with them.

A password is written again with `mail account password ACCOUNT`. It is tried with the server before it takes the place of the old one, so a mistyped one
changes nothing. When only the server for sending refuses, the account reads again and says why it does not send. The one for sending can be left out. Then it is
the same password if the account sends with the same name at the same server or the same provider, and else the one that it has stays, and that server hears nothing.

**Files that Windows or Android closed do not open on Linux.** It has no key store that could open them later, so there the key is lost, and the
passwords can be written again. Use `mail key open`
before the files are moved to a server, and guard the open key on the way.

## The disk

`mail key` says how the key is kept, who can open it, and whether the system says that the disk is encrypted. It only reads. Blood Mail never turns disk
encryption on or off. When the system does not say, it says that it does not know.
On Linux it looks for `dm-crypt` under the disk. Other ways to encrypt are not seen, so it says that none was found and not that there is none.

## How it is tried

The tests in `vault/key_tests.blood` and `vault/harm_tests.blood` run on every change, on Linux, with a key store that is made up: a process that is ended
and a power cut before and after every step, a disk that fails or is full, a key store that is silent, empty or stops in the middle, programs side by side,
another user, files that are damaged or cannot be read, the way back, and a [copy](../backup.md) that is put back in an empty place.

The same has been tried with real programs and real files on Linux, on 2026-12-26, with a small program that is not kept here: nine at a time closed, opened, removed, wrote and read one key for 25
seconds, and 507 of them were killed in the middle. All 27,671 readings gave the password.

A made up key store shows nothing about the real ones. These have to be tried by hand, and the result is written here. 0.1.4 is released without what is planned or
not known below: an update never closes a key, and in a new installation the worst is that the passwords have to be written again.

| What | Android emulator, 2026-12-26 | Windows 11, 2026-12-26 |
|---|---|---|
| A process ended at any moment, then started again | mail comes, after 12 times | the password is there, after 40 times in the middle of moving the key |
| Power gone while the key is moved | | the password is there, 5 of 5 times. Two were surely in the middle |
| Restart | mail comes | the password is there |
| A new version over the old one | mail comes, also over a build that had named its keys in Android in another way | planned |
| Another password for Windows, set by an administrator | | the key cannot be opened, and it says so. A new one can be made in a new folder. With the first password again the old one opens |
| Another password for Windows, changed by its user | | **not known**: two tries failed because of the test itself |
| Another computer, another user, a restored copy | a copy in a new installation: it says that the password has to be written again. All mail is there, and no file with a key was changed | another user: **not known**. The rest: planned |
| The same, and the password written again | a wrong one changes nothing. With the right one mail comes, and the old keys are set aside | planned |
| One closed key damaged, or missing | the other is used | damaged: the other is used. Missing: planned |
| Both damaged | it says so, takes nothing away, and mail comes again when they are put back | it says so, and the password is there when they are put back |
| Locked screen | mail comes, also when the app is started then. After a restart nothing can be read before the first unlock, as Android has it | the password is there, 7 of 7 times |
| The way back, and then version 0.1.3 | not released | planned |

A new installation on Android never has an open key: there were only the two closed ones from the start.

This was on Android 15. Older versions have not been tried.

On Windows it was a small program with the code of `vault`, from shortly before key close said what it left, and not Blood Mail itself, in a virtual machine for ARM64 without a network.
The power was taken by resetting the machine a few seconds after Windows had been asked to write everything to the disk, so this is milder than a real power cut. Once
Windows then showed its own page for repairs, and started when it was told to. What is **not known** was tried twice, and the test itself failed both times.

Only with invented accounts, on copies. An emulator has no hardware for keys, so that part needs a real phone.

## Later: the whole store

See [the plan](../store-encryption.md). The key made here is what it would use.

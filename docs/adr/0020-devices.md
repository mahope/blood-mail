# 20. One account for all your devices, and a server that has what makes them alike but cannot read it

Date: 2026-12-25, changed 2026-12-26 and 2026-12-30. Status: accepted, apart from what is last here. The first two steps of the order below are written, as the packages
`share` and `hub`. The daemon and the command line use them as [ADR 27](0027-devices-client.md) says, which goes before this text where they differ. **The server is not to be used yet**: it has
not been run outside tests, and what the two say to each other, and the formats of `share`, can change before it is. It is in no release. The window's part is not built.

## Context

With a computer, a phone and an agent on a server, each account has to be set up three times, and so have signatures and settings. A server between
them can help. It can also become the one place where all mail and all passwords can be stolen.

## Decisions

### You sign in to one account, in the window, on the command line and on a phone

A **Blood Mail account** is on a server that runs our program: your own, or one that somebody runs for you. It is not a mail account. On a new
device you give the address of the server, your name there, your password and the **account code**. Then your mail accounts, signatures and settings come,
and the device fetches the mail of each account when the password for that one is written there. It is the same code in the daemon for all three, so what works in one works in the others:

| Step | In the window and on a phone | On the command line |
|---|---|---|
| Make an account | "Use it on more devices" in Settings | a command that asks for the password, never as an argument |
| Sign in on a new device | the first page, beside "Add an account" | the same, and it can read the password from a pipe |
| See the devices, and take one out | Settings | a list, also as JSON |
| Sign out | Settings. It asks if the mail here goes too | the same choice, said in words |

**The account code** is long and random. It is made on the first device, and any device that is signed in can show it, also as a square to
scan with a phone. It is what makes a stolen server useless: whoever has all of its files can guess passwords, and not that code. It is
never sent to the server. The owner is told to keep it somewhere, because **without a device, the password and the code nobody can get in, also not who runs the server**.
What is lost then is only what the server had. The mail is still where it was.

### Each device fetches its own mail

From the mail server, as now. **The server between them never has mail that it can read**, and none at all apart from a message that waits to leave, as below. A device that is lost or new fetches
again. A phone keeps the last months, and asks the mail server for what is older.

### What the server has

| What | How |
|---|---|
| Accounts: name, address, servers | Encrypted on the device |
| Signatures, names, settings | Encrypted on the device |
| Passwords, app passwords, tokens and all else that one signs in with | **Not at all, until the owner turns it on for that one account.** Then encrypted on the device, as a piece of its own. Never in the log or in an error |
| A message that leaves later, if the owner lets other devices send it | Encrypted on the device, and gone when it has left or was taken back |
| Snoozed threads, reminders, what is marked as needing no answer | Encrypted on the device, by message id |

### The keys

Only functions that are known are used, put together in ways that are known, and nothing is invented: Argon2id, HKDF-SHA256, XChaCha20-Poly1305, X25519 and Ed25519.
All five are done by [libsodium](https://libsodium.org), see "Which library does what" below. Each is tested against published vectors, and against Blood's own library.

- **The account** is 16 random bytes, made on the first device. The name is only for signing in, and can change. All that is bound to the account is bound to those bytes.
- **The account key** is 32 random bytes from the first device, and has a number. It encrypts all pieces.
- **The account code** is 160 random bits, written as 32 letters and digits in groups, and two more that find a slip in writing.
- **To sign in**, the password goes through Argon2id with a salt of 16 bytes. The result and the code go into HKDF-SHA256 (extract), and two keys come
  out of it (expand). `blood-mail/1/unlock`, with the account, opens the account key. `blood-mail/1/proof`, with the account and the name of the server, is shown to the
  server, which has a hash of it. So a proof that was given to a false server is of no use at the right one. When the server gets another name, a device that is signed in makes a new proof.
  If there is none, the owner writes the old name of the server as well as the new address, and the device makes a new proof when it is in. **Only the owner says what the old name was.** (There is no place to write it yet, see [ADR 27](0027-devices-client.md).) The program never takes it from
  the server or suggests one, because a false server would name the right one and get a proof that is good there. When nobody is let in, the error has the name of the server in it, and says that it can have had another.
- **The server is given by its name, or by an IPv4 address.** An IPv6 address is refused with an error that says so: it has many spellings, and the proof needs one. `net` takes `[::1]`, so a test on one computer uses `127.0.0.1`.
- **A new password has at least 10 characters.** One that is there already is only asked for. A letter such as `å` can be one character or two, and that differs between systems.
  Blood's library has nothing public that makes them alike (NFC), so a password where characters join is refused with a clear error, and never changed. That is also so for some
  scripts, such as Thai and Hindi, and for some pictures. A few signs with two spellings of one character each are not found. When the library has NFC, it takes the place of this.
- **The server says which salt and how much work**, and so a device has its own least: 64 MiB, 3 rounds, 1 lane. Less is refused, and so is more than 1 GiB or 10
  rounds. libsodium has only one lane. That is no less work: it goes through as much memory as often, and somebody who guesses has fewer parts to do at the same time. A phone can have a lower limit, such as 256 MiB. A device remembers the work of the last time, and tells the owner when the server suddenly asks for less.
  Neither the password nor anything made from it is sent when the work is refused.
- **Each device has two pairs of keys for each account**, X25519 to be sent something and Ed25519 to sign. The secret halves never leave it.
- **The list of devices** has their names and public halves, and the sum of the last change of the key. It is encrypted as a piece is, and has a purpose of its own, `blood-mail/1/devices`, in
  place of a random name, so nothing else can be given for it. The server cannot put in a device. **Whoever has the account key can**, also a thief with one of the devices.
  So each device keeps the list that it has accepted, and compares a new one with it by the keys. **Anything that is not as it was needs a yes from the owner
  before the list here changes**: a new device, one that is gone, one with another name, and most of all a name that belonged to other keys, in large or small letters. The yes is for just the difference that was shown,
  and it is looked at again when it comes: if this device has got another key, a newer list that it could open, or other devices since the question, the yes does not count and the owner is asked again. Otherwise an old yes could put back a device that was taken out.
  A device that the owner has not said yes to here gets no new key from here, so one that a thief put in is left out at the next change even if nobody saw the message. A new device shows the whole list.
  A name with most of the characters that nobody can see is refused. Some of them mean something in a language or a picture, or are drawn as a blank, and are let through. **Neither those nor letters of two alphabets that look alike are found**, so a new device is always said to be new, whatever it is called.
- **Two devices that change the list at once.** The second one fetches the list of the first, asks the owner about it, puts its own change on top, and tries again.
- **After a no** the list here stays as it was, and this device writes no list under the same key. It does not ask again about the same list. It offers a new account key, which leaves out what got the no: only that shuts out
  whoever wrote the list. After a no to a new account key, the device stays with the old one, and gets nothing new until the owner says yes or signs in again.
- **The sum of the last change in that list is compared, and never taken over.** A device compares it with its own. One that just signed in works it out from the change that the server keeps for that key, so a false one is found at once, unless the server lies too.
  Another sum means that there are two branches, **or that a thief with a device wrote a false list**. So the owner looks at the devices first. If they are all known, a device that is signed in writes the list again.
  **If no other device is left**, the new one does not need that list: it makes a new key and a new code for itself alone, after the newest change that the server keeps. The owner is told that nobody else gets the new key.
- **Each piece is bound to its place.** The account, the name of the piece, its number, the number of the key and the version of the format are authenticated
  with it, so the server cannot give one for another, or an old one under a new number. The nonce is random and new each time, and has 24 bytes, so none comes twice.
- **What one signs in with has a purpose of its own**, `blood-mail/1/secret` in place of `blood-mail/1/piece`. The server sees no difference. A device never opens one as the other, so a password is not shown as a name or a signature.
- **A device remembers the highest number of each piece, and its sum** (SHA-256 of what the server has). A lower number is refused. The same number with another sum means that there are two versions, and the owner is told.

### Which library does what

`share` used Blood's own cryptography at first, which nobody outside has reviewed. Before anybody had used the formats, it was changed to libsodium 1.0.23. Its files are in `share/sodium`, unchanged, and are built into the
program as C, without assembler. On Linux and Android that is the portable code, with the code for all arm64 processors for the work on the password. On Windows libsodium itself takes in code for newer instructions too, and asks the processor when it starts. `scripts/sodium.sh` compares them with the release. `share/share.c` is the only thing that calls them. It ends the program when the library does not start. Of the flags that libsodium builds itself with, `-fno-strict-aliasing` is
there, and `-fno-strict-overflow` and `-fstack-protector` are not: Blood does not take them for C in a package.

| What | By whom |
|---|---|
| Encrypting and opening of pieces, the list of devices, the locked key and changes of the key. The work on the password. The keys that are made from others. Signatures on changes | libsodium |
| Random numbers: from the system, through Blood's library, and nothing else when that fails. Wiping of secrets | Blood |
| SHA-256 of what the server may see: the sum of a piece or a change, the mark of a device, the hash of a proof, and the comparison of that hash | Blood. Tested against libsodium |
| All that the server does besides, such as the hashes of tokens | Blood |
| TLS, to this server and to the mail servers | Blood |
| The passwords on the device itself, as [ADR 23](0023-key-store.md) has it | Blood, and the key store of the system |
| The signature on new versions of the program | Blood |

- **AES-256-GCM became XChaCha20-Poly1305**, because libsodium has the first one only for some processors. The version of the formats became 2, so nothing from the tests before that is opened, and it is said why.
- **libsodium was assessed from outside in 2017**, by Matthew Green, in the versions 1.0.12 and 1.0.13. He found
  [no critical flaws](https://www.privateinternetaccess.com/blog/libsodium-audit-results/). That is not the version that is here. Much of it has changed since, and HKDF came in 1.0.19. We know of no assessment of a newer version.
- **How we use it has been reviewed by ourselves only**: `share.c`, the formats, the changes of the key, and what the devices and the server say to each other.
- 1000 random cases of each function are done by both libraries each time the tests are run. They have to give the same, open what the other sealed, believe what the other signed, and refuse what was changed.

### When a device is taken out

It takes the password, on a device that is signed in. That device

1. tells the server to refuse the token of the one that goes, which it does from that moment,
2. makes a new account key **and a new code**, because the one that is gone can know both,
3. finds who stays **from the list that it keeps itself**, never from one that it just fetched. A thief can have put keys of its own in that one, or made it impossible to read,
4. packs the new key for each device that stays: X25519 with a pair made for this one time, HKDF-SHA256 over both public halves, the account and the number of the key, and XChaCha20-Poly1305,
5. encrypts the new code, the list of those that stay and the names of the pieces that go for good with the new key, so the others can show the code,
6. signs all of it, with the sum of the change before, with its own Ed25519 key,
7. encrypts the pieces again, and asks the owner to keep the new code. The old one opens nothing that is made from then on.

**All of it is handed over at once:** the change, the new locked key, the salt, the hash of the new proof, the list of devices and every piece, encrypted again under its next number. The server takes all or
nothing, and keeps every change for as long as there is an account. Before it is sent, the device puts the new key and the new code beside the old ones, and it keeps the old ones until the server has said yes. If it stops in between, it asks the server for the
change with that number: its own means that it goes on with the new key, and none means that it sends it again.
If it is one that another device made, its own is thrown away, and it follows the other one as any device does. Then the owner takes the device out again, if it is still there. The server wants a new proof from the password for each change, and takes one for each number.
Before any of that the device asks the server whether the password is right (`check`), which answers yes or no and nothing else. Whoever is wrong there waits as with all that needs the password. The locked key is not given for it.

**Another device takes the new key** only when a device that it knows has signed it, the number is the next one, and the sum of the change before is the one that it has. The first change has zeros there.
It always says which device did it and that there is a new code to keep, also when no device came or went. A device that was away through several changes reads them one at a time, in order. If a change is missing on the server,
there are two branches, or a change was signed by a device that came while this one was away and that it does not know, it says which, and the owner signs in again with the password and the newest code, which a device that did follow can show. The list that it had before is kept, and the new one is compared with that. If the list is not as this device knew it,
**the owner is asked before the key is taken**, and says yes to just what was shown, also when a known device is only gone: a thief can take out the others too.

**Pieces can go for good with a new key.** What was removed leaves a mark, and marks would fill the account in the end. So a change can name up to 500 of them, and the server deletes those in the same step. The names are in what the
device signs, where the server cannot see or change them. Only the mark of something that was removed may go, and its name is never used again. The device that makes the change refuses to name anything that is not removed there.

**A device that follows deletes only what is removed there already.** A thief with a device who also knows the password, or runs the server, could otherwise name pieces that are in use, and all devices would throw them away without a word: the
devices are the same, so nothing else asks. So when the change takes away a piece that is in use here, or one that this device never had, the owner is shown that **before the key is taken**, and says yes to just those. `share` gives neither the
key nor the names without it. A device that was away can be asked about something that another one rightly removed. After a no it stays with the old key and keeps its pieces, as after any no.

**A piece that the server leaves out is found**, when the device knew it: it did not come, and no change named it. The names from all changes since the last time that all pieces came are kept together with the key for this, so several changes in a
row give no false alarm. A piece that comes although it went is not used, and what else came is. The server cannot
make one, so a device did, by a mistake or because it is stolen, and the next change can name it again. Three things are not found:

- A piece that this device never heard of, whether the device is new or not. The server can keep quiet about what another device wrote.
- After signing in again the changes in between cannot be read, and so nobody knows what they named. A piece that was here and does not come is then a question to the owner, and not a sign that the server lies. Nothing is deleted here before the answer.
- A new device knew nothing before, and believes the server about what there is.

A new password alone does not change the account key. When somebody can know the old one, the owner is offered a new key and a new code, which is the same change with nobody taken out.
A token can also run out: after 90 days without being used. A device gets another one by signing in again, and then the old one ends.

**What none of this prevents:**

- Until it is taken out, a stolen device is one of them. It reads and changes what the others do, and what it read it has. If the thief also runs the server, it can keep the news of the removal from the others.
- A thief with a device has the code. **The password is all that is left then**, so the server gives the locked key only to somebody who shows a right proof, and a device forgets it when it has opened it, or when the server has taken the one that it made. The thief can still try
  passwords by signing in, about one a minute from many addresses, so a stolen device is to be taken out soon. Who has the files of the server as well has the
  locked key, and can try passwords as fast as they like.
- A thief with a device that also knows the password can delete the whole account on the server, at once and for good. The devices keep what they have, and the way back is a new account.
- A thief with a device that also knows the password can take out the owner's devices. The others ask before they follow, but the server has the new key then. The way back is a new account.
- **A server that lies can show two devices a version each of the same number.** Both must have been made by a device, because the server cannot make one. Neither device sees it alone. For a piece it is
  found only when the server shows one of them what the other got. For a change of the key it is also found at the next one, which names the one before. A server that keeps them apart for good is not found.
- A server can say nothing at all, or that there is nothing new. A new device has no numbers and no list to compare with, and believes the server about what is newest.

### When something is lost

| What | What to do |
|---|---|
| The password | A device that is signed in sets a new one. Without the old one it takes three days, and every other device says so and can stop it. Otherwise a thief with an open computer could shut the owner out at once |
| The code | A device that is signed in shows it, when the password is written |
| A device | Take it out from another. **There is a new code then, and it has to be kept in place of the old one** |
| All devices | Sign in on a new one with the password and the code. If the server has got another name since the last device was signed in, its old name is needed too, and there is no place to write that yet |
| All devices, and the password or the code | Make a new account. The server cannot help, and whoever runs it can only delete the old one. The mail is still at the mail servers |

**A device that was stolen has what it had**, until it is wiped: its mail, and the passwords for mail that were written there or shared with it. Taking it out does not change that. So the owner is
told which accounts it had, and that only a new password at each mail server shuts it out from the mail.

### Changes, and a server that is set back

**Two devices that change something at once.** Each account, signature and setting is a piece of its own, with a number that the server counts up. A
device says which number it changed. If another came first, it gets that, puts its own change on top, field by field, and tries
again. What was removed leaves a mark, so an old device does not bring it back. A device remembers the highest number that it has seen, and says so if the
server later has less: then the server was set back, by a fault or on purpose. **A new device has no number to compare with and cannot see it.** It says when
the newest change was made and by which device, and the next device that is signed in finds it, and then all of them say so.

**What never comes from the server:** that an agent may read or send, that a program may send by itself, and the servers that a password goes to
without being shown. When the server for an account changes on one device, the others show the new name before they send a password there.

Signing in with Google is done on each device: what Google gives belongs to one program in one place, and can then be taken back for that one alone.

### Snoozing is the same on all devices

The row of [ADR 18](0018-later.md) is a piece: the account, the `Message-ID` of the newest message in the thread, the moment and why it is or is not away. Each device puts the
thread away when it has that message, and brings it back by its own clock, also without a connection. When two devices choose a time for the same thread, the later choice
counts. When one brings it back, because somebody wrote or the owner did it, it comes back on all. Reminders and "Needs no answer" go the same way.

### A message that leaves later can be sent by any device that is on, and only by one

The owner chooses for each account whether other devices may send what waits. If not, it is as in ADR 18: it leaves from the device where it was approved.

If they may, the finished message is a piece, encrypted as the others, byte for byte as it was approved. When its time comes, a device **asks the server for it, and the server
gives it to the first one and to nobody else, ever**. The server cannot read what it gives away. So:

- **Nothing is sent twice.** A device that stops after it got the message does not make it free again. When it is back, it looks for the `Message-ID` in the sent mail, as ADR 5
  and ADR 9 do, and says what became of it. Another device that is on looks too, 15 minutes after it was given away. Found: it was sent, and all say so. Not found: the owner is
  told that nobody knows, and it is never sent again by itself. Not being there is no proof, because some servers do not keep what was sent.
- **A device that cannot send gives it back**, only when it has not begun: it has no password for that account, or the account is only read there.
- **Taking it back and giving it away are one step on the server**, on the same row. Whoever comes first gets it. Who takes it back after that is told
  "it is being sent", never "taken back". To change it is to take it back, write, and approve a new one.
- **If no device was on, it does not leave late by itself.** Up to 12 hours is as ADR 18 has it. After that no device asks for it, it is a draft again, and the owner
  chooses. The same when our server cannot be reached: it does not leave, not even from the device where it was approved, because another one can have it. The window says so.
- **The moment is in UTC, as in ADR 18.** A device compares its clock with the one of our server each time it asks. When they are more than two minutes apart, it waits until both
  say that the time has come, and tells the owner that a clock is wrong.
- **The server is not told the time that was chosen.** It sees when a message was put there, how large it is, and when it was asked for, which is about when it was sent.
- **A device that is taken out loses what waits.** Its token gets nothing more, and what waits is encrypted again with the new key. What it had been given and had not finished
  counts as not known, and is looked for in the sent mail by another device.
- It leaves by the mail server of the account, as always. Our server sends no mail.
- An agent does not get more by this. The message was approved before it became a piece, and a device that takes it needs no agent.

**To send while all computers and phones are off, something has to be on.** The owner turns it on for each account, and it is off until then. It is a daemon on a server that the owner has let in as a device and given the
password of that account: the next section. It can be the same computer as our server, but then who breaks into it has what that daemon has, so the owner is told
that before. The server alone never can: it has neither the key nor the password.

### An agent is a device

A daemon on a server, for agents, is let in as a device, with only the accounts that the owner chose for it. It has mail for those and no others. It has the account key too, so
**whoever controls that computer can read the names, addresses, servers and signatures of all accounts**, and the owner is told so before it is let in. What an agent may do is
decided there, by the tokens of [ADR 8](0008-agents.md): being let in as a device gives no agent any access.

### Without the server

Everything works as now. The server is a program that anybody can run, and no device needs it to read or send.

### What the server gets, and what it never gets

| It gets | It never gets |
|---|---|
| The name of the account and its 16 bytes, a salt, how much work, the locked key and a hash of the proof | The password, the code, or the key |
| Encrypted pieces with a random name, a number and a size that is rounded up, and the list of devices in the same way, but known as that. So also how many pieces and devices there are, and how often each is changed | Which kind of piece it is, and the names, addresses and servers in it. That some piece is a password or a message can be guessed from its size and when it comes and goes |
| For each device a hash of its token, a mark and the day when it was last there | Subjects, who writes to whom, searches, or what an agent did |
| Which device writes a piece or the list, and when. Which device makes a new key and when, who stays then, how many go, and which pieces go for good | Why, and what the devices are called |
| The invitation, when an account is made. It is the same for all who have it | |
| The internet address that a device comes from, as every server does. When something was wrong, it keeps a sum of the address and of the name for a day or until there are others, made with a secret in the same file. Whoever has the file can try addresses and names against it | |

### Signing in to the server

A new device says the name, and gets the 16 bytes of the account, the salt and how much work.
An unknown name gets them too, made from the name and a secret of the server, so that they are the same each time.
Accounts keep the work that they were made with until their owner makes a new proof. So when the server begins to ask for more, some of the unknown names still get the older work, about as many as among the
accounts, and always the same names. The salt and the 16 bytes look alike for all. Otherwise an unknown name would be known by its new work. A wrong password, a wrong code and an unknown name get the
same answer after the same work. Whoever is wrong has to wait, twice as long each time, from 30 seconds:

| What waits | Free | At most |
|---|---|---|
| An address, whatever it asks about | 10 | 1 hour |
| The first 48 bits of an IPv6 address | 40 | **1 minute** |
| A name together with an address | 5 | 1 hour |
| A name, wherever the others are | 5 | **1 minute** |
| A device that is signed in and shows a wrong proof | 5 | 1 hour |

**A name alone never waits long, and neither does a whole network**, because anybody can make it wait, and the owner would be kept out by one wrong guess an hour. So somebody with many addresses can try one password a minute. That is no way in: the proof is made from the
account code too, and nobody guesses 160 random bits. Whoever has a device, or finds where the code is kept, has it already, as said above. The code carries the security here, and the waits are for whoever has the code and not the password. Somebody who guesses all the time can still make a new device wait a minute, and has
a chance to come first each time. Devices that are signed in notice nothing.

**Making an account says that a name is taken.** So whoever has the invitation can find out which names there are. Nobody else can by asking once. Somebody who asks for the same name for weeks can: the salt of an account is another one after each
new key, and when the account is made or deleted, and the one of a name that is not here never changes. A wrong proof for a name that is there counts as a wrong password, with the same waits.

### The server is one small program

`hub FOLDER PORT` is all of it. Where this text could be read in two ways, the simplest was chosen:

- **It speaks HTTP on 127.0.0.1 only.** A web server on the same computer has the certificate. We have read through Blood's TLS as a client, and not as a server. What the web server has to do is in a list below.
- **Making an account needs an invitation**, a line of at least 20 characters in a file in the folder. Without the file nobody can make one. It is read each time, so another one counts at once. There are at most 20 new accounts a day, if it came further than it was meant to. Otherwise a server that anybody can reach would have to keep things for everybody.
- **The name to sign in with** has the letters a to z, digits and `. - _ + @`, and large letters are small ones. So there is one way to write each.
- **A device is known by a mark**, 16 bytes of a hash of the account and its two public keys. The others work it out from the list, so they know whose token to have refused, and the server needs no
  name, also not an encrypted one. A device that signs in again takes the place of itself.
- **A change of the key names those who stay**, by their marks. All other tokens end in the same step, also one of a device that signed in and is in no list.
- **A piece that was removed is still a piece** until a new key names it as gone. The mark that it leaves is inside, where the server cannot see it. It counts among the 2000.
- **What is asked for twice is done once.** A device that did not get the answer asks for exactly the same again, and is told that it is done.
- **The wait after wrong passwords** is kept for names that are no account too, so it tells nothing. A right one clears the name and not the address: who has an account could otherwise go on guessing at others. An IPv6 address counts as its first half, and
  together with its neighbours.
- **Everything has a most**, and is measured before it is read: 1000 accounts, 64 devices, 2000 pieces and 8 MiB in each, 1000 changes of the key, and 12 MiB in one request.
- **How often somebody asks is counted for each device**: 300 times a minute, and 3000 for all devices of an account. To ask whether the password is right, to refuse a token, to change the key and to delete the account have a most of their own, 20 a minute together for the device that asks.
  So a device that was stolen cannot use up what the owner needs to take it out. It can change pieces all the time, and then a new key comes too late each time. That is why its token is refused first. Without a token it is 60 for an address and
  240 for the first 48 bits of an IPv6 one. These numbers are only in memory, for 20 000 at a time, and begin again when there are more. Somebody with very many networks can make that happen.
- **Few cannot take all the places.** There are 64 connections at a time. Without a token it is 32 for all, 8 for an address and 16 for its neighbours, with 5 seconds for what is sent. With one it is 4 for a device and 16 for an account, one new key at a
  time for a device and two for an account.
- **The file has at most 8 GiB of content.** An account can come to about 32 MB: 8 MiB of pieces, and 1000 changes of at most 24 KB. So 1000 accounts that are all full do not fit. Then nothing is added, and there are no new accounts. A new key is still
  taken, so a device can always be taken out, and so the file can become a little larger than that. After 1000 changes of the key there is no new one. A token can still be refused, and the way on is a new account.
- **The disk needs more than that: 12 GiB free from the start.** On top of the 8 GiB come what is written and not yet moved into the file, about as much as the largest request, and the new keys that are taken when it is full. Those are at most 24 MB for an
  account, so 24 GB if each of 1000 accounts changed its key 1000 times. Nobody does that by accident, but whoever lets in people that they do not trust needs 32 GiB, or something that warns when the disk gets full. The file does not become smaller when something is
  deleted, and the room in it is used again. When the disk is full, nothing is taken, and what is there stays.
- **A program that is ended, and a loss of power, are tried on a disk in memory**, before and after each step of a new key (`hub/cut_tests.blood`). That is not a real disk: one that says that something is kept when it is not can lose what was answered. It has
  not been tried with a real computer.
- **All of it is in one SQLite file**, and one request is done at a time. What was answered is on the disk, and what was cut short is not there. When an account is deleted its rows go at once, but the bytes can stay in the file until
  something else is written there. They are as unreadable as before.
- **When the database can neither finish something nor undo it, the server stops**, and says so. To go on could lose what it answers next.
- **Another version** of what is said, such as `/2/`, gets the answer `version` with the one that this server speaks, before anything is read or changed.
- **It writes down nothing about anybody.** Whoever runs it is told that the database failed, or that the web server does not say who asks, and no more. The web server before it has its own log, and whoever sets it up has to think of that.

**What the web server before it has to do:**

- Have the certificate, and take only HTTPS.
- Write `X-Real-IP` itself for each request, over whatever came from outside. Without it all count as one address and wait for each other. The server says so once, at the first request without it.
- Take in the whole request before it passes it on, with its own time for that, and send it on with `Content-Length` and not in chunks. This server lets go of whoever is slow, and would let go of the web server.
- Refuse more than 12 MiB, and have a most of its own for connections from one address. What fills the web server never comes to this one.
- Keep `Authorization` and what is in the requests out of its log.

**Other programs on the same computer** can ask this server directly and write any address in `X-Real-IP`. So they can get around what is counted for an address, or make somebody else's wait. They get no further than that: a token, or a password
and a code, is needed as from outside. The computer should run nothing for people who are not trusted with that.

Not there yet: a new password or a new name for the server without a new key, a new password without the old one after three days, and what is under "Snoozing" and "A message that leaves later".

### One protocol, and agents can use all of it

The window, the command line and the phone all have the daemon in them, and only the daemon speaks to the server: JSON over HTTPS, with a version in it, through `net` as
all else. A server that is newer or older says so, and nothing is changed until both can.

Each step is an action in the catalog, so it has a check, a line in the log and an answer in JSON, and works on a computer without a screen. An agent can see how it goes, and can do none of them: they are the owner's. The password
and the code come from the terminal or a pipe. They are never an argument, in an answer to an agent, or in the log.

**What the daemon has to see to**, because `share` cannot:

- It keeps the new key, the code, the pieces with the names of those that went, and the list of devices **in one step**. If it stops in between, all of it is as before or all of it is new. A device that has the new key and forgot which pieces went
  would believe that the server left them out.
- It forgets the locked key as soon as it has opened it, and does not keep it with the rest. One that it made itself it keeps until the server has taken it. Whether a password is right is asked of the server.
- **It waits for the owner itself.** When a change needs a yes, it keeps the change and the question, also through a new start, and goes on with the old key. It never says yes because nobody answers.
- That is so without a screen too. A daemon on a server says in its state, on the command line and as JSON, that something waits and what it is, and the owner answers there. An agent can see that something waits, and cannot say yes. Until then that device gets nothing new.
- When the yes comes, it is looked at again with what the device has at that moment, in the same step as the key is kept.

## The order

1. The pieces and their encryption, as a package without network and files, with published vectors, and tests for what is damaged, old, in the wrong place or from somebody
   else. Somebody who did not write it reads it before the server is built.
2. The server: accounts, tokens, pieces and numbers, with limits for how much and how often. It is tested against a client that lies.
3. The daemon and the command line. Two daemons and one server on one computer show that an account and a signature made in one come to the other.
4. Snoozing and what leaves later. The kill test of ADR 18 is run with two devices: 300 messages, both killed at random, and none may come twice.
5. The window, and then the phone, with the same errand.

## What is still to be decided

- Where the server runs, who has the backup of it, and what it costs. That is chosen when there is something to run. It needs little: some megabytes for each
  account, and a backup is as unreadable as the server.
- When others may use a server that we run. **It is for the owner of this project alone until somebody independent has reviewed how the encryption is used.** The owner has chosen, on 2026-12-30, to have their own accounts, signatures and
  settings on their own server before that, and the passwords of those accounts that they choose one by one. No password goes there unless it was chosen. What is shared is encrypted by a library that was assessed from outside in an older version,
  and how we use it has been reviewed by ourselves and by nobody outside. Our own reading and our tests are not that review. The choice is about one person's own mail. It says nothing about whether it is safe for others, and no other user is covered by it.

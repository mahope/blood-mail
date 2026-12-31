# 27. What the daemon keeps and does for one account on several devices

Date: 2026-12-26. Status: the third step of [ADR 20](0020-devices.md), built for the daemon, the command line, the window and the phone.

**Nothing is shared before the owner has chosen it.** A daemon on a device that is not signed in asks nobody. After `create` nothing is sent but the device itself. `choose-shared` (`mail devices share ACCOUNT ...`,
`share --all`, `share none`) says which mail accounts are shared, all of them each time. It is about the device that it is done on:

- An account that is not in the choice gets a row with a no. That holds until the owner says something else on that device, also when another device shares the account again.
- An account without a row was never asked about, such as one that is added later. It is not sent. If another device shares the same account, the two are joined, because the owner chose it there.
- What is left out stays on all devices. Its mark says that it was *left* and not removed, so the others are told (`unshared`) and are not asked whether to remove anything.
- Signatures that belong to no address are shared only while an account is, in all ways: a new one, a change and a deletion. When nothing is shared, their pieces are let go, and say nothing about a signature here. Shared again, a
  piece is linked with a signature that says the same, or comes as a new one. So a deletion from that time is never sent, and what was changed is there twice rather than lost.

**What travels:** accounts (name, address, servers, sender addresses), and for each address the signatures, the name and what is used where. A signature that belongs to no address is a piece of its own, and goes along as soon as one account is shared, because any address can use it. An address says which one it uses by the
name of that piece. When a device does not have it, its own choice stays, and the state says so. **No mail and no password.** A device says which
accounts wait for a password. Whether an account is read-only is said on each device and does not travel, so ADR 20's table is changed there. What an agent may do does not travel either.

**A received account is read-only and has no password**, until the owner says something else on that device. If the same account is there already (address, server and user), it stays as it is and the two are linked.
Which server the password goes to is said before it is typed, because another device chose it. An account that signs in at a provider is only taken with that provider's own server.

**A picture in a signature** that came from another device is fetched by each device by itself, once, as when the owner keeps a signature ([ADR 19](0019-who-it-is-from.md)). So a device that was stolen can learn the internet addresses of the
others, until it is taken out, by writing a signature with a picture on a server of its own.

**Where things are.** The package `devices` has it all, and never waits: it says what to ask the server next, and takes in the answer. The daemon has one task that asks, and that never sees the store.

- **The vault:** the account key, the code, the token and the secret halves of the device's keys, in one file with a number in its name. What is needed once, the password and the invitation, is in files of
  its own until the server has answered or 10 minutes have passed. That time is looked at also when nothing else is due, and begins anew when the clock was set back.
- **The database, format 21:** `devices` has one row: the server, the name, the mark of this device, whether the owner has chosen, *which file in the vault counts*, the number and the sum of the last key, the list that was said yes to, how far the pieces are read, the
  errand and how it went. `device_pieces` has for each piece its number, its sum, what all agreed on and how it looked here then, so a change here is what differs from that. `device_gone` has the names that went.
  `device_shares` has what the owner said about each account. `device_questions` has what waits for the owner, with the sealed bytes that it is about.
- **One step:** the new file in the vault is written first. Then one transaction points to it and changes the list, the sum and the names that went. If it stops before that, all is as before. The other file is deleted afterwards, or at the next start.

**States:** `none`, `making`, `signing-in`, `on`, `asking` (a list or a key waits for a yes, and nothing is exchanged), `refused` (the owner said no to a list: nothing new until a new key, or signing in again), `refused-key` (the
owner said no to a new key: this device cannot make one after that, so only signing in again helps, or a new account), `out` (the token is
gone: sign in again). An errand with a password is one of `make`, `sign-in`, `new-key` (also takes devices out) and `check` (before the code is shown). A password is tried with a word of its own at the server, `check`, first and alone, so a wrong one is used once and never together with something that changes anything. `leave` needs none: this device signs out at the server, and
forgets its keys also when the server does not answer.

**A question** has a number, and is about exact bytes. When the yes comes, it is read again with what the device has then. If the difference is another one, the yes does not count and there is a new question. These are
asked: another list of devices, another key that the owner did not ask for here, an account that was removed elsewhere (no keeps it here, on its own), another server to send through, and pieces that are not on the server after signing in again.
A new key that was asked for here is followed like any other, from what the server keeps, and without a question only when it is exactly what was asked for. So nothing has to be put beside the old key
before it is sent. If the server does not have it, nothing has happened, and the owner asks again. This takes the place of what ADR 20 said about that.

**An answer that cannot be acted upon yet**, such as a yes to removing an account that still has something to send, or any answer while the key store of the system is closed, waits for a minute by itself. The state says
why, once.

**Taking out a stolen device.** It has the key and a token until the owner does something, so it can write what nobody can read. None of that may keep it in:

- `new-key --without` does not wait for an answer about a list, because the device can write another good one before each answer. It counts as a no to that list. Only a question about another key goes before it.
- The server is told first to take nothing more from it, before this device reads the list or any piece. Then the pieces are read, and the new key is made. If it stops in between, the owner is told that the device is out and still has
  the old key, and asks again.
- A list that cannot be read, or that has any difference, counts as one that got a no, and the new key comes with another list. The owner is told that such a list was passed over, and
  that a device that was added rightly in that time has to sign in again.
- A piece that cannot be read, or is not text, is left out and said, and the next ones are read. The number that the server gives for it proves nothing, so it is kept apart from the number that was read. The real piece is taken when it
  comes, also under the same number. No number can be higher than the place that the server gives, or it is not taken.
- Before something is written over it, and before a new key, it is asked for once more, because it can have been spoilt on the way. If it still does not open, what was last known takes its place, or the mark of something removed when
  nothing was known, and the owner is told what that was. What does not come at all when it is asked for once more was made up by the server, and is forgotten.
- What the store does not take is noted on the row of that piece, and the next ones go on.

**When an account goes.** Nothing in the store keeps its number, because the next account can get the same. What was shared about it is a mark without its address until the others are told, and an account that is set up again is shared
under a new name. Removed on another device, it stays here, shared with nobody, until the owner has answered. That row and its question are written in one step and outlive a new key. Yes to a new key is not yes to removing the mail of
an account that is used here: that is a question of its own.

**Who may do what:**

| On the command line | Action | Who |
|---|---|---|
| `mail devices` | `devices` | An agent too, but it is only told the state and how many questions wait |
| `mail devices create ADDRESS NAME --device NAME`, `sign-in ADDRESS NAME --device NAME` | `make-devices`, `join-devices` | The owner |
| `mail devices answer NUMBER yes`, or `no` | `answer-devices` | The owner |
| `mail devices share ACCOUNT ...`, `share --all`, `share none` | `choose-shared` | The owner |
| `mail devices new-key [--without DEVICE]` | `change-devices-key` | The owner |
| `mail devices code` | `check-devices-password` | The owner |
| When the code is written down, in the window | `saw-devices-code`, with the number of the code that was shown, so a newer one is still said to be new | The owner |
| `mail devices sign-out` | `leave-devices`. The mail and the accounts stay | The owner |

ADR 20 said that an agent can be given these. It cannot. The command reads the password, the code and the invitation from the terminal or a pipe and puts them in the vault; the action has none of them, and only says that they are there. They need a daemon that runs.

**When two have the same**, or change it, one function decides (`merged` in `devices/merge.blood`). What the owner has said here and the others have not heard is also decided in one place, for all that a piece can say (`unheard` in `devices/fields.blood`). It compares what all agreed on before, what came, and how it looked here when that was last put in place:

- A field is taken in only when it differs from what all agreed on before. So another name on the desk, or a new key, does not bring the desk's old signature with it.
- What the owner changed here in the meantime stays and is sent. If two changed the same one, the last to reach the server counts.
- **That is also so when the owner puts it back as it was.** Something came while the owner had changed the same here, and then the owner puts it back before anything was sent. It looks as if nothing was changed here, but the others have something else by now, and what
  was written last is what the owner put back. So the row remembers what came like that (`@over`), and it is sent. Words that came and never were here are kept beside it, as everywhere else. It is also so for the first words at an address, when two devices wrote some at the same moment, and when what came was not done here because the owner had stopped sharing for a while. It holds for a name, both signatures, which ones are used, a signature
  that belongs to no address, and the server for sending, which the other devices ask about first. For an address to send from it is the row itself: what the owner did here and another device did too is what all agree on, and taking it back is a change. One case is not like that: an address that two devices put in while one of them had stopped sharing, and that is
  taken out there before it shares again, comes back. It is then in on both, and nothing is lost.
- **What another device has said just the same is heard.** If the owner writes the same on two devices, and one of them has sent it when the other one reads, the other one has nothing more to say about it. What is written after that on the first one is then the last, and is on both.
- The first time that an account or an address here meets one from another device, what only one of them says is for both, and where both say something each keeps its own, until one of them is changed. **Only what was there on a device before it shared the account is kept like that. Whatever is written while two share it is a change, also the first one at an address, and the last to reach the server counts.** So each device remembers, with its row of the account and for itself alone, which addresses had something when the account was shared, each time that it is (`@had`).
- **What names something that is not there means the same on every device.** One device can take the words of an address away while another one chooses them, and since each sends only what it changed, the server would have both. So a piece that says that an address uses its own words, and has none and names no other signature, says that it has what its account has (`meant` in
  `devices/merge.blood`). It is read like that before it is compared with anything, and written like that. Where the server already has one like it, nobody sends anything for that alone, and it is right again as soon as somebody writes there. A device compares with what the server has, and not with what it made of it itself. The other names that can point at nothing:
  - A signature that another device deleted: the address has its own words, or what the account has.
  - One that belongs to an account that is not shared (`?`): what is here stays, and the owner is told. When the words that were used here are gone too, the address has what its account has.
  - For answers, the short signature of the account: it is in another piece, and can come later or be taken away. An address goes on saying that it uses it, and until there is one, answers get what other messages get. Only the account's own address cannot say so, because there is no other place to look, and there it means what an account says from the beginning.
- **Of a signature that is not shared the others hear only that (`?`), so when that is what all have, they have heard it.** Two devices can each have chosen one that the other cannot find. Neither has anything more to say then, and what is chosen on any of them after that is on both. That is decided when it is read and not later, so it is the same when the program ends
  right after it has read (`is_all_told` in `devices/merge.blood`).
- **Two devices can go on being different about which signature an address uses**, when each has chosen one that the other cannot find, such as one that belongs to an account that is not shared. Neither can do what the other one says, so each keeps its choice until the owner says something else there. That is not told.
- **No words are lost.** When a signature from elsewhere takes the place of one here that the others never had, or the other way round, the old one is kept beside it once, as a signature that belongs to no address, called "Kept from this device". That is also so for a signature that belongs to no address and was written anew on two devices.
- What something from another device does here, such as an address that loses the signature that was deleted there, is not a change by the owner, and is not sent back as one.
- A signature that was written anew on one device and deleted on another stays, whichever of the two is heard first.
- Of the addresses to send from, each that was put in or taken out is one change. Capitals make no difference. One that there was no room for on a device is not taken out for the others. That is said, and it comes when there is room.
- Which signature an address uses is remembered by its number here, and not by the name of its piece, because it gets that name later. A signature that the others do not have is `?` for them, until it has one.
- What came and could not be done yet, such as something about an address that the account has not said that it has, is noted on its row (`@waits`) and done later, and only that. The state says what waits.
- A piece is in place together with its row, or neither is, wherever the program ends.
- **An answer that is lost.** The server can have taken what was sent although nobody heard it, and then a device would read its own words as those of another one, and put them over what the owner has written since. So the row is kept as it is to be, in
  `sending`, before it is sent. When the same content comes back, it is known, and what differs from it was changed here since. When all is read and nothing came, it was not taken. After a no of the server, or when it
  never got the question, nothing is on its way any more. Only "failed" says nothing about that, because something can have gone wrong after it was written. `sending` is not encrypted, so nothing secret may ever be sent in this way.
- **What was sent, and is not what is there now.** Others can have gone on from it, or have written without it: two times, or once and a new key, and then the number says nothing. So each device that writes a piece puts a mark in it, in the field `by`:
  `DEVICE:NUMBER`, the first 12 letters of the mark of the device in the account, and 8 random bytes that are new each time. There is one for each device. It is put in when something is sent anyway, on top of the marks in what all agreed on, also in what says that
  something was removed, and it is never a change by itself nor in `here`. A new key keeps them. The device that lost an answer looks for its own mark, which is the one that is new in what it sent, and not the one with its name now: it can have signed in again with other keys.
  - It is there: the server had taken it, and what others changed since is newer.
  - It is not, or is the one from before, and somebody else has put a new mark in: it never got there. What the owner changed still counts as changed here, and is sent.
  - Anything else, such as no marks at all: nobody can say. The newer one counts, and the owner is told what it was here and what it is now.
  In all of these, words that only were here are kept, also when what came is a mark that they were removed: the other device need not have seen them. It makes no difference how often others wrote.
- **Marks, and other versions.** A version that does not know the field keeps it and sends it on, like every field that it does not know, and does not refuse the piece. That there is no mark is never taken for a yes. None is taken away before there are 64, and then only those of
  devices that are not in the list: a device that has just come can have written before the others have seen the list with it. Only who has the account key can write one. A device that is still in the account and means harm can change those of others, and then something is
  sent once more, or the owner is told. If it gets hold of what was sent, it can say that it was taken. It can write whatever it wants in the piece anyway. The server sees no marks. Passwords do not use them.
- **Words that are kept because something else takes their place at an address** are sent before that. A device that stops sharing in between then has them. When a signature that belongs to no address takes the place of
  another one, the order is not certain. The others get the old words too, unless the sharing ends just between the two. The device that kept them has them in any case.

If two devices shared the same mail account at the same moment, the piece with the smaller name stays, and the other is removed from the server. One about an address that was not sent yet is nothing, and what it was to say is said in the one that came.

**What a hostile server can do:** say nothing, or say old things. An answer that does not get any further is not asked for again at once, and one that the store would not have is said as a problem and
stops nothing else. The same piece twice in one reading, or one that comes in the wrong order, is not taken, and after 100 pages or 5000 pieces it is not listened to until later. When it
asks for less work with the password than before, that is said each time a password is used. A new device sees the list of names before it gives or takes anything, but it has nothing to compare with: if all of the list is false, only the owner can see that.

**When it asks:** every five minutes, and two seconds after something changed here. While the owner waits for another device it asks every ten seconds, for ten minutes at the most: after an account was made, signed in to, answered for or
chosen. When somebody asks for news it asks once, because Android does that by itself each quarter of an hour. Nothing keeps a phone awake for it. After a mistake it waits longer each time, up to an hour.

**A server that was set back to an older copy** cannot be told from one that hides the newest on purpose. So a device that has seen more stops, also after it has signed in again, and says what happened and what helps: sign out
on all devices, and make a new account there from the device that has the newest. Nothing here is lost by that. Signing in to the old account again does not help, because the server would go on from the copy. A device that did not see more than the copy has goes on
as before, and a new one cannot see it. When all is read once more, words that something else takes the place of are kept beside it, because what comes can be the older of the two.

**A signature that is too large** for a piece is not sent. The state says so until it is smaller, and the rest goes on.

**Not in this step:** passwords for mail between devices, snoozing, messages that leave later, a new password alone, and deleting the account on the server. Nor is there a place to write the old name of a server that has got another one, which ADR 20 speaks of. Until there is, the server has to have
the same name as before when a device signs in, and what is said then asks for no more than that.

**In the window and on the phone** it is one page, `app/ours.blood`, which does what the command line does with the same actions. Either device can be the first one.

- The password, the code and the invitation go from the page to the task beside the window, and from there to the vault. They are in no errand, answer or action. The code comes back the same way, is wiped when the page goes
  on, and on Android no picture of the screen has it meanwhile.
- All accounts are chosen with one press and one yes. Which of them may send is said for one account at a time, and there is nothing that says it for all.
- An answer to a question counts only when the questions have stood still for a second, because the next one takes the place of the one that was answered. A yes that deletes an account here has a button that says that.

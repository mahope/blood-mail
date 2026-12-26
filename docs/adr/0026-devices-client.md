# 26. What the daemon keeps and does for one account on several devices

Date: 2026-12-26. Status: the third step of [ADR 20](0020-devices.md), built for the daemon and the command line. The window and the phone are not in it.

**What travels:** accounts (name, address, servers, sender addresses), and for each address the signatures, the name and what is used where. **No mail and no password.** A device says which
accounts wait for a password. Whether an account is read-only is said on each device and does not travel, so ADR 20's table is changed there. What an agent may do does not travel either.

**A received account is read-only and has no password**, until the owner says something else on that device. If the same account is there already (address, server and user), it stays as it is and the two are linked.

**Where things are.** The package `devices` has it all, and never waits: it says what to ask the server next, and takes in the answer. The daemon has one task that asks, and that never sees the store.

- **The vault:** the account key, the code, the token and the secret halves of the device's keys, in one file with a number in its name. What is needed once, the password and the invitation, is in files of
  its own until the server has answered or 10 minutes have passed.
- **The database, format 20:** `devices` has one row: the server, the name, *which file in the vault counts*, the number and the sum of the last key, the list that was said yes to, how far the pieces are read, the
  errand and how it went. `device_pieces` has for each piece its number, its sum, what all agreed on and how it looked here then, so a change here is what differs from that. `device_gone` has the names that went.
  `device_questions` has what waits for the owner, with the sealed bytes that it is about.
- **One step:** the new file in the vault is written first. Then one transaction points to it and changes the list, the sum and the names that went. If it stops before that, all is as before. The other file is deleted afterwards, or at the next start.

**States:** `none`, `making`, `signing-in`, `on`, `asking` (a list or a key waits for a yes, and nothing is exchanged), `refused` (the owner said no: nothing new until a new key, or signing in again), `out` (the token is
gone: sign in again). An errand with a password is one of `make`, `sign-in`, `new-key` (also takes devices out) and `check` (before the code is shown). `leave` needs none: this device signs out at the server, and
forgets its keys also when the server does not answer.

**A question** has a number, and is about exact bytes. When the yes comes, it is read again with what the device has then. If the difference is another one, the yes does not count and there is a new question. These are
asked: another list of devices, another key that the owner did not ask for here, an account that was removed elsewhere (no keeps it here, on its own), another server to send through, and pieces that are not on the server after signing in again.
A new key that was asked for here is followed like any other, from what the server keeps, and without a question only when it is exactly what was asked for. So nothing has to be put beside the old key
before it is sent. If the server does not have it, nothing has happened, and the owner asks again. This takes the place of what ADR 20 said about that.

**Who may do what:**

| On the command line | Action | Who |
|---|---|---|
| `mail devices` | `devices` | An agent too, but it is only told the state and how many questions wait |
| `mail devices create ADDRESS NAME --device NAME`, `sign-in ADDRESS NAME --device NAME` | `make-devices`, `join-devices` | The owner |
| `mail devices answer NUMBER yes`, or `no` | `answer-devices` | The owner |
| `mail devices new-key [--without DEVICE]` | `change-devices-key` | The owner |
| `mail devices code` | `check-devices-password` | The owner |
| `mail devices sign-out` | `leave-devices`. The mail and the accounts stay | The owner |

ADR 20 said that an agent can be given these. It cannot. The command reads the password, the code and the invitation from the terminal or a pipe and puts them in the vault; the action has none of them, and only says that they are there. They need a daemon that runs.

**When two have the same:** the first time that an account or a signature here meets one from another device, what is here stays. After that each field that was changed goes to the others, and if two changed the same
one, the last to reach the server counts. If two devices shared the same mail account at the same moment, the piece with the smaller name stays, and the other is removed from the server.

**What a hostile server can do:** say nothing, or say old things. An answer that does not get any further is not asked for again at once, and one that the store would not have is said as a problem and
stops nothing else. A new device sees the list of names before it gives or takes anything, but it has nothing to compare with: if all of the list is false, only the owner can see that.

**When it asks:** every five minutes, and two seconds after something changed here. After a mistake it waits longer each time, up to an hour.

**Not in this step:** passwords for mail between devices, snoozing, messages that leave later, a new password alone, deleting the account on the server, and the window.

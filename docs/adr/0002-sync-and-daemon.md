# 2. One daemon owns the store, and the server's own state is kept under the owner's changes

Date: 2026-12-23. Status: accepted.

## Context

Mail is changed in two places at the same time, and every program, connection and computer can stop in the middle.
What the owner did must be seen at once, and must neither be lost nor done twice. `bsqlite` has a known fault
([anomalyco/blood#655](https://github.com/anomalyco/blood/issues/655)): when a second process opens the file, later
writes in the first can fail. Blood is pre-alpha, and its cryptography has had no independent audit.

## Decisions

**One process has the store.** Whoever opens it takes a lock on `mail.db.lock` first, and the system lets go of the
lock when the process dies, however it dies. The command line asks the daemon when there is one, and opens the store
itself when there is not. The protocol is the action catalog: the same actions, access checks and audit log, as one
JSON object per line, with a version number and a limit on size. So there is no second way to do anything.

**The socket is for one user.** It is made with mode 600 in a folder with mode 700, and the daemon also asks the system which user is at
the other end. An old socket is removed only by the process that has the lock, and only if it is a socket.

**The server's state is kept apart from what is shown.** For each message the store has what the server last said.
What is shown is that, with the waiting changes on top. When the server refuses a change, the change is taken away,
the rest is worked out again, and the owner is told why. There is no "reverse change" that could be wrong.

**A change is marked as being sent before it is sent.** If the answer is lost, nothing more is sent before the
server has told what changed since. If the message is now as the owner wanted it, the change arrived. If somebody
changed it and it is back as before, the change is not done again, and the owner is told. That is only concluded when
it is certain how the message was at the state the change was sent against: what was fetched can be newer than that
state, and then the news about it is old and proves nothing. Otherwise it is sent again. Every change is also sent with the state it was made against (`ifInState`), so it cannot land on something we
have not seen. After five such collisions in a row it is sent without, so a busy mailbox cannot hold it up for ever.
Folders are sent as the complete list, marks and labels one by one.

**News is read before messages are fetched.** A list can have messages that are newer than the state we have. If one
of those is deleted before we ask for changes, the server may leave it out of the answer altogether (RFC 8620, section
5.2), and it would stay here for ever. The kill test found this, in a few of its runs.

**The server is asked twice.** The test server can say, for up to 10 ms after it has told about a change, what was true
before it: that a deleted message is there, with its old folders. It did so after 8 of about 12,000 deletions, and its
answer had the *new* state, so nothing in it shows that it is old. A message that was made and deleted between two
readings of the news is not in the news at all, so a copy fetched in that moment would have stayed here for ever. So
every message that was read, and every new one that the server did not know, is asked about once more, at least 100 ms
later and up to 500 at a time, before the account counts as synced. Which ones is in the store, so a killed program does
it later. Then the news is read once more. A message with a change whose answer was lost goes first, because nothing more
is sent before that is settled. When there is news of the same messages after each time, more than ten times in a row,
the time between is doubled each time, up to five minutes.

**"Forbidden" is believed the fifth time.** The test server says it also when two programs change the same message at
the same moment. The kill test found this too: a change that was only unlucky was taken back.

**Newest first, and always able to continue.** The first 50 messages are fetched before the rest is listed. What is
still to be fetched is in the store, so a killed daemon goes on where it was. The bytes of each message must be as
many as the server says. When a group of messages fails because of one of them, they are fetched one by one, and one
that fails goes to the end of the list. After three failures it is passed over and counted in `status`. It is tried
once more when the daemon starts, when the owner asks for a sync, and every hour. When five in a row fail, it is
probably the server, so the owner is told and the time between tries grows.

A server that has just accepted the password and then says 401, 403, 429 or 503 to one message says it about that
message, so it counts as one of its failures and not as a wrong password. When it asks for time, that message waits that
long, and others can come meanwhile, also older ones that have not been listed yet. When it says so about three in a
row, it is the server that is busy, and no message is asked for until the time has passed. After three of these in a
row, one message is finished at a time. The command line gives up after six in a row, or at once when the server asks
for more than five minutes.

**Several messages are fetched at the same time.** A server can need longer to find a message than the network needs to
bring it: the first real account took 116 ms for each, one after the other, and an empty request took 24. The server says
how many requests it takes at a time. We use one fewer, and at most four, so the owner's other programs have room. The
extra connections can only read. When one of them gets anything but the message, no more are begun, and what is missing is
fetched one by one as before, so all that is said here about failures holds. Then fewer are tried together for a while.
A server that asks us to wait is therefore asked once more before we do. They are in memory together, so an answer that is
longer than the server said ends it too, and messages over 1 MB are fetched alone. The extra connections are closed when
there is nothing more to fetch.

"Too many requests at the same moment" is about neither a message nor its size. It is tried again after a second, and
the owner is told only when that has failed three times in a row.

**Trouble in one direction does not stop the other.** When the server cannot make a change or a folder at the moment,
the change waits, longer each time, and new mail still comes. The owner is told, and the account does not count as
synced.

**Signing in is not success.** A server can accept the password and answer everything else with an error. So the time
between tries grows until a message, a change or a whole round has come through. The same holds for a server that never
knows what has changed, lists messages it does not have, asks us to come back in zero seconds, or ends the stream of
events at once.

**Every event counts, also one that comes during a job.** News of messages says nothing about a new, empty folder, so an
event about folders makes the folders be read again. When they change each time they are read, the mail goes first after
the third time, and they are read again later, less and less often. The same goes for when the stream of events ends
during a job.

**Tasks do the network, and one loop has the store.** Each account has a task that is given a job and gives back what
came of it. The store is never waited for by the network, or the other way round. To make an account read-only, its
connection is ended first, and only then is the owner answered.

**One module opens connections.** `net` has its own small and strict reader of HTTP/1.1 and event streams: Blood's
`http` package needs access to processes and to the scheduler, which this module should not have. TLS always checks the
certificate and the name, and nothing can turn that off. When a certificate is refused, the owner is told which of these it
is, and what to do: another name, expired, not valid yet, an unknown issuer, one that came alone and that nobody here trusts,
one that is marked as an issuer, or something else. `http/1.1` is offered (ALPN). A server that chooses something else is refused, and
one that does not answer that is accepted. Without TLS it only talks to `127.0.0.1` and `::1`, written as
numbers. The password belongs to one address: a redirect to another is an error and not followed. A read-only
connection has a list of the methods that only read, inside `net`, and refuses every other.

**Passwords are in files of their own** (mode 600), encrypted with
ChaCha20-Poly1305 under a key that is in the configuration folder, away from the mail. That helps when the data folder
is copied, and not against a program that runs as the same user. Blood has no way to the system's own store for passwords.
The mode and the owner are read from the file after it was opened, so it does not help to put another one in its place. A
link is not followed. Two programs that start for the first time together wait for each other with a lock, so there
is only one key.

**A server on another computer, from Linux and Windows, over TLS** (2026-12-24). Until then `vault` refused a password for any address
that is not on this computer. We have now reviewed the TLS client and the cryptography of Blood 0.0.19 ourselves. That was not an
independent audit, and Blood is still pre-alpha. The program is built with 0.0.23, so we read what had changed in both. The certificate and key
checks are the same, except that a name that looks like an IPv4 address is refused now. The trusted issuers are shared between connections, and AES-GCM keeps more of its key ready. Its answers for 1400
messages, up to 699 bytes long and with both key sizes, were the same as those of OpenSSL, and one changed bit was refused in each. How the compiler
changed was not reviewed. The limits we know:

- Revoked certificates are not detected.
- Certificate Transparency is not checked.
- Only x86-64 Linux was measured for constant time.

On a Mac `vault` refused until 2026-12-30, when the check of the file permissions was tried there: `scripts/mac-test.sh`. The mode of a file is not all
there: an access list can let in others, and a disk can ignore who owns what. A file or folder with either is refused. On Windows it was tried
the same day ([ADR 3](0003-app-and-daemon.md)), and so was TLS: a public server was let in, and a certificate signed by itself was
refused with the reason. The system
that the program was built for decides, and no setting or variable does. Released builds are never made with `--dev`.

**Secrets are in as few places as possible.** They are moved and not copied, and the buffers that held a key or a
password are wiped. That is the best we can do and not a promise: the compiler and the libraries can leave copies on a stack,
and the daemon has the password of each account in its memory while it runs. So on Linux and a Mac the programs also ask the system for no core dumps, both
with the limit on their size and with the mark that counts when another program takes them. The package `own` does it in C,
since Blood has no way to it. On other systems nothing does.

**Limits for clients of the daemon.** One client must not stop the others. A greeting has ten seconds, and a line may
not stop halfway for more than a minute. A line can be 1 MB, or 96 MB for adding mail and then only with few values, because JSON in memory takes many
times its own length.

## Known limits

- A server can give a message a new id. The test server does it when a new message joins two threads into one. For us
  the old one is deleted and a new one has come. A change that still waited for the old one is dropped, and the owner is
  told that the message is not on the server any more, although it is there under another id.
- A server that says what is old for longer than 100 ms can still leave something wrong here, until the message is
  changed again.
- An undo is refused when the folder that the message was in is gone. Folder numbers are never used again.
- One large message uses several times its size in memory while it is added through the daemon: 570 MB for one of 60 MB.
- If the server has forgotten its list of changes (`cannotCalculateChanges`) at the same moment as an answer is lost,
  "done, and put back by somebody" looks like "never arrived". Then the change is sent again.
- If a message has a mark that we do not show, and that mark is changed by somebody else at the same moment as our
  change arrived, its answer was lost and it was put back, then our change is sent again.
- A message must come within the time limit of one request. One of 60 MB needs about 8 Mbit/s, and is otherwise passed
  over.
- An older password file can be put back by somebody who can write in the folder. It is whole and made with the same key,
  so nothing shows that it is old. The program then signs in with the earlier password. It cannot be moved to another
  account, server or user.
- A self-signed certificate that is not marked as an issuer looks the same to us as one whose issuer was not sent, because Blood does not
  show the certificate. The owner is told about both.
- The database package does not take a mode, so the program makes the files of the store (`mail.db`, `-wal`, `-shm`, `.lock`)
  before the database opens them. A store from an earlier version on Linux keeps the mode it had. Its default folder is closed to others.
  Since Blood 0.0.23 the package removes `-wal` and `-shm` when the store is closed. So they are made before every attempt to
  open it, and looked at afterwards: if the package has made them itself, the store is closed and opened again.

## Numbers

On 2026-12-23, against a real server in a container on the same computer: two virtual machines with 4 cores of an AMD
EPYC and 8 GB of memory, one with Linux 7.0 and a slower one with 6.8, release build. Only the second ran the newest code. `scripts/server-test.sh` repeats all of it.

| What | Result |
|---|---|
| First 50 threads can be shown, from the start of `account add` | 146 to 213 ms in thirteen runs, 234 to 638 ms in four on the slower one |
| 10,000 messages, 17.6 MB, one account | 6.2 to 9.5 s in thirteen runs, 11 to 18 s in four on the slower one: 560 to 1,610 per second |
| Most memory in the daemon, one account and 10,000 messages | 47 MB |
| Most memory in the daemon, five accounts and 50,000 messages | 57 MB (the plan allows 150) |
| Archived on the server, seen here with push | typically 0.3 s when it was quiet before, 1.0 s when not, at worst 1.4 s (20 times in each run) |
| Archived here, seen on the server | typically 3 to 19 ms, at worst 99 ms (20 times in each run) |
| Killed with SIGKILL while both sides made changes | 28 runs of 120 kills in a row without a difference, with the newest code |

After each run every message is compared, byte for byte, with its folders, marks and labels, and the number of
messages and unread in each folder. The second on the way here is the server's: it gathers its events for a second.

The faults that the kill test found did not show in most of its runs. So one run is not proof, and it should be run
several times, with other values of `SEED`, after a change in `sync/` or `store/`.

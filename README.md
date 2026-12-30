<img src="app/icon/app.svg" alt="" width="96" height="96">

# Blood Mail

A mail client written in [Blood](https://github.com/anomalyco/blood): a desktop app, a headless daemon and a command
line on top of one core, made so that agents can do what a person can, as far as you let them. Blood Mail is
a project of its own, and is not made by those who make Blood.

> [!WARNING]
> This is an early experiment, and Blood is still pre-alpha. We have reviewed its TLS client and cryptography
> ourselves. There has been no independent audit. Do not connect an account you care about.

The first part works. It reads `.eml` files into a local store, or keeps the store the same as a JMAP or IMAP server, also Gmail with its labels, groups mail
in threads, searches it, writes it as Markdown, and can archive, delete, move, label, mark and undo. There is a command line, a
daemon that does the syncing, and an app that reads, searches, archives, copies, writes and sends, and syncs while it is
open. On Linux, Windows and a Mac it can use a server on another computer, over TLS. See [SPEC.md](SPEC.md) for the plan.


## Try it

**Download** the newest [release](https://github.com/mahope/blood-mail/releases/latest). For Windows there is an installer from the next release on, the
file that ends in `-setup.exe`: it is for you alone, asks for no administrator, and puts Blood Mail in the Start menu and among the apps that Windows can
uninstall. Uninstalling leaves your mail, and says where it is. It is not signed for Windows, so Windows warns about it. Everything else is unpacked
with `tar -xf`. For Windows that is the app,
`mail-app.exe`, and the command line, `mail.exe`. Keep the `fonts` folder beside them. For Linux on x64 it has the same, `mail-app` and `mail`. There
`desktop/install.sh` puts the app among your programs, with its icon, and `desktop/install.sh --remove` takes it away again. The app needs a driver for Vulkan.
On x64 the programs need a processor with AVX2. Most from 2015 and later have it, and without it they stop at once with `SIGILL`.
Up to 0.1.3, the programs for Windows also need Microsoft's [Visual C++ runtime](https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist) for
x64. Many other programs bring it along, but a new Windows does not have it, and without it neither of them starts.
The app gets later versions by itself. The command line looks when you say `mail update`. See [New versions](#new-versions).

**Or build it.** Needs Linux or an Apple silicon Mac, and Clang 16 or newer. The script downloads Blood 0.0.23 and checks its
SHA-256. The program is called `mail` for now.

```sh
export PATH="$(scripts/install-blood.sh):$PATH"
blood pkg fetch                          # the packages in package.lock, once
blood build cli --release -o build/mail

build/mail import some-folder            # .eml, mbox, Thunderbird folders and Outlook .pst; added only once, never sent
build/mail export out-folder            # every mail as an .eml file, or one mbox file for each folder with --mbox
build/mail report                       # faults as numbers and fixed words, no addresses, subjects or text; --save FOLDER --yes keeps it
build/mail list
build/mail search "from:anna invoice has:attachment after:2026-01-01"
build/mail search boat --threads         # each thread once, with the words around what was found
build/mail people anna                   # the addresses of those you write with
build/mail read 1885266562394960
build/mail read 1885266562394960 --html > page.html     # the HTML it came with, made safe. Nothing is fetched
build/mail read 1885266562394960 --unseal    # opens one that was encrypted to you. See Signed and encrypted below
build/mail markdown --thread 1885266562394960          # several numbers make one text
build/mail markdown --search "from:anna offer" --out notes # a file for each thread
build/mail save 1885266562394960 --out papers          # the files of a message
build/mail source 1885266562394960                     # the message itself as an .eml file, with all that stands over it
build/mail files boat kind:picture larger:1mb          # the files in all mail, narrowed like a search
build/mail archive 1885266562394960
build/mail delete 1885266562394960       # to the bin of its account. `list --bin` shows it, and `put-back` takes it out
build/mail undo
build/mail snooze 1885266562394960 --until "fri 9"     # away from the inbox until then. See Until later below
build/mail reply 1885266562394960 --body "Yes, on Friday."
build/mail forward 1885266562394960 --to bo@example.com --whole # the message as a file, unchanged and with all its headers
build/mail again 1885266562394960        # a new draft with its text and files, and its recipients when you sent it
build/mail copy-to 1 books@example.com --hidden # everything from account 1 gets a copy. `none` stops it
build/mail draft 1                       # as it will be sent, with what it quotes
build/mail write 1 --cc bo@example.com
build/mail attach 1 plan.pdf boat.jpg    # the draft gets a copy of each; `detach 1 2` takes the second out
build/mail attach 1 boat.jpg --size small # photos can be made medium or small; where one was taken is always left out
build/mail link send film.mp4              # too large to send? See Large files as links below
build/mail account signature 1 "**Ida**, Example Ltd"   # under everything that account sends. See Signatures below
build/mail send 1                        # leaves after ten seconds; `undo` takes it back
build/mail send 1 --at "fri 9"           # leaves then, while the program or a daemon runs. See Until later below
build/mail waiting                       # who you owe an answer, and who owes you one. See Until later below
build/mail today                         # what comes back or leaves today, and mail with a time in it
build/mail watch 1885266562394960 --days 7    # tells you if nobody has answered what you sent
build/mail invitation 1885266562394960 yes    # a draft that answers an invitation; `appointment` saves it as a file
build/mail send-again 1885266562394960   # a draft of what did not arrive, to those who did not get it
build/mail status                        # how the accounts are, and what went wrong; `dismiss` takes that away
build/mail actions                       # everything that can be done, and the access it needs
```

Several threads as Markdown are one text: a list with subject, people and dates, and then each thread under its own
heading. Text that was quoted from an earlier message in it is there once. It has room for 4 MB, made from at most 67 MB of mail. When that is
not enough, whole threads are left out, and the text says how many and which. `--search` takes the newest 50 threads, or as many as `--limit` says, and tells you
when there are more. `--out` names the files after date and subject, and never replaces one: a name that is taken gets a number.

### Signed and encrypted

A line above a message says whether it is signed, by whose key, whether the signature fits, and who vouches for that key. S/MIME and OpenPGP are both read. A signature
of an old kind that others can copy is said to prove nothing, and so is a key that nobody vouches for: anybody can make one in your name.

What was encrypted to you opens with your own key. Add it from the file that your other mail program exports, and write the password of that file:

```sh
build/mail sealed add ann.p12            # .p12 or .pfx for S/MIME, or a secret key that OpenPGP has exported
build/mail sealed                        # which keys are here. `sealed remove KEY` takes one away
```

In the window it is "Keys for encrypted mail" in the settings, and "Open with your key" above the message. What is opened is only on the screen: it is not stored, and is not found by
a search. An answer to it is not encrypted, so it quotes nothing. No agent can open one. The program does not sign or encrypt yet, and nobody independent has
reviewed this part ([ADR 33](docs/adr/0033-signed-and-encrypted.md)).

### Leaving a list

A newsletter says in its headers how to get off it. `mail unsubscribe 1885266562394960` shows how, and which computer or address would be told. With `--yes` the program sends the one request
that some lists take. For the others it says where to write, or which page to open. In the app, **Leave this list** is under the message and in the menu of the right button: it asks first, makes the draft
or opens the page, and then offers to archive the rest from the same sender. `mail newsletters` lists those that sent at least three messages in half a year without one being opened.

**Whoever has the list learns that somebody reads mail at your address.** So nothing is asked before you say yes, there is no button in spam, and no agent can do it. A server that answers has heard you:
it can take some days before the mail stops ([more](docs/adr/0048-leaving-a-list.md)).

### Marks and folders of your own

`1` to `9` put a coloured mark on a thread, and the same key takes it off. They are called Urgent, Paid, To do, Waiting, Important, Private, Work, Later and Idea until you give them other names. `0`
lists them, and makes a **folder that is only here** from the name that you write: for a case with mail from several accounts, or in an account that is read-only.

```sh
build/mail own                                       # the marks, the folders, and how many threads each has
build/mail own paid --put 1885266562394960           # `--take` takes it off again
build/mail own "Case 7" --make
build/mail own "Case 7"                              # the threads in it
```

**No server is told, and the mail is not moved or copied.** Your phone and other mail programs do not show them, and neither does another computer with Blood Mail yet. A thread is there from whatever folder it is in, but
not while it is in the bin or in spam. When the server deletes the mail, it is gone from the folder too. Removing the folder leaves the mail where it is
([more](docs/adr/0045-things.md)).

### New senders

Settings, or `mail new-senders on`, keeps mail from anybody who has never written to that account before out of the inbox. It is off until you ask for it. The mail waits under **New senders**: `+` lets the sender in, with all of their mail now
and later, and `-` keeps it out. Nothing is deleted or moved, no server is told, and both can be undone.

Each account decides by itself, also when you answer. Somebody that you have written to from it is never new, and neither is anybody whose mail was here when you turned it on, or an answer in a conversation with somebody you know. **A code for signing in, or a receipt from a new shop,
waits there too**, so look when you expect one. Your phone and other mail programs show all of it in the inbox. An agent sees which mail waits, and cannot let anybody in.

### Until later

`mail when "in 3 days"` says how a time is understood, and does nothing. The same words work wherever a time is asked for, in English and Danish:
`tomorrow`, `fri 9`, `monday at 14:30`, `in 2 hours`, `next week`, `24/12 8:30`, `2027-01-05`, `i morgen`, `fredag kl. 9`, `om 3 dage`. A day
without an hour is 08:00, and in `3/4` the day comes first. What can mean two things is refused, and so is a time that has gone.

A **snoozed** thread is out of the inbox until its time. Then it is at the top again and says why. It comes back earlier when somebody
writes in it. `mail snoozed` lists what is away, `mail unsnooze` brings a thread back now, and `mail undo` takes back the last change.

**This is kept on this computer only.** Nothing is moved, marked or stored on the server, so it also works for an account that is read-only.
It also means that your phone and other mail programs still show the thread in the inbox, and that another computer with Blood Mail does not know about it.
A thread comes back when the program or the daemon runs, or as soon as it does.

A message that is **sent later** (`mail send 1 --at "fri 9"`) waits here, and not on the server. So **something has to run when its time comes**: the app, or the
daemon on this computer or on a server. `mail scheduled` lists what waits, and `mail undo` makes a draft of it again until the moment that it leaves.
What leaves is what you approved, and its date is the time you chose. When nothing ran at that time, it leaves at the next start if it is less than 12
hours late. After that it is a draft again and you are told, because "see you this afternoon" can be wrong by then. A server that could hold
the message for you is not asked to: that is not built, and neither is a message that leaves again and again.

`mail waiting` has **who waits for whom**, in two short lists. *You owe an answer* where the last message is to you, from a person, and you have not answered.
*They owe you* where you wrote last and have waited for three days, or as many as you say with `--days`. After 60 days nobody waits any more. `mail no-answer MESSAGE`
takes a thread off the lists until somebody writes in it again. A draft can ask to tell you if nobody has answered: `mail write 1 --remind 3`. That goes away by itself
when an answer comes.

The lists are made on this computer by rules that you can read in [core/turn.blood](core/turn.blood) and [core/machine.blood](core/machine.blood), and nobody is told. An
answer that you sent from another of your accounts counts. What asks for something is first. The rules are wrong at times: of 1000 invented threads with newsletters,
receipts and automatic answers, 20 were on the wrong list or missing. Mail that people really get has not been measured. `mail waiting --count` says only how many there
are, and nothing about them.

**What a message says is found on this computer too**, when it comes: a delivery that failed, an invitation, a code to sign in with and a time.
You can write a failed message once more to those who did not get it, answer an invitation, copy the code, and open the time in your
calendar as a file. What would be sent is always a draft first. A code is left out for an agent where it is
recognised, in the message and in attached text. That is a guess and no guarantee: an agent that must not see codes to sign in with should have no access to that
account. In the window `Y` has all of a morning on one page: who waits, what comes back or
leaves today, and mail with a time in it. See [ADR 50](docs/adr/0050-what-a-message-says.md).

[ADR 18](docs/adr/0018-later.md) says what happens when a
computer sleeps, its clock is changed or summer time starts.

### A timeline over what was found

Over a search in the window stands a small bar for each month with something in it. A click on a bar shows only that month, by adding `date:2026-03`
to the search, and the bars stay, so that another month is one click more. "All months" takes it off again. When not all months have room, the newest
are shown, and arrows go back in time. The bars are not on the phone.

### Large files as links

A file that is too large to send can be put on a server of your own, over WebDAV, and the message gets the link to it.
You say once where, with the folder and the address under which the same folder is read without a password:

```sh
build/mail link server https://files.example.com/dav --user ida --links https://files.example.com/s
build/mail link send film.mp4       # asks first: which file, how large, which server. Prints the link
build/mail link off                 # forgets the server and the password
```

In the window, "Add a large file to the message as a link" is in the palette and in the menu of a draft. It asks before it
uploads, goes on while you write, and puts the link where the cursor is. The server is set with the command line.

Every file is asked about, and nothing is uploaded without a yes. Each gets a folder with a name that nobody can guess.
Whoever has the link can fetch the file, and the program cannot take it back: remove it on the server. See
[ADR 39](docs/adr/0039-own-server.md).

### Rules, blocked senders and spam

`mail block somebody@example.com` keeps their mail out of the inbox: it goes to the folder for spam, or is set aside on this computer when the account only
reads. `--old` takes what is in the inbox already, and `--off` ends it.

A rule finds mail with the words of a search. It does nothing before you have seen what it finds and switched it on, and one undo takes back all that it did to old mail:

```sh
build/mail rule add Receipts label from:shop.example.com --with receipts
build/mail rule try Receipts                              # shows what it finds, and changes nothing
build/mail rule on Receipts                               # for what comes from now on
build/mail rule run Receipts                              # for what is here
```

A rule that forwards only writes a draft, and you send it. `mail spam-filter learn` learns what spam is from the mail on this computer, and says in numbers how often it was
wrong. It takes nothing away before you say `mail spam-filter on`, which it refuses when it makes too many mistakes ([more](docs/adr/0049-rules.md)).

`mail status` says how full a mailbox is when its server tells, and there is a notice at 90%.

### While you are away

`mail away on 1 "Back on Monday" --until "monday 8"` lets the mail server answer those who write, also when this computer is off. `mail away off 1` ends it. It needs an account
that may send, on a JMAP server that offers it. IMAP has nothing for this, so with Gmail and others you do it in their settings.

### Feeds

`mail feeds follow example.org` brings what is new on a page as mail, in a folder of its own. It works without a mail account. The page is asked once an hour, only over
`https`, and no picture is fetched ([more](docs/adr/0031-feeds.md)).

### Signatures

Each address that you send from can have its own signature, that of the account, or none, and a short one for answers and forwards:

```sh
build/mail signature list                                  # every address and its signature, and then the signatures by number
build/mail signature set 1 "The shop" --address sales@example.com
build/mail signature set 1 "Ida" --short                   # for answers and forwards from now on
build/mail signature answers 1 none                        # or same, short, account
build/mail signature use 1 none --address sales@example.com # or own, account
build/mail signature use 2 sales@example.com               # the same one for another address. A change to it is a change for both
build/mail signature rename sales@example.com "The shop"   # what it is called in lists
build/mail signature file 1 signature.html                 # shows both versions. With --keep it is used
build/mail signature server 1                              # what a JMAP server has, if anything
build/mail signature name 1 "Ida Berg"                     # in front of the address, also with IMAP
build/mail signature remove 1 --short
build/mail write 1 --signature "The shop"                  # only this message. Or a number, none, or on for that of the address
```

You can see who a message is from by a picture beside the name. The pictures are yours: right-click the name and choose
one, or take those that are written into a file of contacts (`Ctrl+K`, "Get pictures of people from a file of
contacts"). Nothing is ever fetched from the net for it, and an address of a picture in such a file is passed over.

```sh
build/mail face import contacts.vcf
build/mail face add ida@example.com ida.jpg
build/mail face list
```

Texts that you use again are templates. What stands in braces is filled in, or has to be before the message can be sent:

```sh
build/mail template write "Meeting" "Hello {first name}, it is on {date}."   # --quick makes it a short answer
build/mail template list                                                     # with what has to be filled in
build/mail template use 12 "Meeting"                                         # in draft 12, over what is written there
```

A signature from an HTML file is sent as it was, with its tables, styles and pictures by `https` address. Scripts, forms, style sheets, hidden
text and everything else that is not known to be harmless are left out, and you are told what. Its pictures are fetched
once when you keep it, to show them in the window, and again only with `mail signature fetch 1`. Whoever has them learns your internet address then. What is sent has only their address.
Only you can choose or change a signature, and no agent. A message that goes from another address after all has the signature of that address. It has not been tried in other mail programs yet: the tests look at the bytes that
are sent ([more](docs/adr/0014-signatures.md)).

Drafts can be written, changed, deleted and put back, by you and by an agent with that access. They are only on this
computer. Two that write in the same draft notice each other with `--version`. Only you can send, until you
[open an account for an agent](#agents).

A message is never sent twice, also when the connection is lost or the program dies in the middle. If somebody did not get
it, you are told who and why ([how](docs/adr/0005-sending.md)). A server that forgets what it has sent cannot say what became of a message
when its answer was lost. Then it is a draft once more, and you are told. With SMTP there is a short moment where nobody can know
whether a message was sent, if the connection is lost just then. The program does not send it again: it is a draft once
more, and you are told ([why](docs/adr/0009-smtp-sending.md)). An account needs a server to send, so mail that was only
imported cannot be answered from here.

The text of a draft is Markdown: `**bold**`, `*italic*`, `` `code` ``, `[a link](https://example.com)`, `# ` headings, lists, `> ` quotes
and blocks of code. It is sent as HTML and as a text that reads well without it, both made from the same reading. A `\` in front of a
mark makes it a letter.

Add `--json` for one JSON object. What a message says is then always inside `from_message`, apart from everything
else. `shapes` says where in its text the headings, tables and code are, in bytes.

The store is `mail/mail.db` in your state folder (`~/.local/state` on Linux), or the file given with `--store`. It is
not encrypted. The files of the store, and the folder it makes for them, are closed to other users of the computer. A
store that an earlier version made on Linux keeps the files as they were, so its folder must be closed.

A search finds words by how they start. Put a word in quotes to find only that word, or several to find them in that
order. `from:`, `to:`, `subject:`, `file:`, `has:attachment`, `is:unread`, `is:read`, `is:starred`, `is:aside`, `label:`, `in:`, `date:`, `before:`, `after:` and `account:`
narrow it down. `label:` takes the whole name of a label, or its last part, with quotes around a name with spaces. The window shows the labels of a
thread on its line, two of them and how many more, where the whole subject leaves room for them, and over the open mail those of the line, or of
the thread where it was opened from a list of files. There are up to twenty of them, and pressing one searches for it. `in:` takes the name of a folder, or `inbox`, `archive`, `sent`, `drafts`, `bin` or `spam`. All accounts and folders are
searched, also the bin and spam; `-in:bin -in:spam` leaves those out. Where the server does not say which folders those are, they are known by
their names, and the search says which it left out. When some mail is not on the computer yet or could not be read, or an account has stopped,
the search says so. `date:` takes a day, a month, a year, words such as `yesterday` and `last-7-days`, or `2026-01..2026-03`. A `-` before a word
leaves out what has it, and `or` between two finds either. Dates are in UTC here, and in your own time zone in the window.

A search looks through the subject, the names, the first 256 KB of the text, and the names of files. The rest of a longer text and the words in
files are not searched yet. Words with letters such as æ, ø and å are found as they are written. On the command line, `--best` puts what has the
words in the subject or in names before what has them in the text.

What a search looks through, the start of each message in a list, and the list of files are written down when mail
comes. Mail that is already here keeps what was written then, also when a new version reads mail better. A message that
you open is always read anew.

## The app

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/pictures/dark.png">
  <img src="docs/pictures/light.png" alt="The app with a list of mail from three accounts on the left and an open message with a table and a list on the right">
</picture>

<img src="docs/pictures/write.png" alt="The same window with an answer being written where the thread was">

<img src="docs/pictures/formatting.png" alt="A draft with headings, bold and slanted words, code, a link, two lists, a quote and a signature, as they will look when they are read">

The people and the mail in the pictures are invented.

```sh
scripts/patched-source.sh build/source   # a copy with two changes to Blood, see patches
(cd build/source && blood build app --release -o ../mail-app)
cp -r app/fonts build/fonts              # it looks for them beside itself
build/mail-app                           # or build/mail-app STORE
```

Without the copy, keys do not scroll a message. One line per message, all inboxes together or one at a time. The buttons beside an open message do not show
their keys, but `Ctrl+K` does. The keys:

| Key | Does |
|---|---|
| `J` `K` or the arrows | Move |
| `Enter`, `Esc` | Open, go back |
| `Space`, `Shift+Space` or `Page Down`, `Page Up` | Scroll the open message |
| `Home`, `End` | The start and the end of the open message |
| `O` | Unfold or fold the messages of a thread |
| `→`, `←` | Go to the next message of the thread, or the one before, and unfold it. A click in a message chooses it too |
| `M`, `Shift+M` | Copy the message, or the thread, as Markdown, or in the form chosen in the settings |
| `Shift+T` | Show the message as HTML, as Markdown or as plain text |
| `X` | Mark the line, and move on |
| `Shift+J` `Shift+K`, or `Shift` with the arrows or a click | Mark all lines on the way |
| `Ctrl` with a click, `Ctrl+A` | Mark one more, or everything that is loaded |
| Drag, two clicks, three clicks | In an open message: mark words, one word, a paragraph. `Shift` with a click or an arrow goes on from there |
| `Ctrl+C`, `Ctrl+A` | In an open message: copy what is marked with its looks, or mark all of the message |
| Right button, menu key, `Shift+F10` | What can be done with what is there: a message, words, a link, a picture, a file, a folder |
| `E`, `Z` | Archive, undo |
| `Del` or `#` | Delete: move to the bin |
| `Shift+V` | Move to a folder. Write part of its name. Those used last come first |
| `B` | Star, or take the star off the thread |
| `!` | Mark as spam. In the folder for spam: not spam, so back where it was |
| `H`, `Shift+H` | Snooze the thread, or see what is snoozed |
| `1` to `9` | Put a coloured mark on the thread, or take it off |
| `+`, `-` | Under New senders: let this one in, or keep it out |
| `0` | Choose a mark or a [folder that is only here](#marks-and-folders-of-your-own), or make one |
| `Y` | See who waits for an answer |
| `I` | Say that the thread needs no answer. In the bin: put back where it was |
| `C` | Write a new message |
| `R`, `A`, `F` | Reply, reply to all, forward. In a thread it is the message that you chose, which has a tone behind its first line. Each message has its own buttons too |
| `Ctrl+Enter` | Send. `Z` takes it back for ten seconds, or as long as you choose in the settings |
| `Ctrl+Alt+Enter` | In an answer: send, and archive the thread. `Z` takes both back |
| `Ctrl+Shift+Enter` | Send later. It is under Drafts until then, where `Enter` opens it and `E` takes it back. Both make it a draft again |
| `Ctrl+Shift+A` | While you write: tell me if nobody has answered in 3 days. Again for 7, 14 and not at all. The same on an open message that you sent |
| `Shift+C` | Copy the code to sign in with, from the line or the open message |
| `D` | Drafts |
| `P` | Open a file in the message. A PDF opens here |
| In a PDF | `Space`, arrows, `Home` and `End` move, `+` `-` `0` change the size, `M` copies the words of the page, `S` puts a picture of your signature on it, `W` saves it or the signed copy, `R` answers with that copy, and `P` opens the PDF in another program |
| `W`, `Shift+W` | Save a file under a name that you choose, or all of them in a folder |
| `N` | Copy the name of a file |
| `Shift+P` | The files in all mail. There, `/` chooses which |
| `Alt+Left`, `Alt+Right` | Back to what was seen before, in any folder, and forward again |
| `Shift+L` | Hide the list beside an open message, or show it again. The line between them can be dragged, and two clicks on it give the usual width |
| `U` | Mark as read or unread |
| `.` | Open the next unread message. In the folder of one account it goes on to the inbox of the next account that has something |
| `L` | Open a link in the message, after showing where it goes |
| `Q` | Show or hide the quoted text at the end |
| `Shift+O` | Read the message one word at a time: `Space` waits, the arrows move and change the speed, `Esc` stops |
| `=` | Pin the thread to the top, or take it off |
| `,` | Mute the thread, or stop muting it |
| `G` | All inboxes |
| `S` | See what an agent asks to send. Then `Ctrl+Enter` sends it, `N` does not, `Shift+N` does not and says why, and `C` lets you correct it first |
| `Ctrl+Shift+Y` | Send once more what can have arrived already, after the window has said so. Also while you write |
| `B` | Take back what an agent is sending, as long as it can be |
| `Ctrl+Shift+H` | Stop all agents at once |
| `T` | Light or dark |
| `Ctrl+F` | Find words in the open message and the rest of its thread. `Enter` goes to the next one, `Shift+Enter` to the one before. In a list it searches all mail |
| `Ctrl+P` | Print the open message, or save it as a PDF. The whole thread is in `Ctrl+K` and the menu of the right button |
| `Ctrl` with `+`, `-` or `0` | Everything larger, smaller, or as large as the system has it |
| `V` | Update now, when there is a new version |
| `Ctrl+K` or `/` | Search, go to a folder, or find a command |
| `Ctrl+,` | [Settings](#settings) |

`H` and `Ctrl+Shift+Enter` offer four times that fit the hour, and you can type another one, such as "fri 9". The line under what you type says how it was
understood. A thread that has come back says why in its row: "Snoozed until now", or "Back with an answer". This is kept [on this computer only](#until-later).

A click on the name in an open message, or "About who wrote this message" in `Ctrl+K`, says what your own mail has about them: when they last wrote, how
many messages there are, who owes whom an answer, and the latest mail and files. Nothing is fetched for it.


Unread mail from people is bold. What a list or a machine sent has only the mark of its account while it is unread.

A message that comes now with an old date, because it was held up on the way or because a clock was wrong, is at the top too, with the date it has: "Dated 3 Dec 2019".
Without that it would be far down in the list, and nobody would see it. When many come at once, somebody has moved old mail to the account, and they stay where their dates put them.

When lines are marked, a row under the list says how many, and `M`, `E`, `Del`, `H`, `I`, `U`, `B`, `!` and `Shift+V` are about all of them. That is one step for
`Z`. When some could not be done, the others are, and you are told how many and why. `Esc` lets go of the marks. They follow
the threads when new mail comes in, and are gone when you go somewhere else or search. On a Mac, `Cmd` does the same as `Ctrl`.

When no folder has the name that you write for `Shift+V`, it makes one. The menu of the right button on a folder makes one in it, gives it another name, or deletes it when it is empty; `Ctrl+K` does the same for the folder that is open.
Labels are in `Ctrl+K` and in the menu of the right button. One that is on all the lines is taken off, and a new name makes a label. Only what of a
thread is in the list is moved: your answers stay in sent mail. An account that only reads keeps its mail where it is, and says so. A star
on it is kept on this computer.

After a change a line at the bottom says what was done, with a button for `Z`. It stays for ten seconds, and as long as the pointer is on it.
Several changes right after each other are one line, and `Z` takes them back one by one. Later, "Undo" with what it undoes is near the top of `Ctrl+K`.

Delete moves a thread to the bin of its account, here and on the server, and only what is in that account. Nothing is deleted forever by
the program: the server empties its own bin when it wants to. Bin on the left shows what is there. An account that is read-only says so and changes
nothing, and so does one whose server has no bin.

With more than one account, the left side also has All sent, All archives and All spam: that folder of every account as one list. In All sent each
line says who the mail went to. `list --together sent` gives the same.

In the settings, under Accounts, each account can get a name and a colour of its own, another place among the others, and its mail can be left out of All inboxes.
There you also make groups, such as Work, whose inboxes are one list. Mail that came to two of your accounts is one line in these lists. The menu of a folder keeps it at the top, where you can drag
it to another place, gives it a colour, and says that it is the one for sent mail, the archive or spam when the server is wrong about that. Nothing of this is told to a server, so it works
for an account that is read-only too. `mail arrange` does the same ([ADR 51](docs/adr/0051-arranged.md)).

Click on a name in a message to see who it is. There you can write a note, such as that they would rather have a call, and their birthday. The note stands by the next mail from them. When the
same people often get a message together, "Make a group of these recipients" in `Ctrl+K` gives them a name, and typing that name puts all of them in the field. Under People in the settings is
all of it, and there you bring in contacts from a vCard file or from the server of an account, if it has CardDAV. They come once, when you ask, and nothing is changed on the server. `mail contacts` does the
same ([ADR 34](docs/adr/0034-people.md)).

`Shift+Enter`, or the middle button on a line, keeps a message in a tab under the list, so that an offer, the answer and the invoice can be at hand together. `Ctrl+Page Down` and
`Ctrl+Page Up` go between them, and `Ctrl+W` closes one. There can be 12, and they are gone when the window is closed.

On Windows and Mac the new mail of an account can have a sound of its own, under Accounts in the settings. It is played while the window is open.

Recently opened has the mail that you read last. It is only on this device, and the settings can stop it and forget it.

Under an account stands how many of its messages could not be fetched and are only on the server. What became of a message that you sent, when it did not go as it should, stays there
until you click it away, also when the window has been closed for weeks.

A search shows each thread once, with the words around the one that was found, which is bold with a box behind it. The line above the list
says that it is a search, for what, how many threads there are, and how to leave it.

The list says what a message wants with its first words. Greetings, "view in browser", tables and other lines that a machine writes are
passed over. A store from an earlier version gets this the first time it is opened, for the newest mail up to 1 GB. What is older keeps the start it had.

While you write:

| Key | Does |
|---|---|
| `Ctrl+B`, `Ctrl+I`, `Ctrl+E` | Bold, italic, code, for what is chosen or for what you type next. Again takes it away |
| `Ctrl+K` when something is chosen or the cursor is in a link | Where the link goes. Empty takes it away |
| `Ctrl+Shift+7`, `8`, `9` | Numbers, points, quote. On Linux with an American keyboard, `9` makes points, and the quote is `Ctrl+Shift+.` |
| `- `, `1. `, `> `, `# ` or ```` ``` ```` at the start of a line | Makes it that. `Backspace` right after takes it back |
| `---` and `Enter` | A line across |
| `Enter`, `Shift+Enter` in a list | The next point, or another line in the same one. `Enter` in an empty point ends the list |
| `Tab`, `Shift+Tab` in a list | A level deeper, or back |
| `Alt+F10` | Shows the buttons for all this, and goes to them. They are also there while something is chosen |
| `Ctrl+Shift+V` | Paste only the letters |
| `Ctrl+Shift+E` | The addresses that you can send from |
| `Ctrl+Shift+G` | All your signatures, to choose another one for this message |
| `Ctrl+Shift+S` | Leaves the signature out of this message, or puts it back |
| `Ctrl+Shift+F` | Add a file |
| `Ctrl+Shift+T` | Your templates, to put one where the cursor is |
| `Tab`, `Shift+Tab` when a template has fields | The next field, or the one before |

A template is a text that you keep, with places to fill in: "Hello {first name}, it is on {date}". `{first name}`, `{name}` and `{subject}` are filled in from the
message, when the recipient has a name. An address is never used as one. Any other words in braces are a field that you fill in, and a message with a field left is never
sent: not by pressing Send twice, not at a later time, and not by the command line or an agent. Braces that you write yourself are only braces. Write
templates under Settings, Signatures, or save what you have written with `Ctrl+K` and "Save this as a template".

`Shift+R` on a message shows short answers, such as "Thank you!", and a digit sends one at once. Over them stands who gets it: the one who
wrote, or those that the message asks to have answers sent to. A choice is for the message that was chosen when the list opened. If another is chosen
by then, or somebody has written in the thread or put it away, nothing is sent. It can be taken back for as long as
other messages. Mark a template as a short answer, and yours are there in the place of ours.

"Edit the quote" under an answer puts the quoted message in your text, so that you can answer it line by line or take out what nobody needs. `Enter` in a quote splits
it, and `Enter` on two empty lines after each other leaves it. It is text from then on, without its layout and pictures.

**Send and archive** is `Ctrl+Alt+Enter`, or always for answers when you choose that in the settings. It is off until you do. Mail that came
into the thread after the one you answer, and that you have not read, stays in the inbox. A message that is sent later archives nothing.

`Ctrl+K` also has "Write this again as a new message" and "Forward as a file, just as it is". The first takes the recipients only from a message
that you sent yourself, which is one that is in your sent mail. The second attaches the message byte for byte, so whoever gets it sees all its
headers, also the hidden recipients and the servers it passed, when the message has them. It is refused for a message that files were taken out of
here, until they are fetched back.

**A copy of what is sent** from an account can go to somebody, such as a bookkeeper: choose who in the settings, as Cc or Bcc. They are put in each
new draft, where you see them and can take them out. It is never added to a message that is on its way, and only you can change it.

In a window of 1000 points or more, an answer stands beside the message that it answers, when that is open. In a smaller one it takes its place.

On Windows, Settings can give `Ctrl+Alt+Shift+M` the job of beginning a new message while you are in another program. Blood Mail has to be running.

You see the formatting and never the marks, and a `*` that you type is a `*`. What you paste is text, because `ui` does not give the
formatting of what was copied in another program yet. An address that you paste on chosen words makes them a link.

The signature of the address that you send from stands under the text. One in HTML is drawn as it will be seen, with its table, logo and colours,
and on a light card in the dark when it has colours. One that cannot be drawn is shown as its words. Click on one that you wrote here to change it.
The line under it says which one it is, and opens the list of all of them, with how many addresses have each. The one that you choose is for this message only, also when
you close the draft and open it again, until you choose another address to send from. In the same list you find none, write or change this one, bring one in
from an HTML file, use this one always for the address, change what it is called, and fetch its pictures again. You see both versions of one from a file
before it is used. With `Ctrl+K` and the word "signature" you find the rest: write one for this address alone or a short one for answers,
take over what the server has, and change your name.

From is the first line of a message. A click on it, or `Enter` when it has the focus, shows your addresses right under it: the five that you used last,
and then all of them by account, each with its signature. Write a part of an address, a name or an account to find one. An account that is
read-only is there and says so. When an answer is from one, that stands over the text at once, with a button for the address that you can answer from. The address
is never changed without that. An answer goes from the address that the message came to, also when that was a copy. A new message
goes from the account that is open, and otherwise from the address that you used last ([more](docs/adr/0019-who-it-is-from.md)).

HTML mail is shown as it was made, with its colours, pictures and layout. The app draws it itself, without a browser: no script in it is
ever run, and a picture on another computer is fetched only when you ask, unless you choose otherwise in the settings. A message that is
too large or too odd to draw is shown as text. Each message can be shown as HTML, as Markdown, which is only what it says with headings, lists, tables and
links, or as plain text. That is remembered for its sender, and the settings say what the rest begin with. Text that its sender wrote as Markdown is shown
with its formatting ([more](docs/adr/0027-reading-and-copying.md)). `mail read --html` gives the HTML that a message came with, made safe
to show: without scripts, forms and trackers, and with an empty box for each picture on another computer. With `--json` it also has the links,
where each of them goes, and which pictures came with the message ([more](docs/adr/0004-safe-html.md)).

A link that writes to somebody opens a draft here. All that the link filled in can be seen there, and nobody it asked for a copy to is added.
The address of a link is taken out of the text, and ↗ stands where it was. `L` lists the links with who
each one goes to and its address, and a click on a paragraph lists those in it. A name with letters of another alphabet is written out as `xn--`, apart from
æ, ø, å, ä, ö and ü, and when the words before a link name another place than the address, the real one is shown beside
them. A link with a name or a password in front of the computer is opened without them. On Linux an address is
copied and not opened, because Blood cannot open a browser there yet. The line under the pointer can be archived without opening it: the button comes
beside the time, and nothing in the line moves.

The files of a message are listed under it with name, kind and size, and pictures also show small. A click opens one, and it is
saved in your folder for downloads first, never over another file. A program, a script, a shortcut, a web page or a document that can have
macros is only saved, and the window says why. When there are several, the keys ask which. On Windows and a Mac a file can also be dragged to a folder or another program, and a click on its name opens it, and files that are dropped on the window go in the draft that is open. [ADR 15](docs/adr/0015-files.md) says more.

`Shift+P`, or Files on the left, lists the files in all mail, newest first, with who sent each and its subject. `/` narrows them by one kind,
or by the words of a search: `from:`, `account:`, `after:`, and also `kind:` with picture, document, sheet, archive or other, `larger:` and
`smaller:`. They work in every search. The words are looked for in the message, and the names of its files are a part of it, but not what is in the files. `Enter` goes to the
message. Small pictures that belong to signatures and the layout are left out until you ask for them.

Words that are spelled wrong in Danish and English get a line under them, without a network. The menu of the word (right click, or `Shift+F10`) offers what was meant and can add it to your own words. Where the words come from is in [spell/LICENSES.md](spell/LICENSES.md).

"Photos: full size" beside "Add a file" says how large the photos are that you add from then on. Where a photo was taken is always left out.

`Ctrl+Shift+F` adds a file to what you write. On Windows and a Mac that is the system's own dialog, and `Ctrl+V` also takes files and
pictures that were copied in another program. On Linux you write or paste the path, because `ui` has neither there yet, and
that works everywhere, through `Ctrl+K`. The draft keeps its own copy. When the message gets larger than the server takes, a line says so. Files
can be dropped on the window on Windows. On macOS and Linux they cannot yet, because `ui` does not tell us.

Pictures that came as files are shown right under the text, up to 480 by 320 and at most six for each message. A press opens one.

"Save this message as a file" in `Ctrl+K` or a menu saves a message as it came, as an `.eml` file, and "Show the source" shows all that stands over
it, as text. "Open a saved message" shows such a file with the same safe view, and puts nothing in an account.

To print, the browser opens a page with the message or the whole thread on it, and asks for the printer. "Save as PDF" is one of the printers there. The
page fetches nothing, so pictures from other computers are not on it.

"Copy a link to this message" gives a link such as `mid:abc@example.com`, for a list of things to do, a note or a calendar. Pasted in `Ctrl+K`, or given to
the program when it starts, it opens the message again. It is made of the id that the message has everywhere, so it works on each device that has the
message, and `mail search mid:abc@example.com` and an agent find it too. After the
installer for Windows or the package from Microsoft Store, Blood Mail can be chosen for such links in the settings of Windows, and then a click opens the message.

When you send something that looks like a mistake, it stays, and a line for each thing says why: the text speaks of a file and there is none (in English or
Danish), there is no subject or text, an address is nearly one that you often write to, or an answer goes from another account than the one it
came to. `Ctrl+Enter` again sends it, and the same is not said twice about a draft. `mail draft` and `mail send` say the same, and `mail send` sends it
all the same ([ADR 16](docs/adr/0016-check-before-sending.md)).

When the connection is lost while a message is sent, and nobody can find out whether it was, the draft comes back and says so, in the list and where it
is open. Such a draft is not sent again by itself, and by nobody who has not chosen it: "Send again" or `Ctrl+Shift+Y` in the window, `mail send 1 --again`, or
`again` in the call of an agent that may send ([ADR 5](docs/adr/0005-sending.md)). In the window that is there when you have pressed "Send" and read why nothing
was sent. To press "Send" or `Ctrl+Enter` once more is never that choice.

When a message went to others too, "Reply to all" is there and stands first. If you answer only the one who wrote, a line says who is
left out, and a click takes them in. An answer to all does not go to your own other accounts. When the message did, a line says which, and a click takes them in. A draft that an agent wrote or changed last says so, in the list and over the text, and so does one that waits for
your yes.

A new message or an answer is written where the open thread was. It is saved each time you pause, and `Esc` closes it
without losing anything: it is under Drafts. A few letters of a name are enough: people you have written to come first,
then those who have written to you. `Enter` or `Tab` takes the one that is marked, and the arrows mark another. A whole
address that you type stays as it is, and somebody you have never written to is marked by the first `Enter` and taken by
the next. `Enter` also goes from one line to the next, `Ctrl+J` shows what is quoted, and `Ctrl+Shift+Del` deletes the
draft, which `Z` takes back. What an agent writes in the draft you have open shows there. If you have written in it too,
both are kept, as two drafts.

New mail comes in while the app is open, without moving what you are looking at. An account says how it is only when there
is something to say: how much there is to fetch, that changes wait, or what is wrong. `Ctrl+K` has "Sync now".

**An account is added in the window**, with an address and a password. The form is what the app shows when it is empty, and otherwise "Add an account"
is in `Ctrl+K`. "Only read" is on from the start. The servers are found from the domain of the address ([decision](docs/adr/0024-finding-servers.md)), and the form says which one the password goes to
before it can be sent. If they cannot be found, or are wrong, you write them yourself.
"The server is another one" shows the fields for it: IMAP, and SMTP for sending, or a JMAP address. The server is asked once each time you press the
button, over TLS with a full check. When it does not work, the form says why and what to do, and keeps what you typed apart from the password.
The password is drawn as dots, is not said by a screen reader and cannot be copied. The form works in a window of 360 by 640 points without a
keyboard. Signing in with a browser is still [on the command line](#accounts-and-the-daemon).

**An account only reads until you say otherwise**: nothing is changed on its server, and nothing is sent.
You can still mark its mail as read, flag it and archive it. That is [kept on this computer only](docs/adr/0028-kept-here.md). "Let an account send, or only read" opens it,
and closes it again. With IMAP it first needs a server for sending, and signs in there once before anything is changed.

The window has been tried on Windows 11. On Linux its tests have run, and it has been opened with X11 and with Wayland, on a computer without a screen, with a message written in it with a Danish keyboard, but nobody has used it. On a Mac its tests have run too, and it has been opened
with invented mail, but nobody has used it. On Windows and a Mac it follows the system: dark or light, until `T` chooses the other one, and no movement when the system is told to show less of it.

**Android.** `scripts/build-android.sh --try` builds an app for phones with 64-bit ARM and Android 9 or newer. It is the same program with pages of its own, and
keeps the mail on the phone ([decision](docs/adr/0022-android.md)). It has run in an emulator only, an account that signs in with a browser cannot be added in it, and while it is closed it looks for new mail only about every fifteen minutes.
So it is not in the releases. `--demo` builds one to look around in: with invented mail, a name and an identity of its own, and without Android's
permission to use the network, so it can fetch and send nothing. `scripts/android-demo-test.sh` looks in the finished files that this is so, and that nothing of the demo is in the others.

On a phone a short swipe across a line archives it, and a long one snoozes it until tomorrow morning. The line says which before you let go, and both can be undone.
The inbox can stand on the home screen, with a button that archives. It asks first what others may read there: how many are unread, who wrote, or the subject too
([ADR 53](docs/adr/0053-home-screen.md)). Neither has been tried on a phone.

In a small window, what is beside an open message gives way: first the places, then the list. `Esc` brings them back.

Each line, button and field has a name for a screen reader that says what it is, such as "Unread, Ida Vinther, The boat hall
drawings, 3 messages, 1 file, 08:21, Studio", and what happens is announced. The tests read those names, and on a
Mac most of the window has been read the way a screen reader gets it. Nobody has listened to it with a screen reader yet. `.github/workflows/screen-reader.yml` starts the window on Windows, asks for the names as a screen reader does, and keeps what
NVDA says. It is started by hand, and has not been run yet. `ui` has no screen reader on Linux, and the text you write is one part to it, so the place of the cursor in it is not told.

### The list your way

`Ctrl+K` and the settings have these. Nothing here changes mail on a server unless it says so.

- A line for each message instead of each thread, everywhere or in one folder.
- A folder sorted by sender, subject, size or files, with a heading for each group. It is remembered for the folder.
- What you archive can stay in the inbox for a week, faint, with a button that brings it back.
- A message can have one, two or three lines of its start in the list, or none.
- The inbox can be shown only at the hours you choose, for an hour each. In between it says when it is time again, and searching works as always.
- You choose the buttons over an open message and on a line. The keys work also for those that are not shown.
- "Show everything from this sender" in the menu of a line, and then "Archive all". "Archive everything before a day" leaves every thread with something newer in it.
- "Always show this sender first" puts their unread mail at the top. On a phone, nothing is told of a muted thread, and those who come first are named first.

### Settings

Everything that can be chosen is on one page. The wheel at the bottom of the left side opens it, and so do `Ctrl+,` and "Settings" in `Ctrl+K`. On a
phone it is the last line under the places. `Esc` closes it. What you type at the top leaves the rows that match: "dark", "password", or the name of an
account. The parts stand to the left, or at the top of a narrow window: a click shows one, and so do `Ctrl+Page Down` and `Ctrl+Page Up`. The arrows
go from row to row, `Tab` from choice to choice, and `Enter` does it. "Reset" at the end of a part takes back what was chosen there.

- **Appearance:** light, dark, or what the system has. `T` changes the same. The text can be small, usual, large or larger (90, 100, 115 and 130 %),
  and buttons and lines grow with it. The lines of the list can be close, usual or roomy. Two lines show how it looks, and the rest follows when
  you leave the page. "Reset all" takes it back ([decision](docs/adr/0025-size.md)). Until you choose, the size is that of the system where it says
  one: on Windows and Android, from 90 to 130 %. macOS and Linux do not. A phone has no small text and no close lines, because a finger needs the
  room. Nothing that you send changes. The language of the window is here too: English, or Danish if you choose it. Your mail, folders and accounts keep their own words, and
  the command line stays in English ([decision](docs/adr/0043-languages.md)).
- **Reading:** mail as it was made, as Markdown or as text, what is copied, pictures from the internet, when an open message counts as read (at once, after 3 seconds or only when
  you say so), and whether the next message or the list comes after archiving and deleting.
- **Writing:** how long a message can be taken back (5, 10, 20 or 30 seconds), whether `R` answers the sender or everybody, which account new mail is
  from, and whether it is sent with formatting.
- **Search:** whether what you search for is remembered.
- **Accounts:** what each may do, how it is with its server, "Sync now" and "Fetch everything again", and the forms to add one, give a new password, or remove it. An account that only reads is opened in its form, which
  asks first. Letting agents send from an account takes one more yes.
- **Signatures and names:** the name, the signature, and what answers get, for each address you send from. "Change the text" opens a new message
  with the signature open for writing, and the page is there again when you close it. Not on a phone.
- **Agents:** make one, and say what each can reach and until when, whether it can send and how much, and whether it goes on or is paused. Removing one
  takes one more yes. Not on a phone, where no agent runs.
- **New versions:** by themselves, only told about, or never asked for. Nothing is marked until you have chosen. A program that cannot update
  itself says why.
- **Keyboard shortcuts:** all of them. "Change the key" waits for the next key you press: a letter, a sign or `F1` to `F12`, alone or with `Ctrl` and
  `Shift`. A command without a key can get one. The buttons, the menus and the palette name the new key at once, and the old one tells you where it
  went. A key that something else has is refused, with what has it. The arrows, `J`, `K`, `Enter`, `Esc`, `Ctrl+K`, "Stop all agents", the keys
  that go back, forward and between tabs, and the keys in a draft and in a PDF stay as they are.

What you choose about reading, writing, searching and the language is kept on this device only, beside the store, in a file that ends in `.choices`. Your own keys
are in one that ends in `.keys`.

**When the window is closed**, on Windows. Under "In the background" in the settings you choose what closing it means. From the start it ends the
program. With "Keep it running" there is an icon beside the clock: mail is fetched, and what you have put off comes back and leaves at its time. A click
on the icon opens the window where you left it, and "Quit" in its menu ends all of it. It can also start when you sign in to Windows, and then without a
window. Starting it once more shows the window that is there. In the same place you choose whether Windows tells you about new mail: not at all,
only from people who have written to you, or all of it, with or without the sender and subject, for which accounts, and in which hours not. The number on the
button in the taskbar is how much is not read.

**With the installer, or from Microsoft Store,** a message about one new mail has buttons: mark as read, archive and delete, without opening the program.
An account that only reads has no Delete, and what you do is kept on this device. Without the installer a click opens the mail. "Use Blood Mail for mail"
in the same place opens the settings of Windows, where you choose it for links that write to somebody. It never chooses itself.

A choice is kept at once. If it could not be, the page says why and shows how it is. Without a connection its row says that it waits.

```sh
build/mail settings                      # the same as text, each with a command that changes it
build/mail settings --json
```

Words in capitals in a command, such as `NAME`, are for you to fill in. New versions can be `on`, `tell` or `off`.

An agent that asks sees only the accounts it has access to and itself, and no commands.

## Agents

An agent is a program that acts for you, such as a language model with tools. It gets a name, a token, and access to the
accounts that you say, and to nothing else.

In the window it is made under Settings, Agents: write a name, choose a level for each account, and copy what the program that is the agent has to be told.
The token is in a file that only you can read, beside the mail, and is never shown. The same on the command line lets one read an account and write drafts there:

```sh
build/mail agent add helper --out ~/.config/mail/helper.token   # only you can read the file
build/mail agent allow helper 1 draft                           # 1 is the account, from `mail account list`
build/mail agent list
```

The levels are `read`, `sort`, `draft`, `organise` and `manage`, and each has what comes before it. An account that the agent has
no access to does not exist for it. `mail account private 1 on` closes an account to all of them.

Access can end by itself: `mail agent allow helper 1 draft --until "in 3 days"`, or an hour, a day, 7 or 30 days in the window. What the agent has asked for or
has in line then ends with it. An agent that is done can also give its access back, with `end_access`.

**Connect it with MCP.** `mail mcp` speaks the [Model Context Protocol](https://modelcontextprotocol.io), versions 2026-07-28 and 2025-11-25, on
standard input and output. It needs the daemon or the app to be running. Many programs take this:

```json
{"mcpServers": {"mail": {"command": "/path/to/mail", "args": ["mcp", "--token-file", "/home/you/.config/mail/helper.token"]}}}
```

**Sending is closed.** An agent can ask with `request-send`. You see the message as it will be sent, with `S` in the app or
`mail agent requests` and `mail agent request 1`, and your yes is for exactly that. You can say no with a reason (`Shift+N`, or `mail agent answer 1 no --because TEXT`), or
correct it and send it yourself (`C`, or `mail agent correct 1 --seal SEAL`). The agent gets the reason, or what you changed.

**It hears of new mail** with `wait_for_news`, or `mail news --after MARK --wait 50`: what has come to the accounts it has access to, and your answers. It learns nothing about other accounts.

**Ask it for something where you read.** "Ask an agent" in the menu of a message or in `Ctrl+K` lets one that may read the account sum up the thread, translate it, write a draft of an answer, or do what you write. The answer
comes over the thread, and nothing is sent: a draft is opened with a button, and you send it. The program has no language model of its own, so without an agent this is not offered. What the agent does with what it reads is between you and the agent.
The agent has to be running and look for tasks, with `list_tasks` or `wait_for_news`. On the command line:

```sh
build/mail ask helper 12                          # sum up the thread of message 12
build/mail ask helper 12 --translate Danish
build/mail ask helper 12 --draft "Yes, but not before Friday"
build/mail tasks                                  # what was asked for, and the answers
```

To let it send by itself, say yes twice:

```sh
build/mail account agents-send 1 on
build/mail agent allow helper 1 draft --send
build/mail agent limit helper 1 --hour 5 --day 20 --recipients 5 --new 3     # what it is at first
```

Then it has the same ten seconds as you, and the app shows who sends what to whom, and `B` takes it back. It can also send later. That needs the same permission and
counts in the same limits, both when it asks and when the message leaves, and you see it under Drafts until then. Only you can ask to be told when nobody answers. `--new` is how many people a day it can write to that
the account never wrote to.

**When something goes wrong:**

```sh
build/mail agent pause all               # at once, also what is about to be sent. `resume` lets them go on
build/mail agent changes helper --since 2h
build/mail agent undo helper --since 2h  # everything it did that nobody has changed since
```

In the app, `Ctrl+Shift+H` or "Stop all agents" in `Ctrl+K` stops them at once and says which were stopped and what was held back. Where
the name of an agent is seen, there is a button that stops that one. "Let it go on" is in the same places.

An agent that changes more than 200 messages in ten minutes is paused by itself.

What this does not do:

- **A program that runs as you can be you.** It can use the daemon without a token and read the store. The token is a limit
  for a program that is given it, and a name in the log. It holds back nothing that can run commands on your computer.
  [ADR 8](docs/adr/0008-agents.md) says how an agent can run as another user on Linux, which keeps it away from your files.
- **It does not find messages that are written to fool an agent.** What they say is marked with `from_message`, which helps a model that
  listens. What protects you is what the agent cannot do. Do not open an account for sending to an agent that reads something it must not pass on:
  it can carry text from one account to another.

`mail agent --help` has the rest. On a phone nothing about agents can be changed, because none runs there.

## Accounts and the daemon

There is a real mail server to try it on, in a container, with two invented accounts. It needs Docker.

```sh
eval "$(dev/server/server.sh start | grep '^MAIL_TEST_')"       # its address, and the file with its passwords
build/mail daemon                                               # in another terminal; Ctrl-C stops it
build/mail account add work "$MAIL_TEST_URL" alice@example.test # asks for the password, and signs in once
build/mail sync                                                 # waits until everything is the same on both sides
build/mail status
dev/server/server.sh stop                                       # throws the server and its mail away
```

The daemon listens for changes on the server, and asks now and then if the server cannot tell. Changes made here show
at once, are sent when the server can be reached, and are taken back with an explanation if the server refuses them
(`mail status` shows it).
When something looks wrong, `mail fetch-again 1` compares all of account 1 with its server again and fetches what is missing. The server is not changed, and what you have said about mail stays. In the window it is "Fetch everything again" in Settings.

To make the copy smaller, `mail take-out 12 13 --to ~/old-files` saves the large files (100 KB and more) of messages 12 and 13 there and then takes them out of the copy here. A short text stands where each was. The server keeps the whole message, and `mail bring-back 12` fetches it again. Messages of an account without a server are left alone, because that can be the only copy. The room that is freed is used again by new mail; the file itself does not shrink. In the window it is "Move the large files out of this mail".

To keep less of an account here, `mail keep-months 1 12` keeps the last year, and `mail fetch-folder 7 off` leaves a folder on the server; `mail fetching` lists what is chosen, and 0 months or `on` brings it back. Copies that are not to be here are taken away, except what you have starred, noted, put off or begun to answer. The server is not changed. A search says how many messages are only on the server, and cannot look through them. In the window both are under the account in Settings.

A file that several messages have is kept once, and mail is packed ([ADR 37](docs/adr/0037-smaller-store.md)); mail from before is packed a little at a time while the program is left alone. The window can be locked with a code, in Settings ([ADR 47](docs/adr/0047-window-lock.md)). That locks the window only: the file with the mail is not encrypted ([ADR 44](docs/adr/0044-encrypted-store.md)).

The app has a daemon in it. If one runs already for the same store, the app uses that, and if that one ends, the app goes
on with its own. So `mail` works while the app is open, with the same answers, and there is no need to start a daemon
for the app. If you close the app while a message can still be taken back, it asks whether to send it now, keep it as a draft, or not to close. It asks about messages from other windows and the command line too. If the computer shuts down first, the message is a draft again and you are told the next time. What an agent sent is a draft again. Changes that have not reached the
server are sent the next time.

Without any daemon the commands use the store themselves, and `mail sync` does one round. It can give up: when the
server cannot be reached, asks for more than five minutes, or never comes to rest. Then it prints how far it came, says
why, and ends with exit code 1. With a daemon, which goes on trying, it does the same when there is a problem.

Only one program can have the store open. Programs talk to the daemon through a socket that only you can open. Windows
has a port on `127.0.0.1` instead, where both ends must prove that they can read a file in your folder before anything
is said ([why](docs/adr/0003-app-and-daemon.md)). `mail daemon --loopback` does that on Linux too.

**On a Linux server** the daemon can run as a service, and an agent can have a user of its own: [docs/server.md](docs/server.md).

**Which servers an address has** can be asked before there is an account:

```sh
build/mail account servers me@example.org                  # with `--json` for a program
```

It says the name and port of the servers for reading and sending, and the address to give to `account add`. It also says who runs the
mail when that is known, where to make a password for apps when no other is taken, and whether only signing in with a browser works.
No password is asked for, and nothing is kept or changed. Only the domain leaves this computer, never what is before the "@". It goes
to `cloudflare-dns.com`, and perhaps to the domain itself and a server that it points to ([what is asked](docs/adr/0024-finding-servers.md)). Nobody is asked about an
address whose servers the program knows, such as one at gmail.com.

When the domain does not say where its mail is, the usual names are given as **a guess**, and called that. In JSON `found` is `false` then, and the
names are in `guess` and not in `servers`. When only the server for reading is known, the one for sending is the guess, and the only one in `guess`. When there is no answer, or it is not a domain on the internet, it says why, and the exit code is not 0.

**Removing an account** (`mail account remove ACCOUNT`, or "Remove an account" in the app) is not the same as deleting mail, unless the account has no server. Deleting moves a message to the trash, also on the server.
Removing an account takes the copy on this computer away, with its passwords. Nothing goes to the trash, and nothing is changed on the server. What is only here is lost: sent mail that the server has no copy of yet, changes that it has not got yet, drafts, signatures that no other account uses, what is snoozed, reminders and the settings of the account.
**The mail of an account without a server, such as mail that you imported, is deleted, and that can be the only copy.** The account is gone at once. What is left of its text in the file is cleared away a little later, when nobody uses the program. It needs free room on the disk, and cannot be done with more than about 1 GB of mail. The app and `build/mail status` say so until it is
done ([how, and what can stand in the way](docs/adr/0026-what-a-removed-account-leaves.md)). Copies made with `build/mail backup` still have it. So have the copies that an update made
beside the store: most go after about seven days, but not on Android, in a program that you built yourself only with a command while no daemon runs, and never one named `mail.db.damaged` ([which, and for how long](docs/adr/0026-what-a-removed-account-leaves.md#what-still-has-the-account)).

**An account on an IMAP server** has one address for reading, and another for sending:

```sh
build/mail account add post imaps://mail.example.com me@example.com --send-url smtps://mail.example.com
build/mail account sending 2 smtp://mail.example.com:587   # later, or when it has changed; `--user` if the name is another
build/mail account from 2 sales@example.com                # another address that you can send from; `--off` takes it away
build/mail write --account 2 --from sales@example.com --to bo@example.org --subject Hello
```

`smtps://` is encrypted from the first byte. `smtp://` changes to encryption before anything else is said, and is refused if
the server cannot do that. The password for sending is asked for on its own, also when it is the same one. When they are
read from standard input, each is on a line of its own. Without an address for sending, such an account only reads. After a
message is sent, a copy is put in the folder for sent mail, unless the server has done so.

### Gmail

> [!IMPORTANT]
> This has **not been tried with a real Gmail account yet**. It is made from what Google has written, and tested only against our own
> scripted server. Begin with `--read-only`, and with an account that you can do without.

There are two ways in. The addresses of the servers are known, so you give only your own.

**With an app password**, if your Google account can have one. It needs 2-Step Verification, and some work accounts and those with
Advanced Protection cannot. Make it at <https://myaccount.google.com/apppasswords>, and then:

```sh
build/mail account add home gmail you@example.com            # asks for the app password
```

**By signing in with a browser.** Google wants to know which program asks, by a *client id*. Its terms do not let one stand in
open source, so there is none here, and you make your own. It costs nothing, and is done once: [how to make one](docs/client-id.md#google). Then:

```sh
build/mail provider set google --client-id 1234-abcd.apps.googleusercontent.com   # asks for the secret
build/mail account add home gmail you@example.com --sign-in
```

Or do both in the window: choose "Sign in with a browser instead" in the form for a new account, and paste the client id and its secret there. An account that is here is
signed in again from its row in the settings.

On Windows a browser opens. On Linux you open the address that is shown, in a browser on the same computer. If that computer is somewhere else,
bring the port in the address to where the browser is, with `ssh -L`. It waits for five minutes.

If the sign-in ends, because you changed your password or took the access back, the account says "sign in again" once. The mail and the changes that wait stay,
and `mail account sign-in 1` goes on from there. It also changes an account from an app password to a browser. An account that was added with
`--read-only` gets its address for sending in the same way: `mail account read-only 1 off`, and then `mail account sign-in 1`. With an app
password it is `mail account sending 1 smtps://smtp.gmail.com`. What you signed in with is kept as a password is ([how](docs/adr/0012-provider-sign-in.md)).

### Outlook.com and Microsoft 365

Microsoft takes no password from a program, so you sign in with a browser. It has not been tried with a real account yet. The client id is yours here too:
[how to make one](docs/client-id.md#microsoft). Then choose "Sign in with a browser" in the form for a new account, or:

```sh
build/mail provider set microsoft --client-id ID
build/mail account add work outlook you@example.com --sign-in
```

### Labels

**Labels** are folders here, and a message with three labels is one message in several folders ([how](docs/adr/0013-labels.md)):

```sh
build/mail archive 1885266562394960                        # takes it out of the inbox, and nothing else
build/mail label Travel 1885266562394960                   # puts a label on, and makes it if it is not there
build/mail move 12 1885266562394960 --from 9               # puts on the label of folder 12 and takes off that of 9
build/mail spam 1885266562394960                           # to the folder for spam. With --off, back where it was
build/mail folder make 1 Travel/Norway
build/mail folder rename 12 Trips                          # and those inside it
build/mail folder remove 12                                # the mail stays. This cannot be undone
```

- All Mail, Spam and Trash must be shown to mail programs: *Settings, Labels, Show in IMAP*. If one is not, nothing is read or changed, and the
  account says why. Another label that is hidden is not shown here, and is left alone.
- Under *Settings, Forwarding and POP/IMAP*, do not limit the size of folders, or older mail does not come.
- Google lets a program fetch 2500 MB a day. After 2000 MB the rest waits until the next day, and the account says so. The same is true when Google says
  that it is too much, or that too many programs are connected.
- A label that you change somewhere else is here within minutes on the newest mail: the last 500 numbers in All Mail, which are fewer
  messages when some have been deleted. On older mail it can take six hours, if Google does not tell about it.

### All accounts

`mail account add --read-only`, or `mail account read-only 1 on`, makes an account that never sends a request that changes
anything. You can read all of its mail. What you read, flag or archive is marked here, and its server is not told, also not when you let the account change mail later (undo such a mark in this version, and not in one before 0.1.9). Moving, labels and the bin
need the server, and are refused. Such an account never connects to a server for sending.

**Passwords.** The password is typed without being shown, or read from standard input, and never taken from the
command line. It is kept in a file only you can read, encrypted with a key in another folder
(`~/.config/mail/key`). That protects a copy of the mail folder, not against programs that run as you. A file that
others can read, or that belongs to somebody else, is not used.

On Windows the system closes that key. In a new installation it is so from the start, and where there was a key before, after `mail key close`. Then a copy of the files of Blood Mail is not enough to read the passwords. A copy of everything that is yours on
the computer has the keys of Windows in it too, and they open with your password for Windows, so take a long one. `mail key` says how it is
now, and whether the disk is encrypted. A program that runs as you can still use the key ([ADR 23](docs/adr/0023-key-store.md)). Before you
take a copy of your mail, or move it to another computer, read [how](docs/backup.md). What is only here, such as drafts and signatures, is copied by itself each day.

When a password has changed, `mail account password 1` takes the new one, or "Write the password of an account again" in the window. It is tried at the
server first. Mail, drafts and what waits to be sent stay. If the account sends through another server or with another name, the second
line is for that password, and when it is empty that one stays as it is and is not tried.

**A server on another computer.** Only over TLS 1.3, on Linux, Windows and a Mac. [What to do when a server does not have it](docs/old-servers.md). On a Mac the program also refuses to save a password
in a file that an access list opens for others, or on a disk that ignores who owns the files. Without encryption it
only talks to `127.0.0.1` and `::1`. No setting changes any of this. A certificate that is not right is always refused, and
the program says what is wrong with it and what to do. A server with a certificate of its own needs one that is not
marked as an issuer (CA), signed by an issuer that your computer trusts.

What you should know before you use it:

- The review of Blood's TLS client and cryptography was our own, and not an independent audit. It was of version
  0.0.19, and then of what changed in them up to 0.0.23, which the program is built with.
- A certificate that has been revoked is not detected.
- Certificate Transparency is not checked.
- That the cryptography takes the same time whatever the secret is was only measured on x86-64 Linux.

**Core dumps.** On Linux and a Mac the command line, the daemon and the app keep their memory out of core dumps from the start. On
Windows they do not: a crash report there can have a password in it.

**Building.** What you use, and what is released, is built with `--release`. A build with `--dev` is only for working on the
code.

## The same accounts on several devices

This is new, and has only been used in tests. A server that you run yourself (the package `hub`) keeps your accounts, signatures and names the same on
your devices. All of it is encrypted before it leaves a device, and the server has no key. **No mail and no password for mail travels.** A daemon has to run.
**Nothing is shared, and no server is asked, before you make an account there and say which mail accounts to share.**

```sh
build/mail devices create https://sync.example.com me@example.com --device Desk     # asks for a password and the invitation, and shows a code
build/mail devices sign-in https://sync.example.com me@example.com --device Laptop  # on the next one: the password and the code
build/mail devices share work home       # on the first one: these mail accounts, and no others. Or: share --all
build/mail devices                       # how it goes, what is shared, and what it asks you
build/mail devices answer 1 yes
build/mail devices new-key --without Laptop
```

`share` takes the whole choice each time, and `share none` ends all of it. What you leave out stays on every device that has it, and nothing is deleted. An account that you add
later is not shared before you say so. If a device already has an account that another one shares, the two are joined, unless you have left it out on that device.
You can only leave it out there after it has signed in: a device that was just signed in joins what the others share. And when you leave out an account that was shared, it ends for all devices, until somebody shares it again.
Each of them keeps what it has said about that account, and gets what only the other has said. After that a change is for both. When it takes the place of a signature that only one of them had, that one is kept beside it, as "Kept from this device". The signatures and
the name of an account go along with it, and so do all signatures that belong to no address, as soon as one account is shared. While a device shares nothing, what you do to those there is not told to the others, and nothing changes
them there. If you share again, a signature that you deleted in between comes back, and one that was changed is there twice. What you left out on a device is forgotten when you sign out there.

In the window and on the phone the same is under *Settings*, *Accounts*, *Use it on more devices*. A phone without mail has it on its first page.

Write the code down. Nobody can give you another one, and it is needed with the password on each new device. A new device shows you which devices are there
before it takes anything, and the others ask you about the new one. An account that comes from another device is read-only and has no password there, until
you give it one with `mail account password` and open it with `mail account read-only ACCOUNT off`. An agent sees only how it goes and how many questions wait.

## New versions

This is about the programs from the [releases](https://github.com/mahope/blood-mail/releases). What you build yourself never asks the internet for a
new version, and says so. Changing from one version to the next has been tried with invented releases, on Linux and on Windows 11.

```sh
build/mail version
build/mail update --check                # only asks
build/mail update                        # puts the newest one in place
build/mail update back                   # uses the one before again, while it can use the store
build/mail update back copy              # when it cannot: says what going back to the copy of the store means
build/mail update auto on                # by itself; `tell` only says that there is one, `off` never asks
```

The app updates itself, unless you choose otherwise. A daemon on its own only says that there is a new version. The program asks once
a day, and sends nothing about you or your computer. It fetches slowly, and changes when it is closed, or when nobody has used it for 15
minutes and nothing is being sent. Then one line says it. Only you can do or see any of this, and no agent.

- **What is installed is never changed.** A new version stands beside it, and is used when its signature and every file are right.
- **A new version is tried first.** If it fails twice, the one before is used again by itself. Nothing is sent or changed before it has worked. If it is stopped before that, the audit log does not say
  what you looked at meanwhile.
- **When the store changes, a copy is made first**, and kept beside it for seven days as `mail.db.kept`. You can go back to it, but what you wrote since is
  lost, and mail that waited to be sent is a draft again. Changes that a server had not got are not done. The copy also has what you have deleted since, and accounts that you have removed. When another
  version has come after that, or you came from a version before 0.1.3, the copy cannot be used.
- **It needs room for two copies of your mail** while the store is changed, and a fifth of one and 67 MB more. On a disk where a file cannot have two names it is three copies, but not for a version that you install by hand. The second one has `original` in its name, and no version puts it back by itself. It goes seven days after a new version has worked. If the new version did not work and you stay with 0.1.3 or older, it stays until you remove it.
- **Nothing is put in place** where another program or an administrator looks after the files. Then you are only told.

What it does not do: whoever has the key and can change the release page can put bad code on your computer. On Linux releases have the command line and
not the app, so an app that you built there yourself is not updated. On Windows the command line, a daemon and the window have each
become a new version, and have gone back from one that did not work. The programs are built on GitHub and are not signed for Windows, so Windows warns about them the first time. [ADR 11](docs/adr/0011-updates.md) has the threats and the reasons, and
[docs/releasing.md](docs/releasing.md) how a release is made.

## Speed

100,000 generated messages, 2026-12-23. The process was warm, and every action was written to the audit log. The
laptop runs Windows 11 on an AMD Ryzen AI 7 350, plugged in. The server is a virtual machine with 4 cores of an AMD
EPYC, 7 GB of memory and Linux 6.8. Each number is typical (p50), then p95.

| What | Windows laptop | Linux server | Limit in the plan |
|---|---|---|---|
| The newest 50 a search finds, every key press while typing 15 searches | 19 and 96 ms | not measured on a quiet machine | 50 and 150 ms |
| The same, and counting everything it finds | 33 and 198 ms | 19 and 98 ms | |
| First 50 threads of all inboxes | 4 and 6 ms | 4 and 8 ms | |
| Open the store and show them | 18 and 20 ms | 8 and 12 ms | |
| Archive a message | 4 and 5 ms | 4 and 8 ms | |
| Find somebody to write to | 5 and 7 ms | not measured | |

Measured on 2026-12-25 on the server, with 100,000 messages: the newest 8 threads that `Ctrl+K` finds, each with the words around what was found, took
6 and 25 ms for each key press, and at worst 85. The list with the newest 200 took 18 and 78 ms, and counting the threads 31 and 64 ms. The window waits
for none of it. Making the first words in the list again for all 100,000 took 3 seconds, once.

The app shows the newest without counting, and the command line counts. Four very common words take about 280 ms on
the laptop.

Copying 100 threads, 168 KB as one text, took 180 ms on the server (460 ms at p95), measured on 2026-12-24 with 30,000
messages. Archiving 100 messages as one change took 500 ms, and undoing it the same. Other programs kept all cores busy
meanwhile: one thread took 43 ms and archiving one message 64 ms in the same run, so a quiet machine is faster. The window does
not wait for any of it.

Large HTML mails cost the most. Asked for 60 threads with one HTML mail of 1 MB each, it took 330 ms (350 ms at p95): the text is full
after four, and the rest is not read. With 60 mails that are nearly all markup the text never fills up, and all of it took 1.8 seconds.
At most 67 MB is read for one text.

In the app on the laptop, with 100,000 messages and the daemon, a few runs of each on 2026-12-24: what a key does is on
the screen after 1 to 2 ms, because the window does not wait for the store. The limit for that is 50 ms. The store has
archived a message or undone it after 45 to 80 ms, and a message is open after 15 to 50 ms. The window is there, with
the mail in it, after 0.35 to 0.51 seconds in 26 of 29 starts and 0.6 in the others, where the plan says 0.5. More than
half of that is the graphics driver. The first start of a new build took from 2 to 20 seconds. It uses 95 MB.

What the window asks for, measured without drawing, on the Linux server on 2026-12-23, asked of the store itself and
through the daemon in the same program:

| What | The store itself | Through a socket | Through a port, as on Windows | Limit |
|---|---|---|---|---|
| Open a thread and mark it as read | 15 and 28 ms | 14 and 20 ms | 15 and 22 ms | 50 ms |
| Archive | 12 and 23 ms | 11 and 16 ms | 11 and 16 ms | 50 ms |
| The newest 50 found, every key press of six searches | 16 and 140 ms | 15 and 145 ms | 15 and 141 ms | 50 and 150 ms |

The daemon costs less than the difference between two runs. One or two letters can take longer to search for than 50 ms. The
window does not wait for it. A daemon without accounts uses 10 ms of processor time in a minute, and 50 ms with a port.

Adding all of them took 105 seconds on the server and 206 on the laptop, and they fill 503 MB. It takes about a tenth
longer since the store also notes who there is to write to. Killing the program
while it was writing, 160 times on Linux and 40 on Windows, lost nothing it had confirmed.

Not measured: what the app uses at rest, the port on Windows without the app, real mail, large
attachments, a cold disk, a power cut, and macOS. More in
[the decision about storage](docs/adr/0001-storage.md). `scripts/measure.sh` and `scripts/kill-test.sh` repeat it on
Linux, `bench through STORE` the table about the daemon, `bench keys` a key in a long draft, and `scripts/kill-test.ps1` does both on Windows.

### With a server

2026-12-23, on two virtual machines with 4 cores of an AMD EPYC and 8 GB of memory, one with Linux 7.0 and one with 6.8,
with the test server on the same machine and without encryption. The second is slower: its first sync took 11 to 18
seconds, and on a slower day 20 to 27, with the code before the app became a client as well as after. Only the second
ran the newest code. `scripts/server-test.sh` repeats it.

| What | Result | Limit in the plan |
|---|---|---|
| First 50 threads can be shown after adding an account | 146 to 638 ms | |
| 10,000 messages | 6.2 to 26.7 s, 374 to 1,610 per second | |
| Most memory in the daemon: one account, 10,000 messages | 47 MB | |
| Most memory in the daemon: five accounts, 50,000 messages | 57 MB | 150 MB |
| Archived on the server, seen here | typically 0.3 s, and 1.0 s when much happens; at worst 1.4 s | 2 s |
| Archived here, seen on the server | typically 3 to 19 ms, at worst 161 ms | 2 s |

Afterwards every message, folder, mark and label was the same on both sides, byte for byte. The same was true after
the daemon was killed 120 times in a row while both sides made changes, in 28 runs out of 28 with the newest code. Two
faults that this test finds in fewer than one run in ten were corrected before that. Adding files uses more memory: the daemon used 570 MB while it took a message of 60 MB.

A real account on another computer, over TLS and JMAP, from the laptop on 2026-12-24: 3,042 messages in 18 folders, 256 MB,
were here after 3 minutes and 15 seconds. It took 7 and a half minutes before several messages were fetched at the same
time. That server needs about 0.1 seconds to find each message, and takes four requests at a time.

Not measured: a slow or bad connection, a real account over IMAP, anything at Gmail, a mailbox on a server with more than 10,000 messages,
a daemon that runs for days, a power cut and macOS. More in [the decision about sync](docs/adr/0002-sync-and-daemon.md).

## What is here

| Path | What it is |
|---|---|
| [core](core) | Reads mail, writes text and Markdown, finds threads and search words |
| [compose](compose) | Reads what you write, and makes the message to send from it |
| [editor](editor) | The text you write in, with its formatting |
| [pdf](pdf), [bloodpdf](bloodpdf) | Shows a PDF and puts a picture of a signature in a copy, and the library it uses for that |
| [seal](seal) | Reads mail that is signed or encrypted with S/MIME or OpenPGP |
| [store](store) | The database, search, undo, the queue of changes for the server, and the audit log |
| [actions](actions) | The catalog of actions: the one way to do anything, with access checks |
| [net](net) | The only code that opens connections: HTTPS, limits, and the read-only lock |
| [jmap](jmap) | The mail protocol JMAP |
| [oauth](oauth) | Signs in at a provider with a browser, and keeps the tokens |
| [sync](sync) | Keeps the store and a server the same |
| [vault](vault) | The passwords |
| [tray](tray) | The icon beside the clock on Windows, and messages about new mail |
| [own](own) | Closes files to other users, and keeps passwords out of core dumps |
| [keep](keep) | Saves and opens files from messages, and reads those that go in a draft |
| [update](update), [place](place) | What a signed release is, and the versions that stand beside the program |
| [release](release) | Describes and signs a release |
| [daemon](daemon) | Has the store, runs the syncing, and answers other programs |
| [mcp](mcp) | The tools that agents get through the Model Context Protocol |
| [cli](cli) | The command line |
| [app](app) | The window, and the pages of the phone |
| [android](android) | The app for Android around them |
| [fake](fake), [live](live), [dev/server](dev/server) | A server that misbehaves on command, the tests against a real one, and that server |
| [gen](gen), [bench](bench), [standin](standin) | Invented mail, the measurements, and a small program that is updated in tests |
| [docs/adr](docs/adr) | Decisions, with numbers |
| [docs/research](docs/research) | Protocols, provider sign-in, safe HTML mail and prompt injection, with sources |
| [spikes/tls](spikes/tls) | Does Blood's own TLS reject bad certificates and talk to real mail servers? |
| [spikes/inbox](spikes/inbox) | A 10,000-message inbox in five visual directions, with speed measurements |
| [spikes/window](spikes/window) | How should the window be put together, so that what waits for an answer is found and answered fastest? |
| [spikes/html](spikes/html) | Can Windows' web view show hostile HTML mail without scripts or network traffic? |
| [patches](patches) | Fixes to Blood that are reported upstream but not released yet |

Known limits: a message over the size limit in [core/limits.blood](core/limits.blood) is not added, and a folder that is not a label
can be removed only when it is empty. A folder that is made or renamed here is not subscribed to at an IMAP server, so a program that shows
only such folders does not show it. A window that talks to a program from version 0.1.9 or older, which still
runs in the background, gets no labels from it, and a search with `label:` looks for those words in the mail instead. Quit the program and start
it again, so that both are the same version.

[CONTRIBUTING.md](CONTRIBUTING.md) says how to help, and [SECURITY.md](SECURITY.md) how to report a hole.
[PRIVACY.md](PRIVACY.md) says what the program sends and to whom, which is not much.

## License

[MIT](LICENSE)

It uses Blood's standard library and its packages in [package.lock](package.lock), which are MIT licensed, a copy of
Kalka Engine, which is too: [engine/OURS.md](engine/OURS.md) names what that builds on, and some files of
[libsodium](share/sodium/README.md), under the [ISC license](share/sodium/LICENSE). The
typeface is Instrument Sans, under the [SIL Open Font License](app/fonts/OFL.txt), and the tables for older character sets are
from the Encoding Standard, under the [BSD 3-Clause License](core/ENCODING-LICENSE.txt). The test server, Stalwart, is a
separate program under the AGPL. It is only downloaded and talked to by the tests: none of its code is here.

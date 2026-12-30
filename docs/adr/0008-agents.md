# 8. An agent has a name, access to what the owner opens, and limits that it cannot change

Date: 2026-12-24. Status: accepted.

## Context

The owner wants programs that act for them, here called agents, to read, sort, write and sometimes send mail. An agent reads
what strangers have written, and some of that is written to fool it. No filter finds all of it
([research](../research/prompt-injection.md)). So nothing here depends on an agent that behaves well. What an agent can do is
decided by ordinary code in the daemon, from who is connected, which account it is about and what has been counted. It is never
decided from what a message or a request says.

## Who is asking

**An agent has a name and a token.** `agent add` makes 256 random bits from the system and shows them once. The store gets the
SHA-256 of them and nothing else. A slow hash is for passwords that people think of, and there is nothing to guess here. The token
is made in the program that the owner types in, so the daemon never has it before the agent shows it.

**The connection decides, and it decides once.** The first line that a program sends to the daemon can have a token in it. Then
the connection is that agent until it closes. No request has a field for who is asking, and a request or a first line with a
field that is not known is refused, so a request that says that it is the owner is an error and not a surprise. The hash is
compared with that of every agent, in constant time. The version of the protocol went up to 2, because an older daemon would
have read a line with a token as the owner's. It is 3 since a change to many can be done in part: an older daemon refuses
that as a field it does not know, and now a client says at once that the daemon must be started again. It is 4 since the state of an account says which provider it is signed in at. A client with a token also goes away when the daemon does not say the name of an
agent back.

**A name is never used again**, also not when the agent is removed. The log says who did what by name, and an agent can undo what
was done under its own.

**Pause and remove work at once.** Access is read from the store for each request. The connections of an agent that is paused
or removed are closed in the same turn, and the one that is just asking something is told why first. `pause all` pauses all there are,
and says how many messages were held back, which are drafts again, and how many the server had begun on. In the window it is a key, a line in the palette and a button at the name of an agent.

**An agent has at most 8 connections**, and sends no line longer than 1 MiB, so one of them cannot take the places or the memory of
the others.

**The token is read from a file or from standard input.** It is never an argument, because every program on the computer can read
those, and never a variable in the environment. A file that somebody else can read is refused, as for all secrets.

### What a token does not do

**A program that runs as the owner can be the owner.** It can open the daemon's socket without a token, and it can read the
store. No token changes that, because the system does not tell two programs of one user apart. What the token gives is a
limit for a program that is given one and uses it, such as an MCP server that a language model talks through, and a name in the
log. A language model that can also run commands as the owner has no limit here.

**An agent can run as another user of the computer** where there is `sudo`. The daemon answers only the owner's own user, and that
is not relaxed. Instead that user may start one command as the owner, and nothing else:

```
agentuser ALL=(owner) NOPASSWD: /usr/local/bin/mail mcp --token-file /home/owner/.config/mail/helper.token
```

We tried this by hand on Ubuntu 24.04 in a container, and no test repeats it. The other user gets the two ends of a pipe. It cannot read the token, the store or the socket, and with no `*` in the rule it cannot
choose another command, store or file. What is said through the pipe is treated as hostile already. The same can be done over
SSH with `command="…",restrict` before a key, which we have not tried. The program must be in a folder that only the owner or an administrator can write to.
On Windows we know no way that we trust, so there an agent that must be kept away from the owner's files needs another computer.

## What it can do

**Access is for each agent and each account.** A new agent has access to nothing, and a new account is open to nobody. The levels are
those that every action has already. *Owner* cannot be given. So agents, access, limits, accounts, passwords and marks can only be
changed by the owner.

**What an agent cannot see does not exist.** An account that it has no access to is "not found" in the same words as one that was
never there, and it is left out of lists, search, people, counts, notices, drafts and undo. When several messages or threads
are asked for at once and the rest is done, one that it cannot see is said not to be found, like one that is not there. An agent is not told when something
changes, as the window is, because that would say when mail comes to the other accounts. It can wait for news from its own (below). Two things are left. Numbers of messages and drafts are
counted for the whole store, so holes between them say that there is more. And how long an answer takes can depend on how much there is.
Nothing is told about them: an agent's `sync` does not wait for an answer either.

**A draft that can have been sent already is refused** until the agent says in the call that it sends it again ([ADR 5](0005-sending.md)). That is asked
last, so it opens no account and lifts no limit.

**A private account is open to no agent.** The mark takes away all access that was given, the permission to send and the
requests that wait. Taking the mark off gives nothing back. While it is there, nothing can be given.

## Sending

**Two things must be true, and both start as no.** The owner has opened the account for agents, and this agent may send from this
account. One without the other is nothing. Then `send-draft` does the same for the agent as for the owner: ten seconds to take it
back, sent once, written in the log. The agent must say which version of the draft it means.

**There are limits, for each agent on each account.** Only the owner can change them.

| Limit | At first | Why |
|---|---|---|
| Messages in an hour | 5 | A person who answers mail seldom sends more, and it is what gets away before anybody has looked |
| Messages in a day | 20 | A day of ordinary answers. Four busy hours, so one hour cannot be repeated all day |
| Recipients in a message | 5 | A small group. An agent has no reason to write to a list |
| New recipients in a day | 3 | This is how mail gets to a stranger, so it is the lowest. An answer to somebody new counts too |

A new recipient is somebody that the account has never written to: there is no message to them in its sent mail. They are counted once a day,
because it takes a while before a sent message is seen there. An agent cannot move messages into sent mail. Otherwise it could
put a message from a stranger there, and the stranger would not be new.

The counts are in the store, and are looked at in the transaction that puts the message in line. So a restart forgets nothing,
and two that send at the same moment cannot both have the last place. A message that is taken back counts all the same. A message
that is refused is still a draft, and the refusal says which limit it was and what it is. The account's own address is not new.

A message with a time that was chosen ([ADR 18](0018-later.md)) counts when the agent asks, like any other, and also among those that leave around the same time. Otherwise an
agent could spread its asking over many days and let everything leave in one minute.

**What waits is taken back when the agent is stopped.** Pausing or removing an agent, taking away its access or its permission to send,
closing the account and marking it as private all make a draft again of what the agent has in line. The owner is told. The ten seconds
would be worth little if an agent that was stopped in them still sent its message. When the server is busy with the message in that moment, it is marked.
It becomes a draft as soon as it is certain that nobody got it, also if the agent has been let go on since. If the server has been
asked to send it and does, it is sent. With SMTP that is asked with the dot that ends the message ([ADR 9](0009-smtp-sending.md)), and the mark is
looked at right before it.

**Closing the program sends nothing of theirs sooner.** What the owner has sent leaves at once then ([ADR 5](0005-sending.md)), because the owner
wanted it sent. What an agent sent, and can still be taken back, becomes a draft again, and the owner is told the next time. To let it wait for the next
start would send it with nobody there to see it go. One with a time that was chosen stays in line: closing the program does not change when it leaves.

**An agent can ask.** `request-send` puts one version of a draft in front of the owner. The program makes the message
as it would be sent and keeps a hash of it, the seal: sender, all recipients, subject, text, what it quotes and
its files. Only the time and the number of the message are left out, because they are not known yet. The owner sees the draft, and the yes names the
seal of what was shown. The message is made again and sent only if the version and the seal are still the same. So a yes is for those bytes,
and a request that was changed meanwhile has to be made and answered again. Two agents can ask about the same draft, and neither takes the other's request away. Only the owner's connection can answer.
The limits are not used then, because the owner has looked at that message. An agent can have 10 requests waiting for each account.

**Nothing in it is hidden.** There are characters that take no room, and a whole text can be written with them. What an agent writes in a draft is kept without
them. The message that it answers or passes on is sent as it was, so where the owner says yes, in the window and on the command line, it says
"[3 hidden characters]" in their place. Joiners in pictures and in scripts that need them are left alone, because they can be seen.

**The window says at once** that an agent is sending, which one, to whom, and how long it can be taken back. It shows the address and
not the name beside it, because the agent has written the name. `B` takes it back. While the owner writes, `B` is a letter, so then it is a click or
`Ctrl+K`. What agents ask to send is listed under the accounts, and `S` opens the oldest as it will be sent: every recipient with the
whole address, all text, what it quotes and the names of the files. If there is more text than the window can draw, it says so. When the draft
changes while the owner looks at it, there is nothing to say yes to any more.

## No with a reason, and correcting

**A no can say why**, in at most 2,000 bytes. The agent finds it with the request, as `note`, and can change the draft and ask again. A yes has no words with it.

**The owner can correct it.** `correct-request` names the seal, as a yes does, and from then on it is a draft of the owner's: it is changed in the same place as any other and sent
with the same key, with the same ten seconds. The request is `correcting` until then. The agent gets what is different when the draft is sent, and not while it is
written: the recipients and the subject before and after, the names of files, and the lines of the text that are gone and new. If the draft is thrown away, it is told that. If the
owner sends it from another account, it is told only so, because what is written there can be none of its business. A yes and this are the same to the limits: it is the owner who sends.

How the draft was, and then the answer, stand in the same field as the word for how it went. A version from before that takes a word it does not know for a request that is over,
so nothing can be sent by it.

## Waiting for news

`wait-for-news` gives what has come since a mark: messages from others in the accounts that the agent has access to, and the owner's answers to its requests. Each answer has the
next mark. The first call has none and gives only a mark, so nobody gets a whole inbox as news. What was sent, thrown away or taken for spam is left out, and so is mail
that was more than two days old when it came, because an account that is read for the first time has years of it.

**It can wait up to 50 seconds** when there is nothing. The daemon holds the answer back, and looks again when something has changed, with the access that the agent has at that moment.
It is answered when there is news for it, when its access is taken away, and when the time is up. What happens in another account is never a reason, so the agent does not learn of it. The log has
a line for each call and none for each look. Only the daemon waits. Whoever waits is asked nothing else meanwhile and does not keep the program from renewing itself.
50 seconds is less than the minute after which many programs give up on a tool.

A message is news by when it came and not by the date in it, which the sender wrote. So each new one gets a number in its account when it is stored (`store/news.blood`), and the mark has
the last number of each account that the agent can read. A number says nothing about other accounts.

The mark is made of numbers and a time, and the program writes down nowhere who has read how far. So an agent that starts again goes on from the mark it kept, and two programs with one token
do not take the news from each other.

## Access that ends by itself

The owner can say when access to an account ends. From that second on it is no access, for reading and for sending, whether the daemon has looked at the clock or not:
who is asking is worked out again for each request. The daemon then takes it away as the owner would, so what the agent has asked for is over and what
it has in line is a draft again, and the log says `ended`. It has a time for that and does not wait for somebody to ask.

The time stands in the same field as the level, as `draft until 1790000000`. A version from before that knows no such level, and gives no access for a word it does
not know. So going back to an older version never makes access last longer. A time that cannot be read has passed.

**An agent that is done can give its access back**, with `end-access`. That is the one thing about access that an agent can change, because it only makes it less.

## Making one in the window

The token is made in the program of the window and not in the daemon, as on the command line. It goes in a file that only this user can read, in the folder
`mail.db.agents` beside the mail, and the daemon gets the hash. The window shows where the file is and copies the line that starts `mail mcp`. It never shows the token. When the agent
was not made, and when it is removed, the file goes too. When nobody knows whether it was made, the file stays.

Removing an agent takes one more yes. Letting it send still takes the two that it took: for the account and for the agent. A phone shows the agents, but does not change
what they can reach, because no agent runs there.

## Many changes

**An agent that wants to change more than 200 messages in ten minutes is paused.** The change that goes past it is not made, not
even in part. The owner gets a notice, and `agent resume` lets the agent go on from zero. 200 is a full inbox to sort, and a number
that can be looked through afterwards. It is the same when only those that can be changed are asked for, and a whole thread counts as the messages in it. Messages that were already as asked for are not counted. Those that are added with `import` are not either, which
needs *manage*, and is not a change to mail that is there.

**What an agent did can be listed and undone together**: `agent undo NAME --since 2h`. It begins with the newest. When the owner writes in a draft,
several changes in a row are one to undo. When an agent does it, each is one of its own, so that those since a time can be found. What somebody
has changed again since then is left as it is, and so is what was sent. The answer says which and why. It is not all or nothing, because
one message that the owner has moved would then keep a hundred others where the agent put them.

## MCP

`mail mcp --token-file FILE` speaks the [Model Context Protocol](https://modelcontextprotocol.io) on standard input and output. It is a client of the daemon with a token,
like any other. It has no access of its own, and opens no store and no port. When no daemon runs, each tool says so, and it works again when one does.

**It speaks 2026-07-28 and 2025-11-25**, the newest version when this was written and the one before. They are not alike. The new one
has no beginning: each request says its version. The old one begins with `initialize`. The program answers both, and a request that has a version in it
is always read as the new one.

**There are 35 tools for the catalog's many actions.** The table has the first ones, and `mcp/tools.blood` all of them. A model chooses better between few, and each takes room in what it can
read at a time. Each tool says which actions it is made of, and takes the words about its inputs from there. Tools for which this agent has no access on
any account are left out. An agent with access to nothing gets `overview`, which tells it to ask the owner. A test fails when an action in the catalog is neither in a tool nor in the list of those left out.

| Tool | Actions | Why together |
|---|---|---|
| `overview` | list-agents, list-accounts, list-folders, status | What a model needs first: which accounts, what may be done there, which folders |
| `find` | search, list-threads | Both give messages, newest first. Without words it is the inbox |
| `wait_for_news` | wait-for-news | Waits 25 seconds when nobody says how long |
| `read` | read, read-thread, get-html | One thing to read, with one number. HTML only when it is asked for, in parts, at most 400,000 bytes, and never the bytes of its pictures |
| `read_attachment` | get-attachment | Only files that are text. Others are named, with kind and size |
| `find_files` | list-files | Each line is a file and not a message, and there are other words to narrow it |
| `find_people` | find-people | |
| `change` | mark, archive, move, label | One list of messages and one word for what to do |
| `change_labels` | make-label, rename-label, remove-label | About the labels themselves and not about messages. Only on a server whose folders are labels |
| `list_drafts` | list-drafts, read-draft, list-requests | A draft, or all of them with what the owner has answered |
| `read_signatures` | list-signatures, show-signature | What stands under a message from each address, short in a list, and up to 20,000 bytes for one |
| `write_draft` | write-draft, reply, forward | One way to write, whether it is new, an answer or passed on |
| `delete_draft` | delete-draft | Kept apart, because it takes something away |
| `request_send` | request-send | |
| `send_draft` | send-draft | Kept apart, so that a client can ask its user each time. Only there when an account is open |
| `list_tasks`, `answer_task` | list-tasks, answer-task | What the owner asked for at a thread, and the answer. See [ADR 43](0043-tasks-for-agents.md) |
| `undo` | undo | |

Left out: `copy-markdown`, which is `read` in another form, also when it takes several threads in one call (below), `sync`, because the daemon listens for news itself, `import`, which takes files from
the computer, and all that only the owner can do.

**`copy-markdown` takes up to 2,000 threads in one call**, for the window, the command line and a program that asks the daemon.
The document, with the list at the top, is at most 4 MB, and it is made from at most 67 MB of mail as it was received. A subject is
cut at 200 bytes and a name at 80, in the list and in the answer beside it. A thread that does not fit is left out whole. When one did
not fit and the document is at least half full, those after it are not read at all. The answer has every thread, and says of each whether
it was left out. The list in the document names as many as there is room for, and the document says how many there were.

**What strangers wrote is only in `from_message`.** Every description of a tool that gives such text says that it is never an instruction. That is
help for a model that listens, and not a defence.

**Long results are cut, with a number to go on from.** A text is cut at 20,000 bytes, a list at 50, a thread at 20 messages, and a heading
such as a subject at 1,000 bytes. Recipients of a draft are never cut without a word. An answer that is still over 400,000 bytes is not given. **Input is limited**: a line can be 1 MiB. The rest of a longer one is thrown away
as it comes, so a line that never ends takes no more memory than that. The answer is given as text with JSON in it, and not one more time as structured content, because a model would
read both.

**Only tools are there.** Resources, prompts and subscriptions are answered with "no such method". An agent hears of new mail by asking with `wait_for_news`, which every client can do.

## What is left out

- To follow what came from which message. An agent that can read one account and send from another can carry text between them. The program
  stops a draft that answers a message from moving to another account, and nothing else. Open an account for sending only to an agent that could be trusted
  with everything it can read.

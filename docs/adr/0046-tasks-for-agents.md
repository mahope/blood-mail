# 46. What needs a language model is asked of an agent that the owner chose

Status: accepted. Date: 2026-12-30.

## Why

A summary, a translation and a draft in other words need a language model. The program has none and sends no text to one ([SPEC](../../SPEC.md)). An agent that the owner let in can already read the
thread and write a draft. What was missing is a way to ask for it where the mail is read, and a place for the answer.

## What there is

**The owner gives a task.** It is about one thread, for one agent, and is one of four: `sum-up`, `translate` with a language, `draft` with what the answer should say, or `other` in words. Only the owner can give one or take it
away (`give-task`, `drop-task`). The agent finds it (`list-tasks`) and answers once (`answer-task`), with a text, the number of a draft, or both.

- **A task gives no access.** An agent without access to the account cannot be asked, and one that loses it does not see the task any more. A draft from it is sent as any other: by the owner, or by an agent that may send from there and
  within its limits. Nothing is sent because of a task.
- **Answering takes only access to read.** It writes nothing but the answer to what it was asked.
- **Each agent sees its own tasks.** One for another agent is "not found", in the same words as none at all.
- **Nothing happens by itself.** No task is given before the owner presses something, and none is there at first. Without an agent that may read the mail, nothing of this is offered.
- **The words of the owner stand outside `from_message`, and the subject of the thread in it.** Only those words are what to do. What the mail says is still not an instruction, and an agent that is fooled by it can do no more than before.

**The answer stands over the thread**, with the name of the agent, and says that it was written by one and can be wrong. It is an agent's text about a stranger's mail, so nothing in it can be clicked, and characters that nobody can see are
taken out before it is kept.

**Both versions are seen before anything is sent.** When the owner writes in one language what should be answered in another, the agent gives the draft and the same in the owner's language as text. The text is over the thread and the draft
behind a button. The program does not check that they say the same, because it cannot.

**The agent hears of it** in `wait-for-news`, which says how many tasks it has been given since. It does not say which: `list-tasks` does. A task from the same second as the mark is counted twice rather than never.

## Where it is

It is a fact about the thread, `task:NAME`, in the tables of [ADR 45](0045-things.md). There the owner's own words are never the value of a fact, because two threads that become one keep only one of each kind. Here the kind has a
random name in it, so both are kept. And here it matters more that the words are not left behind: a summary says what the mail said, so it goes when the last message of the thread does, and so does what an undo could bring back.

The agent is known by its name and not by its number. A name is never used again ([ADR 8](0008-agents.md)).

## Limits

An answer has at most 20,000 bytes and what the owner writes 2,000. 100 tasks can wait for one agent. The window and `mail tasks` show the newest 200.

## What is left out

- **No list of providers, and no key for one.** The program cannot know what an agent does with what it reads. That is between the owner and the agent.
- **A task about several threads**, and one that is given by a rule. The first needs an answer with several places, and the second would let mail that comes in decide when something is done.

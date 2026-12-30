# 30. Rules, people whose mail is not wanted, spam, and the answer while the owner is away

## Context

The owner wants mail from somebody out of the way, and wants some mail sorted without doing it by hand. Most accounts here are read-only, so their
servers cannot do it. A rule that finds too much can hide what matters, and nobody notices.

## Decision

- A rule finds mail with the words of a search, and one function answers for both (`ids_between`): for a message that has just come it is asked about that
  message alone. So what the trial shows on old mail is what is done to new mail.
- A rule is off until it was tried on the mail that is here. One that finds or does something else than before is off again. Dates, accounts and what is
  read cannot be in a rule, because they are different later.
- A rule is for what comes to its server after it was switched on. What was there before is changed only by `run-rule`, which is one change to undo.
- It is done in the same transaction that adds the message, so a message is never seen where it should not be. A rule that goes wrong is left out, and
  the message comes all the same.
- Mail of a blocked address goes to the spam folder. The whole address has to fit. Nobody can block an address of their own.
- Where the server cannot do it, because the account is read-only or has no such folder, the thread is *set aside*: it is out of the inbox on this device
  alone, and has a list of its own. It is so only when everything that the thread has in the inbox is from those who are blocked or fits the rule. As soon
  as somebody else writes in it, it is back.
- A rule that forwards writes a draft and says so. It leaves when the owner sends it and never before. At most 20 of those wait at a time, and an account that is
  read-only has none.
- Only the owner makes rules. One that an agent had made would go on after the agent was stopped.
- They are things of the owner ([ADR 28](0028-things.md)), so the format of the store is the same. The rules are done by `rules` in the audit log, which has no address
  and no words of theirs.

### Spam

- What is spam is learned on this device from its own mail, by counting words, and nothing that anybody else has made comes with the program. What is in the folder for spam or was
  called spam by the owner is spam. What the owner has read and left elsewhere is not. What this has taken for spam is never learned from.
- **It is off until it was measured.** One message in four is judged by what was learned from the others, and only the numbers are shown: how much spam it knew, and how much other
  mail it took for spam. It can be switched on after 40 messages that are spam and 100 that are not, with at most 1 mistake in 200 and at least half of the spam found.
- When it learns again and has become worse than that, it is off again. It never learns or switches itself on by itself.
- Mail from somebody whom the owner has written to, and answers to the owner, are never taken. What is taken goes to the folder for spam, or is set aside where the account only reads,
  and can be undone.

### The answer while the owner is away

- **The mail server gives it, and never this program.** One that this program sent would stop when the computer sleeps, and could answer lists and other machines for ever.
  Servers have solved that, and decide who gets it and how often.
- It is there when the server offers it over JMAP (`VacationResponse`, RFC 8621), and only for an account that may send. It is off from the start, and nothing is said to the
  server before the owner has written an answer. To an account that is read-only nothing is said, also not to end one.
- What the owner wants is kept here first, and the server is told when the two are different. A refusal is shown and not repeated.
- **With IMAP it is not there.** Such servers have Sieve for it, on another port and with one script at a time. To begin an answer there would end the filters that the owner has on
  the server, without a word. So the settings of the mail provider are the place for it.

## Consequences

A rule works while this program runs, and not on a phone that asks the server itself. To mark as read, put a star on or label needs an account that can be
changed. What is set aside is still in the inbox at the server, and for others who look there.

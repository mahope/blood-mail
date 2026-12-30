# 30. Rules, and people whose mail is not wanted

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

## Consequences

A rule works while this program runs, and not on a phone that asks the server itself. To mark as read, put a star on or label needs an account that can be
changed. What is set aside is still in the inbox at the server, and for others who look there.

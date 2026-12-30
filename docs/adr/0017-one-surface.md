# 17. The window is one surface, and what waits for an answer is first

Date: 2026-12-25. Status: accepted, not built yet.

## Context

The first window has a column of places at the left, a list, and a message. Five invented people with different habits did a day's work in it: find
what needs them, answer two questions in one message, get an archived message back, say yes or no to an agent, and find a word and come back.
They lost time at the same places. Nothing said what waits for an answer. The message was hidden while it was answered. The places took a fifth of a small
window and were seldom used. It was hard to see how to stop an agent.

Three designs were made on the same mail, each with a structure of its own: places at the side, a day in order, and one surface. They were given points for the same five
tasks, up to 125, and the best parts of all three were put in the third.

## Decisions

**One surface.** The names of what is open are in one line, each above its column. Places are a sheet that opens on a click or a key. The space goes to
the mail.

**The answer stands beside the message.** Both are seen, from a window of 1000 points. In a smaller one the answer is under it, with the lines that ask
still in sight. Since 2026-12-30 the first is so. In a smaller window the answer still takes the place of the message.

**What waits for an answer is first in the list**, with the words that ask. It is a rule in ordinary code that can be read, and not a model. `W` corrects it. It
is shown only when it is right often enough on real mail, and the measure is in [window.md](../window.md).

**Typing is never a shortcut while an answer is open.** In the prototype, a click in the message and then "the rest" turned the theme dark, archived the message
and opened another answer. This is a rule of the program and not of the look, and it is tested with real keys.

**Undo belongs to the sentence beside it, and Stop holds back what is on its way.** Both were wrong in the first prototype, and no picture showed it.

**Who a message is from, and its signature, are chosen in the message.** The signature follows the address.

**Everything has a number.** Sizes, colours, times and widths are in window.md, so that a test can check them.

## How it was judged

A judge who had not made it tried it with keys and pointer. The first round gave 100 of 125, and five faults in what it does. With those mended it got 108, and
no task under 4 of 5 for anybody. The goal was 110. The people are made up and the points are an estimate, so this says which design is better, and not that it is
good. What people do with it decides that.

## What is left out

- Short forms of the names of accounts in a narrow list. Nobody could guess them.
- A model that decides what is important. Agents can move threads in and out, within what they are allowed.
- Colours for accounts in the list. The name says it, and colour is kept for what was found, links and the cursor.
- Themes and densities to choose from. They come later, on top of the same sizes.

# The window

What the window looks like, how it behaves, and the sizes it is built from. Why it is so is in [ADR 17](adr/0017-one-surface.md). A
[prototype](../spikes/window) shows it in a browser, with the same invented mail as the pictures. Where the two differ, this page is right.

The window that is released does not look like this yet. This page is what it is built from.

## One surface

One line at the top has the names of everything that is open, each above its own column. Under it are the list, the thread and the answer, as
many as there is room for. There is no column at the side with places: a click on the name of where you are, `Ctrl+K`, or an arrow down
from the name shows them all, with the number of unread for each. Writing part of a name finds it.

- Opening a thread moves the list aside. It stays there, on the same line.
- An answer comes beside the thread, so the message can be read while it is answered. In a narrow window it comes under it.
- The names in the line are also the way back. `Esc` goes one step back, to the same line and the same place in the list.
- **Agents** and **Stop** are at the same place in every state, also in the middle of a draft. Without an agent the window never
  says the word, except in the settings.
- **The line between the list and the thread can be dragged** within the 7 points around it. The list can also be left out. Both are remembered.
- **Tabs are a row of 36 under the list and the thread**, and only there when something is kept in one. When they do not all fit, the row follows the open one.
- **Back and forward** go between what was seen, also in another folder. A tab and a step back both find a message that was moved since.

## What the list says

1. **Waiting for you**: a person wrote to the owner, not to a list, in the last 14 days, has not been answered, and asks for something. The
   line shows the words that ask. Five at most, then "19 more". What an agent asks for is first. `W` moves a thread in or out, with undo, and
   goes before the rule.
2. **Today**, **Yesterday**, **Last 7 days**, and months after that, in order of time.

`Y` is all of a morning on one page: who waits, what comes back or leaves today, and mail with a time in it. In the morning it has a dot and no number, until it was
looked at. A thread in two accounts is one line in the list of all inboxes.

A question mark is one sign that something is asked for. "I suggest", "let me know", "please send" and the same in Danish, with and without a question
mark, are others. The words are lists, one for each language, as those about a file are ([ADR 16](adr/0016-check-before-sending.md)). A mailing
list is known by the head of the message and never by its name. When a message asks for several things, the first that is not a courtesy is shown: not
"Any questions?". Something about today goes before the rest.

**When the rule is good enough.** Counted on 200 messages that people really got: at most 1 of 5 that are shown is wrong, and at most 1 of 10 is missing. Until
then the group is not shown, and the list is in order of time alone.

**Your way.** A line for each message, groups by sender, subject, size or files, what was archived kept faint for a week, and up to three lines of
each message are choices, not the usual. So are hours for mail: between them the inbox is a page with the next hour and one button, "Show mail now".
It is not a lock. Search, folders of other kinds and the daemon work as always, and nothing is said of numbers meanwhile.

People are in full weight while unread. What machines send is quieter, and never bold. `P` shows only people, and says how many are hidden.

## A message and its answer

- The newest message is open, older ones are one line each, and more than four of them are folded into "23 earlier".
- **What is asked for is marked** in the message, with a tone and a line in the margin, while it is waiting. Only the words that ask.
- **An answer goes to the message that is chosen**, and so do a copy and `U`. With more than one unfolded, the chosen one has a tone behind its first line, and
  the row above the thread says "Reply to Ida". A click in a message chooses it, and so do unfolding it, Tab to its first line, and the arrows to the left and right.
  Each message has its own Reply under it.
- **A name that is another address is not shown** in the list or over the message. The address that it came from is.
- What Reply leaves out is said: "Rasmus Fisher does not get this. Include Rasmus".
- **What is typed while an answer is open goes to the answer**, wherever the last click was. Only keys with Ctrl, and Esc, do something else. Marking
  text in the message and copying it still works.
- **An answer belongs to its message.** Going to another message, or archiving this one, closes the answer and keeps it. `D` brings it back.
- No text is ever lost. A draft that gives way to another is among the drafts, and every line there can be opened.
- `C` is always a new and empty message. It goes from the account that is open, or else from the address used last.
- An answer without a word in it is asked about once before it is sent, as other slips are.
- **A PDF opens where the message was**, with a click on it. Esc goes back to the message. "Open outside" is always there, also when the page cannot be drawn.
- **Who signed a message stands between its first lines and its text**, in one sentence. A signature is grey only when it fits and somebody vouches for the key.
  Otherwise it has the colour of the text. There is no lock and no green tick: those say more than is known.
- An encrypted message has the button "Open with your key" there. What it opens goes away with the thread.

### From, and the signature

- **From** is a line of its own, first of all: the account, the address and an arrow. A click, `Ctrl+Shift+F`, or Tab and Enter opens a list right under
  it: address, account and signature, the last five used first and then all the others. Writing finds in all three.
- **The signature** stands under the text as it will be sent, with its table, logo and colours. In the dark theme it is on a white card.
- "Signature: Studio" with an arrow, or `Ctrl+Shift+S`, opens the list of signatures with their first words, then "None", "Write or change" and "Always use
  this for" the address. A choice is for this message only, and that is said.
- **Another From brings its own signature**, and says so: "Signature now: Rowing club", until something is typed.
- In a low or narrow window, From and Signature share one line of 28 above To, and the lists open upwards, so that Send and three lines of
  the text can be seen.

## Agents

- A request shows the one who gets it, the reason and the whole text, before yes or no. What an agent claims is told apart from what
  the program knows.
- **Stop holds back everything that an agent has written**, also what was approved and is on its way. That is a request again. What the owner has written goes on,
  and the line says so. If something had just left, the line says that too.
- Stopping twice does not start them again. Starting is a choice of its own.
- "No" takes one letter only while the request itself is in use, not after a click somewhere else.
- A reason is written under the bar, over the message, so that the message can be read meanwhile. `Esc` takes the field away and not the request.
- To correct a request opens it where drafts are written. It is the owner's from then on, and closing it sends nothing.
- Making an agent and what it can reach are in the settings. The token is never shown, only what to copy for the program that is the agent.

## Rules, feeds and the time away

- "Block sender" is in the menu of a message. Rules are made from a search in the settings under **Rules and blocked**, where "On" is there only after "Try".
- **Set aside** is a place under the others, and only when something is there. A folder of a feed is under it, with its unread articles.
- "Answer while you are away" is a row under an account whose server offers it. It says that the server has not heard yet, or would not, until it has.
- The server of an account in the settings says how full the mailbox is, when it tells.

## Undo, and what is on its way

The foot of the window says what was done, with a button for undo, for ten seconds and as long as the pointer is on it. A message on its way has a
place of its own beside it, with its own ten seconds. **Undo belongs to the sentence it stands beside.** `Z` stands only at the newest.

## Search

The line says that this is a search, and for what. "Close Esc" stands beside the words, also when something that was found is open. It goes back to the place,
the line and the message that the search was begun from. What was found in the archive says so, and `E` puts it back.

What can be done comes first, then folders, then what is offered, then mail. A folder that is found only by the name of its account comes after the mail,
so `Enter` after "bo" opens a message, and not the inbox of the account "Boat shop".

A name of more than one word is read as one person: "clara h", "from:clara h". The one who is taken stands in the place of all of it. After `from:` only those who
have written are offered, and after `to:` only those the owner has written to.

These words find something in the palette, or an honest sentence: delete, trash, spam, cc, mark, settings, account, bigger, help.

## Sizes

All sizes are in points at 100 %. `Ctrl` with `+` and `-` scales everything in the window, from 90 to 130 %, and `Ctrl+0` goes back to what the system has. Widths are counted in scaled points.

- **Edges**: text 48 from the left edge of its column and 32 from the right. In the margin: the bar of the chosen line at 8 (3 by 24), the box at 13 (14), the
  dot at 34 (6). Names, titles, buttons and text share the edge at 48.
- **Heights**: the line at the top 64, with a hairline and a bar of 2 under the level in use. A line in the list and the name of a group 40. The row of actions 56, and 48 when it
  is at the bottom of an answer. An older message and an agent 44. A field 40, a button 32, a small button 28. A line in the sheet 32. The foot 56.
- **Corners**: 6 on lines and buttons, 3 on the tone behind what is asked for. The fill of a line goes 8 past the sides, and leaves 1 above and below.
- **A line in the list**: sender 136, or 176 from a width of 800. Subject. The start of the text 12 after it. File. Account 88. Time 44.
- **The account in a narrow list**: with less than 600, it is shown only at the chosen line and the one under the pointer, in full. No short forms.
  A line that is waiting shows the question instead of the subject when there is no room for both.
- **Lists under From and Signature**: 584 wide and 12 outside the text on both sides, at most 376 high, edge 1, corner 8. Search field 40, lines 32, names of groups 28. Account 104,
  signature 96.
- **The text field** is at least 140 high, or 84 in a small window.

The window opens as large as it was when it was closed. On Windows and a Mac it is also where it was, on the same screen, unless that screen is gone.

### How many columns

| Width | What is seen |
|---|---|
| Under 940, or 1000 with an answer | One. An answer is at the bottom of the thread, at most half of the window, with a line above it |
| Up to 1440 | Two. List and thread: the thread has 56 %, 500 to 720. Thread and answer: half each, at most 720 |
| From 1440 | Three. The list 28.5 % (440 to 640), the answer 33 % (500 to 720), the thread the rest, at most 720 |

The list has at least 440, and the thread and the answer 500. The list alone fills the window up to 2080.

When there is too little room, long names of keys go first, then all names of keys, and then the row of actions takes two lines. In the line at the
top: names of keys, "Back" instead of the name, Search, Write. Agents and Stop never go.

## Colours

| | Light | Dark | Contrast on the surface and on a chosen line (light; dark) |
|---|---|---|---|
| Surface | `#fdfcfd` | `#19171b` | |
| Text | `#1b171c` | `#f0edf1` | 17.3 and 15.1; 15.3 and 12.8 |
| Text 2: start of the text, names behind | `#4d474f` | `#c0bac2` | 8.8 and 7.7; 9.4 and 7.8 |
| Text 3: time, keys, labels | `#686169` | `#9d969f` | 5.9 and 5.1; 6.2 and 5.2 |
| Edge of a button and a box | `#8a828c` | `#7a737d` | 3.6 and 3.2; 3.9 and 3.2 |
| Plum: words that were found, links, cursor, marked text | `#8b1e4b` | `#f3a3c4` | 8.6 and 7.5; 9.2 and 7.7 |
| Hairline, chosen, under the pointer | `#e2dee3` `#efecf0` `#f7f5f8` | `#332f36` `#2a262d` `#211e23` | they never carry anything alone |
| On a filled button: text, key | `#fdfcfd` `#cfc9d1` | `#19171b` `#463f49` | the key 10.9; 8.7 |

A filled button has the colour of the text. The shadow of a sheet is 0 12 32, the text colour at 14 %, or black at 50 % in the dark. What is behind a sheet is dimmed
with the surface at 60 %. Chosen is a fill and a bar in the margin: in the text colour at the level in use, and in the edge colour elsewhere.

## Type

Instrument Sans, 400 and 600.

| Size and line | For |
|---|---|
| 13 / 20 | time, account, keys, names of groups, who a message is to |
| 15 / 20 | lines, buttons, fields. A quote has 15 / 24 |
| 17 / 28 | reading and writing, at most 680 wide, 12 between paragraphs |
| 24 / 28 | the line at the top. Letters -0.018 em, words 0.05 em |

Times have figures of one width, and end at the right edge.

## Language

English, and Danish when it is chosen ([ADR 43](adr/0043-languages.md)). Danish is often longer, so nothing gets a width that only its English fits: a row of buttons goes on to another line, and a
name in a line is cut with `…` after what stands beside it has had its room. The tests draw every page in both.

## Motion

Only place and transparency change, on the curve `cubic-bezier(.2,.8,.2,1)`. Fading is linear.

| What | ms |
|---|---|
| Columns, names and the bar, together | 210 |
| Lines that close a gap | 180 |
| A line that moves more than 120, to another group: it fades in at its new place and never flies past others | 120 |
| Foot, sheets, fading | 120 |
| The choice moved with keys, and everything when the system asks for less motion | 0 |

- The widths are final from the first picture, so nothing is broken into lines anew on the way.
- A key in the middle of a movement works at once.
- The line that goes is gone before the next one takes its place, so two texts are never on top of each other.

## What it gives up

- Unread for each account is seen in the sheet and not all the time: one click or `Ctrl+K`.
- With 1280, the list is away while something is answered. `Esc` brings it back on the same line.
- With larger text and narrow lists, subjects are cut short early.

## Not tried yet

The movements at full speed on a real screen, the rule for "Waiting for you" on real mail, and a screen reader. The points and the counts behind this
page are from invented mail in a browser, judged by people we made up.

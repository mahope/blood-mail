# 10. What is written is kept as Markdown, and shown as what the parser read

Date: 2026-12-24. Status: accepted. What it says about signatures was changed by [ADR 14](0014-signatures.md).

## Context

A draft was plain text with Markdown marks, and only the one who got the mail saw what the marks became. The owner wants to
see it while writing. Drafts are also written by the command line and by agents, so what is stored has to stay a text that
anybody can write. The fault to avoid is two readers of that text, one for the screen and one for the mail, that disagree.

## Decisions

**Markdown stays what is stored.** Drafts, undo in the store, the command line, agents and the daemon are as they were.

**There is one parser, `compose.read`, and what it gives is the text.** It makes a list of lines. Each has its letters
without any marks, which stretches of them are bold, slanted, code or a link, and what the line is: ordinary, a heading, a point,
code, or a line across, how deep it is in lists, and how deep in quotes. Four things are made from these lines, and nothing else
reads a mark:

| Made by | What |
|---|---|
| `compose.html` | The HTML version |
| `compose.plain` | The text version, without marks |
| `compose.markdown` | What is stored |
| `editor` | The screen |

**The editor has the lines, and not the marks.** The first proposal was a layer over the Markdown that knows which bytes are
marks and hides them. Then a caret can stand on either side of a mark that nobody sees, a letter that is deleted can leave half a
mark behind, and each key has to be right at each hidden mark. In the lines there are no marks, so there is no such place.
One arrow is one letter, always. Nothing is hidden, so nothing is shown faintly either.

**What was changed is written as Markdown and read again before it is shown.** So what is on the screen has always been through the
parser, and if the writer and the parser ever disagreed, the owner would see it, and not the one who gets the mail. Only the
lines that changed are read. A test makes random changes and compares with reading everything.

**A letter that is typed is that letter.** A typed `*` is stored as `\*` where it would be a mark. Only `- `, `1. `, `> `, `# ` and three
backticks at the start of a line, and `---` before `Enter`, become something. That is a change of its own, so `Backspace` or
undo right after takes back only that, and the letters stay.

**A blank line is a line.** It is lower than the others, as high as the space between two paragraphs is when a message is read, and the caret
can stand in it. So a text looks the same while it is written, and each `Enter` does one thing that can be seen.

**A space takes what is on both sides of it.** Markdown cannot end bold with a space, so a space is bold only between two bold
words. The editor remembers what the next letter will be, so writing several bold words works as expected.

**What is pasted is letters.** `ui` 0.0.21 gives only text from the clipboard, on every system, so formatting from a web page is lost
before we see it. Marks in a pasted text are not used either: `__init__` in a piece of code is not a bold word. What was copied
from the editor keeps its formatting when it is pasted there again. `Ctrl+Shift+V` leaves that out too. An address pasted on chosen
text makes a link of it. Everything pasted goes through `core.clean_text`, as mail does.

**`Ctrl+K` makes a link when text is chosen in the message**, and opens the palette otherwise. Without a choice there is nothing
to make a link of, so the two never compete. `Ctrl+Shift+K` and the button always ask, and write the address itself when no words are chosen.

**Colour and underline are written where the address of a link goes**: `[late](look:red)`, `[late](look:red,under)`. Markdown has no mark for them, and
this is still text that anybody can write. There are six colours with names, and no others. Struck text is `~~late~~`, also in the text version,
because without the marks it would say the opposite.

**The message that is quoted is never read as Markdown.** It is somebody else's text. Its marks stay as they are in both versions.
The line over it is in the language of that message: Danish when its own words are, and otherwise English. `core/trim.blood` knows both again.

**The HTML version has the layout of the message that is quoted.** It is what `safe.clean` leaves of it, so nothing in it runs or is fetched. A picture that came
with the message goes along as a part of the new one. Of a picture on another computer only its words are left, and never the address, so nobody can see that
the answer was read. When the HTML is over 2 MB or the pictures over 10 MB, the text is quoted in its place.

**One message can go as plain text.** Then there is no HTML version, and the formatting stays in the draft.

**Both versions are sent**, unless the owner chose plain text. Many programs show the lines of a text as they were broken on the way, so the HTML version is also
for messages without formatting. It says nothing about the size or the colour of ordinary text, so it follows the reader's own, also
dark. It names only a plain family of letters, because some programs else show a serif one. The greys in it are seen on both. The styles
are on each tag, because many programs take out everything else.

**A signature is not in the draft.** It belonged to the account here, and belongs to an address since [ADR 14](0014-signatures.md). It is put in when the message is shown and when it is sent, by the same
code, between the text and what is quoted. So it cannot be there twice, and it follows when the account of a draft is
changed. When the text already ends with it, because somebody wrote it by hand, it is left out. A new signature makes a new version of each
draft in the account, so a message is not sent with another one than was seen. In the window it is changed where it stands, under the
text. One message can be without it since ADR 14.

**What an agent asks to have sent is shown as Markdown, with its marks**, and with the signature under it. Then the address of
each link is seen before the owner says yes. The seal of a request is made of both versions, and a new signature makes the
agent ask again ([ADR 8](0008-agents.md)).

## What the parser knows, and what it does not

It knows paragraphs, three levels of headings, points and numbers in ten levels, quotes in ten levels, code, lines across, bold, italic, code in a
line, links to pages, to mail and to telephone numbers, addresses that stand by themselves, and pictures that come with the message. In four places
it is simpler than CommonMark:

- A quote is around a list, and not in one. A `>` in a point is a letter.
- A line that is not moved in is not part of the point above it.
- Bold and italic can overlap without being inside each other. HTML gets them in order.
- Headings of level four and more are of level three.

Tables are text. Two blocks of code right after each other become one, because nothing in the lines says where the first ended.

## What we learned

- **The editor could show something that could not be written.** A space at the end of bold letters was bold on the screen, and its
  marks came back as letters. The random test found it, because it reads what is stored and compares. Now a line is tidied before it is
  written, and what is shown is what was read back.
- **Our own change of the signature made the open draft old.** Each draft gets a new version, so the next save of the one that is open
  was refused and became a second draft. The window now takes over the new version when nobody else has written in between, also when the
  signature waits behind a save, or behind an answer that the store has not made yet.
- **Code at the end of a line is left with `Ctrl+E`**, as bold is with `Ctrl+B`. An arrow does not do it, because there is no place
  between the last letter of the code and what comes after it.
- **`Ctrl+Shift+7` is not the same key everywhere.** Windows gives the digit, and Linux the letter above it, which depends on the
  keyboard. The editor knows those of the most used ones, but `(` is above 8 on a Danish or German keyboard and above 9 on an American
  one, and nothing says which it is. It is read as 8. So on Linux with an American keyboard `Ctrl+Shift+9` makes points, and
  `Ctrl+Shift+0` a quote. `>` means a quote on every keyboard: there it is `Ctrl+Shift+.`. The button works everywhere.
- **Speed**, on a virtual machine with 6 cores that did other work too, in a text of 50,000 bytes. `bench keys` measures what the editor
  uses, with letters of a made-up width and without drawing, and fails when p95 is over 8 ms. With all kinds of formatting a key takes
  typically 0.2 ms, 0.4 to 0.5 ms at p95 and 1.1 at worst. If all of it is one paragraph, that is 4, 6 and 8 to 11 ms.
- **That a key is drawn within 8 ms is not proved.** The whole window was measured once by hand, and nothing here repeats that. It needed
  0.5 ms from the key to a picture that is ready to be drawn, on average of 2,000 keys. That machine has no graphics card. Drawn by the
  processor, a key is on the screen after 19 to 24 ms, and after 18 to 22 ms in a short text, so the length of the text hardly counts.
  With a graphics card it has not been measured.

## Drafts that begin from a message, and copies

Writing a message again and forwarding it as a file are made by `actions`, so the window, the command line and an agent do the same. Recipients are
taken only from a message that the owner sent, because those of another are written by a stranger. A file is the stored bytes, so nothing in it is
read as the owner's words. A copy of everything is a thing of the store, one for each account. It is put in a draft when the draft begins, or when
it gets another account, so that the owner always sees it before sending.

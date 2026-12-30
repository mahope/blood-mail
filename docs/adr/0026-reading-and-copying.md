# ADR 26: Three ways to read a message, and three to copy it

Status: accepted, 2026-12-30.

## Reading

A message can be shown in three ways, with buttons under it and `Shift+T`, which goes round:

| Way | What is shown |
|---|---|
| HTML | The message as its sender made it, made safe ([ADR 4](0004-safe-html.md)) |
| Markdown | Only what it says, with headings, lists, tables, quotes and links |
| Plain text | Its words and nothing else |

What is chosen for a message is remembered for its sender, in `mail.db.views` beside the store, on this device only. The settings say
what the rest begin with. Which message the key is about is decided by `app/meant.blood`, as for every other key.

**The Markdown way is drawn as HTML.** `core` writes the message as Markdown, `compose/page.blood` makes HTML of that, `safe.clean` cleans it like
any other, and it is laid out by the same code as every message in HTML. So links, the warning about a link that misleads, and dark and light are the
same, and there is only one thing to draw. No picture is in it. A picture that a sender wrote in Markdown is a link.

**Text is taken for Markdown only when it has something that nobody writes for another reason:** a link with words, words between `**`, code
between lines of backticks, a table with a line under its headings, or a heading that stands alone. A list, a `*`, a `_` in the name of a file
or a line of dashes is not enough. When in doubt it is ordinary text. The owner can still choose Markdown for it.

**Drawings and columns** in a text keep their spaces, and are shown in letters of one width. That is so when more than half of the lines in a paragraph,
and at least two, have columns that are far apart or are drawn with signs. What is under the line before a signature never is.

**A table in HTML** is a table in Markdown when it has header cells, or rows that are alike with a column of figures. Everything else is layout, and
becomes lines.

## Copying

The message or the thread is copied as Markdown, with its formatting, or as plain text. All three are made of the same Markdown, so they say the
same. With formatting, the clipboard has HTML and plain text, and the program it is put in takes the one that it knows. `M` and `Shift+M` copy in the
form that is chosen in the settings, which is Markdown at first.

- One message is copied without what it quotes at the end, unless the quoted text is shown. A message that is passed on keeps it.
- A thread has all its messages, from every folder, each text once. A message that answers one that is not here says so in the copy.
- Markdown that a sender wrote is copied as it was written, but for what could do harm where it is put: pictures become links, HTML becomes letters, and
  code that does not end does not take what is after it.

## What this does not do

- A sender who writes `*this*` and nothing else is not taken for one who writes Markdown.
- The phone has the text as before. It cannot turn between the three.
- Whether a missing message was ever sent to the owner is not known. The copy only says that it is not here.

# 4. HTML mail is written again from a list of what is allowed

Date: 2026-12-23. Status: accepted. Changed 2026-12-28: pictures behind something, `calc()`, `flex` and gradients are kept in a message. Changed 2026-12-30: the app shows a message as HTML, with an engine of its own, and can fetch its pictures.

## Context

"Show original" opens a message in the system's web view. The view is locked, but one of its layers relies on browser
arguments that may change at any time, and a frame alone was enough to have a name looked up without them (see the
[prototype](../../spikes/html)). A sanitiser must therefore remove what loads before the view sees it. The known
way past a sanitiser is a mutation: HTML that it reads in one way and a browser in another.

## Decisions

**A list of what is kept, never of what is removed.** It covers elements, attributes for each element, CSS
properties, and the form of each value. What nobody thought of is not on it. The lists are `shape_of`
(`safe/tree.blood`), `attrs_of` and `attr_value` (`safe/clean.blood`), `value_of` (`safe/values.blood`) and `values_of` (`safe/backdrop.blood`).

**Nothing is copied from the input.** The message is read into tokens as the HTML standard says, and a tree is built
that a browser has no reason to change: nothing that ends a `p` is inside one, no link is inside a link, and a table
holds only rows of cells. The tree is then written in one form. So the output means the same whoever reads it.
It is not the exact tree a browser would build from the broken input. That is harmless, because the browser never
sees the input. Two things are simpler: a stray word between two rows gets a cell where it is, instead of being moved
out in front of the table, and `</b>` around a paragraph closes the paragraph too.

**The same for CSS.** It is read into tokens, where escapes and comments are already gone, and each value is written
from the parts that were recognised. A value with anything else in it is left out as a whole.

**The output is one `style` element and one `div class="safe-mail"`.** Every selector begins with that class. Rules for
`body` and `html` become rules for the `div`. Classes and ids get `x-` in front, so no rule of the page around the
message is about them. The `div` always has `overflow:auto`, and a message cannot change that or its `display`, so
nothing is drawn outside it.

## What is kept

| | |
|---|---|
| Structure | Paragraphs, headings, lists, tables with all their parts, `div`, `center`, `blockquote`, `pre`, `hr`, `br`, and `article`, `section` and the like |
| Text | `a`, `b`, `i`, `u`, `font`, `span`, `code`, `sub`, `sup` and the like |
| Attributes | Sizes, alignment, colours, borders, `colspan`, `rowspan`, `class`, `id`, `style`, `title`, `alt`, `lang`, `dir`, and `role` when it says that a table is only layout |
| CSS | Colours, background colour, fonts by name, text, borders, sizes, margins and padding, lists, tables, `float`, `display` without grid, `overflow`, `opacity` |
| Layout, only in a message that is shown | `flex` in a row or a column with its sizes, distances and alignment, but never turned around. `calc()` with at most 4 numbers in a width, a height, a padding, a `gap`, a `flex-basis`, and the place and size of a picture behind something |
| Behind something, only in a message that is shown | `background`, `background-image`, and the attribute `background` of a table and its parts, with at most 4 layers: a picture under the same rules as any other, or a `linear-gradient()` of at most 16 colours. Where it is, how large, and whether it repeats |
| Selectors | Elements, classes, ids, `*`, the four combinators, `:hover`, `:link`, `:visited`, `:active`, `:first-child`, `:last-child` |
| `@media` | `screen` and `all`, with a smallest or largest width |
| Links | `https`, `http`, `mailto` and `tel`, with `rel="noreferrer noopener"` |
| Images | From the message itself (`cid:`), and PNG, JPEG, GIF and WebP inside the HTML, up to 2 million characters each and 8 million together. At most 500 behind something |

## What is not kept, and why

- **Everything that runs or asks:** scripts, `on…` attributes, frames, objects, forms and their fields, templates,
  `meta`, `base`, `link`, SVG and MathML. The words in a button or a form are kept, since they can matter.
- **Everything that loads by itself:** `url()` anywhere but behind something, `@import`, `@font-face`, `srcset`, `poster`,
  `ping`. A `background` with something in it that we do not know keeps only its colour. `image-set()`, `cross-fade()` and other
  gradients are not known.
- **What moves things out of their place:** `position` and all that belongs to it, `transform`, margins below zero, and what
  turns the boxes of `flex` around or gives them another order.
- **What changes over time or adds text:** animations, transitions, `content`, `::before`.
- **What hides a value:** `var()`, `env()`, `attr()`, and `calc()` with anything but numbers. Each product in it has exactly one
  length, as a browser wants it: what a browser throws away must not hide the size of a tracker. In a margin `calc()` is lost, since it can come to
  less than zero, and in the size of text too, since it could hide a word from the reader and not from us.
- **Selectors that read attributes** and functions such as `:has()` and `:not()`. They are how text is stolen with CSS.
- **Rules for dark mode.** The app decides, see below. `@media print` is left out as well.
- **Comments**, also those with content for one mail program only.
- **Control characters and the two marks that turn letters around** (U+202D and U+202E), which can make
  `gpj.exe` read as `exe.jpg`.

## What the app is told

**Links.** Each has the text, the address exactly as in the HTML, the host in ASCII, and whether it misleads. An address
is read as a browser reads it, then written in one form without the name in `name@host`. A link misleads when its text
has a host that is neither the real one, nor above or below it (`example.com` and `news.example.com`), when the address had
the form `name@host`, or when the host has letters from another alphabet that look like plain ones. `alt` counts as
text. The text is read in three ways, and one that misleads is enough: as it is seen, the same without `alt`, and with
everything that is hidden. `safe/sight.blood` says what is hidden:
`display`, `visibility`, `opacity`, `hidden`, and text of two pixels or less, on the element or around it.

Words with only an image, a cell or the edge of a box between them touch each other, and `safe/line.blood` reads them together.
A space or a new line where a box on the same line, a cell or something with `float` begins or ends is not seen, so it does not
part them. An image with `float` is out of the line, so what is around it is read as if it was not there. What is on lines of its own does: a paragraph, a heading, a list item, or a `span` with `display:block`. A table, or a
part of one, that is `inline` is on the line of the words around it.

Two parts that touch in the HTML can still be seen apart. We do not know how wide an image is, and an element with a `margin`,
`padding` or `border` at its side keeps a distance. So do those that a browser gives one of its own, such as a `blockquote`. So a host may begin at any of these places, and end at any of them. All such
hosts count, and one that is not the host of the link is enough. `dans` and `kebank.example` with an image between them are read as
`danskebank.example`, also when the link does lead to `kebank.example`, and `visit` and `danskebank.example` with a margin between
them are read as `danskebank.example`, also when the link leads to `visitdanskebank.example`. The words of an image are
the exception. They are read together with what is next to them only when that is not a host, since a logo beside an address is common.

Mail to more than one place has no host, so any host in its text is marked. We have no list of public suffixes, so `shop.example.com` as text for `news.example.com` is marked, and so is honest
mail that sends its links through a counter on another host. So are `Shipped.` and `Track` in two cells or with an image between
them, which are read as `shipped.track`, and `example.org` with an image and then `Buy`. A link with two such parts and no space is
rare, and we would rather mark it than miss a real one. The mark is a reason to show the address, not proof of fraud.

The mark can still be avoided, since we do not lay out the page. We do not see:

- what a rule in a `style` element hides, or puts on one line without `flex`,
- text that is transparent or in the colour of what is behind it, or a box with no size that cuts off what is in it,
- letters and spaces drawn on top of each other with `letter-spacing` or `word-spacing`, or lines with `line-height` or `height`,
- words that are seen apart in one that is written together, with a large `letter-spacing`, or on two lines with `wbr` in a narrow box,
- one line of a box with several: with `Hello`, a new line and `om` in an `inline-block` or a cell, `om` can be seen right after
  the `bank.example.c` in front of the box,
- a space between text that stands directly in something with `display:table` and a cell after it, which is not shown,
- words that are shown in another order than they are written, with `float`, `dir` or `direction`,
- the words of an image that is not shown, right beside a host: `alt=dans` and then `kebank.example`,
- what stands next to the link, outside it or in another link.

Nor is a Latin letter with a mark, such as `ạ`, taken for the plain one: in many
languages it is an ordinary letter. So the app must always be able to show the real address.

**Images on other computers.** In the HTML, number N is an `img` without an address, with `data-remote="N"`, the size it
asked for and its `alt`. The addresses are in a list. When the reader asks for images, `clean` is called again with
`pictures`, and number N has the address `remote:N`, which the app answers. The real address is never in the HTML.
A message can write such a number itself. It can then only point to its own images, or outside the list, where there is nothing.
We measured that a browser makes such a box only as large as its `alt` in a page with a doctype, so one rule of our own
comes first in the `style` element. It is limited to the message with `:where`, so every rule of the message still wins.

**Pictures behind something.** One on another computer has a number in the same list. In the HTML there is `none` in its place, so other layers
keep theirs, and `url('remote:N')` when the reader asks for images. An attribute with one is left out until then. One behind something that
is hidden in its own or an outer `style` is a tracker. In a rule with `:hover`, `:active` or `:visited`, or in an `@media` that asks for a width, one on another
computer is `none` also when the reader asks for images, and still has its number in the list. It would be fetched later, and tell the sender what the reader does. One behind a very small box is not taken for one, because the box can grow with what is
in it. A rule that is left out has no pictures.

**Boxes beside each other.** The space between two elements directly in one with `flex` is not shown, so in a link their words touch, as those of
two cells do. With `flex-direction:column` they are on lines of their own, but only when the column cannot wrap: with little height, one that can goes on
in a new column beside the first. A `flex-flow` with two directions is left out, as a browser does. We do not work out which elements a rule in a `style`
element is about. So when any rule in the message has `flex` in it, or says how such boxes stand, every link is also read as if each element in it was a box beside
the next. In such a message an honest link with `Shipped.` and `Track` in two elements is marked too.

**Trackers.** Images of two pixels or less, in any unit that the CSS reader keeps, with a width or height below one pixel, or hidden in their own or an outer `style`
are left out and counted. One hidden by a rule in a `style` element is not noticed, nor one with a size that is left out, such as `1q` or
`inherit`, or a `calc()` with a share in it. It is then only a box that
nobody sees, but it is fetched if the reader asks for images.

**Colours.** `has_own_colours` is true when the message sets any colour for text or background, or has a picture or a gradient behind something. Such a message must be
shown on white. Any other can follow the theme. It errs towards white: a reply where a program has written
`color:black` everywhere counts.

## How the app shows it

A message with HTML is shown as HTML in the window, and `Shift T` shows its text. There is no browser in the app. `engine` lays out and draws HTML and CSS. It is
made by others, in Blood, and the copy in this repository is what is built: `engine/OURS.md` says where it is from and what we changed. It can open no file and no
connection, and runs nothing. It gets only what `safe.page` has written, the pictures that came with the message or that the owner asked for, and the fonts of the
computer: when a message names another file as a font, nothing is read. A message without a font for its words is shown as text, because it would look empty.

`drawn` asks the engine for a message in the dots of the screen, as a browser does, so that lines and letters stand on whole dots where there are 1.2 dots to a point too.
It gives where the words, links and pictures stand, for clicks, marking and screen readers, and draws the message in pieces of 512 dots. The window asks for those that can
be seen and one more on each side, and lets go of those far away when all of them take more than 64 MB. When the room or the screen changes, what was
drawn stays until all that takes its place is there. A message without colours of its own has those of the window. A link opens in the browser of the system, and one that
misleads is shown first, with where it goes.

**Pictures on other computers** are fetched only when the owner says so, for one message with `Show pictures`, or for everything from a sender with `Always from`. That list
is in a file beside the store, on this device only. The sender's address is what the message says, so somebody who writes with that name gets the same. The daemon does it, with
the action `fetch-message-pictures`: only by `https`, without cookies or where they are asked from, never from an address in the local network, at most 60 pictures of 5 MiB and 24
MiB together. All are asked for at once, so that a sender cannot see how far somebody has read. They are in memory only, and `get-message-pictures` gives them. No agent has either.

**In the browser.** `Open in browser` writes the same HTML to one file beside the store that only this user can read, with a policy that allows no script and fetches nothing. It has the
pictures that came with the message, and never those on other computers. The next one takes its place. It has at most 48 MiB with its pictures: those that there is no room for
are left out, and the line at the bottom of the window says so.

## How it is asked for

The action `get-html` gives the HTML of one message, cleaned each time. Reading a message still gives its text and nothing else. The access and the
log are those of reading, nothing is marked as read, and nothing is kept in the store. The answer says when the message has no HTML, and when there
is too much of it to clean.

**What comes with it.** The links with the address of each, at most 1,000, how many more there are, and how many of them all are misleading. An
address that one link misleads about is marked in every link that goes there, and is in the list also when that link comes after the first 1,000. There is room
for 10,000 such addresses after them. When there are more, the rest are counted with the other links, and `cut` is set. How many pictures are on other computers, but not
their addresses. How many trackers were taken out. Whether something was cut, and whether it must be shown on white. What the sender wrote is inside
`from_message`, as everywhere else. `safe` calls a link misleading, and that word is beside the link it is about.

**Pictures in the message.** `cid:NAME` is the part of the same message with that Content-ID, when the sender calls it PNG, JPEG, GIF or WebP and its
first bytes say that it is one of them. Which one is said by the bytes. A message inside the message is not looked in. When several parts have the name, it
is the one in the closest `multipart/related` around the HTML. When there are two there as well, or the HTML is in several parts, none is given and it is
counted as missing: a guess could show another picture than the sender's own program does. At most 100 pictures and 16 MiB of them are given. The
bytes are only for a program that shows them, and come only when it asks with `pictures`. Others get the name, kind and size, and the number that `get-attachment` takes.

**HTML in several parts**, with text between them, is one page in their order. The text is escaped before it is cleaned with the rest.

**What an agent must know.** The HTML can hold words that a person does not see. So `read` gives the text, and HTML only when it is asked for. The message is cleaned again for each
part, since nothing of it is remembered: an agent can lose its access between two parts. So an agent gets at most the first 400,000 bytes, and `cut` says when there was
more. Each part has the addresses that the links beginning in it go to, each once, with the text of a link in the message that goes there. That link can be in another
part. All in the list that mislead are there, then others until there are 50, and how many more addresses the part has. Nothing is said of those, so they are not to be
taken for honest.

An older daemon answers that it does not know the action, in words that a newer program recognises. So the number of the protocol is the same.

## A page for an engine

`clean` writes HTML that is safe in any browser, and keeps the CSS that our own drawing knows. An engine that lays out pages by itself knows far more
CSS, and mail that is written today uses it. So `page` in `safe/page.blood` keeps most of CSS, and makes one promise instead of many: **every address in
what it writes is a number of ours.** `p/3` is picture 3, `f/0` is font 0 and `l/7` is link 7, and what they stand for is in lists beside the HTML.
Whoever shows the page gives it what the numbers stand for and nothing else, so nothing in the page can ask for more, whatever the CSS does.

- Nothing is copied. A sheet is read as rules and declarations, and what is on our lists of properties, functions and signs is written again. A value is read
  for the property that it is written for, and is written whole or not at all. There are no comments in what is written. So whoever reads it finds the rules that we judged.
- `attr()` and `@import` are left out, and so are most properties of a message's own (`--a`) with their `var()`, because they bring something to a place where
  it was not judged. Only one that is a colour and nothing else is kept, and only where a colour can stand: then dark mode works as it was written. A declaration that is
  left out does not hide the one before it. When the colour of the letters or of what is behind them is left out in a rule, both are, so that the words can still be read.
- A font can only be on the net, in the message, or in the HTML. No string that looks like a file or another computer is kept as a name, and in names `/`,
  `\` and `:` become `_`: whoever lays out the page may look for a font by any of them, and on Windows that alone would tell another computer who the owner is.
- Pictures on other computers are fetched only when the reader asks, and then all of them at once. If only those that are shown were fetched, `:hover` and
  `@media` would tell the sender what the reader does and how wide the window is.
- Scripts, forms, frames, `svg` and `math` are gone. At most 100 elements are open at one time, because an engine calls itself for each of them.
- Nothing can be made larger than a page by multiplying: there is no `scale()`, `matrix()`, `skew()` or `zoom`, a sum has at most 8 numbers, and at most 10 columns stand beside
  each other. Lengths in filters and shadows are kept to what can be seen. All CSS of a message together has at most 5,000 selectors and 400,000 words, in 4 MiB.
- What a link shows and where it leads is still judged by `clean`, which reads only the text. So rules bring no words. `content` can be a picture or a few signs, without full stops,
  colons and slashes. An item of a list can have a dot, a number or a letter, and no string and no name of a `@counter-style`. Nothing turns letters around. A page can still move the
  words of a link past each other. So the app asks `misleads` about the words as they were drawn, too. A font that came with the message can draw one letter as another, and no text
  tells that. Only the address of the link itself does. `cut` says when words were left out.
- A picture that is hidden has a number, because a rule can show it again on a phone. When there is no such rule, `unseen` has the number, and it is not
  fetched: then all it can do is tell the sender something.

## Limits

16 MiB in and out, 100 open elements, 100,000 elements, 100 attributes on one, 100 declarations in a rule,
5,000 selectors, 8,192 bytes in an address. Smaller ones are 20 classes on an element, 12 parts in a selector, 60 in a value,
3 `@media` inside each other, and 16 elements that are opened again. One that waits between the parts of a table to be opened counts as an element, and nothing is kept of a link that
is never opened. A message that is too large is refused, and the text version is still there. Beyond
the other limits the rest is left out, and what is there stays whole. `cut` tells the app when elements or images
were left out, but not when CSS or attributes were.

Every step reads forward only, and looking back goes no further than the 100 open elements.

## How it is checked

- A reader in the tests knows only the form the output may have, with a list of its own. It checks the 29 hostile mails
  of the prototype, our own hostile mails, random HTML and random bytes. Cleaning the output again must give the same bytes.
- Once, by hand: 6,125 results (all the mails and 6,000 random ones) were read by Chrome 159, with and without a doctype, and its
  tree written out. All were the same as ours, byte for byte. This is not in CI, because it needs a browser.
- The hosts in parts that touch are compared with those found the slow way, where every run of parts is read as a word by itself.
- Once, by hand: 48,000 random links with boxes, cells, floats, margins and images were drawn by Chrome 151, and the place of each letter
  was measured. 22,295 of them showed a host that is not the one of the link. All but one were marked. That one had two lines in
  a box, as in the list above.
  Later 36,000 more, with images that have `float`, and elements with a margin of the browser's own: 7,711 showed another host, and
  5 of those were not marked, all of kinds that are in the list.
- More than 140 kinds of input made to be slow. 10 MB of each took at most 1.5 seconds in a release build.

## What this does not do

- It has not been run in WebView2, WKWebView or WebKitGTK. The hostile set must be run there as well.
- It does not replace the layers of the view. Both are needed.
- Hosts are not normalised as fully as in a browser (no NFKC). The address is written in ASCII, so a link still goes
  where we say, but a rare one can lead nowhere. An address of a computer that is written in another way than `192.0.2.1`, for
  example as one number, is no link.
- A picture behind something that a rule hides at first and shows later can be fetched when it is shown. So the app must fetch all the images it was asked for at
  once, and not each when the view wants it. The step that shows HTML in the app must have a test of that.
- Hidden text is not removed. It is in the text version too, and is a question for what an agent is shown.

A message can still find a mistake in the code that decodes its pictures, places it or draws it, and that ends the program. So its number is in a small
file beside the store before its pictures are decoded, and until it has been seen in the window. One that is there at the next start is shown as text,
with a line that says why, and nobody looks at its pictures until the owner asks for its HTML. A phone
shows no HTML, and has only small pictures of files. There the number is in the file while such a picture is decoded, and a message that is there at the next start has none.
See `app/mark.blood`.

The window does not draw messages itself either. A process of the same program does it, without a window, a store or a connection, and the only files it reads are the
fonts. What it says is checked before it is used: how long it is, how many dots there are, and that it is about what was asked. The engine calls itself for each
element inside another, so it runs on a thread with 256 MB of stack, of which only what is used is taken. When it stops, takes more than 3 seconds to lay a message out or 1
second for a piece, or says something wrong, the message is shown as text, and that process is never asked again: the next message gets a new one. It has 1 GB of memory
at most, and ends when it asks for more. macOS has no such limit. Where the system starts no process, messages are shown as text. Starting a process cannot be called off,
so a window that closes waits 5 seconds for it at most, and then the program ends. The mail is saved before that. A program that ends like that does not start again by
itself, also when it was closed for a new version, which is put in place the next time it closes. See `app/apart.blood` and `drawn/desk.blood`.

A message that could not be drawn says so over its text, with `Try again`, and its HTML can still be chosen. Each message has the fonts to itself, and what was made of them:
a message can give an installed font another name or size, and the next one does not see that.

A picture with more than 24 million dots is not shown, and the pictures of one message have 200 million together at most. They are kept no finer than a message is shown,
with 50 million dots together. A line over the message says how many were left out. The process keeps three messages at most, and fewer when they have large pictures: one that
is asked for again is laid out again.

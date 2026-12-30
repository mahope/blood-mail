# Where this comes from

This folder is Kalka Engine, an engine for HTML and CSS written in Blood by others, from
<https://github.com/leyscore/kalka-engine-blood>, commit `322969d15b925710ff3be83d8fb5bfd85ef8f935`. It is under the [MIT license](LICENSE). What it
builds on has licenses of its own: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md), [licenses](licenses) and [avif/LICENSE-DAV1D](avif/LICENSE-DAV1D).

It is a copy, so that what we read is what we build. `engine`, `avif` and `pictures` can open no files and no connections (`caps: []`): whoever calls
gives the fonts and the pictures. Only `files`, which finds the fonts of a computer, reads files.

## What we changed

The first commit of this folder is the source as it was. Everything after that is ours:

- Left out: `shot` and `bench`, the command lines. They open the files that a page points at.
- A table does not hand on to what is in it that it was centred by `align` or `<center>`, as in browsers.
- `-apple-system` is a name that Windows does not know, so the next one in the list is used.
- A picture that cannot be shown takes no room when its `alt` is empty and it has no size, and one of a single point does not lift its line.
- On Windows the height of a line comes from the numbers in a font that Windows itself uses, as in browsers there.
- `Doc.prefer_dark` says that the reader prefers dark, for `prefers-color-scheme`.
- `Doc.dots` lays a page out for a screen with more than one dot to a pixel, with the rules that were there for `zoom`.
- `Doc.letters_drawn` counts the letters that there is no font for.
- `Doc.leaves` gives what is in the page in the order it was written.
- The names that Android has for its fonts. A family that it does not have, such as `Inter`, is passed over for the next in the list.
- `Doc.nearest` and `TextRun.node` say where a piece of text comes from.
- Numbers that are larger than anything that is drawn are made smaller before they become whole numbers, a blur is never wider than in Chromium, and
  a name in a font that ends in the middle of a sign is read.
- What is inside something that is only measured is answered from memory too, so columns in columns do not take twice as long for each.
- Columns stand in at most four others with columns, and the lists of signs in a font are read once, also when they say the same again.
- `Doc.plain_pictures` gives an image that cannot be shown a plain place of its size with its text, and nothing where it is very small.
- What comes out of a sum has a limit as a length written by itself has. A blur keeps its limit when the page is made larger, a surface has at most
  100 million points, a line has at most 20,000 dots or dashes, and there are at most 1,000 columns.
- A selector is tried as in Servo: what failed says whether another brother, another one further out or nothing can still help. `~` goes once back through
  the brothers. All selectors of a page together, and what they find for each element, have `MOST_STEPS`, and `Doc.gave_up` says when that was too little.
- A picture is kept no finer than a page is shown, and all those of a page together have `MOST_KEPT` dots. One that there is no room for is not shown.
  `Doc.dots_kept` says how many there are.
- `Doc.text_runs` and `Doc.seen_of` leave out what a box with `overflow` hides, so that nothing is clicked or copied that cannot be seen.

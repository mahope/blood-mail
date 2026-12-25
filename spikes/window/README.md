# One surface

A prototype of the window in one HTML file, to find out how it should be put together before it is built in Blood. Open `index.html` in a browser; it
needs nothing else, apart from the fonts in `app/fonts`. All mail in it is invented.

What was decided is in [ADR 17](../../docs/adr/0017-one-surface.md), and every size, colour and movement in [docs/window.md](../../docs/window.md). Where they
differ from the prototype, they are right.

## What to try

| Key | What it does |
|---|---|
| Arrows, `Enter`, `Esc` | Choose, open, one step back |
| `R`, `Ctrl+Enter` | Answer beside the message, and send |
| `E`, `Z` | Archive, undo |
| `W` | Move a thread to or from "Waiting for you" |
| `P` | Only people |
| `/` | Search |
| `Ctrl+K` | Places and commands |
| `Ctrl+Shift+F`, `Ctrl+Shift+S` | From and signature, while writing |

Make the window narrower than 940 points, and wider than 1440, to see one and three columns.

## What it does not show

- Nothing is sent, saved or fetched. Some of the commands only say what they would do.
- What asks for an answer is found by a short list of English words, enough for the mail in the file. The rule in the program has to be counted on real
  mail first.
- Speed. A browser with a few dozen messages says nothing about 100,000.
- How it is with a screen reader.

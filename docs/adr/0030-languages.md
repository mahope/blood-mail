# 30. The language of the window

Status: accepted. Date: 2026-12-30.

## Why

The window was only in English. It should be in Danish for somebody who wants that, and nobody should be given another language than the one they had without asking for it.

## What was decided

- **English is what a new window has, and the language is a choice** in the settings under Appearance. The language of the system is not looked at. Each language is called
  what it calls itself, so that it is found by somebody who cannot read the other one.
- **The texts stand in English in the code**, inside `tr`, or `fill` when something is put in them. The Danish is a list beside them, `app/danish.blood`. So the code can be read as before, a text
  without Danish is shown in English and never as nothing, and tests of the window in English did not change.
- **What is put in a text is never looked up.** A folder called "Archive" keeps its name, and so do agents, accounts and files. Mail is shown as it was written.
- **What other parts say**, such as why something failed, comes as a whole sentence in English. The daemon and the command line do not know what language a window has, and an agent should read the same
  as before. The window compares it with a short list of forms (`TOLD`) and leaves alone what it does not know.
- **`scripts/texts.py` looks at every text in the code** and fails when one has no Danish, or has another number of places for names. It runs with the tests. What nobody reads is in `scripts/texts-not.txt`.
- **The settings and the palette find a thing by its name in both languages.** The words for a search (`from:`, `is:unread`) are the same in both, because they are also on the command line and in saved searches.
- **It is one of the choices of this device**, in the file that ends in `.choices`. Another device can have another language.
- **When it changes, the list and the open thread are asked for again**, because dates are made into words when they are fetched. Nothing has to be started again, and what was being written stays.

## What it gives up

- A language that comes after this one needs a list of its own, and one more look at the widths. `Tongue.or`, for one word in English that is two in Danish, is then a choice between more than two.
- The command line, the daemon and what an agent reads are in English.
- What Android itself shows, such as a notice about new mail, follows the language of the phone (`android/res/values-da`) and not the choice in the app, because it can be shown while the app is not running.

## Tried

Every page and form is drawn by tests in Danish at 640, 900 and 1280 points and on the phone with the largest text. They fail when a word of English is left, or when something has no room. It was not seen on a
real screen or with a screen reader, and nobody other than us has read the Danish.

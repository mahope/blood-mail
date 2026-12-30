# 26. What is marked is known by the place of each line, and copied from the message itself

Date: 2026-12-30. Status: accepted.

## Context

Words in a message are marked with the mouse, copied, and pasted in a document or another mail. `ui` can mark words only in fields. A message is
shown either as text or as HTML, and how the HTML is drawn may change.

## Decisions

**Marking knows only lines with a place.** `app/marking.blood` gets a list of lines, each with where it stands, its words and its letters, in the
order that they were written. `safe/placed.blood` is the form that whoever draws HTML gives it. So a table is marked cell by cell and not across two
columns, and another way of drawing needs no other marking.

**A message that is text is set in lines here.** `app/lines.blood` does what `ui` did before, with words that were measured in the window, some in each
turn. Until they are, and on a phone, the text is drawn as before. So is what is over 6000 lines in one thread, and that cannot be marked.

**The HTML that is copied comes from the message, not from what is seen.** The words are found again in the HTML that was made safe, and that part of it is
taken out with the tags around it. That keeps tables, lists, links and bold. Addresses of pictures are left out, so pasting fetches nothing. A line
that the window broke is one line again, and a link that was shown short is copied as all of its address.

**One menu for everything.** The right button, the menu key and `Shift+F10` open a menu of what is there. `app/subject.blood` alone says what is in it. What
an account does not allow is not in it.

## What is left out

- Text from right to left is marked by whole lines.
- Marking does not go from one message of a thread into the next.
- A screen reader hears a message as one text, and not paragraph by paragraph, once it is set in lines.
- On Linux only the words are copied, and a picture cannot be, because `ui` owns the clipboard there.

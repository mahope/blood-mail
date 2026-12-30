# 42. Letters from before Unicode

Status: accepted. Date: 2026-12-30.

## Why

Only UTF-8 and the sets of western Europe were read. Mail in Polish, Russian, Greek, Turkish, Chinese, Japanese or Korean, and mail in UTF-16, was
unreadable in the subject and in the text.

## What was decided

- **The Encoding Standard says how bytes are read,** as in every browser. `scripts/charset-tables.py` makes `core/charset_tables.blood` from its index
  files, which are under the BSD 3-Clause License in source code. No code or table is from another mail program.
- **A name that nobody knows is read as before:** as UTF-8 when it can be that, and else as Windows-1252. The same is so for bytes in a header that say nothing.
- **A known name is believed,** as the standard says, also when the bytes could be UTF-8. There are two exceptions, where the bytes show that the name is
  wrong and the mail would be unreadable. What is called UTF-16 and has no zero byte, is UTF-8 and has a space or a line break, is read as UTF-8. So is what is
  called ISO-2022-JP, has bytes from 128 on and is UTF-8. A short text in real UTF-16 without any ASCII could be taken for UTF-8, which is rare.
- **The other sets are not guessed at.** UTF-8 that is called KOI8-R or Big5 comes out wrong, as in a browser.
- **What cannot be read is `U+FFFD`,** and a byte that is a letter of ASCII by itself is never lost with it. Otherwise half a letter could hide a `<`.
- **UTF-16 that does not say which half comes first** is read the way that has zeros in the first half, as spaces and line breaks have.
- **What is noted when a message comes stays as it was:** the subject, the name, the start and the words for the search of mail that is here already
  are not noted again. Its text is read with these sets when it is shown.

## What it costs

- The program is about 250 KB larger.
- The rare Japanese letters of JIS X 0212, which take three bytes in EUC-JP, are not read. Neither are UTF-7, HZ and the Chinese and Korean forms of ISO 2022.

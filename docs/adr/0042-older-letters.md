# 42. Letters from before Unicode

Status: accepted. Date: 2026-12-30.

## Why

Only UTF-8 and the sets of western Europe were read. Mail in Polish, Russian, Greek, Turkish, Chinese, Japanese or Korean, and mail in UTF-16, was
unreadable in the subject and in the text. The subject, the name, the start and the words for the search are noted when a message comes, so what was
noted wrong stays wrong after an update.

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
- **Mail that is here already is read again in small parts,** the newest first, between the questions of the clients. Only a message that names one of
  these sets is noted again. The mail itself is never changed, no server hears of it, and it is not in the audit log, because nobody asked for it.
- **A message that goes wrong is passed over,** so that it does not keep the older ones from being read. Nobody is added to those there are to write to.
- **How far that has come is a row in `remains`,** so the format of the store is the same. A version on trial does not do it, and it waits while a
  copy of the mail is made.

## What it costs

- The program is about 250 KB larger.
- The rare Japanese letters of JIS X 0212, which take three bytes in EUC-JP, are not read. Neither are UTF-7, HZ and the Chinese and Korean forms of ISO 2022.
- All mail is looked through once after the update. In a store with several GB that takes some minutes, a small part at a time.

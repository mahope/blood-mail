# 52. Moving in from other programs

## What

`mail import` takes, besides `.eml` files: mbox files, the profile or mail folders of Thunderbird (and Apple Mail's `.mbox`
folders), and the data files of Outlook (`.pst`). The mail goes into an account on this device, in folders with the same names.
An account that has a server refuses it, so nothing that is moved in is ever sent to one.

## How

- A new package, `movein`, only reads. The rest is the `import` action, which now takes a folder.
- mbox files are read piece by piece, because they can be larger than the memory. A "From " line starts a message only after an empty
  line and before a header line. Messages that Thunderbird marks as deleted are left out.
- The `.pst` reader is our own, written from Microsoft's open specifications ([MS-PST], [MS-OXCMSG], [MS-OXRTFCP]). No code from
  other readers, which are mostly under licences that we do not take. It reads both the old and the new layout and both kinds of
  scrambling. It does not read the newest `.ost` files (4 KB pages, which the specification does not describe).
- A message with the headers that it came with keeps them. One without is written from its properties. It is written the same way
  each time, so moving in twice adds nothing.
- The files are as hostile as mail: every number is looked at before it is used, and depth, count and size have limits.

## What it costs

The same message in two folders is in the first one only, as `import` has always added each message once. Stars and categories of
Outlook and tags of Thunderbird are not carried over.

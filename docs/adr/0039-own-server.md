# 39. Large files go to the owner's own server, and the message gets a link

Status: accepted. Date: 2026-12-30.

## Why

A mail server takes messages up to some size, and a large file does not go. Other programs put such a file on their own servers. We have none, and will not have one, so the file
goes to a server that the owner has already.

## What there is

- **WebDAV, and nothing else.** A folder is made (`MKCOL`) and the file is put in it (`PUT`). Many servers that people run themselves can do that.
- **The owner gives two addresses**: the folder that files are put in, and the address under which the same folder is read without a password. WebDAV has no way to make a link for
  strangers, so the owner sets that up on the server. Both have to begin with `https://`, apart from the numbers of this computer.
- **Each file has a folder of its own** with 32 random letters and digits as its name. Whoever has the link has that one file, and cannot find another by guessing. The server still has to refuse to
  list the folder above, and that is for the owner to see to.
- **Nothing is uploaded without a yes to that one file**, with its name, its size and the server. No setting turns the question off. The yes is written in the log as `share-file`,
  without the name.
- **Only the owner.** An agent cannot set the server, see it or upload.
- **The password is in the vault**, for that address and that name, and not in the store. What is in the store is a thing with the two addresses and the name ([ADR 28](0028-things.md)).
- **The program that the owner sits at uploads**, not the daemon: it reads the file and the password, and nobody else gets either.
- **Nothing is taken away again.** The file stays on the server until the owner removes it there. So does the password file when the setting is undone.
- A redirect is not followed, the file is at most 100 MB and is held in memory while it is sent.

## What was not done

No expiry, no password on a link and no upload from a phone. A link cannot be taken back by the program.

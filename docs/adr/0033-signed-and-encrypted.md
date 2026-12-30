# 33. Mail that is signed or encrypted is read here, and what is opened is never written down

Date: 2026-12-30. Status: accepted.

## Context

Some mail is signed, so that one can see whether it was changed and who it is from. Some is encrypted, so that only the receiver can read it.
There are two ways, S/MIME (CMS, RFC 5652 and 8551) and OpenPGP (RFC 9580 and 4880, in mail by RFC 3156). Until now the program showed an
attachment that nobody could use. Blood has no library for either, and those that others use are in C or under a licence that we do not take.

## Decisions

**It is written here, from the standards** (`seal`). It uses no files, no network and no clock, and borrows hashes, curves and the checks of signatures from Blood's own
`std.crypto` and `tls`. What was not there is AES in other modes than those of TLS, OCB, the wrapping of keys, the files that keys come in, and RSA with a secret key.
No code of another project was used or looked at as a model. The examples in the tests were made with OpenSSL and GnuPG as programs, or stand in the standards.

**Who signed is said in one line above the text, in words.** A signature that fits is not enough: anybody can sign as anybody. So the line says whose the key says it is, and
whether somebody vouches for that. For S/MIME that is an authority that this system trusts, for the address that the mail is from. For OpenPGP
nobody does, and the line says that the key itself says so. "Signed by" is only said when the address in the certificate is that of the sender, and "signed by someone other
than the sender" otherwise. A key that came with the message proves nothing about who it is from.

**What can be forged does not count as signed.** SHA-1, MD5 and RSA under 2048 bits are said to be too weak. A certificate that is not for mail does not fit, and an authority between it and a root that may only make certificates for other things, such as sites, vouches for nobody.
A signature over a part of the message is said to be about that part. The subject, the date and the addresses are never covered, whatever the signature is.

**A message is opened when the owner asks, with a click or `Read --unseal`, and never by itself.** Only the owner can, no agent: the text of an encrypted message
is what its sender did not want a program to read. For agents the message stays closed.

**What is opened is not written down.** It is in the answer to that one question, and in the memory of the window until the owner leaves the thread. It is not in the
store, the search, the lists, the log or a copy for backup. An answer quotes nothing of it, because the answer leaves without encryption.

**All of it opens or nothing does.** Encryption without a check of its own lets somebody who holds a copy change it, and have the receiver's program send the text away
("EFAIL"). That needs a program that fetches something for a message. This one never does: only the text is shown, and no picture and no link is fetched for it.
OpenPGP without its check is refused. S/MIME often has none, so it is opened, and the line says that it could have been changed on its way. The whole
message has to be one encrypted part. A part of a message that is encrypted beside others is not opened.

**The owner's keys are in the vault, as one secret** ([ADR 23](0023-key-store.md)). They come from a file `.p12`, `.pfx` or one that OpenPGP exported, whose password is asked once
and wiped. Only the numbers that opening needs are kept, so a key here cannot sign. At most 12 files. They are read for each message that is opened and wiped after. No request
to the daemon can add, show or remove one: that is done in the vault by the command line and the window, as with passwords. They go in a copy for backup as
the passwords do, encrypted.

**There are limits before anything is worked out**: sizes, depth, the number of signers, certificates, receivers and packets, how often a password is stirred, and what
compressed text may grow to. In a thread the 25 newest signatures are looked at.

## What we looked for in our own code

We went through `seal`, what gives it bytes and what shows its answers. Nobody independent has.

- **A signature about something else than what is shown.** The bytes that are checked are cut from the message as it came, and the text that is shown is read from the same bytes.
  There is a test for a signed part with another beside it, and one with the signature of another message.
- **A name that looks like an address.** Names and addresses from certificates are cleaned as those in mail are, and are inside `from_message` for a program.
- **Which error is given.** When a key does not open a message with RSA padding of the first form, the answer is the same as for any other damage, and nobody outside hears it.
  Nothing is sent back to the sender, so an answer cannot be measured from elsewhere.
- **Time.** RSA with the secret key takes the same steps for every key (`seal/power.blood`). AES uses tables, so another program on the same computer could in
  theory learn something from the cache. Such a program, run by the same user, can also ask the vault.
- **Secrets that stay in memory.** Keys, passwords and what is unpacked on the way are wiped. The opened text is not, as other mail is not.

## What is not done

- Nothing is signed or encrypted here. An answer to an encrypted message leaves as other mail does.
- Whether a certificate was called back is not asked: that would tell its maker when the mail was read.
- The time that is used is the one the signer wrote. A certificate that has ended since was good then.
- Not read: OpenPGP inside the text of a message, its version 6, encryption with 3DES or RC2, keys on a card, and messages that are locked with a password.
- The text of a message that is inside its signature is shown when it is opened, and is not in the lists or the search.
- Keys of other people for OpenPGP are not kept, so of such a signature it is only said that the key is not here, unless the message brings it.

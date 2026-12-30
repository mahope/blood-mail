# libsodium

These are files from [libsodium](https://libsodium.org) 1.0.23, unchanged, under the ISC license in `LICENSE`. Only those that `share` needs are here, and
none in assembler. `share/share.c` calls them, `share/package.blood` says how they are built, and `scripts/sodium.sh` compares them with the release.

- File: `libsodium-1.0.23.tar.gz`, from `download.libsodium.org`, and the same from the project's releases on GitHub
- SHA-256: `7a43b97568d3a6b6dbfe1ccef8f13a7a0a04d8ec06499c0353014d5bfe47adf4`

On 2026-12-30 both signatures of the file were found to be right:

- Minisign, with the key `RWQf6LRCGA9i53mlYecO4IzT51TGPpvWucNSCh1CBM0QTaLn73Y7GFO3`, which the project's documentation had until 2026-12-10. It was checked
  with OpenSSL, over the file and over the comment, and a changed file was refused. Newer documentation has a key for Minisign 2, which was not checked.
- GnuPG, with the key `54A2 B889 2CC3 D6A5 97B9 2B6C 2106 27AA BA70 9FE1` from the documentation.

They are built with `NDEBUG`, as the project's own builds for Windows are, and unlike those for other systems. Otherwise each `assert` puts the name of the folder that it was
built in into the program. `share.c` looks at all sizes itself.

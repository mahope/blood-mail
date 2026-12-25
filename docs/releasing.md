# Making a release

A release is a file for each system and `update.txt`, which describes them and is signed. Programs that are installed take a new
version only when that signature is right. [ADR 11](adr/0011-updates.md) says why it is like this.

You need `gh`, signed in as somebody who can write to the repository, and what is needed to build this project.

## Once: the keys

The keys in `update/keys.blood` are for tests, and everybody can sign with them. A program that is built with them never asks the
internet for updates. Make two keys of your own, on a computer that you trust:

```sh
blood build release --release -o build/release
build/release new-key main.key       # prints the public key
build/release new-key spare.key
```

Put the two public keys in `KEYS` in `update/keys.blood`, the one in use first, and commit that. Move the secret ones out of
this folder: the first to a password manager, and the spare to another place, such as paper or a USB stick in a drawer. Never put
them on GitHub, also not as a secret of a workflow. Then who gets into the repository still cannot make an update.

The first release with your keys has to be installed by hand, by everybody. After that they update by themselves.

## Each time

1. **Choose the version.** It is in `program/program.blood` and nowhere else. The last number goes up by one: 0.1.0, 0.1.1, 0.1.2. It never goes
   down, and a number that has been published is never used again.
2. **Look at what changed** since the last release. The signature says that you stand behind it. Run `scripts/test.sh`, and commit.
3. **Build** on GitHub's machines. This makes a draft that nobody else sees:

   ```sh
   scripts/release.sh build
   ```

4. **Write what is new**, in at most six short lines, in a file. The first one is what people see.
5. **Sign.** The key is read from standard input, so it is not in the history of your shell or in the list of programs:

   ```sh
   scripts/release.sh sign --share 10 news.txt < main.key
   some-password-manager get main-key | scripts/release.sh sign --share 10 news.txt
   ```

   It downloads the draft, checks that it was built from the commit you have here, reads each archive as the program does, signs, and
   puts `update.txt` in the draft. It prints what it signed.
6. **Try the files** from the draft on a computer of your own.
7. **Publish** with the command that it prints. It has to be the latest release, since that is the one programs ask for.

`--share 10` gives it to about ten of a hundred users. To give it to more, sign the files that are published again, with a larger share. That is done
in a folder, because the release is not a draft any more. Take the same options and the same news as the first time, and use the source of that version
(`git checkout v0.1.1`):

```sh
gh release download v0.1.1 --pattern 'mail-*.tar.gz' --dir /tmp/files
scripts/release.sh sign --folder /tmp/files --share 50 news.txt < main.key
gh release upload v0.1.1 --clobber /tmp/files/update.txt
```

`--urgent` says that it closes a hole: then programs wait at most a day for a quiet moment.
`--from` is the lowest version that can go straight to this one.

If the format of the store changes, the description says so by itself. Programs then make a copy of the store before they change it.

## What is in it

| System | Files |
|---|---|
| Windows | The command line, the app and its fonts |
| Linux | Only the command line. The machine that builds does not have the libraries that `ui` draws with, so an app from there could not open a window. The build says so and leaves it out |

Somebody who built the app on Linux and put it beside the command line is not updated to a release without it. They are told why.

## When something is wrong

- **A bad version is out.** Do not delete it or go back: programs never take an older version. Make a new one with the fault corrected. Until it is there,
  take `update.txt` away from the release, and nobody else gets the bad one.
- **The key is lost.** Sign with the spare. Before that, put two new public keys in `update/keys.blood`, so that the release that is signed with
  the spare brings them.
- **The key is stolen.** Do the same at once, with `--urgent`. Until a program has the new keys, it accepts what the thief signs.

## Trying it without publishing

```sh
scripts/patched-source.sh /tmp/source && scripts/build-release.sh /tmp/source linux-x64 /tmp/files
echo 000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f | scripts/release.sh sign --test --folder /tmp/files news.txt
```

This signs with a key for tests, and needs an archive for both systems in the folder.

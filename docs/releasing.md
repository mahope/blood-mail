# Making a release

A release is a file for each system and `update.txt`, which describes them and is signed. Programs that are installed take a new
version only when that signature is right. [ADR 11](adr/0011-updates.md) says why it is like this.

You need `gh`, signed in as somebody who can write to the repository, OpenSSL 3 with its latest fixes, and what is needed to build this project.

## Once: the keys

The keys in `update/keys.blood` are for tests, and everybody can sign with them. A program that is built with them never asks the
internet for updates. That is every program you build yourself. The public keys of our releases are in `update/release.keys`, and only
`scripts/build-release.sh` and `scripts/release.sh` put them in, in a copy of the source.

They have been made. Whoever makes releases somewhere else makes two of their own, on a computer that they trust:

```sh
blood build release --release -o build/release
build/release new-key main.key       # prints the public key
build/release new-key spare.key
```

Put the two public keys in `update/release.keys`, a line for each and the main one first, and commit that. Since 0.1.5 the spare signs, and never the main key alone: see below. Move the secret ones out of
this folder: the first to a password manager, and the spare to another place, such as paper or a USB stick in a drawer. Never put
them on GitHub, also not as a secret of a workflow. Then who gets into the repository still cannot make an update.

The first release with your keys has to be installed by hand, by everybody. After that the app updates by itself, and the command line when it is asked to.

## Each time

1. **Choose the version.** It is in `program/program.blood` and nowhere else. The last number goes up by one: 0.1.0, 0.1.1, 0.1.2. It never goes
   down, and a number that has been published is never used again.
2. **Look at what changed** since the last release. The signature says that you stand behind it. Run `scripts/test.sh`, and commit.
3. **Build** on GitHub's machines. This waits for the build, and then makes a draft that nobody else sees:

   ```sh
   scripts/release.sh build
   ```

   Everybody who is signed in to GitHub can get what a build there keeps, so the programs are locked with a key that is made for this one build. The key is only on
   your computer, and is removed when the command ends or is stopped. If it is stopped, or the build fails, start again: nobody can open those files any more.
   Only when the computer stops in the middle, or the command is killed with `kill -9`, the key stays in its folder for temporary files, where only you can read it.

   A key that stayed is in a folder with `key` and `certificate` in it. Look for it before you start again:

   ```sh
   ls -d "${TMPDIR:-/tmp}"/tmp.*/key
   ```

   See that no build is running, because it needs its key: `pgrep -af release.sh` finds nothing. Then:

   - Do not use the key again, do not copy it, and do not open the files of that build with it. They are not tried, and a new build makes its own.
   - Stop the build on GitHub if it still runs: `gh run list -R OWNER/REPOSITORY --workflow release.yml`, and
     `gh run cancel -R OWNER/REPOSITORY NUMBER`. What it keeps is removed after a day.
   - Look at the certificate beside it, `openssl x509 -in certificate -noout -subject`. It says `release build`. Then remove that one folder.
   - Look whether there is a draft of this version. If the build was stopped while it made the draft, a file can be missing. Remove it on the page
     of releases before the next build, which stops when it finds one. See that it says Draft there: what is published is never removed.

   The key opens only the files of that one build. If somebody else may have read it, only what is in those files is known before it is published:
   it signs nothing, and nothing that is installed trusts it.

4. **Write what is new**, in at most six short lines, in a file. The first one is what people see.
5. **Sign, with the spare.** The tool refuses the main key, because programs that were installed as 0.1.3 or older start nothing that only that one signed.
   The key is read from standard input, so it is not in the history of your shell or in the list of programs:

   ```sh
   scripts/release.sh sign --share 10 news.txt < spare.key
   some-password-manager get spare-key | scripts/release.sh sign --share 10 news.txt
   ```

   It downloads the draft, checks that it was built from the commit you have here, reads each archive as the program does, signs, and
   puts `update.txt` in the draft. It prints what it signed.
6. **Try the files** from the draft on a computer of your own. Your computer has more than a new one: the build looks at which libraries the
   programs for Windows need, and stops at one that Windows does not come with. `scripts/windows-imports.py mail.exe mail-app.exe` does the same by hand.
7. **Publish** with the command that it prints. It has to be the latest release, since that is the one programs ask for.

`--share 10` gives it to about ten of a hundred users. To give it to more, sign the files that are published again, with a larger share. That is done
in a folder, because the release is not a draft any more. Take the same options and the same news as the first time, and use the source of that version
(`git checkout v0.1.1`):

```sh
gh release download v0.1.1 --pattern 'mail-*.tar.gz' --dir /tmp/files
scripts/release.sh sign --folder /tmp/files --share 50 news.txt < spare.key
gh release upload v0.1.1 --clobber /tmp/files/update.txt
```

`--urgent` says that it closes a hole: then programs wait at most a day for a quiet moment.
`--from` is the lowest version that can go straight to this one.

If the format of the store changes, the description says so by itself. Programs then make a copy of the store before they change it, and keep it for seven days. Before such a
release, try the way back with the files from the draft: from the last release to the new one, use it, `mail update back copy`, and forward again.

## What is in it

| System | Files |
|---|---|
| Windows | The command line, the app and its fonts |
| Linux | Only the command line. The machine that builds does not have the libraries that `ui` draws with, so an app from there could not open a window. The build says so and leaves it out |

Somebody who built the app on Linux and put it beside the command line is not updated to a release without it. They are told why.

## When something is wrong

- **A bad version is out.** Whoever has it can go back with `mail update back`, or with `mail update back copy` when it has changed the store. Do not delete it or go back: programs never take an older version. Make a new one with the fault corrected. Until it is there,
  take `update.txt` away from the release, and nobody else gets the bad one.
- **The key is lost.** Sign with the spare. Before that, make a new key and put its public one in `update/release.keys` in place of the one that is
  lost. Leave the spare there, because the tool checks what it signed with the keys in that file. The release brings the new key. A program that somebody installed before that never learns the new key, and starts only what the keys it was
  built with have signed. So go on signing with the spare for as long as such programs are to be updated. [ADR 11](adr/0011-updates.md) says how that can end.
  Put the SHA-256 of each `update.txt` that was published with the old key, also when it was signed again for a larger share, in `KNOWN` in `update/keys.blood`: then the owner can still go back to those versions.
- **The key is stolen, or may be.** Do the same at once, with `--urgent` when it is known to be stolen. Until a program has the new keys, it accepts what the thief signs.

## Trying it without publishing

```sh
scripts/patched-source.sh /tmp/source && scripts/build-release.sh /tmp/source linux-x64 /tmp/practice --test
echo 000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f | scripts/release.sh sign --test --folder /tmp/practice news.txt
```

This signs with a key for tests, and needs an archive for both systems in the folder.

### In Windows, in a short time

`windows-short` under Actions tries one commit in Windows. It is started by hand, has no secrets and keeps no program. The commit has to be on
GitHub, and the workflow on `main`. `scripts/windows-short.py` lets each version that is out become the new one: as an update, and with the new
files put in place by hand, also with a log that is not in the store yet. It looks at the mail, the copies, who can read each file, going back,
and an update that is ended in the middle. All cases are run, also after one that went wrong.

- That a store is copied and left byte for byte is shown by the case `by-hand`. An old version that updates itself writes in its store before the new
  one begins, so `signed` only shows that nothing has changed since the new one made its copy.
- Each draft and each message that waits is compared by every column that it has: who it is for, when it leaves, its text and its files. The log
  has a sum of each, before and after. On Linux the case `finds` changes one at a time, and each has to be found.
- `scripts/windows-tests.py` runs the tests of `store`, `place`, `own` and `daemon` that are named in `scripts/windows-tests.txt`, and prints the
  names of all others as not tried. Those need files, modes or folders that Windows does not have. A name that is not run is an error.
- It is not known how long it takes. `TOO LITTLE TIME` and `NOT SEEN` are red, but do not say that the program is wrong. `WRONG` does.
- Try the scripts first with `scripts/windows-short-linux.sh FOLDER COMMIT`, which uses real programs on Linux. It says nothing about Windows, and
  its last line says so. Only a line that begins with `WHOLE` or `TESTED` is from Windows.
- Some of it is a stand-in. The page is on the same computer. Both versions are built there with the keys for tests, because what is out takes only
  what our own keys sign. The archive that is out is used too, but there the new files are put in its place by hand. The mail is invented, and
  the server it would be sent through does not exist. The message that waits is put in
  line by 0.1.3 itself. For 0.1.0, 0.1.1 and 0.1.2 the trial writes it in the store, so there it is not from the queue of the program. The log and the
  summary of each version say which it was.
- With `is-busy` it shows that it can find a fault. `aabd5385f72d623f67fc57946769ec2f3d3a61cc` has to fail with the known message, and leave the store as it was.
  Six tests of the update have to fail there too, each with an error of the store, and one more shows that the message is the known one.
- It does not show: a clean Windows without the files of Visual C++, Windows 11, the window, a loss of power, many ends at many places, a large
  store, other programs that hold the files, the seven days, disks without hard links, and the files that are signed and sent out.

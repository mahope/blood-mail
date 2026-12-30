# 35. An installer for Windows, and an edition for Microsoft Store that never changes itself

Date: 2026-12-30. Status: accepted. Nothing is published.

## Context

A release for Windows is a file to unpack ([ADR 11](0011-updates.md)). Microsoft Store installs, updates and uninstalls programs that come as an MSIX package. The program is in a folder
that nobody can write in, and Windows brings the new versions. So everything that `place` and `update` do is in the way there.

Windows keeps apart what a package writes under `AppData`, but not all of it:
[a file that is there already is opened as it is](https://learn.microsoft.com/en-us/windows/msix/desktop/desktop-to-uwp-behind-the-scenes). With the usual path the program from the Store would find
the mail of an ordinary installation, open it and change it, perhaps to a format that the other one cannot read. Without one, the same path would be another
file. Nobody could say which mail a program has.

## Decision

**The program is the same, and asks Windows whether it was started from a package.** There is no build of its own that could be the wrong one. When Windows cannot
say, it counts as one for updating: then nothing is changed.

**In a package nothing of the updating runs.** `place.begin` gives back at once, before it looks for other versions, reads what is noted or starts anything. There is no
upkeep, so the daemon has no task that asks for versions, and `renew` is never reached. `update` on the command line is refused in all its forms. The settings say that Microsoft Store does it,
and offer nothing to choose.

**The store is in the folder that Windows has for the package**, `LocalState`, by its whole path. Windows does not move that path about. The key for the passwords is in
`LocalCache`, because Windows can make a copy of `LocalState` and does not of the other. That keeps the rule that a copy of the mail does not have the key ([ADR 23](0023-key-store.md)).

**It never opens the store of another installation, and says that there is one**, the first time and in the settings. Bringing mail over is a thing the owner does,
[step by step](../microsoft-store.md). To do it by itself, the program would have to know that the other one is closed and stays closed.

**What an ordinary program writes in the registry stands in the manifest**: starting with Windows, links to write to somebody or to a message (`mailto:` and `mid:`), and saved messages. A package has a registry of its own,
so writing it there would do nothing. Starting with Windows is off until the owner turns it on, in the settings of Windows. Our settings open that page, and offer no yes and no of their own.

**The command line is `blood-mail`**, a name that Windows starts it by, because the file itself cannot be started from where it is. `mail` is too short a name to take from others.

## The installer

A file to unpack gives no shortcut, nothing to uninstall and nothing that can be chosen for mail. `packaging/windows/setup.iss` makes an installer with
[Inno Setup](https://jrsoftware.org/isinfo.php), which the machines at GitHub have. What is unpacked by hand is still there, and is what a program that updates itself fetches.

- **For one user, without an administrator.** The program changes its own versions beside itself, and could not where only an administrator writes.
- **It takes nothing over.** It tells Windows that Blood Mail can open links to write to somebody, links to a message and saved messages. What does is chosen in the settings of
  Windows, and `app/press.blood` opens that page. Windows lets no program choose itself.
- **It never ends the program.** What was just written or sent could be lost. It asks the owner to quit it, and in silence it gives up. Running is found by whether the files can
  be written to, also those of a version beside it.
- **Uninstalling takes the program**, the versions it has put beside itself, what stood in the registry, and that it starts with Windows. **The mail stays**, and the last
  thing said is where it is.
- **It is not signed.** That takes a certificate, which costs money. Windows warns until then. `update.txt` does not have it, because no program fetches it.
- The name of the program for Windows is in `program/program.blood` and in the installer. `scripts/build-setup.ps1` stops when they differ, because then there would be no messages
  with buttons.

## What follows

- When the program is uninstalled, Windows takes its folder, and the mail in it. That is how packages work, and the page about it says so.
- The package can do what an ordinary program can (`runFullTrust`). It is not in a sandbox. The Store wants to know why.
- The name and the publisher are given when it is built, and are invented until somebody publishes it.

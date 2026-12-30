# The package for Microsoft Store

Nothing has been published there. This is how the package is made, what is different in it, and how to bring mail over from a Blood Mail that was
installed in the ordinary way. [ADR 35](adr/0035-installing.md) says why.

## What is different

| | The ordinary one | From Microsoft Store |
|---|---|---|
| New versions | It finds them, checks our signature and puts them in place | Microsoft Store does. The program never asks and never changes itself. `blood-mail update` says so, and so do the settings |
| Mail | `%LOCALAPPDATA%\mail` | `%LOCALAPPDATA%\Packages\FAMILY\LocalState\mail` |
| The key for the passwords | `%APPDATA%\mail` | `%LOCALAPPDATA%\Packages\FAMILY\LocalCache\mail` |
| The command line | `mail.exe`, where you put it | `blood-mail`, in every terminal |
| Starting with Windows | In its own settings | Settings of Windows, Apps, Startup. It is off at first |
| Mail links and saved messages | The same, when it was installed with the installer | Settings of Windows, Apps, Default apps |
| Uninstalling | The mail stays | **Windows takes the mail on this device away with the program** |

`FAMILY` is the name that Windows gives the package. In PowerShell, `(Get-AppxPackage *BloodMail*).PackageFamilyName` says it.

Mail that is on a server comes again by itself. What is only on this device is gone when the program is uninstalled: drafts, what waits to be sent,
imported files, signatures and settings. Make a copy first, with `blood-mail backup FOLDER`.

## Both on one device

They do not know each other's mail. Each has its own accounts, drafts and agents, and one never opens the store of the other. When the one from Microsoft Store
starts for the first time and there is another, it says so. An account in both is read by both, and what is sent in one is seen in the other through the server.

## Bringing the mail over

From the ordinary one to the one from Microsoft Store, for the same user on the same device:

1. Start the new one once, and close it. Then its folders are there.
2. In the old one: `mail scheduled` shows what waits to be sent. Send it or make it a draft again, so that it is not sent twice.
3. `mail backup FOLDER`, and then stop every program that uses the old store: the window, the daemon and the agents.
4. Give `Packages\FAMILY\LocalState\mail` another name. Do not copy into it: an old `mail.db-wal` beside another `mail.db` damages it.
5. Copy what is in the copy to a new `Packages\FAMILY\LocalState\mail`.
6. Copy everything in `%APPDATA%\mail` to `Packages\FAMILY\LocalCache\mail`. The key opens for the same user of Windows only.
7. Start the new one, and look at the accounts and the drafts. Uninstall the old one when all is there.

The version from Microsoft Store has to be at least as new as the old one. An older one says that the store is from a newer version, and changes nothing.
An agent needs its command changed to `blood-mail`. Its token is the same.

The other way is the same, with the folders changed about.

## Making the package

```powershell
scripts\build-msix.ps1 -From FOLDER -Out mail.msix -Name NAME -Publisher "CN=..." -PublisherName "..."
```

`FOLDER` has the files of a release for Windows. The name and the publisher are those that Microsoft gives whoever publishes it. Without them they are
invented, and the package is only good for tests. The script does not sign: Microsoft Store does that, and a package for tests is signed with a certificate made for it.

`.github/workflows/try-msix.yml` builds, signs, installs, starts, closes and uninstalls it on a machine at GitHub, with `scripts/msix-test.ps1`.

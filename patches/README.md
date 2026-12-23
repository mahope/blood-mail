# Changes to Blood's packages

Blood does not take pull requests from outside, so each patch here is also in an issue there. A patch is deleted
when a release we use has the fix.

| Patch | What it does | Issue | Used by |
|---|---|---|---|
| `ui-scroll-by.patch` | Lets a program scroll a text itself, for keys such as Page Down | [#1390](https://github.com/anomalyco/blood/issues/1390) | `scripts/patched-source.sh` |
| `ui-windows-frame.patch` | On Windows, gives the title bar the color of the window under it, and the window the icon that is linked in as resource 1, from `app/icon/app.rc` | [#220](https://github.com/anomalyco/blood/issues/220), [#2959](https://github.com/anomalyco/blood/issues/2959) | `scripts/patched-source.sh` |

`ui-windows-frame.patch` changes only Windows. The command line and the daemon need no patch on any system.

`app/` holds the code of ours that needs a patch, and its tests. `scripts/patched-source.sh` puts it over the files with
the same names in `app`, which do nothing, so that `blood check` works here without the patches.

# Changes to Blood's packages

Blood does not take pull requests from outside, so each patch here is also in an issue there. A patch is deleted
when a release we use has the fix.

| Patch | What it does | Issue | Used by |
|---|---|---|---|
| `bsqlite-windows-lease.patch` | On Windows, looks up the four file names of the database once for every commit, and not for every statement | [#1065](https://github.com/anomalyco/blood/issues/1065) | `scripts/patched-source.sh` |
| `ui-wrap-last-line.patch` | Keeps the last line of wrapped text | [#362](https://github.com/anomalyco/blood/issues/362) | `scripts/patched-source.sh`. Fixed in Blood after 0.0.19 |

`bsqlite-windows-lease.patch` changes only Windows, so the command line and the daemon can be built without it on Linux
and macOS. The app needs the other one everywhere: without it the end of a paragraph can be missing. The tests of the app
do not draw real text, so they pass either way.

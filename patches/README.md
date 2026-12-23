# Changes to Blood's packages

Blood does not take pull requests from outside, so each patch here is also in an issue there. A patch is deleted
when a release we use has the fix.

| Patch | What it does | Issue | Used by |
|---|---|---|---|
| `bsqlite-windows-lease.patch` | On Windows, looks up the four file names of the database once for every commit, and not for every statement | [#1065](https://github.com/anomalyco/blood/issues/1065) | `scripts/patched-source.sh` |
| `ui-wrap-last-line.patch` | Keeps the last line of wrapped text | [#362](https://github.com/anomalyco/blood/issues/362) | nothing yet. Fixed in Blood after 0.0.19 |

`bsqlite-windows-lease.patch` changes only Windows. Linux and macOS builds use the package as released.

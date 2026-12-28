# Tests that ran outside CI

The job `check` in `ci.yml` takes a quarter of an hour. The same steps can run on three machines at once before a pull request is
opened. The machine that starts them signs what came out, and CI reads the signed receipt in a few seconds instead of running the steps again.

| File | What it is |
|---|---|
| `command.sh` | What each part runs, after a first line `PART=1`, `PART=2` or `PART=3`. The split of the packages is fixed here |
| `policy.json` | How old a receipt may be, and which files always need the ordinary run |
| `key.pub.pem` | The public key. The private one is not in CI and not in this repository |
| `verify.mjs` | The check. `verify.test.mjs` holds the attacks it must refuse |
| `decide.sh` | Fetches main and the pull request as git objects and runs `verify.mjs` from main |

## What the answer means

- `APPROVED`: all parts ran the command on main for exactly this commit, with every file unchanged. Every package passed, with no fewer tests than on main and no more skipped. `check` leaves its steps out.
- `FULL CI REQUIRED`: there is no receipt, it is more than 72 hours old, main has none to compare with, or the pull request changes a file in `control`. `check` runs everything.
- `REFUSED`: a part is missing, red or from another commit, the signature is wrong, fewer tests passed than on main, or the pull request changes `.github/`. `check` runs everything, and `boat / receipt` is red, so somebody looks at it.

Nothing waits for a receipt. It is there when CI starts, or CI runs everything. Pushes to main always run everything, and so do
`android.yml` and `release.yml`, which never ask.

A new package in `scripts/test.sh` must also be put in one of `P1`, `P2` and `P3`. Until then every part ends with an error.

`boat.yml` uses `pull_request_target`, so the workflow, script, command, policy and key come from main. The pull request is only fetched
as git objects. It is never checked out there, and nothing in it runs. The repository has no Actions secrets that this event could give away. Keep it that way.

## When `boat / receipt` is red but the change is right

- A test was taken out or moved on purpose, so a package has fewer than on main: `check` has run everything. Say in the pull request which tests went and why. Somebody other than the author agrees before the merge.
- Main got more tests after the branch was made: merge main into the branch.
- The pull request changes `.github/`: somebody other than the author reads that part, `check` must have run in full on this commit, and the owner merges it by hand.

## Known limits

- A status belongs to a commit, not to a pull request. Look at the changes to `.github/` before a merge, also when everything is green.

- A pull request that changes `ci.yml` can skip its own tests, as it always could. Then `boat / receipt` is red, and somebody other than the author must read the change.
- The receipt protects against mistakes and against a pull request that changes its own check, not against whoever holds the key.
- A test can be made weaker without changing the number of tests. That is what review is for.

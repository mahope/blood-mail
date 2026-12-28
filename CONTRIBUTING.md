# Contributing

Issues are welcome: what you did, what you expected, what happened, and the commit you built. Never put real
mail in an issue. Make the smallest invented `.eml` that shows the same, with addresses at `example.com`. For security
holes, see [SECURITY.md](SECURITY.md).

Ask in an issue before you write a larger change. The plan is in [SPEC.md](SPEC.md), and what is not in it is probably
left out on purpose. Pull requests are read by a person before anything in them is run.

## Working on it

[AGENTS.md](AGENTS.md) has the commands, the folders and the rules, for people as much as for programs. In short:

- `scripts/test.sh` must pass. CI runs it too, and tries the program and our changes to the packages.
- Write a test that fails without your change. When you add a rule, add a line to `scripts/mutants.txt` that breaks it.
  `scripts/mutants.sh` then shows that a test notices.
- After a change in `sync` or `store`, run `scripts/server-test.sh` and `scripts/kill-test.sh`. The first needs Docker, or
  bubblewrap when it is run with `scripts/closed.sh`.
- Only invented mail, names and addresses in tests.
- No code from GPL or AGPL projects, and nothing modelled on it. Everything here is under the MIT license, and so is
  what you contribute.
- Found a fault in Blood? Report it to [Blood](https://github.com/anomalyco/blood/issues) with a small example, and put
  the number of the issue next to the workaround.

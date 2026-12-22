# Inbox spike

**Question.** Is Blood's `ui` fast enough for a 10,000-message inbox, and which visual direction should the
client take?

**Speed (Blood 0.0.19, one Windows 11 laptop, 1280x800 window at 120 % scale, 2026-12-22): fast enough.**
The list scrolls 61 points on every turn of the event loop for 12 seconds.

| Direction | p50 | p95 | p99 | Worst | Peak memory |
|---|---|---|---|---|---|
| 1 Depth | 16.7 ms | 17.0 ms | 18.5 ms | 23.7 ms | 87 MB |
| 2 Sorted, four lists at once | 16.7 ms | 17.0 ms | 20.4 ms | 59.1 ms | 87 MB |
| 3 Focus | 16.7 ms | 17.0 ms | 18.9 ms | 34.4 ms | 86 MB |
| 4 Daylight | 16.7 ms | 17.2 ms | 18.3 ms | 64.6 ms | 85 MB |
| 5 Line | 16.7 ms | 16.9 ms | 17.2 ms | 21.4 ms | 88 MB |

The numbers are the time between turns of the loop, which follows a 60 Hz display. They are not measured at
the screen, and time from key press to pixel has not been measured. The messages are generated in memory, so
nothing here includes a database or a network.

**Directions**

1. **Depth**: list, message and agent side by side. The open message is a lit sheet above the list.
2. **Sorted**: four lanes under colour fields. The bar on each message shows its account.
3. **Focus**: one column. A message unfolds where it lies, and the agent takes instructions at the bottom.
4. **Daylight**: bright and quiet. Accounts on the left, new mail grouped in cards, and the agent in a card of its own.
5. **Line**: one line per message. Opening one folds the list aside. **This is the direction we build.**

**Run.** `INBOX_DIR` is `1` to `5`, `INBOX_THEME` is `light` or `dark`, and `INBOX_SCENE` is `list`,
`open`, `reply`, `palette`, `play` (archives and undoes on its own) or `bench`. Run from the `inbox` folder so it finds `fonts/`.

Keys: `1` to `5` direction, `t` theme, `j` `k` move, arrows change lane, `Enter` open, `Esc` back, `e` archive,
`z` undo, `a` approve. In direction 5 also `Ctrl+K` palette, `m` copy as Markdown, `r` reply.

**Found on the way.** Wrapped text could lose its last line on Windows and Linux:
[anomalyco/blood#362](https://github.com/anomalyco/blood/issues/362). Until it is fixed upstream, apply
[`patches/ui-wrap-last-line.patch`](../../patches/ui-wrap-last-line.patch).

All names, addresses and messages are invented. The fonts are under the SIL Open Font License; each licence
is next to its font.

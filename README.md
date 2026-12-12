# Decision log template

![Decision log template: proposed, accepted, superseded and rejected decisions, each with a named owner, a recorded reason and a review date](assets/decision-log.svg)

[![tests](https://github.com/toukirtasnim/decision-log-template/actions/workflows/test.yml/badge.svg)](https://github.com/toukirtasnim/decision-log-template/actions/workflows/test.yml)

A free decision log template for project managers and team leads: an
automated Excel workbook with a live dashboard, plus CSV + Markdown and a
checker that catches decisions with no owner, no reason, a stale "proposed"
status, or a superseded decision that doesn't name its replacement. No sign-up.

**Before:** "We decided that months ago." Nobody remembers who, why, or whether
it still stands — so the same argument runs again.
**After:** one row per decision, and one command tells you which rows are
missing an owner, a reason, or a review.

## Excel workbook — start here

Open `decision-log-template.xlsx`. It has three sheets:

| Sheet | What it does |
|---|---|
| **Dashboard** | Live KPI tiles (total, accepted, proposed, overdue reviews, stale proposals, % accepted), a decisions-by-status chart, a needs-attention chart and table — all formulas over the log, recalculated on every edit |
| **Decision Log** | The log itself, pre-filled with the fictional worked example and formatted for 100 rows. Status and Superseded-by are dropdowns; dates are validated; Review flag and Days-since-decision columns calculate themselves |
| **Instructions** | Two-minute guide: what to type, what never to type over, how superseding works |

Colour does the chasing: an accepted decision past its review date turns the
whole row red, a proposal older than 30 days turns amber, superseded rows go
grey italic, and the Dashboard overdue/stale tiles turn red when the count is
above zero. Filters are on, headers are frozen, and both sheets print
landscape fit-to-width — print the Dashboard for the steering meeting.

## Quickstart (one command)

```sh
sh examples/demo.sh
```

That runs the checker on a clean log (READY) and a deliberately broken one
(NOT READY, every problem named). To check your own log:

```sh
cp decision-log.csv my-decision-log.csv   # edit it, then:
python3 decision_log_check.py my-decision-log.csv
```

Python 3 standard library only. No install, nothing uploaded, read-only.

Clean example output (byte-true, `--today 2026-12-12`):

```text
READY: 6 decision(s) -- 3 accepted, 1 proposed, 1 rejected, 1 superseded
  Every decision has an owner, a reason, and a live status.
```

Broken example output (first lines; full run names 7 errors and 11 warnings):

```text
NOT READY: 7 decision(s) -- 4 accepted, 1 proposed, 0 rejected, 1 superseded
  ERROR: DEC-001: missing decided_by -- who made this call?
  ERROR: DEC-001: accepted decision with no reason -- the reason is the part people come back for
  ERROR: DEC-001: duplicate id (first on row 2)
```

## Make it yours

1. Open `decision-log-template.xlsx` and replace the fictional example rows
   (or copy `decision-log.csv` / `decision-log.md` if your team lives in docs).
2. Replace the fictional rows with your real decisions. One row per decision,
   written as the outcome: "Launch without single sign-on", not "Discussed SSO".
3. Never delete a row. When a decision changes, mark the old row `superseded`
   and put the new decision's ID in `superseded_by`.
4. Run the checker before your steering meeting, or in CI with `--strict`.

## Field guide

| Column | What to write | Watch out for |
|---|---|---|
| `id` | Stable reference, e.g. `DEC-014` | Reusing an ID after deleting a row |
| `date` | When it was decided, `YYYY-MM-DD` | The date you logged it |
| `decision` | One sentence, as the outcome | A discussion summary |
| `decided_by` | The person or body who made the call | "The team" — name who |
| `status` | `proposed`, `accepted`, `superseded`, `rejected` | Leaving decided items as `proposed` |
| `reason` | Why, in a sentence or two | Skipping it; this is the column people return for |
| `options_considered` | What was ruled out, and why not | Blank — the ruled-out option gets re-proposed |
| `source` | Link or name of the notes/thread/ticket | "Verbal" with no record |
| `superseded_by` | ID of the replacement decision | Deleting the old row instead |
| `review_by` | Date to revisit temporary calls | Blank on a decision that was meant to expire |

## What the checker verifies

Errors (exit 1): missing or duplicate `id`; missing `decision`, `decided_by`
or `date`; invalid date or status; an accepted decision with no `reason`;
`superseded` without `superseded_by`; `superseded_by` pointing at a missing ID,
itself, or forming a cycle; `superseded_by` set while status is not
`superseded`; invalid `review_by`.

Warnings (exit 1 only with `--strict`): accepted with no
`options_considered` or no `review_by`; accepted or superseded with no
`source`; `review_by` already
passed; `proposed` for more than 30 days; future-dated decision; two rows with
the same decision text.

Options: `--json` for automation, `--report report.md` for a meeting-ready
Markdown summary (counts, what needs attention, overdue reviews, accepted
decisions still in force), `--strict`, and `--today YYYY-MM-DD` to pin the
date in tests and CI.

| Exit code | Meaning |
|---|---|
| 0 | Ready (warnings allowed unless `--strict`) |
| 1 | Errors found, or warnings under `--strict` |
| 2 | File missing, blank, unreadable, missing or duplicate column, or a row with more fields than the header |

## FAQ

**Is there a free decision log template for Excel?**
Yes — `decision-log-template.xlsx` is a proper automated workbook: dashboard
with charts, status dropdowns, conditional formatting for overdue reviews and
stale proposals, and formulas throughout. No sign-up, no email gate.

**What is the difference between a decision log and a decision register?**
Same idea, two names. A decision log is the running record; "register" is the
PMO-flavoured name for it. This template works as either.

**Decision log vs ADR — which do I need?**
An architecture decision record (ADR) is one document per technical decision,
usually in the code repo. A decision log is one table for all project
decisions — scope, dates, vendors, process. Many teams keep both.

**What status should a reversed decision have?**
`superseded`, with `superseded_by` naming the decision that reversed it. The
old row stays, so anyone can trace what changed and when.

**How often should the log be reviewed?**
When a `review_by` date passes, and whenever a `proposed` row ages past a
month. The checker flags both; `--report` gives you the meeting summary.

**Can I run this in CI?**
Yes: `python3 decision_log_check.py decision-log.csv --strict` fails the build
on errors and warnings. A ready-made GitHub Actions workflow is in
`.github/workflows/test.yml`.

## Troubleshooting

| Message | Fix |
|---|---|
| `missing column(s): ...` | Your header row changed. Restore the ten column names from `decision-log.csv` (order can differ). |
| `invalid date '10/09/2026'` | Use ISO dates: `2026-09-10`. Ambiguous formats are rejected on purpose. |
| `status is superseded but superseded_by is empty` | Add the replacement decision as a new row, then put its ID here. |
| `proposed 180 days ago and still not decided` | Accept it, reject it, or delete the proposal — a stale proposal is not a decision. |
| `no decision rows -- the log is blank` | The file has only a header. Add rows, or check you pointed at the right file. |

## What this does NOT do

- It does not judge whether a decision was *right* — only whether it is
  recorded well enough to be found, owned and revisited.
- It is not an ADR tool and does not write decision documents for you.
- The checker reads CSV, not `.xlsx`: keep the workbook for the team, and
  save/export the Decision Log sheet as CSV when you want the full check set.
- It does not sync with Slack, Notion or Confluence; the log lives where you
  keep the CSV.

## More from this series

- [Stakeholder register template](https://github.com/toukirtasnim/stakeholder-register-template) — power/interest grid with engagement-gap checks.
- [RAID log template](https://github.com/toukirtasnim/raid-log-template) — risks, assumptions, issues, dependencies.
- [AI agent register template](https://github.com/toukirtasnim/ai-agent-register-template) — every agent, one named owner.

A 30-minute session script for introducing the log to a team is in
[docs/decision-log-workshop.md](docs/decision-log-workshop.md).

## License

MIT. Use it, fork it, adapt it.

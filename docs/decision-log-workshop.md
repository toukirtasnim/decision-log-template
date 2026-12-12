# Decision log workshop — 30 minutes

Goal: leave with your team's last five real decisions logged, owned and dated,
instead of another blank template nobody fills in.

## Before (5 min prep)

- Copy `decision-log.csv` to a shared place your team already opens.
- Pick the last steering or planning meeting; bring its notes.

## Session script

1. **Why (5 min).** Ask: "What decision did we re-argue recently?" Write it
   down. That argument is the cost of no log.
2. **Backfill (15 min).** Log the last five decisions from the notes. For
   each: outcome sentence, who decided, date, reason, what was ruled out.
   If nobody can name the decider, that row is your first finding.
3. **Status honesty (5 min).** Mark anything replaced as `superseded` and
   link the replacement. Mark undecided items `proposed` with a review date.
4. **Check (5 min).** Run `python3 decision_log_check.py decision-log.csv`
   together and fix what it names. Agree who owns the log and when new
   decisions get added (same day, by the meeting chair, is the rule that works).

## Rules that keep it alive

- One row per decision, written as the outcome.
- Never delete; supersede.
- A decision with no named decider is a discussion, not a decision.
- Review `review_by` dates monthly; decide or drop stale proposals.

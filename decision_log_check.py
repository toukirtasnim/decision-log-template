#!/usr/bin/env python3
"""Validate a decision log CSV.

Checks that every decision has an owner, a date, a reason, and an honest
status -- and that superseded decisions point at the decision that replaced
them. Offline, standard library only, read-only.
"""
import argparse
import csv
import json
import re
import sys
from datetime import date

REQUIRED_COLUMNS = [
    "id", "date", "decision", "decided_by", "status",
    "reason", "options_considered", "source", "superseded_by", "review_by",
]
STATUSES = {"proposed", "accepted", "superseded", "rejected"}
PROPOSED_STALE_DAYS = 30


def parse_date(value):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value or ""):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def check(rows, today):
    """Return (errors, warnings, counts) for parsed CSV rows (list of dicts)."""
    errors, warnings = [], []
    counts = {status: 0 for status in sorted(STATUSES)}
    ids = {}
    decisions_seen = {}

    for line, row in enumerate(rows, start=2):
        rid = (row.get("id") or "").strip()
        label = rid or f"row {line}"
        if not rid:
            errors.append(f"row {line}: missing id")
        elif rid in ids:
            errors.append(f"{rid}: duplicate id (first on row {ids[rid]})")
        else:
            ids[rid] = line

        decision = (row.get("decision") or "").strip()
        if not decision:
            errors.append(f"{label}: missing decision")
        else:
            key = " ".join(decision.lower().split())
            if key in decisions_seen and decisions_seen[key] != rid:
                warnings.append(
                    f"{label}: same decision text as {decisions_seen[key]} "
                    "-- duplicate entry or a reversal that should supersede it?")
            decisions_seen.setdefault(key, rid)

        decided_by = (row.get("decided_by") or "").strip()
        if not decided_by:
            errors.append(f"{label}: missing decided_by -- who made this call?")

        status = (row.get("status") or "").strip().lower()
        if status not in STATUSES:
            errors.append(
                f"{label}: invalid status '{status}' "
                f"(use one of: {', '.join(sorted(STATUSES))})")
            status = ""
        else:
            counts[status] += 1

        raw_date = (row.get("date") or "").strip()
        decided_on = parse_date(raw_date) if raw_date else None
        if not raw_date:
            errors.append(f"{label}: missing date")
        elif decided_on is None:
            errors.append(f"{label}: invalid date '{raw_date}' (use YYYY-MM-DD)")
        elif decided_on > today:
            warnings.append(f"{label}: date {raw_date} is in the future")

        reason = (row.get("reason") or "").strip()
        if status == "accepted" and not reason:
            errors.append(
                f"{label}: accepted decision with no reason -- "
                "the reason is the part people come back for")
        if status == "accepted" and not (row.get("options_considered") or "").strip():
            warnings.append(
                f"{label}: no options_considered -- record what was ruled out "
                "so it is not proposed again in three months")
        if status in ("accepted", "superseded") and not (row.get("source") or "").strip():
            warnings.append(
                f"{label}: no source link (meeting notes, thread, ticket)")

        superseded_by = (row.get("superseded_by") or "").strip()
        if status == "superseded" and not superseded_by:
            errors.append(
                f"{label}: status is superseded but superseded_by is empty -- "
                "name the decision that replaced it")
        if superseded_by and status and status != "superseded":
            errors.append(
                f"{label}: superseded_by is '{superseded_by}' but status is "
                f"'{status}' -- set status to superseded")
        if superseded_by and superseded_by == rid:
            errors.append(f"{label}: superseded_by points at itself")

        raw_review = (row.get("review_by") or "").strip()
        review_by = parse_date(raw_review) if raw_review else None
        if raw_review and review_by is None:
            errors.append(f"{label}: invalid review_by '{raw_review}' (use YYYY-MM-DD)")
        if status == "accepted" and review_by and review_by < today:
            warnings.append(
                f"{label}: review_by {raw_review} has passed and the decision "
                "is still accepted -- review it or extend the date")
        if status == "accepted" and not raw_review:
            warnings.append(
                f"{label}: no review_by -- fine if permanent, risky if it was "
                "a temporary call")
        if (status == "proposed" and decided_on
                and (today - decided_on).days > PROPOSED_STALE_DAYS):
            warnings.append(
                f"{label}: proposed {(today - decided_on).days} days ago and "
                "still not decided -- accept, reject, or drop it")

    # Second pass: supersede links must resolve and not cycle.
    by_id = {}
    for row in rows:
        rid = (row.get("id") or "").strip()
        if rid and rid not in by_id:
            by_id[rid] = row
    for rid, row in by_id.items():
        target = (row.get("superseded_by") or "").strip()
        if target and target != rid and target not in by_id:
            errors.append(f"{rid}: superseded_by '{target}' is not in the log")
        if target == rid:
            continue
        seen, cursor = set(), rid
        while cursor in by_id:
            nxt = (by_id[cursor].get("superseded_by") or "").strip()
            if not nxt:
                break
            if nxt in seen or nxt == rid:
                errors.append(f"{rid}: supersede chain cycles back to {nxt}")
                break
            seen.add(cursor)
            cursor = nxt

    return errors, warnings, counts


def load_rows(path):
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return None, "file is empty -- no header row"
        columns = [(name or "").strip() for name in reader.fieldnames]
        duplicates = sorted({c for c in columns if columns.count(c) > 1})
        if duplicates:
            return None, f"duplicate column(s): {', '.join(duplicates)}"
        missing = [c for c in REQUIRED_COLUMNS if c not in columns]
        if missing:
            return None, f"missing column(s): {', '.join(missing)}"
        rows = []
        for line, raw in enumerate(reader, start=2):
            if raw.get(None):
                return None, (f"row {line}: more fields than the header "
                              "-- check for an unquoted comma")
            row = {(k or "").strip(): (v or "") for k, v in raw.items() if k}
            if any(value.strip() for value in row.values()):
                rows.append(row)
        if not rows:
            return None, "no decision rows -- the log is blank"
        return rows, None


def render_report(rows, errors, warnings, counts, today):
    lines = [
        "# Decision log report",
        "",
        f"Checked {len(rows)} decision(s) on {today.isoformat()}: "
        + ", ".join(f"{counts[s]} {s}" for s in sorted(counts)) + ".",
        "",
    ]
    overdue = [
        (r.get("id") or "").strip() for r in rows
        if (r.get("status") or "").strip().lower() == "accepted"
        and parse_date((r.get("review_by") or "").strip())
        and parse_date((r.get("review_by") or "").strip()) < today
    ]
    lines.append("## Needs attention")
    lines.append("")
    if errors:
        lines += [f"- ERROR: {e}" for e in errors]
    if warnings:
        lines += [f"- Warning: {w}" for w in warnings]
    if not errors and not warnings:
        lines.append("- Nothing. Every decision has an owner, a reason, and a live status.")
    if overdue:
        lines += ["", f"Overdue for review: {', '.join(overdue)}."]
    lines += ["", "## Accepted decisions still in force", ""]
    accepted = [r for r in rows if (r.get("status") or "").strip().lower() == "accepted"]
    if accepted:
        for row in accepted:
            lines.append(
                f"- {(row.get('id') or '').strip()}: {(row.get('decision') or '').strip()} "
                f"(decided by {(row.get('decided_by') or '').strip()}, "
                f"{(row.get('date') or '').strip()})")
    else:
        lines.append("- None.")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate a decision log CSV: owners, reasons, honest "
                    "statuses, and supersede links that resolve.")
    parser.add_argument("path", help="decision log CSV to check")
    parser.add_argument("--json", action="store_true", help="machine-readable output")
    parser.add_argument("--report", metavar="PATH",
                        help="also write a meeting-ready Markdown report to PATH")
    parser.add_argument("--strict", action="store_true",
                        help="treat warnings as failures (exit 1)")
    parser.add_argument("--today", metavar="YYYY-MM-DD",
                        help="pin 'today' for review/staleness checks (testing, CI)")
    args = parser.parse_args(argv)

    today = date.today()
    if args.today:
        today = parse_date(args.today)
        if today is None:
            print(f"error: --today '{args.today}' is not YYYY-MM-DD", file=sys.stderr)
            return 2

    try:
        rows, problem = load_rows(args.path)
    except FileNotFoundError:
        print(f"error: file not found: {args.path}", file=sys.stderr)
        return 2
    except (OSError, UnicodeDecodeError) as exc:
        print(f"error: cannot read {args.path}: {exc}", file=sys.stderr)
        return 2
    if problem:
        print(f"error: {problem}", file=sys.stderr)
        return 2

    errors, warnings, counts = check(rows, today)
    ready = not errors and not (args.strict and warnings)

    if args.report:
        try:
            with open(args.report, "w", encoding="utf-8") as handle:
                handle.write(render_report(rows, errors, warnings, counts, today))
        except OSError as exc:
            print(f"error: cannot write report {args.report}: {exc}", file=sys.stderr)
            return 2

    if args.json:
        print(json.dumps({
            "ready": ready,
            "decisions": len(rows),
            "counts": counts,
            "errors": errors,
            "warnings": warnings,
        }, indent=2))
    else:
        print(f"{'READY' if ready else 'NOT READY'}: {len(rows)} decision(s) -- "
              + ", ".join(f"{counts[s]} {s}" for s in sorted(counts)))
        for error in errors:
            print(f"  ERROR: {error}")
        for warning in warnings:
            print(f"  Warning: {warning}")
        if ready and not warnings:
            print("  Every decision has an owner, a reason, and a live status.")
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())

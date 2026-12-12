import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from decision_log_check import check, load_rows, main, render_report  # noqa: E402

TODAY = date(2026, 12, 12)
HEADER = ("id,date,decision,decided_by,status,reason,options_considered,"
          "source,superseded_by,review_by\n")
ROOT = os.path.join(os.path.dirname(__file__), "..")


def row(**overrides):
    base = {
        "id": "DEC-001", "date": "2026-11-01", "decision": "Ship without SSO",
        "decided_by": "Head of Product", "status": "accepted",
        "reason": "Vendor contract unsigned", "options_considered": "Delay launch",
        "source": "Meeting notes", "superseded_by": "", "review_by": "2027-05-01",
    }
    base.update(overrides)
    return base


class CheckTests(unittest.TestCase):
    def test_clean_row_passes(self):
        errors, warnings, counts = check([row()], TODAY)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(counts["accepted"], 1)

    def test_missing_decided_by_is_error(self):
        errors, _, _ = check([row(decided_by="")], TODAY)
        self.assertTrue(any("missing decided_by" in e for e in errors))

    def test_missing_decision_is_error(self):
        errors, _, _ = check([row(decision=" ")], TODAY)
        self.assertTrue(any("missing decision" in e for e in errors))

    def test_missing_id_is_error(self):
        errors, _, _ = check([row(id="")], TODAY)
        self.assertTrue(any("missing id" in e for e in errors))

    def test_duplicate_id_is_error(self):
        errors, _, _ = check([row(), row(decision="Other call")], TODAY)
        self.assertTrue(any("duplicate id" in e for e in errors))

    def test_invalid_status_is_error(self):
        errors, _, _ = check([row(status="done")], TODAY)
        self.assertTrue(any("invalid status 'done'" in e for e in errors))

    def test_status_is_case_insensitive(self):
        errors, _, counts = check([row(status="Accepted")], TODAY)
        self.assertEqual(errors, [])
        self.assertEqual(counts["accepted"], 1)

    def test_invalid_date_is_error(self):
        errors, _, _ = check([row(date="01/11/2026")], TODAY)
        self.assertTrue(any("invalid date" in e for e in errors))

    def test_missing_date_is_error(self):
        errors, _, _ = check([row(date="")], TODAY)
        self.assertTrue(any("missing date" in e for e in errors))

    def test_future_date_warns(self):
        _, warnings, _ = check([row(date="2027-01-01")], TODAY)
        self.assertTrue(any("in the future" in w for w in warnings))

    def test_accepted_without_reason_is_error(self):
        errors, _, _ = check([row(reason="")], TODAY)
        self.assertTrue(any("no reason" in e for e in errors))

    def test_proposed_without_reason_is_allowed(self):
        errors, _, _ = check([row(status="proposed", reason="", date="2026-12-10")], TODAY)
        self.assertEqual(errors, [])

    def test_accepted_without_options_warns(self):
        _, warnings, _ = check([row(options_considered="")], TODAY)
        self.assertTrue(any("options_considered" in w for w in warnings))

    def test_accepted_without_source_warns(self):
        _, warnings, _ = check([row(source="")], TODAY)
        self.assertTrue(any("no source" in w for w in warnings))

    def test_accepted_without_review_by_warns(self):
        _, warnings, _ = check([row(review_by="")], TODAY)
        self.assertTrue(any("no review_by" in w for w in warnings))

    def test_overdue_review_warns(self):
        _, warnings, _ = check([row(review_by="2026-10-01")], TODAY)
        self.assertTrue(any("has passed" in w for w in warnings))

    def test_invalid_review_by_is_error(self):
        errors, _, _ = check([row(review_by="soon")], TODAY)
        self.assertTrue(any("invalid review_by" in e for e in errors))

    def test_stale_proposal_warns(self):
        _, warnings, _ = check([row(status="proposed", date="2026-06-01")], TODAY)
        self.assertTrue(any("still not decided" in w for w in warnings))

    def test_recent_proposal_does_not_warn(self):
        _, warnings, _ = check([row(status="proposed", date="2026-12-01")], TODAY)
        self.assertFalse(any("still not decided" in w for w in warnings))

    def test_superseded_without_target_is_error(self):
        errors, _, _ = check([row(status="superseded")], TODAY)
        self.assertTrue(any("superseded_by is empty" in e for e in errors))

    def test_superseded_with_valid_target_passes(self):
        rows = [row(status="superseded", superseded_by="DEC-002"),
                row(id="DEC-002", decision="Add SSO")]
        errors, _, _ = check(rows, TODAY)
        self.assertEqual(errors, [])

    def test_superseded_by_unknown_id_is_error(self):
        errors, _, _ = check([row(status="superseded", superseded_by="DEC-099")], TODAY)
        self.assertTrue(any("not in the log" in e for e in errors))

    def test_superseded_by_self_is_exactly_one_error(self):
        errors, _, _ = check([row(status="superseded", superseded_by="DEC-001")], TODAY)
        self.assertEqual(len(errors), 1)
        self.assertIn("points at itself", errors[0])

    def test_superseded_by_with_accepted_status_is_error(self):
        rows = [row(superseded_by="DEC-002"), row(id="DEC-002", decision="Add SSO")]
        errors, _, _ = check(rows, TODAY)
        self.assertTrue(any("set status to superseded" in e for e in errors))

    def test_supersede_cycle_is_error(self):
        rows = [row(status="superseded", superseded_by="DEC-002"),
                row(id="DEC-002", decision="B", status="superseded",
                    superseded_by="DEC-001")]
        errors, _, _ = check(rows, TODAY)
        self.assertTrue(any("cycles" in e for e in errors))

    def test_duplicate_decision_text_warns(self):
        rows = [row(), row(id="DEC-002")]
        _, warnings, _ = check(rows, TODAY)
        self.assertTrue(any("same decision text" in w for w in warnings))

    def test_counts_cover_all_statuses(self):
        rows = [row(), row(id="DEC-002", decision="B", status="rejected"),
                row(id="DEC-003", decision="C", status="proposed", date="2026-12-10")]
        _, _, counts = check(rows, TODAY)
        self.assertEqual(counts, {"accepted": 1, "proposed": 1,
                                  "rejected": 1, "superseded": 0})


class LoadAndCliTests(unittest.TestCase):
    def write(self, text):
        handle = tempfile.NamedTemporaryFile(
            "w", suffix=".csv", delete=False, encoding="utf-8")
        handle.write(text)
        handle.close()
        self.addCleanup(os.unlink, handle.name)
        return handle.name

    def test_blank_file_rejected(self):
        rows, problem = load_rows(self.write(""))
        self.assertIsNone(rows)
        self.assertIn("empty", problem)

    def test_header_only_rejected(self):
        rows, problem = load_rows(self.write(HEADER))
        self.assertIsNone(rows)
        self.assertIn("blank", problem)

    def test_missing_column_rejected(self):
        rows, problem = load_rows(self.write("id,date,decision\nDEC-1,2026-01-01,X\n"))
        self.assertIsNone(rows)
        self.assertIn("missing column", problem)

    def test_bom_and_blank_lines_tolerated(self):
        path = self.write("\ufeff" + HEADER +
                          "DEC-001,2026-11-01,Ship,Lead,accepted,Why,Other,Notes,,2027-05-01\n\n")
        rows, problem = load_rows(path)
        self.assertIsNone(problem)
        self.assertEqual(len(rows), 1)

    def test_extra_fields_row_rejected(self):
        path = self.write(HEADER + "DEC-001,2026-11-01,Ship, now,Lead,accepted,Why,Other,Notes,,2027-05-01\n")
        rows, problem = load_rows(path)
        self.assertIsNone(rows)
        self.assertIn("more fields than the header", problem)

    def test_duplicate_column_rejected(self):
        path = self.write("id," + HEADER + "DEC-999,DEC-001,2026-11-01,Ship,Lead,accepted,Why,Other,Notes,,2027-05-01\n")
        rows, problem = load_rows(path)
        self.assertIsNone(rows)
        self.assertIn("duplicate column", problem)

    def test_compact_date_rejected(self):
        errors, _, _ = check([row(date="20261101", review_by="20270501")], TODAY)
        self.assertTrue(any("invalid date" in e for e in errors))
        self.assertTrue(any("invalid review_by" in e for e in errors))

    def test_missing_file_exit_2(self):
        self.assertEqual(main(["/nonexistent/log.csv"]), 2)

    def test_bad_today_exit_2(self):
        path = self.write(HEADER + "DEC-001,2026-11-01,Ship,Lead,accepted,Why,Other,Notes,,2027-05-01\n")
        self.assertEqual(main([path, "--today", "next week"]), 2)

    def test_clean_example_exit_0(self):
        path = os.path.join(ROOT, "examples", "clean-decision-log.csv")
        self.assertEqual(main([path, "--today", "2026-12-12"]), 0)

    def test_broken_example_exit_1(self):
        path = os.path.join(ROOT, "examples", "broken-decision-log.csv")
        self.assertEqual(main([path, "--today", "2026-12-12"]), 1)

    def test_blank_example_exit_2(self):
        path = os.path.join(ROOT, "examples", "blank-decision-log.csv")
        self.assertEqual(main([path, "--today", "2026-12-12"]), 2)

    def test_strict_turns_warning_into_exit_1(self):
        path = self.write(HEADER + "DEC-001,2026-11-01,Ship,Lead,accepted,Why,,,,\n")
        self.assertEqual(main([path, "--today", "2026-12-12"]), 0)
        self.assertEqual(main([path, "--today", "2026-12-12", "--strict"]), 1)

    def test_json_output_shape(self):
        path = os.path.join(ROOT, "examples", "clean-decision-log.csv")
        out = subprocess.run(
            [sys.executable, os.path.join(ROOT, "decision_log_check.py"),
             path, "--today", "2026-12-12", "--json"],
            capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)
        payload = json.loads(out.stdout)
        self.assertTrue(payload["ready"])
        self.assertEqual(payload["decisions"], 6)
        self.assertEqual(payload["errors"], [])

    def test_report_written(self):
        path = os.path.join(ROOT, "examples", "broken-decision-log.csv")
        with tempfile.TemporaryDirectory() as tmp:
            report = os.path.join(tmp, "report.md")
            self.assertEqual(
                main([path, "--today", "2026-12-12", "--report", report]), 1)
            with open(report, encoding="utf-8") as handle:
                text = handle.read()
        self.assertIn("# Decision log report", text)
        self.assertIn("Overdue for review: DEC-006", text)
        self.assertIn("Accepted decisions still in force", text)

    def test_report_bad_path_exit_2(self):
        path = os.path.join(ROOT, "examples", "clean-decision-log.csv")
        self.assertEqual(
            main([path, "--today", "2026-12-12",
                  "--report", "/nonexistent-dir/report.md"]), 2)

    def test_render_report_clean(self):
        rows = [row()]
        errors, warnings, counts = check(rows, TODAY)
        text = render_report(rows, errors, warnings, counts, TODAY)
        self.assertIn("Nothing.", text)
        self.assertIn("DEC-001: Ship without SSO", text)


if __name__ == "__main__":
    unittest.main()

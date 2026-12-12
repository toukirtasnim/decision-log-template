# Changelog

## v1.0.0 — 2026-12-12

- Automated Excel workbook (`decision-log-template.xlsx`): Dashboard with KPI
  tiles and charts, status/superseded-by dropdowns, conditional formatting
  for overdue reviews and stale proposals, formula columns, Instructions sheet.
- Decision log template in CSV and Markdown (ten fields, four statuses).
- Offline validator: owners, reasons, honest statuses, supersede links that
  resolve and do not cycle, stale proposals, overdue reviews.
- `--json`, `--report`, `--strict`, `--today`; exit codes 0/1/2.
- Worked clean example, deliberately broken example, blank template.
- 30-minute workshop guide. 44 tests, standard library only.

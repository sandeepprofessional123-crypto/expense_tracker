# Input Reconciliation — Codebase vs PRD

## Input: expense-tracker codebase (app.py, templates/, database/db.py, static/)

### Gaps / Alignment Notes

1. **app.py scaffold confirms teaching-first structure** — Routes are placeholder stubs (`return "coming in Step N"`), confirming the PRD's teaching scaffold framing. The blueprint refactor described in the architecture is not yet reflected in app.py; PRD correctly scopes this as future student work.

2. **landing.html bar-chart mock is CSS/HTML only** — The visual is a static CSS mock, not a real chart. Confirms the PRD `[NOTE FOR PM]` callout in §6.2 about chart expectations. No gap.

3. **landing.html: "Join thousands of people"** — Aspirational marketing copy not grounded in actual user count. Not a PRD gap; worth flagging for landing page copy review before any public launch. Captured in review-rubric.md.

4. **database/db.py is blank stub** — Confirms FR-12, FR-13, FR-14 are the correct teaching deliverables. No gap.

5. **Only 4 categories shown in landing mock** (Bills, Food, Health, Transport) — PRD documents 7 (adding Shopping, Entertainment, Other). Architecture schema CHECK constraint lists all 7. The mock only shows top-4 by amount — this is display, not definition. No gap; PRD is correct.

6. **No `requirements.txt` content checked** — requirements.txt exists in the file tree but was not read. Flask version, Werkzeug version, and pytest versions in the architecture table should be verified against requirements.txt before final delivery. Recommend checking.

7. **No existing tests directory** — `tests/` described in architecture is not yet in the scaffold. PRD does not promise tests in v1 scope — this is a teaching deliverable, not a PRD gap.

### Summary
No PRD content gaps found from codebase reconciliation. One action item: verify requirements.txt versions match architecture's stack table before final delivery.

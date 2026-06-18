---
story: 2.3
title: Date Filter on Dashboard
epic: 2 — Expense Tracking & Dashboard
status: ready
requirements: FR-11
---

# Story 2.3: Date Filter on Dashboard

As an authenticated User,
I want to filter my expense list by a start date, end date, or both,
So that I can focus on my spending within a specific time period.

---

## File to Implement

**`app.py`** — extend the existing `GET /dashboard` route to read filter query params and conditionally restrict the expense list query. `templates/dashboard.html` already has the filter form markup.

---

## Technical Specification

### Extend `dashboard()` in `app.py`

Read filter params at the top of the handler:

```python
start_date = request.args.get("start_date", "").strip()
end_date   = request.args.get("end_date", "").strip()
```

Build the expense list query dynamically:

```python
query  = "SELECT * FROM expenses WHERE user_id = ?"
params = [user_id]

if start_date:
    query  += " AND date >= ?"
    params.append(start_date)
if end_date:
    query  += " AND date <= ?"
    params.append(end_date)

query += " ORDER BY date DESC, created_at DESC"

expenses = db.execute(query, params).fetchall()
```

Pass filter state to the template so input fields are pre-filled and the Clear link is conditionally shown:

```python
return render_template(
    "dashboard.html",
    expenses=expenses,
    summary=summary,
    monthly_total=monthly_total,
    today=today.isoformat(),
    start_date=start_date,
    end_date=end_date,
)
```

**The Monthly Summary query must NOT change** — it always covers the current calendar month regardless of the date filter.

### Template context additions
- `start_date` — string or `""` — pre-fills the filter start input
- `end_date` — string or `""` — pre-fills the filter end input
- Template should render a "Clear" link (to `/dashboard` with no params) when either filter is active

---

## Acceptance Criteria

**Given** I visit `GET /dashboard` with no query params,
**When** the page loads,
**Then** the filter inputs are empty and all my expenses are displayed

**Given** I enter a start date only and submit the filter form,
**When** the Dashboard renders with `?start_date=YYYY-MM-DD`,
**Then** the expense list shows only my expenses with `date >= start_date`
**And** the Monthly Summary remains unchanged (current calendar month, unfiltered)

**Given** I enter an end date only and submit,
**When** the Dashboard renders with `?end_date=YYYY-MM-DD`,
**Then** the expense list shows only my expenses with `date <= end_date`

**Given** I enter both a start and end date and submit,
**When** the Dashboard renders with both params,
**Then** the expense list shows only my expenses within the inclusive date range

**Given** the filter is active and no expenses match the range,
**When** the expense list renders,
**Then** the empty-state section is shown
**And** a "Clear" link is visible to remove the filter

**Given** the filter is active and I click "Clear",
**When** the Dashboard reloads without query params,
**Then** all my expenses are shown again

**Given** a filter is applied and I reload the page,
**When** the Dashboard renders with the same query params,
**Then** the same filtered list is shown
**And** the start_date and end_date inputs are pre-filled with the active filter values

---

## Dependencies

- Story 2.1 must be complete (the base `dashboard()` route must exist to extend).
- Story 2.2 must be complete (expense data must exist to test filtering).

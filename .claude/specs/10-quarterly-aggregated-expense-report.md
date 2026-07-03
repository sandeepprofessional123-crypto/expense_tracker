# Spec: Quarterly Aggregated Expense Report

## Overview
Add a quarterly expense report page that lets logged-in users see their spending
summarised by calendar quarter (Q1–Q4) and broken down by category within each
quarter. This gives users a higher-altitude view of their finances beyond the
per-transaction list on the profile page — helping them spot seasonal patterns
and compare total spend across three-month periods. The page is purely read-only:
no forms, no mutations, no new DB tables.

## Depends on
- Step 01 — Database setup (`expenses` table, `get_db()`)
- Step 02 — Registration (users must exist)
- Step 03 — Login / logout (route is login-protected)

## Routes
- `GET /reports/quarterly` — render the quarterly report for the logged-in user — logged-in only

## Database changes
No new tables or columns. All data comes from the existing `expenses` table.

A new query helper must be added to `database/queries.py`:
- `get_quarterly_breakdown(user_id)` — returns a list of quarters, each containing:
  - `label` — e.g. `"Q1 2026"`
  - `year` — integer
  - `quarter` — integer (1–4)
  - `total` — formatted string e.g. `"3,450.00"`
  - `categories` — list of `{name, amount, percent}` dicts, same shape as
    `get_category_breakdown()`, sorted by amount descending

  SQL: use `strftime('%m', date)` to derive the quarter, then GROUP BY year and
  quarter. Return quarters in reverse chronological order (most recent first).

## Templates
- **Create:** `templates/quarterly_report.html`
  - Extends `base.html`
  - Shows a card per quarter with: quarter label, total spend, category breakdown
    bars (reuse the same percent-bar pattern used in `profile.html`)
  - If no expenses exist, show an empty-state message: "No expenses recorded yet."
  - Use `url_for('quarterly_report')` for any self-referencing links

## Files to change
- `app.py` — add the `GET /reports/quarterly` route function `quarterly_report()`
- `database/queries.py` — add `get_quarterly_breakdown(user_id)` helper

## Files to create
- `templates/quarterly_report.html` — new report template
- `static/css/quarterly_report.css` — page-specific styles (import via block in template)

## New dependencies
No new dependencies. Uses only SQLite's built-in `strftime()` and existing helpers.

## Rules for implementation
- No SQLAlchemy or ORMs
- Parameterised queries only — never f-strings or string formatting in SQL
- Use `strftime('%Y', date)` and `strftime('%m', date)` in SQL to extract year
  and month; derive quarter in Python as `(month - 1) // 3 + 1`
- Passwords hashed with werkzeug (not relevant here but included for consistency)
- Use CSS variables — never hardcode hex values in the stylesheet
- All templates extend `base.html`
- Route must redirect to `url_for('login')` if `session.get('user_id')` is falsy
- DB logic belongs in `database/queries.py`, not inline in the route
- Percentage rounding: use the same `int(total/grand_total * 100)` pattern with
  remainder correction on the first item as used in `get_category_breakdown()`

## Definition of done
- [ ] `GET /reports/quarterly` renders without errors for a logged-in user
  who has expenses spread across multiple months
- [ ] Each quarter card shows the correct total matching the sum of expenses
  in that quarter (verifiable by manual addition or SQLite query)
- [ ] Category percentages within each quarter sum to 100
- [ ] Quarters are ordered most-recent first (e.g. Q2 2026 before Q1 2026)
- [ ] A user with no expenses sees the empty-state message, not an error
- [ ] An unauthenticated GET redirects to `/login`
- [ ] Demo user (demo@spendly.com / demo123) sees at least one quarter of data
  given the seeded expenses (April 2026)
- [ ] No raw SQL strings are constructed using f-strings or `.format()` in the
  new query helper

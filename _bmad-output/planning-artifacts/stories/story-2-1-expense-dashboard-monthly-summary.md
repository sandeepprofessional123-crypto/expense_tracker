---
story: 2.1
title: Expense Dashboard with Monthly Summary
epic: 2 — Expense Tracking & Dashboard
status: ready
requirements: FR-9, FR-10
---

# Story 2.1: Expense Dashboard with Monthly Summary

As an authenticated User,
I want to view all my expenses listed newest-first with a monthly spending summary,
So that I can see my complete transaction history and understand my current month's spending at a glance.

---

## File to Implement

**`app.py`** — implement the `GET /dashboard` route. `templates/dashboard.html` already exists.

---

## Technical Specification

### Route: `GET /dashboard`

```python
@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    user_id = session["user_id"]

    # Expense list — reverse-chronological (FR-9)
    expenses = db.execute(
        "SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC, created_at DESC",
        (user_id,)
    ).fetchall()

    # Monthly summary — current calendar month only (FR-10)
    import datetime
    today = datetime.date.today()
    month_start = today.strftime("%Y-%m-01")
    month_end   = today.strftime("%Y-%m-") + str(today.day).zfill(2)  # or use today.isoformat()

    summary = db.execute(
        """
        SELECT category, SUM(amount) as total
        FROM expenses
        WHERE user_id = ?
          AND date >= ?
          AND date <= ?
        GROUP BY category
        ORDER BY total DESC
        """,
        (user_id, month_start, today.isoformat())
    ).fetchall()

    monthly_total = sum(row["total"] for row in summary)

    return render_template(
        "dashboard.html",
        expenses=expenses,
        summary=summary,
        monthly_total=monthly_total,
        today=today.isoformat(),
    )
```

**Important:** The `expenses` table must already exist. It is created in Story 1.1 (`init_db()`). The query will return an empty list if no expenses have been logged yet — the template handles the empty state.

### Template context variables expected by `dashboard.html`
- `expenses` — list of expense Row objects (may be empty)
- `summary` — list of `(category, total)` rows for the current month (may be empty)
- `monthly_total` — float: sum of all expense amounts in the current month
- `today` — ISO date string `YYYY-MM-DD` (used by the date filter form default)

### `app.py` must already import
```python
import datetime
from config import CATEGORIES
```

---

## Acceptance Criteria

**Given** I am authenticated and visit `GET /dashboard`,
**When** the page loads,
**Then** I see the Dashboard page with my expenses (or empty state)
**And** the authenticated navbar shows Dashboard, Profile, and Log out links

**Given** I have one or more expenses,
**When** the expense list renders,
**Then** my expenses are listed in reverse-chronological order (newest date first)
**And** each row shows: date, category badge, description (or "—" if absent), and amount formatted as ₹X.XX
**And** each row has "Edit" and "Delete" action links

**Given** I have no expenses,
**When** the expense list renders,
**Then** an empty-state section is shown with a link to `/expenses/add`

**Given** two users each have expenses,
**When** each user views their Dashboard,
**Then** each user sees only their own expenses (user_id filter enforced)

**Given** I have at least one expense in the current calendar month,
**When** the Monthly Summary section renders,
**Then** I see a grand total for the current month
**And** each Category with at least one expense in the month is listed with its subtotal
**And** Categories with no expenses this month are not shown

**Given** I have no expenses in the current calendar month,
**When** the Monthly Summary section renders,
**Then** the section shows ₹0.00 or "No expenses this month"

---

## Dependencies

- Story 1.1 must be complete (`get_db()`, `expenses` table must exist).
- Story 1.4 must be complete (`login_required` decorator must be defined).

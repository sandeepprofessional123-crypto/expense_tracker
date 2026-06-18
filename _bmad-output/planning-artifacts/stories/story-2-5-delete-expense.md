---
story: 2.5
title: Delete Expense
epic: 2 — Expense Tracking & Dashboard
status: ready
requirements: FR-8
---

# Story 2.5: Delete Expense

As an authenticated User,
I want to permanently delete an expense I no longer need,
So that my expense history stays accurate and free of erroneous entries.

---

## File to Implement

**`app.py`** — implement `POST /expenses/<int:id>/delete`. No new template is needed.

---

## Technical Specification

### Route: `POST /expenses/<int:id>/delete`

```python
@app.route("/expenses/<int:id>/delete", methods=["POST"])
@login_required
def delete_expense(id):
    db = get_db()
    expense = db.execute(
        "SELECT id FROM expenses WHERE id = ? AND user_id = ?",
        (id, session["user_id"])
    ).fetchone()
    if expense is None:
        abort(403)

    db.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (id, session["user_id"])
    )
    db.commit()
    return redirect(url_for("dashboard"))
```

**Method: POST only.** The route must only accept POST requests. The delete action in `dashboard.html` must use a `<form method="POST">` — never a plain `<a>` link — to prevent accidental or CSRF-trivial deletion via GET.

**Ownership check (SECURITY CRITICAL):** The SELECT before DELETE verifies the expense belongs to `session["user_id"]`. If the expense doesn't exist or belongs to another user, `abort(403)`. The DELETE itself also filters by `user_id` as defense-in-depth.

**No confirmation step:** Per OQ-7 (resolved in PRD), deletion is immediate and permanent. No confirmation dialog or soft-delete.

### Dashboard delete button
`dashboard.html` already contains delete buttons. They should be inside a `<form>`:
```html
<form method="POST" action="{{ url_for('delete_expense', id=expense.id) }}">
    <button type="submit">Delete</button>
</form>
```

---

## Acceptance Criteria

**Given** I click "Delete" on an expense I own,
**When** the `POST /expenses/<id>/delete` handler runs,
**Then** the expense row is permanently removed from the `expenses` table
**And** I am redirected to `GET /dashboard` (HTTP 302)
**And** the deleted expense no longer appears in my expense list

**Given** an expense is deleted,
**When** the Monthly Summary recalculates on the next Dashboard load,
**Then** the category total and grand monthly total no longer include the deleted expense's amount

**Given** I attempt to delete an expense belonging to another user by guessing the URL,
**When** the ownership check runs (`WHERE id=? AND user_id=?`),
**Then** the expense is NOT deleted from the database
**And** I receive HTTP 403

**Given** I attempt to delete an expense ID that does not exist,
**When** the SELECT finds no matching row,
**Then** no database change is made
**And** I receive HTTP 403 (same path as ownership failure — no distinction exposed)

**Given** the deletion succeeds and I am redirected to Dashboard,
**When** the page renders,
**Then** my remaining expenses are still displayed correctly in reverse-chronological order

---

## Dependencies

- Story 1.1 must be complete (`get_db()`, `expenses` table).
- Story 1.4 must be complete (`login_required`, session management).
- Story 2.1 must be complete (dashboard as redirect target).
- Story 2.2 must be complete (expenses must exist to delete).

---

## Note

This is the final story. After Story 2.5, the complete Spendly application is implemented:
- Register → Login → Dashboard → Add / Edit / Delete Expenses → Monthly Summary → Date Filter → Profile → Logout.

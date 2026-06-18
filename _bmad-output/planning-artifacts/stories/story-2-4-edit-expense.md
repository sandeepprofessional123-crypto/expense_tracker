---
story: 2.4
title: Edit Expense
epic: 2 — Expense Tracking & Dashboard
status: ready
requirements: FR-7
---

# Story 2.4: Edit Expense

As an authenticated User,
I want to update the details of an expense I previously logged,
So that I can correct mistakes or fill in missing information.

---

## Files to Implement

**`app.py`** — implement `GET /expenses/<int:id>/edit` and `POST /expenses/<int:id>/edit`. `templates/edit_expense.html` already exists.

---

## Technical Specification

### Ownership check pattern (SECURITY CRITICAL)

Every handler that touches a specific expense by ID must verify the expense belongs to the current user:

```python
db = get_db()
expense = db.execute(
    "SELECT * FROM expenses WHERE id = ? AND user_id = ?",
    (id, session["user_id"])
).fetchone()
if expense is None:
    abort(403)
```

`abort(403)` returns HTTP 403 Forbidden. This single pattern prevents horizontal privilege escalation — a user guessing another user's expense ID gets nothing.

### Route: `GET /expenses/<int:id>/edit`

```python
@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_expense(id):
    db = get_db()
    expense = db.execute(
        "SELECT * FROM expenses WHERE id = ? AND user_id = ?",
        (id, session["user_id"])
    ).fetchone()
    if expense is None:
        abort(403)

    if request.method == "GET":
        return render_template(
            "edit_expense.html",
            expense=expense,
            categories=CATEGORIES,
        )
    # POST handling below
```

### Route: `POST /expenses/<int:id>/edit`

1. **Ownership check** — same as GET (already done above in the shared handler).
2. Read `amount_str`, `category`, `date`, `description` from `request.form`.
3. **Validate** using the same rules as Story 2.2 (amount > 0, valid category).
4. **Handle description:** empty string → `None`.
5. **Update:**
   ```python
   db.execute(
       "UPDATE expenses SET amount=?, category=?, date=?, description=? WHERE id=? AND user_id=?",
       (amount, category, date, description or None, id, session["user_id"])
   )
   db.commit()
   ```
   The `WHERE id=? AND user_id=?` in the UPDATE clause is a defense-in-depth measure even after the earlier ownership check.
6. **PRG redirect:** `return redirect(url_for("dashboard"))`

### On validation failure
Re-render `edit_expense.html` with the submitted values (not the original DB values):
```python
return render_template(
    "edit_expense.html",
    expense=expense,
    categories=CATEGORIES,
    error=error_message,
    form=request.form,
)
```

### Template context variables expected by `edit_expense.html`
- `expense` — the original expense Row (used for ID and fallback display)
- `categories` — `CATEGORIES` list
- `error` — optional error string
- `form` — `request.form` for re-populating fields on error

---

## Acceptance Criteria

**Given** I click "Edit" on an expense I own,
**When** `GET /expenses/<id>/edit` loads,
**Then** the edit form is pre-filled with the expense's current amount, category, date, and description
**And** a "← Back to Dashboard" link is present

**Given** I update fields with valid values and submit,
**When** `POST /expenses/<id>/edit` processes the data,
**Then** the expense row in the database is updated
**And** I am redirected to `GET /dashboard` (HTTP 302)
**And** the updated values appear in my expense list

**Given** I submit with an invalid amount (zero, negative, or non-numeric),
**When** the handler processes the data,
**Then** no update is made to the database
**And** the form is re-rendered (HTTP 200) with a validation error
**And** the form retains the values I submitted

**Given** I manually construct a URL to edit an expense belonging to another user,
**When** `GET /expenses/<id>/edit` is requested with my session,
**Then** I receive HTTP 403
**And** the other user's expense data is not displayed to me

**Given** I submit a POST to edit another user's expense by guessing the URL,
**When** the ownership check runs (`WHERE id=? AND user_id=?`),
**Then** no update is made to the database
**And** I receive HTTP 403

---

## Dependencies

- Story 1.1 must be complete (`get_db()`, `expenses` table).
- Story 1.4 must be complete (`login_required`, session management).
- Story 2.1 must be complete (dashboard as redirect target).
- Story 2.2 must be complete (expenses must exist to edit).

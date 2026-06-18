---
story: 2.2
title: Add Expense
epic: 2 — Expense Tracking & Dashboard
status: ready
requirements: FR-6
---

# Story 2.2: Add Expense

As an authenticated User,
I want to log a new expense with amount, category, date, and an optional description,
So that I can record a transaction immediately after it occurs.

---

## Files to Implement

**`app.py`** — implement `GET /expenses/add` and `POST /expenses/add`. `templates/add_expense.html` already exists.

---

## Technical Specification

### Route: `GET /expenses/add`

```python
@app.route("/expenses/add", methods=["GET", "POST"])
@login_required
def add_expense():
    import datetime
    today = datetime.date.today().isoformat()

    if request.method == "GET":
        return render_template(
            "add_expense.html",
            categories=CATEGORIES,
            today=today,
        )
    # POST handling below
```

### Route: `POST /expenses/add`

1. Read from `request.form`: `amount_str`, `category`, `date`, `description`.
2. **Validate amount:**
   - Try `float(amount_str)` — catch `ValueError` and treat as invalid.
   - If `amount <= 0`, re-render with error `"Amount must be a positive number."`.
3. **Validate category:**
   - Must be in `CATEGORIES` (imported from `config.py`).
   - If not, re-render with error `"Please select a valid category."`.
4. **Default date:**
   - If `date` is empty or not provided, use `datetime.date.today().isoformat()`.
5. **Handle description:**
   - Strip whitespace; if empty string, store as `None` (not empty string).
6. **Insert:**
   ```python
   db.execute(
       "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?, ?, ?, ?, ?)",
       (session["user_id"], amount, category, date, description or None)
   )
   db.commit()
   ```
   Use `?` parameterized placeholders — no string interpolation.
7. **PRG redirect:** `return redirect(url_for("dashboard"))`

### On validation failure
Re-render with the form values preserved so the user doesn't have to retype everything:
```python
return render_template(
    "add_expense.html",
    categories=CATEGORIES,
    today=today,
    error=error_message,
    form=request.form,
)
```

### Template context variables expected by `add_expense.html`
- `categories` — `CATEGORIES` list from `config.py`
- `today` — ISO date string for the date field default
- `error` — optional error string
- `form` — `request.form` object for re-populating fields on error

---

## Acceptance Criteria

**Given** I visit `GET /expenses/add`,
**When** the page loads,
**Then** I see a form with: amount (number), category dropdown (all 7 categories), date (defaults to today), description (optional text)
**And** a "← Back to Dashboard" link is present

**Given** I submit with amount > 0, a valid category, and a valid date,
**When** `POST /expenses/add` processes the data,
**Then** a new row is inserted in `expenses` with `user_id = session["user_id"]`
**And** I am redirected to `GET /dashboard` (HTTP 302)
**And** the new expense appears at the top of my expense list

**Given** I leave the description field blank and submit,
**When** the expense is saved,
**Then** the `description` column is stored as `NULL` (not empty string)
**And** the Dashboard shows "—" for that expense's description

**Given** I submit with amount = 0 or a negative number,
**When** the handler processes the data,
**Then** no expense is saved
**And** the form is re-rendered (HTTP 200) with the error "Amount must be a positive number."
**And** my other field values are preserved in the re-rendered form

**Given** I submit with a non-numeric value in the amount field,
**When** the handler processes the data,
**Then** no expense is saved and a validation error is shown

**Given** I submit without selecting a category,
**When** the handler processes the data,
**Then** no expense is saved and a category validation error is shown

**Given** I leave the date field empty and submit,
**When** the handler processes the data,
**Then** today's date is used as the expense date

**Given** a second user is also authenticated and adds an expense,
**When** each user views their Dashboard,
**Then** each expense is associated only with its creator's `user_id`

---

## Dependencies

- Story 1.1 must be complete (`get_db()`, `expenses` table).
- Story 1.4 must be complete (`login_required` decorator, session management).
- Story 2.1 must be complete (dashboard route must exist as the PRG redirect target).

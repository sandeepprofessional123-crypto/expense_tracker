---
story: 1.3
title: User Login
epic: 1 — User Accounts & Access
status: ready
requirements: FR-2
---

# Story 1.3: User Login

As a registered User,
I want to sign in to Spendly with my email and password,
So that I can access my private expense data securely.

---

## File to Implement

**`app.py`** — implement the `POST /login` route handler. The `GET /login` route and `templates/login.html` already exist.

---

## Technical Specification

### Route: `POST /login`

1. Read `email` and `password` from `request.form`.
2. **Look up the user:**
   - `SELECT * FROM users WHERE email = ?`
   - Use parameterized `?` — no string interpolation.
3. **Verify the password:**
   - `from werkzeug.security import check_password_hash`
   - If no user row returned OR `check_password_hash(user["password_hash"], password)` is `False`:
     - Return `render_template("login.html", error="Invalid email or password.")`
     - **The same generic message for both cases** — never reveal whether the email exists.
4. **Start the session:**
   - `session.clear()` first (prevents session fixation).
   - `session["user_id"] = user["id"]`
5. **Redirect (PRG pattern):**
   - Check `request.args.get("next")` — if present and starts with `/`, redirect there.
   - Otherwise redirect to `url_for("dashboard")`.

### Already-logged-in guard (GET /login)
Add to the existing GET handler: if `"user_id" in session`, redirect to `url_for("dashboard")` before rendering the form.

---

## Acceptance Criteria

**Given** I visit `GET /login`,
**When** the page loads,
**Then** I see a login form with email and password fields

**Given** I submit valid credentials (registered email + correct password),
**When** `POST /login` processes the data,
**Then** `session["user_id"]` is set to my user ID
**And** I am redirected to `GET /dashboard` (HTTP 302)

**Given** I submit a registered email with an incorrect password,
**When** `POST /login` processes the data,
**Then** no session is created
**And** the form is re-rendered with the error "Invalid email or password."
**And** the error does NOT indicate whether the email is registered

**Given** I submit an email that is not registered,
**When** `POST /login` processes the data,
**Then** no session is created
**And** the form is re-rendered with the same generic error "Invalid email or password."

**Given** I am already authenticated and visit `GET /login`,
**When** the page would otherwise load,
**Then** I am redirected to `GET /dashboard` without seeing the login form

---

## Dependencies

- Story 1.1 must be complete (`get_db()`, `users` table must exist).
- Story 1.2 must be complete (a registered user must exist to test login).

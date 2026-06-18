---
story: 1.2
title: User Registration
epic: 1 — User Accounts & Access
status: ready
requirements: FR-1
---

# Story 1.2: User Registration

As a Visitor,
I want to register for a Spendly account using my full name, email address, and a password,
So that I can start tracking my personal expenses with a secure, private account.

---

## File to Implement

**`app.py`** — implement the `POST /register` route handler. The `GET /register` route and `templates/register.html` already exist.

---

## Technical Specification

### Route: `POST /register`

The GET handler already returns `render_template("register.html")`. Add the POST handler:

1. Read `name`, `email`, `password` from `request.form`.
2. **Validate:**
   - All three fields must be non-empty strings (strip whitespace).
   - Email must contain `@` and at least one `.` after the `@` (basic format check; no need for a full regex library).
   - Return `render_template("register.html", error="...")` for any failure — do NOT redirect on error.
3. **Check for duplicate email:**
   - Query `SELECT id FROM users WHERE email = ?` with the submitted email.
   - If a row is returned, re-render the form with error `"An account with this email already exists."`.
4. **Hash the password:**
   - `from werkzeug.security import generate_password_hash`
   - `password_hash = generate_password_hash(password)`
   - **Never store the raw password.**
5. **Insert the user:**
   - `INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)`
   - Use parameterized `?` placeholders — no string interpolation.
   - Commit the connection.
6. **Redirect (PRG pattern):**
   - On success, return `redirect(url_for("login"))`.

### Error messages (use these exact strings for test compatibility)
- Empty field: `"Name, email, and password are required."`
- Invalid email format: `"Please enter a valid email address."`
- Duplicate email: `"An account with this email already exists."`

---

## Acceptance Criteria

**Given** I visit `GET /register`,
**When** the page loads,
**Then** I see a registration form with fields for full name, email address, and password

**Given** I submit the form with a valid name, a unique email, and a password,
**When** `POST /register` processes the data,
**Then** a new row is inserted in the `users` table
**And** the stored `password_hash` is NOT equal to the submitted password
**And** I am redirected to `GET /login` (HTTP 302)

**Given** I submit with an email address already registered,
**When** `POST /register` processes the data,
**Then** no new row is inserted in `users`
**And** the form is re-rendered (HTTP 200) with the error "An account with this email already exists."

**Given** I submit with an empty name, empty email, or empty password,
**When** `POST /register` processes the data,
**Then** the form is re-rendered with a validation error
**And** no row is inserted in `users`

**Given** I submit with an email that is not in valid email format,
**When** `POST /register` processes the data,
**Then** the form is re-rendered with a validation error
**And** no row is inserted in `users`

---

## Dependencies

- Story 1.1 must be complete (`users` table must exist, `get_db()` must work).

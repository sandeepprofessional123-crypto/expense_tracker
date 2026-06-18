---
stepsCompleted: [1, 2, 3, 4]
inputDocuments:
  - _bmad-output/planning-artifacts/prds/prd-expense-tracker-2026-06-16/prd.md
  - _bmad-output/planning-artifacts/architecture.md
---

# Spendly — Epic Breakdown

## Overview

This document provides the complete epic and story breakdown for the Spendly personal expense tracker, decomposing requirements from the PRD and Architecture into implementable, sequentially-ordered stories for a single developer or AI dev agent.

---

## Requirements Inventory

### Functional Requirements

FR-1: A Visitor can create a User account by submitting a valid name, email, and password. Password is stored as a hash; duplicate emails are rejected with an error; on success the User is redirected to `/login`.

FR-2: A Visitor can authenticate with a registered email and password to start a Session. Correct credentials redirect to Dashboard; incorrect credentials display a generic error without revealing which field failed.

FR-3: An authenticated User can end their Session by visiting `/logout`. Session data is cleared; subsequent protected route visits redirect to `/login`.

FR-4: All routes except `/`, `/register`, and `/login` require an active Session. Unauthenticated requests redirect to `/login?next=<original-path>`. On successful login the User is returned to their intended destination.

FR-5: An authenticated User can view their profile at `/profile`, showing name, email, and join date. Unauthenticated access redirects to `/login`.

FR-6: An authenticated User can create an Expense at `/expenses/add`. Amount must be a positive decimal; category must be one of the seven predefined values; date defaults to today; description is optional (max 255 chars). On success the User is redirected to Dashboard and the Expense is visible. A User cannot see or modify another User's Expenses.

FR-7: An authenticated User can update an Expense they own at `/expenses/<id>/edit`. All fields pre-populated; same validation as FR-6. Attempting to edit another User's Expense returns 403 or redirects to Dashboard. On success the User is redirected to Dashboard.

FR-8: An authenticated User can permanently delete an Expense they own at `/expenses/<id>/delete`. Deletion is permanent. Attempting to delete another User's Expense returns 403 or redirects to Dashboard. On success the User is redirected to Dashboard.

FR-9: An authenticated User can view all their Expenses on the Dashboard in reverse-chronological order. Each row shows date, category, description (or "—"), and amount. Edit and Delete actions available per row. Empty state shown when no Expenses exist.

FR-10: The Dashboard displays a Monthly Summary — grand total and per-category totals — for the current calendar month, showing only the current User's Expenses. Only Categories with at least one Expense in the month are shown.

FR-11: An authenticated User can filter the Expense list by start date, end date, or both using a form at the top of the Dashboard. Filtering applies to the list only; Monthly Summary remains anchored to the current calendar month. A Clear link restores the full list. Filter state is reflected in query params.

FR-12: `get_db()` returns a `sqlite3.Connection` with `row_factory = sqlite3.Row` and `PRAGMA foreign_keys = ON`. Rows support column-name access; FK constraints are enforced on every connection.

FR-13: `init_db()` creates all required tables using `CREATE TABLE IF NOT EXISTS`. Safe to call on an already-initialized database — no errors raised, no existing data dropped. Minimum schema: `users` (id, name, email, password_hash, created_at) and `expenses` (id, user_id FK→users, amount, category, date, description, created_at).

FR-14: `seed_db()` inserts at least one User and multiple Expenses across different Categories with realistic INR amounts. Uses `INSERT OR IGNORE` on the user row and a count-check before inserting expenses; safe to call multiple times.

---

### Non-Functional Requirements

NFR-1: Passwords must be hashed using `werkzeug.security.generate_password_hash` before storage. Plaintext passwords must never be written to the database.

NFR-2: All SQL queries must use `?` positional parameterization. String interpolation or `.format()` in SQL is strictly forbidden.

NFR-3: Jinja2 auto-escaping (enabled by default for `.html` templates) protects against XSS in all rendered output.

NFR-4: Every expense query that mutates data (edit, delete) must verify ownership by filtering `AND user_id = session['user_id']`. Missing this check is a security defect.

NFR-5: Sessions must be cleared via `session.clear()` on logout. The `SECRET_KEY` must be loaded from `os.environ.get()` and never hardcoded in committed source.

NFR-6: Database-level constraints enforce data integrity: `CHECK (amount > 0)`, `CHECK (category IN (...))`, `UNIQUE` on `users.email`, and `FOREIGN KEY (user_id) REFERENCES users(id)`.

NFR-7: The application runs locally only in v1. `debug=True` is acceptable for local development. No deployment configuration is required.

---

### Additional Requirements (from Architecture)

- **No ORM**: All database access uses raw `sqlite3` with `?` parameterized queries. SQLAlchemy or similar must not be introduced.
- **PRG Pattern**: All successful form submissions (register, login, add/edit/delete expense) must redirect after POST. The browser must land on a GET after a mutation.
- **Inline error display**: Validation errors are passed to templates as an `error` string and rendered via `{% if error %}` in the template. Flash messages are not used.
- **`login_required` decorator**: Implemented once in `app.py` and applied to every authenticated route. The decorator preserves the intended URL via `?next=<path>`.
- **`CATEGORIES` constant**: Defined in `config.py`, imported in `app.py`, and passed as template context wherever a category dropdown is needed. Categories must never be hardcoded in route logic or templates.
- **Date format**: Dates stored and compared as `YYYY-MM-DD` ISO text in SQLite, HTML date inputs, and Jinja2 templates consistently.
- **`get_db()` per request**: Called once at the top of each route handler. Not called multiple times within a single request.
- **Login error**: Always use the generic message "Invalid email or password." — never reveal whether the email exists.
- **`session.clear()` before setting session on login**: Prevents session fixation.
- **Ownership check pattern**: Before any edit/delete, fetch the expense with `WHERE id = ? AND user_id = ?`. If `None`, return 403 or redirect.

---

### UX Design Requirements

No UX specification document was provided. The UI scaffold (templates and CSS design system) is already implemented. UX requirements are captured inline in the PRD and reflected in the acceptance criteria below.

---

### FR Coverage Map

FR-1: Epic 1 — User Registration (Story 1.2)
FR-2: Epic 1 — User Login (Story 1.3)
FR-3: Epic 1 — User Logout (Story 1.4)
FR-4: Epic 1 — Route Protection via `login_required` decorator (Story 1.4)
FR-5: Epic 1 — User Profile page (Story 1.5)
FR-6: Epic 2 — Add Expense form and handler (Story 2.2)
FR-7: Epic 2 — Edit Expense form and handler (Story 2.4)
FR-8: Epic 2 — Delete Expense handler (Story 2.5)
FR-9: Epic 2 — Expense list on Dashboard (Story 2.1)
FR-10: Epic 2 — Monthly Summary on Dashboard (Story 2.1)
FR-11: Epic 2 — Date filter on Dashboard (Story 2.3)
FR-12: Epic 1 — `get_db()` implementation (Story 1.1)
FR-13: Epic 1 — `init_db()` implementation (Story 1.1)
FR-14: Epic 1 — `seed_db()` implementation (Story 1.1)

---

## Epic List

### Epic 1: User Accounts & Access
Users can set up the database, create a Spendly account, sign in securely, view their profile, and sign out. This epic establishes the complete authentication foundation that all subsequent features depend on.
**FRs covered:** FR-1, FR-2, FR-3, FR-4, FR-5, FR-12, FR-13, FR-14

### Epic 2: Expense Tracking & Dashboard
Users can view their expense dashboard with a monthly spending summary, log new expenses, filter by date range, and edit or delete existing entries. This epic delivers the complete core product loop.
**FRs covered:** FR-6, FR-7, FR-8, FR-9, FR-10, FR-11

---

## Epic 1: User Accounts & Access

Enable users to set up the application database, register for a personal account, sign in and out securely, and view their account profile. This epic produces a fully functional authentication layer that gates all subsequent features.

---

### Story 1.1: Database Layer Setup

As a developer/student,
I want to implement `get_db()`, `init_db()`, and `seed_db()` in `database/db.py`,
So that the application has a working SQLite data store with correct connection settings, idempotent schema creation, and sample data for development.

**Acceptance Criteria:**

**Given** `get_db()` is implemented and called,
**When** the function executes,
**Then** it returns a `sqlite3.Connection` object
**And** `connection.row_factory` is set to `sqlite3.Row`
**And** `PRAGMA foreign_keys` returns `1` (enabled) on that connection

**Given** `get_db()` returns a connection,
**When** a query is executed and a row is fetched,
**Then** the row supports column-name access (e.g. `row["email"]`) without error

**Given** `init_db()` is called on an empty database,
**When** execution completes without error,
**Then** a `users` table exists with columns: `id`, `name`, `email`, `password_hash`, `created_at`
**And** an `expenses` table exists with columns: `id`, `user_id`, `amount`, `category`, `date`, `description`, `created_at`
**And** `expenses.user_id` is a foreign key referencing `users.id`
**And** `expenses.amount` has a `CHECK (amount > 0)` constraint
**And** `expenses.category` has a `CHECK (category IN ('Food','Bills','Health','Transport','Shopping','Entertainment','Other'))` constraint

**Given** `init_db()` is called on a database that already has tables and data,
**When** execution completes,
**Then** no error is raised
**And** the existing rows are not deleted or altered

**Given** `seed_db()` is called on an initialized database,
**When** execution completes,
**Then** at least one row exists in `users`
**And** at least three rows exist in `expenses` spanning at least two different categories
**And** all expense amounts are positive INR values (e.g. 500.00, 1200.00)
**And** all seeded expenses have a valid `user_id` that matches a row in `users`

**Given** `seed_db()` is called a second time on a database that already contains seed data,
**When** execution completes,
**Then** no duplicate user rows are created (INSERT OR IGNORE behavior)
**And** no error is raised

---

### Story 1.2: User Registration

As a Visitor,
I want to register for a Spendly account using my full name, email address, and a password,
So that I can start tracking my personal expenses with a secure, private account.

**Acceptance Criteria:**

**Given** I visit `GET /register`,
**When** the page loads,
**Then** I see a registration form with fields for full name, email address, and password
**And** the page title is "Create account — Spendly"

**Given** I submit the form with a valid name, a unique email, and a password,
**When** the POST `/register` handler processes the data,
**Then** a new row is inserted in the `users` table
**And** the stored `password_hash` is NOT equal to the submitted password (it is a hash)
**And** I am redirected to `GET /login`

**Given** I submit with an email address already registered in the system,
**When** the POST `/register` handler processes the data,
**Then** no new row is inserted in `users`
**And** the form is re-rendered (HTTP 200) with an error message such as "An account with this email already exists."

**Given** I submit with an empty name, empty email, or empty password field,
**When** the POST `/register` handler processes the data,
**Then** the form is re-rendered with a validation error identifying the missing field
**And** no row is inserted in `users`

**Given** I submit with an email that is not in valid email format,
**When** the POST `/register` handler processes the data,
**Then** the form is re-rendered with a validation error
**And** no row is inserted in `users`

---

### Story 1.3: User Login

As a registered User,
I want to sign in to Spendly with my email and password,
So that I can access my private expense data securely.

**Acceptance Criteria:**

**Given** I visit `GET /login`,
**When** the page loads,
**Then** I see a login form with email and password fields
**And** the page title is "Sign in — Spendly"

**Given** I submit valid credentials (registered email + correct password),
**When** the POST `/login` handler processes the data,
**Then** `session['user_id']` is set to my user ID
**And** I am redirected to `GET /dashboard`

**Given** I submit a registered email with an incorrect password,
**When** the POST `/login` handler processes the data,
**Then** no session is created
**And** the form is re-rendered with the error "Invalid email or password."
**And** the error does NOT indicate whether the email is registered

**Given** I submit an email that is not registered,
**When** the POST `/login` handler processes the data,
**Then** no session is created
**And** the form is re-rendered with the same generic error "Invalid email or password."

**Given** I am already authenticated (have an active session) and visit `GET /login`,
**When** the page would otherwise load,
**Then** I am redirected to `GET /dashboard` without seeing the login form

---

### Story 1.4: User Logout & Route Protection

As an authenticated User,
I want to log out of Spendly and have all private routes protected,
So that my account data is inaccessible to unauthenticated visitors or after I sign out.

**Acceptance Criteria:**

**Given** I am authenticated and visit `GET /logout`,
**When** the handler processes the request,
**Then** `session.clear()` is called and my session data is removed
**And** I am redirected to the landing page (`/`) or login page

**Given** I have logged out and attempt to visit `GET /dashboard`,
**When** the request is processed by the `login_required` decorator,
**Then** I am redirected to `/login`

**Given** I am NOT authenticated and attempt to visit `GET /expenses/add`,
**When** the `login_required` decorator runs,
**Then** I am redirected to `/login?next=/expenses/add`

**Given** I am NOT authenticated and attempt to visit `GET /profile`,
**When** the `login_required` decorator runs,
**Then** I am redirected to `/login`

**Given** I am NOT authenticated and attempt to visit `GET /expenses/1/edit`,
**When** the `login_required` decorator runs,
**Then** I am redirected to `/login`

**Given** I am NOT authenticated, attempt to visit a protected route, and am redirected to `/login`,
**When** I successfully log in,
**Then** I am redirected back to the originally requested URL (via the `next` query parameter)

**Given** the `login_required` decorator is implemented,
**When** it is applied to a route,
**Then** it uses `functools.wraps` to preserve the original function name and docstring

---

### Story 1.5: User Profile

As an authenticated User,
I want to view my Spendly account details at `/profile`,
So that I can confirm my account information at any time.

**Acceptance Criteria:**

**Given** I am authenticated and visit `GET /profile`,
**When** the page loads,
**Then** I see my full name, email address, and the date I registered
**And** the page title is "Profile — Spendly"
**And** the authenticated navbar is shown (Dashboard, Profile, Log out links)

**Given** I am NOT authenticated and attempt to visit `GET /profile`,
**When** the `login_required` decorator runs,
**Then** I am redirected to `/login`

**Given** I view my profile page,
**When** the data is loaded,
**Then** the user data displayed belongs to my account only
**And** no other user's information is visible

---

## Epic 2: Expense Tracking & Dashboard

Enable users to view their expense dashboard with a monthly spending summary, log new expenses, filter their expense history by date range, and edit or delete individual expenses. This epic delivers the complete expense management loop.

---

### Story 2.1: Expense Dashboard with Monthly Summary

As an authenticated User,
I want to view all my expenses listed newest-first with a monthly spending summary,
So that I can see my complete transaction history and understand my current month's spending at a glance.

**Acceptance Criteria:**

**Given** I am authenticated and visit `GET /dashboard`,
**When** the page loads,
**Then** I see the Dashboard page with my username or "My Expenses" as the heading
**And** the authenticated navbar shows Dashboard, Profile, and Log out links

**Given** I have one or more expenses,
**When** the expense list renders,
**Then** my expenses are listed in reverse-chronological order (newest date first)
**And** each row displays: the expense date, a category badge, the description (or "—" if absent), and the amount formatted as ₹X.XX
**And** each row has "Edit" and "Delete" action links

**Given** I have no expenses,
**When** the expense list renders,
**Then** an empty-state section is shown with a message such as "No expenses yet — add your first one above."
**And** a link to `/expenses/add` is present

**Given** two users each have expenses,
**When** each user views their Dashboard,
**Then** each user sees only their own expenses
**And** no cross-user data is visible

**Given** I have at least one expense in the current calendar month,
**When** the Monthly Summary section renders,
**Then** I see a grand total for the current month (sum of all my expenses in the month)
**And** each Category that has at least one expense in the month is listed with its subtotal
**And** Categories with no expenses this month are not shown

**Given** I have no expenses in the current calendar month,
**When** the Monthly Summary section renders,
**Then** the section shows ₹0.00 or indicates "No expenses this month"

**Given** the Monthly Summary data is computed,
**When** it is displayed,
**Then** it reflects only the current User's expenses
**And** it covers only the current calendar month (not filtered by any date range)

---

### Story 2.2: Add Expense

As an authenticated User,
I want to log a new expense with amount, category, date, and an optional description,
So that I can record a transaction immediately after it occurs.

**Acceptance Criteria:**

**Given** I visit `GET /expenses/add`,
**When** the page loads,
**Then** I see a form with: a numeric amount field, a category dropdown listing all 7 categories, a date field defaulting to today's date, and an optional description text field
**And** the page title is "Add Expense — Spendly"
**And** a "← Back to Dashboard" link is present

**Given** I submit the form with amount > 0, a valid category, and a valid date,
**When** the POST `/expenses/add` handler processes the data,
**Then** a new row is inserted in the `expenses` table with `user_id` = my session user ID
**And** I am redirected to `GET /dashboard`
**And** the new expense appears at the top of my expense list (most recent)

**Given** I leave the description field blank and submit,
**When** the expense is saved,
**Then** the `description` column is stored as `NULL` (not an empty string)
**And** the Dashboard shows "—" for that expense's description

**Given** I submit with amount = 0,
**When** the handler processes the data,
**Then** no expense is saved
**And** the form is re-rendered with the error "Amount must be a positive number."
**And** my other field values are preserved in the re-rendered form

**Given** I submit with a negative amount,
**When** the handler processes the data,
**Then** no expense is saved and a validation error is shown

**Given** I submit without selecting a category (empty option selected),
**When** the handler processes the data,
**Then** no expense is saved and a validation error is shown

**Given** I submit with a non-numeric value in the amount field,
**When** the handler processes the data,
**Then** no expense is saved and a validation error is shown

**Given** I leave the date field empty and submit,
**When** the handler processes the data,
**Then** today's date (`datetime.date.today().isoformat()`) is used as the expense date

**Given** a second user is also authenticated and adds an expense,
**When** each user views their Dashboard,
**Then** each expense is associated only with its creator's user ID
**And** neither user sees the other's expense

---

### Story 2.3: Date Filter on Dashboard

As an authenticated User,
I want to filter my expense list by a start date, end date, or both,
So that I can focus on my spending within a specific time period.

**Acceptance Criteria:**

**Given** I am on `GET /dashboard` and the filter form is visible,
**When** the page loads without any query params,
**Then** the start_date and end_date filter inputs are empty
**And** all my expenses are displayed (no filter applied)

**Given** I enter a start date only and submit the filter form,
**When** the Dashboard renders with `?start_date=YYYY-MM-DD`,
**Then** the expense list shows only my expenses with a date >= the start date
**And** the Monthly Summary is unchanged (still current calendar month, unfiltered)

**Given** I enter an end date only and submit the filter form,
**When** the Dashboard renders with `?end_date=YYYY-MM-DD`,
**Then** the expense list shows only my expenses with a date <= the end date

**Given** I enter both a start date and an end date and submit,
**When** the Dashboard renders with both query params,
**Then** the expense list shows only my expenses within the inclusive date range

**Given** the filter is active and no expenses fall within the selected range,
**When** the expense list renders,
**Then** the empty-state message is shown with text indicating no expenses match the filter
**And** a "Clear" link is visible to remove the filter

**Given** the filter is active and I click the "Clear" link,
**When** the Dashboard reloads without query params,
**Then** all my expenses are shown again (filter removed)

**Given** a filter is applied and I reload the page,
**When** the Dashboard renders with the same query params,
**Then** the same filtered list is shown
**And** the start_date and end_date input fields are pre-filled with the active filter values

---

### Story 2.4: Edit Expense

As an authenticated User,
I want to update the details of an expense I previously logged,
So that I can correct mistakes or fill in missing information.

**Acceptance Criteria:**

**Given** I click "Edit" on an expense I own,
**When** `GET /expenses/<id>/edit` loads,
**Then** the edit form is pre-filled with the expense's current amount, category, date, and description
**And** the page title is "Edit Expense — Spendly"
**And** a "← Back to Dashboard" link is present

**Given** I update one or more fields with valid values and submit,
**When** `POST /expenses/<id>/edit` processes the data,
**Then** the expense row in the database is updated with the new values
**And** I am redirected to `GET /dashboard`
**And** the updated values appear in my expense list

**Given** I submit the edit form with an invalid amount (zero, negative, or non-numeric),
**When** the handler processes the data,
**Then** the expense is NOT updated in the database
**And** the form is re-rendered with a validation error
**And** the form retains the values I submitted

**Given** I manually construct a URL to edit an expense belonging to another user,
**When** `GET /expenses/<id>/edit` is requested with my session,
**Then** I receive HTTP 403 or am redirected to my Dashboard
**And** the other user's expense data is not displayed to me

**Given** I submit a POST to edit another user's expense by guessing the URL,
**When** the handler checks ownership (`WHERE id = ? AND user_id = ?`),
**Then** no update is made to the database
**And** I receive HTTP 403 or am redirected to my Dashboard

---

### Story 2.5: Delete Expense

As an authenticated User,
I want to permanently delete an expense I no longer need,
So that my expense history stays accurate and free of erroneous entries.

**Acceptance Criteria:**

**Given** I click "Delete" on an expense I own and confirm the action,
**When** `POST /expenses/<id>/delete` (or `GET` if simpler) is processed,
**Then** the expense row is permanently removed from the `expenses` table
**And** I am redirected to `GET /dashboard`
**And** the deleted expense no longer appears in my expense list

**Given** an expense is deleted,
**When** the Monthly Summary is recalculated on the next Dashboard load,
**Then** the category total and grand monthly total no longer include the deleted expense's amount

**Given** I attempt to delete an expense belonging to another user by guessing the URL,
**When** the handler checks ownership (`WHERE id = ? AND user_id = ?`),
**Then** the expense is NOT deleted from the database
**And** I receive HTTP 403 or am redirected to my Dashboard

**Given** I attempt to delete an expense with an ID that does not exist,
**When** the handler queries for the expense,
**Then** no database change is made
**And** I receive HTTP 404 or am redirected to my Dashboard without an error

**Given** the deletion is processed successfully,
**When** the redirect lands on Dashboard,
**Then** the remaining expenses are still displayed correctly in reverse-chronological order

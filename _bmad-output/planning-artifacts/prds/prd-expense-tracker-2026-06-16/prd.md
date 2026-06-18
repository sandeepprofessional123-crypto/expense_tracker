---
title: Spendly — Personal Expense Tracker
status: final
created: 2026-06-16
updated: 2026-06-16
---

# PRD: Spendly — Personal Expense Tracker

## 0. Document Purpose

This PRD defines requirements for Spendly, a personal expense tracking web application built on Flask and SQLite. It is intended for the project's developer(s), course instructors (where used as a teaching scaffold), and anyone contributing to or reviewing the implementation. The document uses Glossary-anchored vocabulary throughout; all inline `[ASSUMPTION]` tags are indexed in §9.

---

## 1. Vision

Spendly is a lightweight, web-based personal finance tracker that helps individuals — particularly urban Indians — understand where their money goes. Users log expenses against named categories, review monthly totals, and filter spending by date range. The app surfaces patterns that are otherwise invisible when cash and UPI transactions go unrecorded.

The core promise is friction-free logging: one authenticated session, one form, one saved expense. No import flows, no bank integrations, no gamification — just a clean record of what you spent and where. Spendly earns daily use through speed and clarity, not feature breadth.

As a structured learning project, Spendly also serves as a full-stack Flask curriculum: students implement the database layer, authentication system, and CRUD routes step by step, arriving at a working personal tool they can actually use.

---

## 2. Target User

### 2.1 Jobs To Be Done

- **Functional:** Log an expense immediately after it occurs, before I forget the amount.
- **Functional:** See at a glance how much I've spent this month, broken down by category.
- **Functional:** Filter my expense history to a specific date range to answer "how much did I spend on food last week?"
- **Functional:** Correct or remove an expense I entered incorrectly.
- **Emotional:** Feel in control of my finances without the overhead of a spreadsheet.
- **Contextual (teaching):** Build a working Flask app end-to-end and understand every layer of the stack.

### 2.2 Non-Users (v1)

- Teams or households tracking shared expenses.
- Users needing multi-currency support beyond INR.
- Users wanting automated bank or UPI transaction import.
- Users needing budget goal-setting or savings targets.

### 2.3 Key User Journeys

**UJ-1. Rohan logs a grocery expense right after checkout.**
- **Persona + context:** Rohan, 24, software intern in Bengaluru, tracks daily spending but finds spreadsheets too slow.
- **Entry state:** Authenticated via a previous session; opens Spendly on mobile browser at the billing counter.
- **Path:** Taps "Add Expense" → enters amount (₹480), selects category "Food", adds description "BigBasket groceries", date defaults to today → submits.
- **Climax:** Expense appears instantly in his list; monthly Food total updates.
- **Resolution:** Rohan closes the browser, confident the transaction is recorded.
- **Edge case:** If the session has expired, he is redirected to login and returned to the add-expense form after authenticating.

**UJ-2. Priya reviews her monthly spending before paying rent.**
- **Persona + context:** Priya, 28, freelance designer in Mumbai, checks spending on the last day of each month.
- **Entry state:** Authenticated; lands on the expense dashboard.
- **Path:** Sees this month's total at the top → scans category breakdown → notices Bills is higher than expected → filters to the current month → identifies a duplicate internet payment entry.
- **Climax:** Priya deletes the duplicate; Bills total corrects immediately.
- **Resolution:** She has an accurate picture of her spending and proceeds to pay rent.

**UJ-3. A student completes Step 1 (database setup) and verifies it works.**
- **Persona + context:** Student enrolled in a Flask curriculum, implementing Spendly step by step from the provided scaffold.
- **Entry state:** Has cloned the repo; `database/db.py` is empty with instructions only.
- **Path:** Reads the spec → implements `get_db()`, `init_db()`, `seed_db()` → runs `flask shell` to invoke `init_db()` → queries the database to verify tables and seed rows exist.
- **Climax:** `seed_db()` completes without error; querying returns expected rows.
- **Resolution:** Student moves to Step 2 (authentication) with a working database layer.

---

## 3. Glossary

- **Expense** — A single financial transaction recorded by a User. Has: amount (INR, positive decimal), category, date, description (optional), and owner (User). One User owns many Expenses.
- **Category** — A named grouping for Expenses. [ASSUMPTION: Predefined set — Food, Bills, Health, Transport, Shopping, Entertainment, Other — matching the UI mock on the landing page. Not user-editable in v1.]
- **User** — An authenticated account holder. Identified by email and password. Owns zero or more Expenses.
- **Session** — A server-side authenticated login state. Persists until the User logs out or the session expires.
- **Dashboard** — The authenticated home screen showing the User's Expense list, Monthly Summary, and date filter controls.
- **Monthly Summary** — Aggregate totals of Expenses grouped by Category for the current calendar month.
- **Date Filter** — A start-date / end-date constraint applied to the Expense list on the Dashboard.

---

## 4. Features

### 4.1 User Authentication

**Description:** Users register with an email and password, log in to access their data, and log out to end the Session. Passwords are hashed server-side before storage. All routes beyond the landing page, `/register`, and `/login` require an active Session; unauthenticated requests redirect to `/login`. Realizes UJ-1 (entry state), UJ-2 (entry state).

**Functional Requirements:**

#### FR-1: User Registration

A Visitor can create a User account by submitting a valid email and password.

**Consequences (testable):**
- Password is stored as a hash — never as plaintext — in the database.
- Registering with an already-registered email returns a validation error without creating a duplicate account.
- Email field rejects input that is not a valid email format.
- On success, the User is redirected to `/login`. [ASSUMPTION: No auto-login on registration.]

**Out of Scope:** Email verification, OAuth/social login, invite-only registration.

#### FR-2: User Login

A Visitor can authenticate with a registered email and password to start a Session.

**Consequences (testable):**
- Correct credentials create a server-side Session and redirect to the Dashboard.
- Incorrect credentials display an error message and do not create a Session.
- A User who is already logged in and visits `/login` is redirected to the Dashboard.

#### FR-3: User Logout

An authenticated User can end their Session by visiting `/logout`.

**Consequences (testable):**
- Session data is cleared on logout.
- Visiting any authenticated route after logout redirects to `/login`.

#### FR-4: Route Protection

All routes except `/`, `/register`, and `/login` require an active Session.

**Consequences (testable):**
- A GET request to `/expenses/add` without a session returns a redirect to `/login`.
- [ASSUMPTION: Login redirect preserves the originally requested URL via a `next` parameter for UX continuity.]

---

### 4.2 User Profile

**Description:** Each User has a profile page at `/profile` displaying their account information. [ASSUMPTION: Shows email and join date; no avatar, display name, or editable fields in v1.] Realizes UJ-1, UJ-2 (account awareness).

**Functional Requirements:**

#### FR-5: View Profile

An authenticated User can view their profile at `/profile`.

**Consequences (testable):**
- Page displays the User's email address.
- Page is inaccessible without a Session (redirects to `/login`).

**Out of Scope:** Password change, account deletion, profile photo, display name editing (v2 candidates).

---

### 4.3 Expense Logging

**Description:** The core feature. Authenticated Users add Expenses via a form capturing amount, category, date, and an optional description. The form validates all inputs before saving. Realizes UJ-1.

**Functional Requirements:**

#### FR-6: Add Expense

An authenticated User can create an Expense by submitting the form at `/expenses/add`.

**Consequences (testable):**
- Expense is saved to the database and associated with the current User's ID.
- Amount must be a positive decimal; zero, negative, or non-numeric input returns a validation error.
- Category must be one of the predefined Category values; the form renders a dropdown.
- Date defaults to today if not supplied; past and future dates are accepted.
- Description is optional with a maximum of 255 characters. [ASSUMPTION]
- On success, the User is redirected to the Dashboard and the new Expense appears in the list.
- A User cannot see or modify Expenses owned by other Users.

#### FR-7: Edit Expense

An authenticated User can update an Expense they own at `/expenses/<id>/edit`.

**Consequences (testable):**
- All editable fields (amount, category, date, description) are pre-populated with current values.
- The same validation rules from FR-6 apply.
- Attempting to edit an Expense belonging to another User returns HTTP 403 or redirects to the Dashboard.
- On success, the User is redirected to the Dashboard with updated values reflected.

#### FR-8: Delete Expense

An authenticated User can permanently delete an Expense they own at `/expenses/<id>/delete`.

**Consequences (testable):**
- The Expense is removed from the database.
- Attempting to delete another User's Expense returns HTTP 403 or redirects to the Dashboard.
- Deletion is permanent — no soft-delete or undo. [ASSUMPTION]
- On success, the User is redirected to the Dashboard.

---

### 4.4 Expense Dashboard

**Description:** The authenticated home screen. Displays the current User's Expenses in reverse-chronological order, a Monthly Summary by Category, and date filter controls. Realizes UJ-2.

**Functional Requirements:**

#### FR-9: Expense List

An authenticated User can view all their Expenses in reverse-chronological order on the Dashboard.

**Consequences (testable):**
- Only Expenses belonging to the current User are displayed.
- Each row shows: date, category, description (if present), amount.
- Edit and Delete actions are available per row.
- An empty-state message is shown when the User has no Expenses. `[UX: suggested copy — "No expenses yet — add your first one above."]`

#### FR-10: Monthly Summary

The Dashboard displays a Category breakdown of the User's total spending for the current calendar month.

**Consequences (testable):**
- Totals are calculated from the current User's Expenses only.
- Each Category with at least one Expense in the current month is listed with its total.
- A grand monthly total is displayed.
- [ASSUMPTION: Always reflects the current calendar month; no month navigation in v1.]

#### FR-11: Date Filter

An authenticated User can filter the Expense list by a start date, end date, or both.

**Consequences (testable):**
- With start date only: shows Expenses from that date through today.
- With end date only: shows Expenses up to and including that date.
- With both: shows Expenses in the inclusive date range.
- Clearing the filter restores the full Expense list.
- Filtering applies to the Expense list only; the Monthly Summary remains anchored to the current calendar month.
- [ASSUMPTION: Filter is applied via form submission, not live/AJAX filtering.]

---

### 4.5 Database Layer (Teaching Scaffold)

**Description:** The `database/db.py` module provides three functions students implement in Step 1. This is a first-class deliverable of the teaching project — the rest of the application cannot run without it. Realizes UJ-3.

**Functional Requirements:**

#### FR-12: Database Connection (`get_db`)

`get_db()` returns a SQLite connection configured with `row_factory = sqlite3.Row` and `PRAGMA foreign_keys = ON`.

**Consequences (testable):**
- Rows returned from queries support column-name access (e.g. `row["email"]`).
- Foreign key constraints are enforced on every connection returned by `get_db()`.

#### FR-13: Schema Initialization (`init_db`)

`init_db()` creates all required tables using `CREATE TABLE IF NOT EXISTS`.

**Consequences (testable):**
- Running `init_db()` on an empty database creates all tables.
- Running `init_db()` on an already-initialized database does not error or drop existing data.
- Minimum schema: `users` table (id, email, password_hash, created_at) and `expenses` table (id, user_id FK → users, amount, category, date, description, created_at).

#### FR-14: Seed Data (`seed_db`)

`seed_db()` inserts representative sample data for development and testing.

**Consequences (testable):**
- Invoking `seed_db()` populates the database with at least one User and multiple Expenses across different Categories.
- Seed amounts use realistic INR values.
- `seed_db()` uses `INSERT OR IGNORE` on the user row and a count-check before inserting expenses; calling it multiple times is safe.

---

## 5. Non-Goals (Explicit)

- **No budget goals or spending limits** — Spendly tracks; it does not constrain.
- **No bank or UPI import** — all entries are logged manually.
- **No shared or household expense splitting** — one account, one person's data.
- **No native mobile app** — web only (mobile-responsive browser).
- **No recurring expense automation** — every expense is logged manually each time.
- **No data export (CSV/PDF)** — v1 is view-only within the browser.
- **No charts or visualizations** — category totals are text/tabular; no graphs in v1.
- **No email notifications or reminders.**
- **No multi-currency** — INR (₹) only throughout.
- **No OAuth or social login** — email + password only.
- **No user-editable categories** — Category list is fixed in v1.

---

## 6. MVP Scope

### 6.1 In Scope

- User registration, login, logout (server-side session authentication)
- User profile page (read-only)
- Add, edit, and delete Expenses
- Expense Dashboard with reverse-chronological Expense list
- Monthly Summary by Category (current month)
- Date range filter on Expense list
- Database layer: `get_db`, `init_db`, `seed_db`
- Route protection with unauthenticated redirect
- Input validation: amount (positive decimal), category (enum), email format
- Mobile-responsive web UI (existing CSS/HTML scaffold)

### 6.2 Out of Scope for MVP

- Password reset / forgot-password flow `[NOTE FOR PM: significant friction gap for real-world users — high priority for v2]`
- Email verification on registration
- User-editable or custom Categories `[NOTE FOR PM: most commonly requested feature in comparable tools]`
- Budget goals and overspend alerts
- Expense search beyond the date filter
- Category filter on Dashboard
- Month navigation on Monthly Summary
- Data export (CSV, PDF)
- Charts and visualizations `[NOTE FOR PM: the landing page mock creates a user expectation — address visually in v2]`
- Admin panel
- Deployment configuration (PythonAnywhere, Render, etc.)

---

## 7. Success Metrics

**Primary**
- **SM-1:** Teaching completion rate — ≥ 80% of students who begin Step 1 reach a working app by Step 9. Validates FR-12 through FR-14 (scaffold quality reduces abandonment).
- **SM-2:** Core loop retention — a User who logs at least one Expense in week 1 also logs at least one in week 4. Target: ≥ 60%. Validates FR-6, FR-9.

**Secondary**
- **SM-3:** Add-expense form completion rate — of Users who visit `/expenses/add`, ≥ 85% submit successfully (measures validation friction). Validates FR-6. `[NOTE: requires event tracking not in v1 scope; measure manually or add analytics in v2.]`
- **SM-4:** Time-to-Monthly-Summary — a new User can see their first Monthly Summary within 2 screens of logging in. Validates FR-9, FR-10. `[NOTE: qualitative measure in v1; instrument in v2 when analytics are available.]`

**Counter-metrics (do not optimize)**
- **SM-C1:** Expenses logged per User — do not optimize for volume. Spendly should be used when real spending happens, not gamed with dummy entries. Counterbalances SM-2.

---

## 8. Open Questions

All seven open questions were resolved on 2026-06-16 during the finalize session.

| OQ | Question | Resolution |
|---|---|---|
| OQ-1 | Auto-login after registration? | **No.** Successful registration redirects to `/login`; the User must authenticate explicitly. |
| OQ-2 | Month navigation on Monthly Summary? | **No.** Monthly Summary always displays the current calendar month. Navigation is a v2 candidate. |
| OQ-3 | User-editable Categories in v1? | **No.** Categories are predefined and fixed. A `CHECK` constraint in the schema enforces this at the database level. |
| OQ-4 | `next` param on login redirect? | **Yes.** `login_required` passes `next=request.path`; login POST reads `request.args.get('next')` to return the User to their intended destination. |
| OQ-5 | `seed_db()` idempotent? | **Yes.** Uses `INSERT OR IGNORE` on the user row; checks expense count before inserting seed rows. Safe to call multiple times. |
| OQ-6 | Deployment target? | **Local only** in v1. `SECRET_KEY` is sourced from an environment variable; `debug=True` for local development only. No deployment configuration in scope. |
| OQ-7 | Delete confirmation step? | **No.** Deletion at `POST /expenses/<id>/delete` is immediate and permanent. A confirmation page is a v2 candidate (OQ-7). |

---

## 9. Assumptions Index

- **§2.1** — No shared or collaborative expense tracking in v1; each User's data is private to that User.
- **§3 / Category** — Categories are predefined (Food, Bills, Health, Transport, Shopping, Entertainment, Other) and not user-editable. Derived from the landing page mock UI.
- **§4.1 / FR-1** — Successful registration redirects to `/login`, not auto-login.
- **§4.1 / FR-4** — Login redirect preserves the originally requested URL via a `next` parameter.
- **§4.2 / FR-5** — Profile page shows email and join date only; no editable fields in v1.
- **§4.3 / FR-6** — Description field has a 255-character maximum.
- **§4.3 / FR-8** — Deletion is permanent; no soft-delete or undo mechanism.
- **§4.4 / FR-10** — Monthly Summary always reflects the current calendar month; no month-navigation control in v1.
- **§4.4 / FR-11** — Date filter uses form submission, not live/AJAX filtering.
- **§4.5 / FR-14** — `seed_db()` idempotency confirmed (OQ-5 closed): `INSERT OR IGNORE` on the user row; count-check before inserting expenses.

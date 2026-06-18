---
stepsCompleted: [1, 2, 3, 4, 5, 6, 7, 8]
inputDocuments:
  - _bmad-output/planning-artifacts/prds/prd-expense-tracker-2026-06-16/prd.md
  - BMAD_KNOWLEDGE.md
workflowType: architecture
project_name: expense-tracker
user_name: Admin
date: '2026-06-16'
status: complete
completedAt: '2026-06-16'
---

# Architecture Decision Document
## Spendly — Personal Expense Tracker

---

## Project Context Analysis

### Requirements Overview

**Functional Requirements (14 FRs across 5 feature areas):**

| Area | FRs | Architectural Weight |
|------|-----|----------------------|
| User Authentication | FR-1 to FR-4 | Session management, password hashing, route protection decorator |
| User Profile | FR-5 | Simple DB read; low complexity |
| Expense Logging | FR-6 to FR-8 | Core CRUD; ownership enforcement is the critical invariant |
| Expense Dashboard | FR-9 to FR-11 | Aggregate SQL queries; date filtering via query params |
| Database Scaffold | FR-12 to FR-14 | Teaching deliverable; idempotent setup + seed functions |

**Non-Functional Requirements (derived from PRD §6 and resolved open questions):**

- **Security:** Passwords hashed (never plaintext). SQL injection prevented via parameterized queries only. Jinja2 auto-escaping covers XSS. Ownership checked on every expense mutation.
- **Data integrity:** SQLite `FOREIGN KEY` constraints enforced on every connection. `CHECK` constraint enforces category enum. `amount > 0` enforced at DB level.
- **Reliability:** `init_db()` is idempotent (`CREATE TABLE IF NOT EXISTS`). `seed_db()` is safe to call multiple times (`INSERT OR IGNORE` + count check).
- **Deployment:** Local development only (OQ-6 resolved). `SECRET_KEY` sourced from environment variable; `debug=True` for local only.
- **Teaching scaffold:** Clear step-by-step separation. Stub comments guide students. No magic — every mechanism must be visible and understandable.

**Scale & Complexity:**

- Complexity level: **Low** (single-user CRUD web app, no concurrency, no external integrations)
- Primary domain: **Server-rendered full-stack web** (Python/Flask backend + Jinja2 templates)
- Estimated components: 5 route groups, 8 templates, 1 database module, 1 test suite (3 files)
- No real-time features, no background jobs, no caching layer, no external APIs

### Technical Constraints & Dependencies

- Stack is **pre-decided** by the existing scaffold: Python + Flask 3.1.3 + SQLite + Jinja2
- `werkzeug 3.1.6` is already available (password hashing, test client)
- `pytest 8.3.5` + `pytest-flask 1.3.0` for testing
- No ORM — raw `sqlite3` from Python stdlib
- No JavaScript framework — Jinja2 server-rendering only, minimal vanilla JS
- Currency fixed to INR (₹); no internationalization layer needed

### Cross-Cutting Concerns

1. **Authentication state** — every authenticated route must check `session['user_id']`; implemented via a single `login_required` decorator to prevent drift
2. **Ownership enforcement** — every expense query must filter by `user_id = session['user_id']`; missing this is a security defect, not just a bug
3. **Form validation** — all inputs validated server-side before any DB write; client-side HTML5 attributes are a UX convenience, not a security control
4. **SQL parameterization** — all queries use `?` placeholders; no f-strings or `.format()` in SQL ever
5. **Secret key management** — `SECRET_KEY` read from `os.environ.get()`; never hardcoded in committed code

---

## Starter Template Evaluation

### Primary Technology Domain

**Server-rendered full-stack web** using an existing Flask scaffold. No starter template selection is needed — the project directory and initial files already exist. Architecture decisions build on the existing code, not a fresh scaffold.

### Existing Scaffold Decisions (Already Established)

The scaffold in `app.py`, `database/`, `templates/`, and `static/` establishes the following technical decisions:

| Decision | Choice | Established By |
|----------|--------|----------------|
| Language | Python 3.x | `app.py`, `requirements.txt` |
| Web framework | Flask 3.1.3 | `requirements.txt` |
| Templating | Jinja2 (Flask built-in) | All `*.html` templates |
| Database | SQLite (stdlib `sqlite3`) | `database/db.py` comments |
| Styling | Custom CSS design system | `static/css/style.css` |
| Testing | pytest + pytest-flask | `requirements.txt` |
| Password hashing | werkzeug.security | `werkzeug 3.1.6` in deps |
| Rendering model | Server-side (SSR) | All templates use Jinja2 blocks |

**First implementation story:** Students begin with `database/db.py` (Step 1 — DB Setup). No project initialization command is needed; the scaffold is already in place.

---

## Core Architectural Decisions

### Decision Priority Analysis

**Critical Decisions (block implementation):**
- Authentication mechanism: Flask server-side sessions
- Password storage: `werkzeug.security` hash functions
- Route protection: `login_required` decorator pattern
- DB connection: `get_db()` per-request with `row_factory` + FK enforcement
- Ownership enforcement: `user_id` filter on all expense queries
- Form handling: POST-Redirect-GET (PRG) pattern

**Important Decisions (shape architecture):**
- No ORM — raw parameterized SQL throughout
- No AJAX — all interactions are full-page form submissions
- Error display — inline via Jinja2 `{% if error %}` block (not flash messages)
- `next` parameter on login redirect — `login_required` passes `?next=<path>`

**Deferred Decisions (post-MVP):**
- CSRF protection (browser SameSite cookies provide partial mitigation; explicit token is v2)
- Password reset flow (email not in scope for v1)
- Custom categories (DB schema change needed; v2 candidate)

---

### Data Architecture

**Database: SQLite via Python stdlib `sqlite3`**

Rationale: Zero-configuration, file-based, fits a single-user local app with low write volume. No connection pooling or server process needed. Matches teaching intent — students see raw SQL, not ORM abstraction.

**Schema:**

```sql
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    UNIQUE NOT NULL,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    amount      REAL    NOT NULL CHECK (amount > 0),
    category    TEXT    NOT NULL CHECK (category IN (
                    'Food','Bills','Health','Transport',
                    'Shopping','Entertainment','Other')),
    date        TEXT    NOT NULL,
    description TEXT,
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);
```

**Data modeling decisions:**
- `date` stored as `TEXT` in `YYYY-MM-DD` ISO format — SQLite `date()` functions work with this; avoids timezone complexity
- `amount` stored as `REAL` — sufficient precision for INR; no `DECIMAL` type in SQLite
- `category` enforced by DB `CHECK` constraint — prevents invalid values even if route validation is bypassed
- `description` is `NULL`-able — `NOT NULL` would force storing empty string; NULL is semantically cleaner

**No migrations:** `CREATE TABLE IF NOT EXISTS` handles schema creation. For a teaching project, schema changes are handled by deleting and re-running `init_db()`.

---

### Authentication & Security

**Mechanism: Flask server-side sessions (cookie-based, server-signed)**

Rationale: Built into Flask, no additional dependencies. Session data is stored in a signed cookie; the server never stores session data. `SECRET_KEY` protects session integrity.

**Password hashing: `werkzeug.security`**

```python
from werkzeug.security import generate_password_hash, check_password_hash

# On register:
password_hash = generate_password_hash(password)          # pbkdf2:sha256 by default

# On login:
check_password_hash(user['password_hash'], password)       # returns True/False
```

**Route protection: `login_required` decorator**

```python
from functools import wraps
from flask import session, redirect, url_for, request

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return decorated
```

Applied to: `dashboard`, `profile`, `add_expense`, `edit_expense`, `delete_expense`, `logout`.

**Session key:** `session['user_id']` holds the authenticated user's integer ID. Set on successful login; cleared (`session.clear()`) on logout.

**Ownership check pattern (every expense mutation):**

```python
expense = db.execute(
    "SELECT * FROM expenses WHERE id = ? AND user_id = ?",
    (id, session['user_id'])
).fetchone()
if expense is None:
    abort(403)   # or redirect(url_for('dashboard'))
```

**next parameter handling:**

```python
# In login POST handler:
next_url = request.args.get('next') or url_for('dashboard')
return redirect(next_url)
```

**SQL injection prevention:** All queries use `?` positional parameters. Zero string interpolation in SQL.

**XSS prevention:** Jinja2 auto-escaping is enabled by default for `.html` templates — all template variables are HTML-escaped.

**CSRF:** Not in v1 scope. Browser `SameSite=Lax` cookie behavior provides partial protection. Explicit CSRF token is a v2 item.

---

### API & Communication Patterns

**Pattern: Server-rendered HTML forms with POST-Redirect-GET (PRG)**

No JSON API. All routes return rendered HTML or redirects. No AJAX, no fetch calls in v1.

**PRG pattern (prevents duplicate form submissions on browser back):**

```
GET  /expenses/add          → render add_expense.html
POST /expenses/add          → validate → save → redirect(dashboard)
                                        ↑
                                   on error: re-render form with error message
```

**Route table:**

| Method | Path | Auth | Purpose |
|--------|------|------|---------|
| GET | `/` | Public | Landing page |
| GET | `/register` | Public | Show register form |
| POST | `/register` | Public | Process registration |
| GET | `/login` | Public | Show login form |
| POST | `/login` | Public | Process login |
| GET | `/logout` | Auth | Clear session, redirect |
| GET | `/dashboard` | Auth | Show expenses + summary + filter |
| GET | `/profile` | Auth | Show user profile |
| GET | `/expenses/add` | Auth | Show add-expense form |
| POST | `/expenses/add` | Auth | Save new expense |
| GET | `/expenses/<id>/edit` | Auth | Show edit form (pre-filled) |
| POST | `/expenses/<id>/edit` | Auth | Update expense |
| POST | `/expenses/<id>/delete` | Auth | Delete expense (OQ-7: no confirm) |

**Error display pattern:** Re-render the form template with an `error` string in context. The base template's `{% if error %}` block displays it.

```python
return render_template('add_expense.html', error="Amount must be positive.", ...)
```

**Date filter via query params:** Dashboard reads `request.args.get('start_date')` and `request.args.get('end_date')`.

---

### Frontend Architecture

**Rendering: Server-side Jinja2 templates (SSR)**

No JavaScript framework. Interactivity is minimal (date inputs, form submissions). `static/js/main.js` is a placeholder for any progressive enhancement students wish to add.

**Template hierarchy:**

```
base.html          ← shared layout (nav, footer, Google Fonts, style.css, main.js)
├── landing.html   ← public marketing page
├── register.html  ← auth form
├── login.html     ← auth form
├── dashboard.html ← authenticated home
├── profile.html   ← user info
├── add_expense.html  ← expense form
└── edit_expense.html ← expense form (pre-filled)
```

**Context variables passed to each template:**

| Template | Required Context |
|----------|-----------------|
| `register.html` | `error` (optional) |
| `login.html` | `error` (optional) |
| `dashboard.html` | `expenses`, `monthly_summary`, `monthly_total`, `current_month`, `start_date`, `end_date` |
| `profile.html` | `user` (Row with name, email, created_at) |
| `add_expense.html` | `categories`, `today`, `error` (optional), `form` (optional, for re-render) |
| `edit_expense.html` | `expense` (Row), `categories`, `error` (optional) |

**Navbar state:** `base.html` conditionally renders nav links based on `'user_id' in session`. Authenticated users see Dashboard / Profile / Log out; unauthenticated see Sign in / Get started.

**CSS design system (existing — do not change class names):**

Key variable tokens: `--ink`, `--paper`, `--accent` (#1a472a green), `--accent-2` (#c17f24 amber), `--danger`, `--font-display`, `--font-body`, `--radius-sm/md/lg`.

New dashboard classes (added in project structure phase): `.dashboard`, `.summary-section`, `.cat-badge.cat-{category}`, `.expense-list`, `.expense-row`, `.filter-section`, `.empty-state`.

---

### Infrastructure & Deployment

**Environment: Local development only (OQ-6 resolved)**

```python
# app.py
import os
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
```

```bash
# Run locally:
python app.py          # or: flask run --port 5001
```

**Database file:** `spendly.db` in project root (gitignored). Created by running `init_db()` from `flask shell` or a CLI command.

**No CI/CD, no containerization, no cloud deployment in v1 scope.**

**Testing:**

```bash
pytest                         # run all tests
pytest tests/test_db.py        # database layer only
pytest -v                      # verbose output
```

---

## Implementation Patterns & Consistency Rules

### Naming Patterns

**Database naming — `snake_case` everywhere:**

| Object | Convention | Example |
|--------|-----------|---------|
| Tables | plural snake_case | `users`, `expenses` |
| Columns | singular snake_case | `user_id`, `password_hash`, `created_at` |
| Foreign keys | `{referenced_table_singular}_id` | `user_id` |
| Indexes | not named explicitly (SQLite auto-names) | — |

**Route naming — Flask conventions:**

| Object | Convention | Example |
|--------|-----------|---------|
| Function names | snake_case verbs | `add_expense`, `edit_expense`, `delete_expense` |
| URL paths | kebab-case nouns | `/expenses/add`, `/expenses/<id>/edit` |
| URL params | snake_case | `<int:id>` |

**Python naming:**

| Object | Convention | Example |
|--------|-----------|---------|
| Functions | snake_case | `get_db()`, `login_required()` |
| Variables | snake_case | `user_id`, `password_hash` |
| Constants | UPPER_SNAKE_CASE | `CATEGORIES` |
| Module files | snake_case | `db.py`, `app.py` |

**CSS naming — `kebab-case`:**

| Object | Convention | Example |
|--------|-----------|---------|
| Classes | BEM-inspired kebab | `.expense-row`, `.auth-card`, `.btn-submit` |
| Category modifiers | `.cat-{category_lower}` | `.cat-food`, `.cat-bills` |
| State variants | modifier suffix | `.mock-bar-2`, `.action-edit` |

**Template naming — `snake_case.html`:** `add_expense.html`, `edit_expense.html`

---

### Structure Patterns

**Route handler structure (every route follows this order):**

```python
@app.route("/expenses/add", methods=["GET", "POST"])
@login_required
def add_expense():
    db = get_db()
    
    if request.method == "POST":
        # 1. Extract form data
        amount = request.form.get("amount", "").strip()
        
        # 2. Validate
        error = None
        if not amount or float(amount) <= 0:
            error = "Amount must be a positive number."
        
        # 3. On error: re-render form
        if error:
            return render_template("add_expense.html",
                                   error=error,
                                   categories=CATEGORIES,
                                   today=date.today().isoformat(),
                                   form=request.form)
        
        # 4. Write to DB
        db.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) VALUES (?,?,?,?,?)",
            (session['user_id'], float(amount), category, expense_date, description or None)
        )
        db.commit()
        
        # 5. PRG redirect
        return redirect(url_for('dashboard'))
    
    # GET: render empty form
    return render_template("add_expense.html",
                           categories=CATEGORIES,
                           today=date.today().isoformat())
```

**DB query patterns:**

```python
# Single row (returns None if not found):
user = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

# All rows:
expenses = db.execute("SELECT * FROM expenses WHERE user_id = ? ORDER BY date DESC", 
                      (session['user_id'],)).fetchall()

# Aggregate:
summary = db.execute(
    "SELECT category, SUM(amount) as total FROM expenses "
    "WHERE user_id = ? AND strftime('%Y-%m', date) = ? "
    "GROUP BY category ORDER BY total DESC",
    (session['user_id'], current_month)
).fetchall()

# Write (always commit):
db.execute("INSERT INTO ...", (...))
db.commit()
```

**Ownership check pattern (every expense read before mutation):**

```python
expense = db.execute(
    "SELECT * FROM expenses WHERE id = ? AND user_id = ?",
    (id, session['user_id'])
).fetchone()
if expense is None:
    abort(403)
```

**Never** query `expenses` without `AND user_id = session['user_id']` in a mutation path.

---

### Format Patterns

**API response:** Not applicable (server-rendered HTML only).

**Date format:** `YYYY-MM-DD` (ISO 8601) everywhere — in DB, in HTML `date` input `value`, in query params, in Jinja2 templates.

**Amount format in templates:** Use Jinja2 filter: `{{ "%.2f"|format(expense.amount) }}`

**Amount validation:** Accept `float(amount)` with try/except; reject `<= 0`.

**Category list (single source of truth):**

```python
# config.py
CATEGORIES = ["Food", "Bills", "Health", "Transport", "Shopping", "Entertainment", "Other"]
```

Imported in `app.py`: `from config import CATEGORIES`. Passed to every template that needs a category dropdown.

**Error messages:** Plain English, user-facing. Do not leak implementation details.

```python
# Good:
"An account with this email already exists."
"Amount must be a positive number."

# Bad:
"UNIQUE constraint failed: users.email"
"sqlite3.IntegrityError"
```

---

### Process Patterns

**Error handling:**

| Scenario | Handler |
|----------|---------|
| Form validation failure | Re-render template with `error=` string |
| Duplicate email on register | Re-render register with specific error |
| Wrong password on login | Re-render login with generic error (don't reveal which field failed) |
| Accessing another user's expense | `abort(403)` or `redirect(url_for('dashboard'))` |
| Missing expense (bad ID) | `abort(404)` |
| Unauthenticated access | `login_required` redirects to `/login?next=<path>` |

**Login error message:** Always use a generic message ("Invalid email or password.") — never indicate whether the email exists.

**Session pattern:**

```python
# Set on login:
session.clear()           # clear any stale data first
session['user_id'] = user['id']

# Clear on logout:
session.clear()
return redirect(url_for('landing'))
```

**Commit pattern:** Always call `db.commit()` after INSERT/UPDATE/DELETE. Never leave uncommitted writes.

**`get_db()` usage:** Call once per route handler at the top. Do not call multiple times per request.

---

### Enforcement Guidelines

**All AI agents and students MUST:**

1. Use `?` placeholders in every SQL query — no string formatting in SQL
2. Filter expenses by `user_id = session['user_id']` in every query that touches expense data
3. Check expense ownership before edit or delete
4. Call `db.commit()` after every INSERT/UPDATE/DELETE
5. Use `CATEGORIES` from `config.py` — never hard-code category strings in routes or templates
6. Use PRG (redirect after POST) on successful form submissions
7. Apply `@login_required` to every authenticated route
8. Store dates as `YYYY-MM-DD` text

**Pattern violations to avoid:**

```python
# NEVER — SQL injection risk:
db.execute(f"SELECT * FROM users WHERE email = '{email}'")

# NEVER — exposes all users' expenses:
db.execute("SELECT * FROM expenses WHERE id = ?", (id,))

# NEVER — hardcoded category:
if category not in ["Food", "Transport"]:

# NEVER — uncommitted write:
db.execute("INSERT INTO expenses ...")
# (missing db.commit())
```

---

## Project Structure & Boundaries

### Complete Project Directory Structure

```
expense-tracker/
│
├── app.py                      # Flask app + all route handlers
├── config.py                   # Config classes + CATEGORIES constant
├── requirements.txt            # Flask 3.1.3, werkzeug 3.1.6, pytest 8.3.5, pytest-flask 1.3.0
├── .gitignore                  # spendly.db, __pycache__, .env, *.pyc
├── spendly.db                  # SQLite database (runtime, gitignored)
│
├── database/
│   ├── __init__.py             # Empty
│   └── db.py                   # get_db(), init_db(), seed_db()
│
├── templates/
│   ├── base.html               # Shared layout: nav (auth-aware), footer, CSS/JS links
│   ├── landing.html            # Public home: hero, features, CTA
│   ├── register.html           # Register form (POST /register)
│   ├── login.html              # Login form (POST /login)
│   ├── dashboard.html          # Monthly summary + filter + expense list
│   ├── profile.html            # User name, email, joined date
│   ├── add_expense.html        # Add expense form (POST /expenses/add)
│   └── edit_expense.html       # Edit expense form (POST /expenses/<id>/edit)
│
├── static/
│   ├── css/
│   │   └── style.css           # Full design system (DO NOT rename classes)
│   └── js/
│       └── main.js             # Placeholder; minimal vanilla JS
│
└── tests/
    ├── __init__.py             # Empty
    ├── conftest.py             # app fixture (in-memory DB), client, auth_client
    ├── test_db.py              # Tests for get_db, init_db, seed_db (Step 1)
    ├── test_auth.py            # Tests for register/login/logout/route-protection (Steps 2-4)
    └── test_expenses.py        # Tests for CRUD + dashboard + ownership (Steps 5-9)
```

### Architectural Boundaries

**Public boundary (no auth required):**
- `GET /` → `landing()`
- `GET /register`, `POST /register` → `register()`
- `GET /login`, `POST /login` → `login()`

**Authenticated boundary (requires `@login_required`):**
- All other routes

**Data boundary (every expense query):**
- `user_id = session['user_id']` filter is mandatory
- Ownership check (`AND user_id = ?`) mandatory before edit/delete
- No cross-user data leakage possible if this pattern is followed

**Teaching scaffold boundary:**
- `database/db.py` is the primary student deliverable for Step 1
- Routes in `app.py` are student deliverables for Steps 2–9
- `templates/` and `static/` are provided — students do not modify them (except `main.js` optionally)

### Requirements to Structure Mapping

| FR | Location |
|----|----------|
| FR-1 Register | `app.py::register()`, `templates/register.html` |
| FR-2 Login | `app.py::login()`, `templates/login.html` |
| FR-3 Logout | `app.py::logout()` |
| FR-4 Route Protection | `app.py::login_required` decorator (applied to all auth routes) |
| FR-5 Profile | `app.py::profile()`, `templates/profile.html` |
| FR-6 Add Expense | `app.py::add_expense()`, `templates/add_expense.html` |
| FR-7 Edit Expense | `app.py::edit_expense()`, `templates/edit_expense.html` |
| FR-8 Delete Expense | `app.py::delete_expense()` |
| FR-9 Expense List | `app.py::dashboard()`, `templates/dashboard.html` |
| FR-10 Monthly Summary | `app.py::dashboard()` (aggregate SQL), `templates/dashboard.html` |
| FR-11 Date Filter | `app.py::dashboard()` (query params), `templates/dashboard.html` |
| FR-12 `get_db` | `database/db.py::get_db()` |
| FR-13 `init_db` | `database/db.py::init_db()` |
| FR-14 `seed_db` | `database/db.py::seed_db()` |

### Integration Points

**Internal data flow:**

```
Browser Request
     ↓
app.py (route handler)
     ↓
database/db.py::get_db()   ←→   spendly.db (SQLite file)
     ↓
Row objects (sqlite3.Row)
     ↓
render_template(context)
     ↓
Jinja2 → templates/*.html
     ↓
HTTP Response (HTML)
```

**Configuration flow:**

```
os.environ["SECRET_KEY"]  →  app.secret_key
config.py::CATEGORIES     →  imported in app.py, passed to templates as context
config.py::Config.DATABASE → used in get_db() for the DB file path
```

**Test fixture flow:**

```
conftest.py::app fixture
     ↓  sets DATABASE=":memory:", TESTING=True
database/db.py::init_db()  (in-memory DB per test session)
     ↓
conftest.py::client fixture
     ↓
test_*.py functions
```

### Development Workflow

**Initial setup (Step 1):**
```bash
pip install -r requirements.txt
# Implement database/db.py
flask shell
>>> from database.db import init_db, seed_db
>>> init_db()
>>> seed_db()
```

**Run development server:**
```bash
python app.py           # runs on http://localhost:5001
```

**Run tests:**
```bash
pytest                  # all tests
pytest tests/test_db.py -v
```

---

## Architecture Validation Results

### Coherence Validation ✅

**Decision Compatibility:**
All technology choices are from a single dependency set (Flask + werkzeug + sqlite3 + pytest). No version conflicts exist. Jinja2, werkzeug, and Flask are co-versioned dependencies. The ORM-less approach with raw `sqlite3` is internally consistent — no impedance mismatch between ORM conventions and raw SQL.

**Pattern Consistency:**
Naming conventions (`snake_case` for Python/DB, `kebab-case` for CSS, `snake_case.html` for templates) are consistent across all layers. PRG pattern is uniformly applied. Ownership enforcement pattern is identical for edit and delete routes.

**Structure Alignment:**
The project structure matches the teaching step sequence exactly: DB module first, then auth routes, then dashboard, then CRUD. Each step has a natural implementation boundary. Tests mirror the step structure.

### Requirements Coverage Validation ✅

**Functional Requirements Coverage:**
All 14 FRs are mapped to specific files and route handlers. No FR is unaddressed.

**Non-Functional Requirements Coverage:**

| NFR | Coverage |
|-----|---------|
| Password hashing | `werkzeug.security.generate_password_hash` |
| SQL injection prevention | `?` parameterization enforced by pattern rules |
| XSS prevention | Jinja2 auto-escaping (default on `.html`) |
| Ownership isolation | `AND user_id = ?` pattern + enforcement rules |
| Idempotent setup | `CREATE TABLE IF NOT EXISTS` + `INSERT OR IGNORE` |
| Session security | `SECRET_KEY` from env; `session.clear()` on logout |

### Implementation Readiness Validation ✅

**Decision Completeness:** All critical decisions are documented with rationale. Technology stack is fully specified with pinned versions from `requirements.txt`. No critical decision is deferred or ambiguous.

**Structure Completeness:** Every file in the project tree is named and has a documented purpose. All 14 FRs are mapped to specific files. Test structure mirrors feature structure.

**Pattern Completeness:** Naming conventions cover all layers. SQL patterns, error handling, session management, PRG, and ownership enforcement are all specified with code examples.

### Gap Analysis Results

**No critical gaps.** All FRs are architecturally supported.

**Minor gaps (non-blocking, noted for completeness):**

1. **CSRF tokens** — Not in v1 scope. Browser `SameSite=Lax` provides partial mitigation. Document as a known gap for students.
2. **Input length enforcement at DB level** — `description` max 255 chars is validated in routes but not in a DB constraint. Template `maxlength="255"` is UX-only. Accept for v1 (low risk for local-only app).
3. **Login rate limiting** — No brute-force protection. Acceptable for local-only v1 deployment.
4. **`SECRET_KEY` default** — The fallback `"dev-secret-change-in-production"` is committed. Students must learn to set it via env var; the string itself signals intent. Acceptable for teaching scaffold.

### Architecture Completeness Checklist

**Requirements Analysis**
- [x] Project context thoroughly analyzed
- [x] Scale and complexity assessed (Low — single-user local CRUD)
- [x] Technical constraints identified (existing scaffold, sqlite3 only, local deployment)
- [x] Cross-cutting concerns mapped (auth, ownership, SQL injection, XSS, sessions)

**Architectural Decisions**
- [x] Critical decisions documented with versions (Flask 3.1.3, werkzeug 3.1.6, pytest 8.3.5)
- [x] Technology stack fully specified
- [x] Integration patterns defined (PRG, `get_db()` per request, PRD-derived session keys)
- [x] Performance considerations addressed (N/A — local SQLite, no concurrency)

**Implementation Patterns**
- [x] Naming conventions established (all layers: DB, Python, CSS, templates)
- [x] Structure patterns defined (route handler order, DB query patterns)
- [x] Communication patterns specified (form-based, PRG, no AJAX)
- [x] Process patterns documented (error display, ownership check, session management)

**Project Structure**
- [x] Complete directory structure defined (every file named with purpose)
- [x] Component boundaries established (public vs. authenticated; teaching scaffold vs. student work)
- [x] Integration points mapped (browser → route → db → template)
- [x] Requirements to structure mapping complete (FR-1 through FR-14 all mapped)

### Architecture Readiness Assessment

**Overall Status: READY FOR IMPLEMENTATION**

**Confidence Level: High** — Stack is pre-decided, PRD is finalized with all OQs resolved, and all 14 FRs are unambiguously mapped to specific files and patterns.

**Key Strengths:**
- Zero new dependency decisions needed — all tools already in `requirements.txt`
- Single-file app (`app.py`) keeps the architecture simple and readable for students
- PRG pattern prevents duplicate submissions without JavaScript
- Raw SQL approach maximizes teachability; students see every query
- Ownership enforcement is a named, repeated pattern — hard to accidentally omit

**Areas for Future Enhancement (v2):**
- CSRF token middleware
- Password reset via email
- User-editable expense categories (schema migration needed)
- Month navigation on Dashboard
- CSV export
- Charts/visualizations (the landing page mock creates user expectation)

### Implementation Handoff

**AI Agent Guidelines:**
- Follow all architectural decisions exactly as documented
- Use implementation patterns consistently — especially the ownership check and `?` parameterization
- Route structure: `app.py` holds all routes; do not create a `blueprints/` structure (over-engineering for this scope)
- Refer to this document for all naming and SQL pattern questions

**First Implementation Priority — Step sequence:**

| Step | What to Implement | File(s) |
|------|-------------------|---------|
| 1 | Database layer | `database/db.py` — `get_db`, `init_db`, `seed_db` |
| 2 | User registration (POST) | `app.py::register()` |
| 3 | User login + logout (POST) | `app.py::login()`, `app.py::logout()` |
| 4 | `login_required` decorator + route protection | `app.py::login_required` |
| 5 | Dashboard route + Monthly Summary | `app.py::dashboard()` |
| 6 | Profile route | `app.py::profile()` |
| 7 | Add expense (GET + POST) | `app.py::add_expense()` |
| 8 | Edit expense (GET + POST) | `app.py::edit_expense()` |
| 9 | Delete expense (POST) | `app.py::delete_expense()` |

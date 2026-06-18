---
title: Spendly — Architecture Document
status: draft
created: 2026-06-16
prd: ../prds/prd-expense-tracker-2026-06-16/prd.md
---

# Architecture: Spendly — Personal Expense Tracker

## 1. Overview

Spendly is a server-rendered Flask web application backed by SQLite. There is no REST API, no JavaScript framework, and no ORM — all pages are full HTML responses from Jinja2 templates, and all data access is raw SQL through Python's `sqlite3` module. This matches the teaching intent: every layer of the stack is visible and hand-written.

**Stack summary**

| Layer | Technology | Version |
|---|---|---|
| Web framework | Flask | 3.1.3 |
| Database | SQLite (stdlib `sqlite3`) | bundled |
| Password hashing | Werkzeug `security` | 3.1.6 |
| Templating | Jinja2 (Flask built-in) | — |
| Testing | pytest + pytest-flask | 8.3.5 / 1.3.0 |
| Frontend | Plain HTML/CSS (existing scaffold) | — |

---

## 2. Project Structure

```
expense-tracker/
├── app.py                        # Application factory, blueprint registration
├── database/
│   ├── __init__.py
│   └── db.py                     # get_db(), init_db(), seed_db()  [Step 1]
├── auth/
│   ├── __init__.py
│   └── routes.py                 # /register  /login  /logout      [Steps 2–3]
├── expenses/
│   ├── __init__.py
│   └── routes.py                 # /expenses/*                     [Steps 6–9]
├── dashboard/
│   ├── __init__.py
│   └── routes.py                 # /dashboard                      [Step 5, 10]
├── profile/
│   ├── __init__.py
│   └── routes.py                 # /profile                        [Step 4]
├── utils.py                      # login_required decorator         [Step 4]
├── schema.sql                    # SQL source consumed by init_db()
├── templates/
│   ├── base.html                 # Shared layout + nav
│   ├── landing.html              # Public home (/)
│   ├── auth/
│   │   ├── login.html
│   │   └── register.html
│   ├── dashboard/
│   │   └── index.html            # Expense list + summary + filter
│   ├── expenses/
│   │   ├── add.html
│   │   └── edit.html
│   └── profile/
│       └── index.html
├── static/
│   ├── css/
│   │   └── styles.css
│   └── js/                       # Empty in v1
├── requirements.txt
└── tests/
    ├── conftest.py
    ├── test_db.py                 # FR-12, FR-13, FR-14
    ├── test_auth.py               # FR-1 through FR-4
    ├── test_expenses.py           # FR-6 through FR-8
    └── test_dashboard.py          # FR-9 through FR-11
```

---

## 3. Database Schema

Defined in `schema.sql` and executed by `init_db()`.

```sql
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS expenses (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    amount      REAL    NOT NULL CHECK (amount > 0),
    category    TEXT    NOT NULL CHECK (category IN (
                    'Food','Bills','Health','Transport',
                    'Shopping','Entertainment','Other')),
    date        TEXT    NOT NULL,          -- stored as ISO-8601 YYYY-MM-DD
    description TEXT    CHECK (length(description) <= 255),
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);
```

**Design notes**
- Dates stored as `TEXT` in ISO-8601 format so SQLite's `strftime()` and lexicographic ordering work correctly without a date extension.
- `CHECK` constraint on `category` enforces the fixed enum at the database level — a second line of defence after form validation.
- `PRAGMA foreign_keys = ON` is enabled on every connection returned by `get_db()` so the `user_id` FK and `ON DELETE CASCADE` are enforced at runtime.
- `CREATE TABLE IF NOT EXISTS` in `init_db()` makes it safe to call repeatedly (FR-13).

---

## 4. Module Responsibilities

### 4.1 `database/db.py`

Three functions students implement in Step 1 (FR-12 through FR-14).

```
get_db()   → sqlite3.Connection
             Opens (or reuses) the per-request connection stored in flask.g.
             Sets row_factory = sqlite3.Row and executes PRAGMA foreign_keys = ON.

init_db()  → None
             Opens schema.sql, executes it against get_db().
             Uses CREATE TABLE IF NOT EXISTS — idempotent.

seed_db()  → None
             Inserts one User (hashed password) and several Expenses across
             multiple Categories with realistic INR amounts.
             Guards against duplicate inserts via INSERT OR IGNORE on the user row
             and a pre-check on the expenses count (OQ-5 resolution).
```

The connection is torn down at request end by a teardown function registered in `app.py`:

```python
@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()
```

### 4.2 `utils.py`

```python
from functools import wraps
from flask import session, redirect, url_for, request

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('auth.login', next=request.path))
        return f(*args, **kwargs)
    return decorated
```

Preserves the originally requested URL via the `next` query parameter (FR-4, assumption §4.1/FR-4). Applied as a decorator on every protected route.

### 4.3 `auth/routes.py`

| Route | Methods | Behaviour |
|---|---|---|
| `/register` | GET, POST | GET renders form. POST validates email format + password presence, checks for duplicate email, hashes password with `werkzeug.security.generate_password_hash`, inserts into `users`, redirects to `/login` (FR-1). |
| `/login` | GET, POST | GET renders form; redirects to `/dashboard` if already authenticated. POST checks credentials with `check_password_hash`, sets `session['user_id']`, redirects to `next` param or `/dashboard` (FR-2). |
| `/logout` | GET | Clears `session`, redirects to `/` (FR-3). |

### 4.4 `dashboard/routes.py`

Single route `/dashboard` (GET). Requires `@login_required`.

1. Parse optional `start` and `end` query-string params (date strings).
2. Build parameterised SQL with conditional `WHERE date >=` / `date <=` clauses (FR-11).
3. Fetch expenses for `session['user_id']` ordered `DESC` by `date` (FR-9).
4. Compute monthly summary via a second query using `strftime('%Y-%m', date)` to group by category for the current calendar month (FR-10).
5. Render `dashboard/index.html` passing both datasets.

### 4.5 `expenses/routes.py`

| Route | Methods | Behaviour |
|---|---|---|
| `/expenses/add` | GET, POST | GET renders blank form with today's date pre-filled. POST validates all fields, inserts expense with `user_id = session['user_id']`, redirects to `/dashboard` (FR-6). |
| `/expenses/<int:id>/edit` | GET, POST | GET fetches expense, verifies `user_id` ownership (403 if mismatch), renders form pre-populated. POST validates and updates, redirects to `/dashboard` (FR-7). |
| `/expenses/<int:id>/delete` | POST | Fetches expense, verifies ownership (403 if mismatch), deletes, redirects to `/dashboard` (FR-8). |

Ownership check pattern (applied in both edit and delete):

```python
expense = db.execute('SELECT * FROM expenses WHERE id = ?', [id]).fetchone()
if expense is None or expense['user_id'] != session['user_id']:
    abort(403)
```

### 4.6 `profile/routes.py`

Single route `/profile` (GET). Requires `@login_required`. Queries `users` for `id = session['user_id']` and renders `profile/index.html` with `email` and `created_at` (FR-5).

---

## 5. Route Table

| Method(s) | Path | Auth required | Blueprint | FR |
|---|---|---|---|---|
| GET | `/` | No | `app` | — |
| GET, POST | `/register` | No (redirects if logged in) | `auth` | FR-1 |
| GET, POST | `/login` | No (redirects if logged in) | `auth` | FR-2 |
| GET | `/logout` | Yes | `auth` | FR-3 |
| GET | `/dashboard` | Yes | `dashboard` | FR-9, FR-10, FR-11 |
| GET | `/profile` | Yes | `profile` | FR-5 |
| GET, POST | `/expenses/add` | Yes | `expenses` | FR-6 |
| GET, POST | `/expenses/<int:id>/edit` | Yes | `expenses` | FR-7 |
| POST | `/expenses/<int:id>/delete` | Yes | `expenses` | FR-8 |

---

## 6. Authentication & Session Flow

```
Visitor → POST /register
           ↓ validate email format, check uniqueness
           ↓ generate_password_hash(password)
           ↓ INSERT INTO users
           → redirect /login

Visitor → POST /login
           ↓ SELECT user WHERE email = ?
           ↓ check_password_hash(stored_hash, submitted_password)
           ↓ session['user_id'] = user['id']
           → redirect /dashboard (or next param)

Authenticated User → GET /logout
           ↓ session.clear()
           → redirect /

Protected route without session
           → redirect /login?next=<original_path>
```

Flask's `SECRET_KEY` signs the session cookie. The key must be set to a random value and kept out of version control (environment variable or `.env`).

---

## 7. Data Flow: Dashboard Request

```
GET /dashboard?start=2026-06-01&end=2026-06-16
      │
      ├─ login_required → session['user_id'] = 7
      │
      ├─ parse start="2026-06-01", end="2026-06-16"
      │
      ├─ SQL (expense list):
      │    SELECT id, amount, category, date, description
      │    FROM expenses
      │    WHERE user_id = 7
      │      AND date >= '2026-06-01'
      │      AND date <= '2026-06-16'
      │    ORDER BY date DESC
      │
      ├─ SQL (monthly summary — always current month, unaffected by filter):
      │    SELECT category, SUM(amount) AS total
      │    FROM expenses
      │    WHERE user_id = 7
      │      AND strftime('%Y-%m', date) = strftime('%Y-%m', 'now')
      │    GROUP BY category
      │    ORDER BY total DESC
      │
      └─ render_template('dashboard/index.html',
             expenses=rows, summary=summary_rows,
             start=start, end=end)
```

---

## 8. Input Validation

All validation is server-side only. No client-side JS validation is required.

| Field | Rule | Error behaviour |
|---|---|---|
| `email` (register) | Must match a valid email pattern (e.g. `re.match(r'^[^@]+@[^@]+\.[^@]+', email)`) | Re-render form with flash message |
| `email` (register) | Must not already exist in `users` | Re-render form with flash message |
| `password` | Must be non-empty | Re-render form with flash message |
| `amount` | Must be a positive decimal (`float(amount) > 0`) | Re-render form with flash message |
| `category` | Must be one of the 7 predefined values | Re-render form with flash message |
| `date` | Must be a valid ISO-8601 date; defaults to today if blank | Re-render form with flash message |
| `description` | Optional; max 255 characters | Truncate or re-render with error |

All SQL uses parameterised queries (`?` placeholders). String interpolation into SQL is never used.

---

## 9. Template Architecture

`base.html` defines the outer shell (nav, flash messages, footer). All other templates extend it via `{% extends 'base.html' %}`.

```
base.html
├── landing.html          (no nav logged-in state)
├── auth/login.html
├── auth/register.html
├── dashboard/index.html  (expense table + filter form + monthly summary table)
├── expenses/add.html
├── expenses/edit.html
└── profile/index.html
```

The nav in `base.html` conditionally renders Login/Register (when `session` is empty) or Dashboard/Profile/Logout (when `session['user_id']` is set).

---

## 10. Application Factory (`app.py`)

```python
from flask import Flask
from database.db import close_db          # teardown function
from auth.routes import auth_bp
from dashboard.routes import dashboard_bp
from expenses.routes import expenses_bp
from profile.routes import profile_bp

def create_app(config=None):
    app = Flask(__name__)
    app.secret_key = os.environ.get('SECRET_KEY', 'dev-only-insecure-key')

    app.teardown_appcontext(close_db)

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(expenses_bp)
    app.register_blueprint(profile_bp)

    @app.route('/')
    def landing():
        return render_template('landing.html')

    return app

app = create_app()
```

Using a factory function makes the app testable: `conftest.py` can call `create_app({'TESTING': True, 'DATABASE': ':memory:'})` with an in-memory database.

---

## 11. Teaching Step Mapping

Each step delivers a vertical slice of the application.

| Step | Deliverable | Files changed | FRs realized |
|---|---|---|---|
| 1 | Database layer | `database/db.py`, `schema.sql` | FR-12, FR-13, FR-14 |
| 2 | Registration | `auth/routes.py` (POST /register) | FR-1 |
| 3 | Login + Logout | `auth/routes.py` (POST /login, GET /logout) | FR-2, FR-3 |
| 4 | Route protection + Profile | `utils.py`, `profile/routes.py` | FR-4, FR-5 |
| 5 | Dashboard skeleton | `dashboard/routes.py`, `dashboard/index.html` | FR-9 (list only) |
| 6 | Add Expense form | `expenses/routes.py` (GET /add) | FR-6 (GET) |
| 7 | Add Expense submit | `expenses/routes.py` (POST /add) | FR-6 (POST) |
| 8 | Edit Expense | `expenses/routes.py` (GET+POST /edit) | FR-7 |
| 9 | Delete Expense | `expenses/routes.py` (POST /delete) | FR-8 |
| 10 | Monthly Summary + Date Filter | `dashboard/routes.py` (full) | FR-10, FR-11 |

---

## 12. Security Considerations

- **Passwords** — stored only as Werkzeug bcrypt hashes; never logged or returned in responses.
- **SQL injection** — all queries use `?` parameterised placeholders; no string concatenation into SQL.
- **Ownership enforcement** — every edit and delete route fetches the expense and compares `expense['user_id']` to `session['user_id']` before acting. Mismatch → `abort(403)`.
- **Session signing** — Flask signs the session cookie with `SECRET_KEY`. In production this must be a high-entropy random value set via environment variable, not hardcoded.
- **CSRF** — in-scope for v2; v1 relies on `secret_key`-signed cookies and same-origin form submissions as a minimal baseline. Adding Flask-WTF is recommended before any public deployment.
- **`debug=True`** — only in local development. Must be `False` or removed in any shared/deployed environment.

---

## 13. Open Questions (Architecture Impact)

| OQ | Question | Architecture impact if yes |
|---|---|---|
| OQ-1 | Auto-login after registration? | `auth/routes.py` sets session immediately after INSERT; no redirect to `/login`. |
| OQ-4 | Preserve `next` param on login redirect? | Already designed in — `login_required` passes `next=request.path`; login POST reads `request.args.get('next')`. |
| OQ-5 | `seed_db()` idempotent? | Use `INSERT OR IGNORE` on `users`; check `SELECT COUNT(*) FROM expenses` before inserting seed rows. |
| OQ-6 | Deployment target? | Affects `SECRET_KEY` source, `debug` flag, and whether to add a `Procfile` / `wsgi.py`. Local only = no change. |
| OQ-7 | Delete confirmation step? | If yes, add a `GET /expenses/<id>/delete/confirm` route rendering a confirmation page; the current `POST /delete` remains the actual deletion endpoint. |

---

## 14. Out of Scope (v1)

Mirrors PRD §5 and §6.2. Not designed for:

- REST API or JSON responses
- AJAX / live filtering
- Charts or visualisations
- CSV/PDF export
- Password reset flow
- User-editable categories
- Budget goals
- Multi-currency
- Shared/household expenses
- OAuth / social login
- Admin panel
- Automated deployment configuration

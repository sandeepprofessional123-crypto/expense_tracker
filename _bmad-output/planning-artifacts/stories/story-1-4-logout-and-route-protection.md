---
story: 1.4
title: Logout & Route Protection
epic: 1 — User Accounts & Access
status: ready
requirements: FR-3, FR-4
---

# Story 1.4: Logout & Route Protection

As an authenticated User,
I want to log out of Spendly and have all private routes protected by a session check,
So that my account data is inaccessible after I sign out or to unauthenticated visitors.

---

## Files to Implement

**`app.py`** — implement the `login_required` decorator and the `GET /logout` route.

---

## Technical Specification

### `login_required` decorator

Add this decorator **above** all route definitions that require authentication:

```python
from functools import wraps
from flask import session, redirect, url_for, request

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return decorated
```

`@wraps(f)` is required — it preserves the original function's `__name__` so Flask's route registry does not raise a `AssertionError: View function mapping is overwriting an existing endpoint function`.

Apply `@login_required` to these routes (add the decorator when each route is implemented):
- `dashboard`
- `profile`
- `add_expense`
- `edit_expense`
- `delete_expense`

For this story, apply it to the stub/placeholder versions of these routes so protection is in place before the full implementations land.

### Route: `GET /logout`

```python
@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))
```

`session.clear()` removes all session data including `user_id`.

### `next` redirect on login

In the `POST /login` handler (Story 1.3), add `next` handling if not already done:

```python
next_url = request.args.get("next")
if next_url and next_url.startswith("/"):
    return redirect(next_url)
return redirect(url_for("dashboard"))
```

The `startswith("/")` guard prevents open redirect to external URLs.

---

## Acceptance Criteria

**Given** I am authenticated and visit `GET /logout`,
**When** the handler runs,
**Then** `session.clear()` is called
**And** I am redirected to the landing page (HTTP 302)

**Given** I have logged out and attempt `GET /dashboard`,
**When** `login_required` runs,
**Then** I am redirected to `/login` (HTTP 302)

**Given** I am NOT authenticated and request `GET /expenses/add`,
**When** `login_required` runs,
**Then** I receive a redirect to `/login?next=/expenses/add`

**Given** I am NOT authenticated and request `GET /profile`,
**When** `login_required` runs,
**Then** I receive a redirect to `/login`

**Given** I am NOT authenticated and request `GET /expenses/1/edit`,
**When** `login_required` runs,
**Then** I receive a redirect to `/login`

**Given** I am redirected to `/login` with a `?next=` param and then log in successfully,
**When** the login POST handler processes my credentials,
**Then** I am redirected back to the originally requested URL

**Given** the `login_required` decorator is applied to a route,
**When** the Flask app registers the route,
**Then** `functools.wraps` is used so the endpoint name is preserved and Flask does not raise a duplicate endpoint error

---

## Dependencies

- Story 1.1 must be complete (`get_db()` available).
- Story 1.3 must be complete (login session creation must work for the `next` redirect test).

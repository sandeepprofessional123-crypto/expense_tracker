---
story: 1.5
title: User Profile
epic: 1 — User Accounts & Access
status: ready
requirements: FR-5
---

# Story 1.5: User Profile

As an authenticated User,
I want to view my Spendly account details at `/profile`,
So that I can confirm my name, email address, and join date at any time.

---

## File to Implement

**`app.py`** — implement the `GET /profile` route. `templates/profile.html` already exists.

---

## Technical Specification

### Route: `GET /profile`

```python
@app.route("/profile")
@login_required
def profile():
    db = get_db()
    user = db.execute(
        "SELECT id, name, email, created_at FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()
    return render_template("profile.html", user=user)
```

- `@login_required` must be applied (implemented in Story 1.4).
- Pass the full `user` Row object to the template — `profile.html` already references `user.name`, `user.email`, `user.created_at`.
- Do not select `password_hash` — only fetch what the template needs.

---

## Acceptance Criteria

**Given** I am authenticated and visit `GET /profile`,
**When** the page loads,
**Then** I see my full name, email address, and the date I joined (from `created_at`)
**And** the authenticated navbar is shown (Dashboard, Profile, Log out links)

**Given** I am NOT authenticated and attempt to visit `GET /profile`,
**When** `login_required` runs,
**Then** I am redirected to `/login` (HTTP 302)

**Given** I view my profile page,
**When** the data is fetched,
**Then** only my own user record is loaded
**And** no other user's data is visible

---

## Dependencies

- Story 1.1 must be complete (`get_db()`, `users` table).
- Story 1.2 must be complete (a registered user must exist).
- Story 1.4 must be complete (`login_required` decorator must be defined).

---

## Note

This completes Epic 1. After Story 1.5, all authentication flows are functional: register → login → protected routes → profile → logout.

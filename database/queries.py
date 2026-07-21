from datetime import date, datetime

from database.db import get_db


def get_expense_by_id(expense_id, user_id):
    conn = get_db()
    row = conn.execute(
        "SELECT id, amount, category, date, description "
        "FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, user_id),
    ).fetchone()
    conn.close()
    if row is None:
        return None
    return {
        "id": row["id"],
        "amount": row["amount"],
        "category": row["category"],
        "date": row["date"],
        "description": row["description"] or "",
    }


def update_expense(expense_id, user_id, amount, category, expense_date, description):
    conn = get_db()
    conn.execute(
        "UPDATE expenses SET amount = ?, category = ?, date = ?, description = ? "
        "WHERE id = ? AND user_id = ?",
        (amount, category, expense_date, description or None, expense_id, user_id),
    )
    conn.commit()
    conn.close()


def delete_expense_by_id(expense_id, user_id):
    conn = get_db()
    conn.execute(
        "DELETE FROM expenses WHERE id = ? AND user_id = ?",
        (expense_id, user_id),
    )
    conn.commit()
    conn.close()


def insert_expense(user_id, amount, category, expense_date, description):
    conn = get_db()
    cursor = conn.execute(
        "INSERT INTO expenses (user_id, amount, category, date, description)"
        " VALUES (?, ?, ?, ?, ?)",
        (user_id, amount, category, expense_date, description or None),
    )
    conn.commit()
    expense_id = cursor.lastrowid
    conn.close()
    return expense_id


def _build_date_filter(date_from, date_to):
    if date_from and date_to:
        return "AND date BETWEEN ? AND ?", [date_from, date_to]
    return "", []


def get_user_by_id(user_id):
    conn = get_db()
    row = conn.execute(
        "SELECT id, name, email, created_at FROM users WHERE id = ?",
        (user_id,),
    ).fetchone()
    conn.close()

    if row is None:
        return None

    name = row["name"]
    initials = "".join(w[0].upper() for w in name.split() if w)
    member_since = datetime.strptime(row["created_at"], "%Y-%m-%d %H:%M:%S").strftime(
        "%B %Y"
    )

    return {
        "name": name,
        "email": row["email"],
        "initials": initials,
        "member_since": member_since,
    }


def get_recent_transactions(user_id, limit=10, date_from=None, date_to=None):
    date_clause, date_params = _build_date_filter(date_from, date_to)
    params = [user_id] + date_params + [limit]

    conn = get_db()
    rows = conn.execute(
        "SELECT id, date, description, category, amount "
        "FROM expenses "
        "WHERE user_id = ? " + date_clause + " ORDER BY date DESC, id DESC "
        "LIMIT ?",
        params,
    ).fetchall()
    conn.close()

    return [
        {
            "id": row["id"],
            "date": datetime.strptime(row["date"], "%Y-%m-%d").strftime("%d %b %Y"),
            "description": row["description"],
            "category": row["category"],
            "amount": "{:,.2f}".format(row["amount"]),
        }
        for row in rows
    ]


def get_summary_stats(user_id, date_from=None, date_to=None):
    date_clause, date_params = _build_date_filter(date_from, date_to)
    params = [user_id] + date_params

    conn = get_db()
    row = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count "
        "FROM expenses WHERE user_id = ? " + date_clause,
        params,
    ).fetchone()
    total_value = row["total"]
    count = row["count"]

    cat_row = conn.execute(
        "SELECT category FROM expenses WHERE user_id = ? "
        + date_clause
        + " GROUP BY category ORDER BY SUM(amount) DESC LIMIT 1",
        params,
    ).fetchone()
    conn.close()

    return {
        "total": "{:,.2f}".format(total_value),
        "count": count,
        "top_category": cat_row["category"] if cat_row else "—",
    }


def get_category_breakdown(user_id, date_from=None, date_to=None):
    date_clause, date_params = _build_date_filter(date_from, date_to)
    params = [user_id] + date_params

    conn = get_db()
    rows = conn.execute(
        "SELECT category AS name, SUM(amount) AS total "
        "FROM expenses "
        "WHERE user_id = ? " + date_clause + " GROUP BY category "
        "ORDER BY total DESC",
        params,
    ).fetchall()
    conn.close()

    grand_total = sum(r["total"] for r in rows)
    if grand_total == 0:
        return []

    pcts = [int(r["total"] / grand_total * 100) for r in rows]
    pcts[0] += 100 - sum(pcts)

    return [
        {
            "name": r["name"],
            "amount": "{:,.2f}".format(r["total"]),
            "percent": pct,
        }
        for r, pct in zip(rows, pcts)
    ]


def get_monthly_trend(user_id, months=12):
    conn = get_db()
    rows = conn.execute(
        "SELECT strftime('%Y-%m', date) AS month, SUM(amount) AS total "
        "FROM expenses "
        "WHERE user_id = ? AND date >= date('now', ? || ' months', 'start of month') "
        "GROUP BY month ORDER BY month ASC",
        (user_id, f"-{months - 1}"),
    ).fetchall()
    conn.close()

    totals = {row["month"]: float(row["total"]) for row in rows}

    today = date.today()
    result = []
    for i in range(months - 1, -1, -1):
        m = today.month - i
        y = today.year
        while m <= 0:
            m += 12
            y -= 1
        key = f"{y:04d}-{m:02d}"
        total = totals.get(key, 0.0)
        dt = datetime.strptime(key + "-01", "%Y-%m-%d")
        result.append({
            "month": key,
            "label": dt.strftime("%b %Y"),
            "short_label": dt.strftime("%b"),
            "total": total,
            "formatted": "{:,.2f}".format(total),
        })

    max_total = max((r["total"] for r in result), default=0)
    for r in result:
        r["pct"] = int(r["total"] / max_total * 100) if max_total > 0 else 0

    return result, "{:,.2f}".format(max_total)


def get_top_expenses(user_id, limit=5):
    conn = get_db()
    rows = conn.execute(
        "SELECT id, amount, category, date, description "
        "FROM expenses WHERE user_id = ? ORDER BY amount DESC LIMIT ?",
        (user_id, limit),
    ).fetchall()
    conn.close()
    return [
        {
            "id": row["id"],
            "amount": "{:,.2f}".format(row["amount"]),
            "category": row["category"],
            "date": datetime.strptime(row["date"], "%Y-%m-%d").strftime("%d %b %Y"),
            "description": row["description"] or "—",
        }
        for row in rows
    ]


def get_monthly_category_breakdown(user_id, months=12):
    conn = get_db()
    rows = conn.execute(
        "SELECT strftime('%Y-%m', date) AS month, category, SUM(amount) AS total "
        "FROM expenses "
        "WHERE user_id = ? AND date >= date('now', ? || ' months', 'start of month') "
        "GROUP BY month, category "
        "ORDER BY month DESC, total DESC",
        (user_id, f"-{months - 1}"),
    ).fetchall()
    conn.close()

    months_map = {}
    month_order = []

    for row in rows:
        key = row["month"]
        if key not in months_map:
            months_map[key] = {"total": 0.0, "categories": []}
            month_order.append(key)
        months_map[key]["total"] += float(row["total"])
        months_map[key]["categories"].append(
            {"name": row["category"], "amount": float(row["total"])}
        )

    result = []
    for key in month_order:
        data = months_map[key]
        dt = datetime.strptime(key + "-01", "%Y-%m-%d")
        result.append(
            {
                "month": key,
                "label": dt.strftime("%B %Y"),
                "total": "{:,.2f}".format(data["total"]),
                "categories": [
                    {"name": c["name"], "amount": "{:,.2f}".format(c["amount"])}
                    for c in data["categories"]
                ],
            }
        )

    return result


def get_quarterly_breakdown(user_id):
    conn = get_db()
    rows = conn.execute(
        "SELECT "
        "strftime('%Y', date) AS year, "
        "(CAST(strftime('%m', date) AS INTEGER) - 1) / 3 AS q, "
        "category, "
        "SUM(amount) AS total "
        "FROM expenses "
        "WHERE user_id = ? "
        "GROUP BY year, q, category "
        "ORDER BY year DESC, q DESC",
        (user_id,),
    ).fetchall()
    conn.close()

    quarters = {}
    quarter_order = []

    for row in rows:
        year = int(row["year"])
        quarter = row["q"] + 1
        key = (year, quarter)
        if key not in quarters:
            quarters[key] = []
            quarter_order.append(key)
        quarters[key].append((row["category"], float(row["total"])))

    result = []
    for key in quarter_order:
        year, quarter = key
        cats = sorted(quarters[key], key=lambda x: x[1], reverse=True)
        grand_total = sum(amt for _, amt in cats)

        pcts = [int(amt / grand_total * 100) for _, amt in cats]
        if pcts:
            pcts[0] += 100 - sum(pcts)

        result.append({
            "label": f"Q{quarter} {year}",
            "year": year,
            "quarter": quarter,
            "total": "{:,.2f}".format(grand_total),
            "categories": [
                {
                    "name": name,
                    "amount": "{:,.2f}".format(amt),
                    "percent": pct,
                }
                for (name, amt), pct in zip(cats, pcts)
            ],
        })

    return result

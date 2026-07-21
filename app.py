import calendar
import sqlite3
from datetime import date, datetime

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash

from database.db import create_user, get_db, get_user_by_email, init_db, seed_db
from database.queries import (
    delete_expense_by_id,
    get_category_breakdown,
    get_expense_by_id,
    get_monthly_category_breakdown,
    get_monthly_trend,
    get_quarterly_breakdown,
    get_recent_transactions,
    get_summary_stats,
    get_top_expenses,
    get_user_by_id,
    insert_expense,
    update_expense,
)

app = Flask(__name__)
app.secret_key = "dev-secret-key"

CATEGORIES = [
    "Food",
    "Transport",
    "Bills",
    "Health",
    "Entertainment",
    "Shopping",
    "Other",
]

with app.app_context():
    init_db()
    seed_db()


def _parse_date(val):
    try:
        datetime.strptime(val, "%Y-%m-%d")
        return val
    except (ValueError, TypeError):
        return None


def _months_ago(today, n):
    m, y = today.month - n, today.year
    while m <= 0:
        m += 12
        y -= 1
    return date(y, m, 1).isoformat()


# ------------------------------------------------------------------ #
# Routes                                                              #
# ------------------------------------------------------------------ #


@app.route("/")
def landing():
    return render_template("landing.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if session.get("user_id"):
        return redirect(url_for("profile"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([name, email, password, confirm_password]):
            flash("All fields are required.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        try:
            create_user(name, email, password)
        except sqlite3.IntegrityError:
            flash("Email already registered.", "error")
            return render_template("register.html")

        flash("Account created! Please sign in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("profile"))
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        user = get_user_by_email(email)
        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return render_template("login.html")

        session["user_id"] = user["id"]
        session["user_name"] = user["name"]
        return redirect(url_for("profile"))

    return render_template("login.html")


# ------------------------------------------------------------------ #
# Placeholder routes — students will implement these                  #
# ------------------------------------------------------------------ #


@app.route("/terms")
def terms():
    return render_template("terms.html")


@app.route("/privacy")
def privacy():
    return render_template("privacy.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("landing"))


@app.route("/profile")
def profile():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    uid = session["user_id"]
    today = date.today()

    date_from = _parse_date(request.args.get("date_from"))
    date_to = _parse_date(request.args.get("date_to"))

    if date_from and date_to and date_from > date_to:
        flash("Start date must be before end date.", "error")
        date_from = date_to = None

    today_str = today.isoformat()
    this_month_from = today.replace(day=1).isoformat()
    this_month_to = today.replace(
        day=calendar.monthrange(today.year, today.month)[1]
    ).isoformat()

    presets = {
        "this_month": {"date_from": this_month_from, "date_to": this_month_to},
        "last_3": {"date_from": _months_ago(today, 3), "date_to": today_str},
        "last_6": {"date_from": _months_ago(today, 6), "date_to": today_str},
    }

    return render_template(
        "profile.html",
        user=get_user_by_id(uid),
        stats=get_summary_stats(uid, date_from, date_to),
        expenses=get_recent_transactions(uid, date_from=date_from, date_to=date_to),
        categories=get_category_breakdown(uid, date_from, date_to),
        date_from=date_from,
        date_to=date_to,
        presets=presets,
    )


@app.route("/reports/quarterly")
def quarterly_report():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    quarters = get_quarterly_breakdown(session["user_id"])
    return render_template("quarterly_report.html", quarters=quarters)


@app.route("/analytics")
def analytics():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    uid = session["user_id"]
    stats = get_summary_stats(uid)
    monthly_trend, max_month = get_monthly_trend(uid)
    categories = get_category_breakdown(uid)
    top_expenses = get_top_expenses(uid)

    total_num = float(stats["total"].replace(",", ""))
    avg = "{:,.2f}".format(total_num / stats["count"]) if stats["count"] > 0 else "0.00"

    return render_template(
        "analytics.html",
        stats=stats,
        avg=avg,
        monthly_trend=monthly_trend,
        max_month=max_month,
        categories=categories,
        top_expenses=top_expenses,
    )


@app.route("/dashboard/monthly")
def monthly_dashboard():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    uid = session["user_id"]
    today = date.today()

    this_month_from = today.replace(day=1).isoformat()
    this_month_to = today.replace(
        day=calendar.monthrange(today.year, today.month)[1]
    ).isoformat()

    last_month_first = date.fromisoformat(_months_ago(today, 1))
    last_month_from = last_month_first.isoformat()
    last_month_to = last_month_first.replace(
        day=calendar.monthrange(last_month_first.year, last_month_first.month)[1]
    ).isoformat()

    ytd_from = date(today.year, 1, 1).isoformat()

    this_month_stats = get_summary_stats(uid, this_month_from, this_month_to)
    last_month_stats = get_summary_stats(uid, last_month_from, last_month_to)
    ytd_stats = get_summary_stats(uid, ytd_from, today.isoformat())

    monthly_trend, max_month = get_monthly_trend(uid, months=12)
    monthly_breakdown = get_monthly_category_breakdown(uid, months=12)

    this_total = float(this_month_stats["total"].replace(",", ""))
    last_total = float(last_month_stats["total"].replace(",", ""))
    if last_total > 0:
        diff = (this_total - last_total) / last_total * 100
        mom_label = f"{'↑' if diff >= 0 else '↓'} {abs(diff):.1f}% vs last month"
    elif this_total > 0:
        mom_label = "↑ First month with data"
    else:
        mom_label = "No spend yet"

    return render_template(
        "monthly_dashboard.html",
        this_month_stats=this_month_stats,
        last_month_stats=last_month_stats,
        ytd_stats=ytd_stats,
        monthly_trend=monthly_trend,
        max_month=max_month,
        monthly_breakdown=monthly_breakdown,
        mom_label=mom_label,
        current_month_label=today.strftime("%B %Y"),
        ytd_label=f"Jan–{today.strftime('%b')} {today.year}",
    )


@app.route("/expenses/add", methods=["GET", "POST"])
def add_expense():
    if not session.get("user_id"):
        return redirect(url_for("login"))

    today = date.today().isoformat()

    if request.method == "POST":
        amount_raw = request.form.get("amount", "").strip()
        category = request.form.get("category", "").strip()
        expense_date = request.form.get("date", "").strip()
        description = request.form.get("description", "").strip()

        try:
            amount = float(amount_raw)
            if amount <= 0:
                raise ValueError
        except ValueError:
            flash("Amount must be a positive number.", "error")
            return render_template(
                "add_expense.html",
                categories=CATEGORIES,
                form=request.form,
                today=today,
            )

        if category not in CATEGORIES:
            flash("Please select a valid category.", "error")
            return render_template(
                "add_expense.html",
                categories=CATEGORIES,
                form=request.form,
                today=today,
            )

        if not _parse_date(expense_date):
            flash("Please enter a valid date.", "error")
            return render_template(
                "add_expense.html",
                categories=CATEGORIES,
                form=request.form,
                today=today,
            )

        insert_expense(session["user_id"], amount, category, expense_date, description)
        flash("Expense added.", "success")
        return redirect(url_for("profile"))

    return render_template(
        "add_expense.html", categories=CATEGORIES, form={}, today=today
    )


@app.route("/expenses/<int:id>/edit", methods=["GET", "POST"])
def edit_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    expense = get_expense_by_id(id, session["user_id"])
    if expense is None:
        abort(404)

    if request.method == "GET":
        return render_template(
            "edit_expense.html",
            expense=expense,
            categories=CATEGORIES,
            form={},
        )

    amount_raw = request.form.get("amount", "").strip()
    category = request.form.get("category", "").strip()
    expense_date = request.form.get("date", "").strip()
    description = request.form.get("description", "").strip()

    try:
        amount = float(amount_raw)
        if amount <= 0:
            raise ValueError
    except ValueError:
        flash("Amount must be a positive number.", "error")
        return render_template(
            "edit_expense.html",
            expense=expense,
            categories=CATEGORIES,
            form=request.form,
        )

    if category not in CATEGORIES:
        flash("Please select a valid category.", "error")
        return render_template(
            "edit_expense.html",
            expense=expense,
            categories=CATEGORIES,
            form=request.form,
        )

    if not _parse_date(expense_date):
        flash("Please enter a valid date.", "error")
        return render_template(
            "edit_expense.html",
            expense=expense,
            categories=CATEGORIES,
            form=request.form,
        )

    update_expense(id, session["user_id"], amount, category, expense_date, description)
    flash("Expense updated.", "success")
    return redirect(url_for("profile"))


@app.route("/expenses/<int:id>/delete", methods=["POST"])
def delete_expense(id):
    if not session.get("user_id"):
        return redirect(url_for("login"))

    expense = get_expense_by_id(id, session["user_id"])
    if expense is None:
        abort(404)

    delete_expense_by_id(id, session["user_id"])
    return redirect(url_for("profile"))


if __name__ == "__main__":
    app.run(debug=True, port=5001)

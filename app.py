"""Gym Member Management — Flask + SQLite.

A small, real working app for a fictional demo gym in Multan, Pakistan.
Members, plans, fee payments, daily attendance check-in and expiry alerts.

Run:
    python -m venv .venv
    .venv/bin/pip install -r requirements.txt
    python app.py
    # open http://127.0.0.1:5000

All sample data is fictional, for demonstration only. No secrets or API keys.
"""
import os
import sqlite3
from calendar import monthrange
from datetime import date, timedelta

from flask import Flask, flash, g, redirect, render_template, request, url_for

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "gym-demo-dev-key-change-in-production")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "gym.db")


# ---------- helpers ----------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def add_months(d, months):
    """Add `months` calendar months to date `d`."""
    month = d.month - 1 + months
    year = d.year + month // 12
    month = month % 12 + 1
    day = min(d.day, monthrange(year, month)[1])
    return date(year, month, day)


def today_str():
    return date.today().isoformat()


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS plans (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            duration_months INTEGER NOT NULL,
            price REAL NOT NULL
        );
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT NOT NULL,
            age INTEGER,
            gender TEXT NOT NULL,
            join_date TEXT NOT NULL,
            plan_id INTEGER NOT NULL,
            expiry_date TEXT NOT NULL,
            FOREIGN KEY (plan_id) REFERENCES plans(id)
        );
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            amount REAL NOT NULL,
            date TEXT NOT NULL,
            method TEXT NOT NULL,
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            member_id INTEGER NOT NULL,
            date TEXT NOT NULL,
            UNIQUE (member_id, date),
            FOREIGN KEY (member_id) REFERENCES members(id) ON DELETE CASCADE
        );
        """
    )
    db.commit()
    seed_db(db)


def seed_db(db):
    if db.execute("SELECT COUNT(*) FROM plans").fetchone()[0] > 0:
        return  # already seeded

    plans = [
        ("Monthly", 1, 3000.0),
        ("Quarterly", 3, 8000.0),
        ("Yearly", 12, 30000.0),
    ]
    db.executemany(
        "INSERT INTO plans (name, duration_months, price) VALUES (?, ?, ?)", plans
    )
    plan_map = {
        row["name"]: dict(row)
        for row in db.execute("SELECT * FROM plans").fetchall()
    }

    today = date.today()
    # (name, phone, age, gender, plan, join_date = today - N days)
    # Join offsets are chosen so expiry alerts show on first run:
    # some expire within 7 days, some already expired, some active.
    seed_members = [
        ("Ahmed Khan", "0300-1234567", 28, "Male", "Monthly", 28),
        ("Bilal Hussain", "0301-2345678", 32, "Male", "Quarterly", 35),
        ("Usman Ali", "0302-3456789", 24, "Male", "Monthly", 9),
        ("Hassan Raza", "0303-4567890", 35, "Male", "Yearly", 89),
        ("Ali Nawaz", "0304-5678901", 29, "Male", "Monthly", 32),
        ("Muhammad Hamza", "0305-6789012", 26, "Male", "Quarterly", 14),
        ("Fatima Zahra", "0306-7890123", 27, "Female", "Monthly", 19),
        ("Ayesha Khan", "0307-8901234", 31, "Female", "Yearly", 106),
        ("Zainab Ali", "0308-9012345", 23, "Female", "Monthly", 40),
        ("Omar Farooq", "0309-0123456", 30, "Male", "Monthly", 2),
    ]
    member_ids = {}
    for name, phone, age, gender, plan_name, join_ago in seed_members:
        plan = plan_map[plan_name]
        join_date = today - timedelta(days=join_ago)
        expiry = add_months(join_date, plan["duration_months"])
        cur = db.execute(
            """INSERT INTO members (name, phone, age, gender, join_date,
                                    plan_id, expiry_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (name, phone, age, gender, join_date.isoformat(),
             plan["id"], expiry.isoformat()),
        )
        member_ids[name] = cur.lastrowid

    # Sample payments — several in the current month so revenue shows.
    seed_payments = [
        ("Ahmed Khan", 3000.0, 0, "Cash"),
        ("Bilal Hussain", 8000.0, 5, "Bank Transfer"),
        ("Usman Ali", 3000.0, 9, "JazzCash"),
        ("Muhammad Hamza", 8000.0, 14, "Cash"),
        ("Fatima Zahra", 3000.0, 3, "Easypaisa"),
        ("Omar Farooq", 3000.0, 2, "Cash"),
        ("Hassan Raza", 30000.0, 89, "Bank Transfer"),
        ("Ayesha Khan", 30000.0, 106, "Cash"),
    ]
    for name, amount, days_ago, method in seed_payments:
        db.execute(
            "INSERT INTO payments (member_id, amount, date, method) VALUES (?, ?, ?, ?)",
            (member_ids[name], amount,
             (today - timedelta(days=days_ago)).isoformat(), method),
        )

    # Sample check-ins — a few today, one yesterday.
    for name in ["Ahmed Khan", "Usman Ali", "Fatima Zahra"]:
        db.execute(
            "INSERT OR IGNORE INTO attendance (member_id, date) VALUES (?, ?)",
            (member_ids[name], today.isoformat()),
        )
    db.execute(
        "INSERT OR IGNORE INTO attendance (member_id, date) VALUES (?, ?)",
        (member_ids["Bilal Hussain"], (today - timedelta(days=1)).isoformat()),
    )
    db.commit()


# Initialise the database on first import / first run.
with app.app_context():
    init_db()


# ---------- dashboard ----------
@app.route("/")
def dashboard():
    db = get_db()
    today = date.today()
    today_s = today.isoformat()
    week_s = (today + timedelta(days=7)).isoformat()
    month_prefix = today.strftime("%Y-%m") + "%"

    total_members = db.execute("SELECT COUNT(*) FROM members").fetchone()[0]
    active_members = db.execute(
        "SELECT COUNT(*) FROM members WHERE expiry_date >= ?", (today_s,)
    ).fetchone()[0]
    revenue = db.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE date LIKE ?",
        (month_prefix,),
    ).fetchone()[0]
    checkins_today = db.execute(
        "SELECT COUNT(*) FROM attendance WHERE date = ?", (today_s,)
    ).fetchone()[0]

    expiring = db.execute(
        """SELECT m.*, p.name AS plan_name FROM members m
           JOIN plans p ON p.id = m.plan_id
           WHERE m.expiry_date >= ? AND m.expiry_date <= ?
           ORDER BY m.expiry_date""",
        (today_s, week_s),
    ).fetchall()
    expired = db.execute(
        """SELECT m.*, p.name AS plan_name FROM members m
           JOIN plans p ON p.id = m.plan_id
           WHERE m.expiry_date < ? ORDER BY m.expiry_date""",
        (today_s,),
    ).fetchall()
    recent_payments = db.execute(
        """SELECT pay.*, m.name AS member_name FROM payments pay
           JOIN members m ON m.id = pay.member_id
           ORDER BY pay.date DESC, pay.id DESC LIMIT 5"""
    ).fetchall()
    return render_template(
        "dashboard.html",
        total_members=total_members,
        active_members=active_members,
        revenue=revenue,
        checkins_today=checkins_today,
        expiring=expiring,
        expired=expired,
        recent_payments=recent_payments,
        today=today_s,
        month_label=today.strftime("%B %Y"),
    )


# ---------- members ----------
@app.route("/members")
def members():
    db = get_db()
    rows = db.execute(
        """SELECT m.*, p.name AS plan_name, p.price AS plan_price
           FROM members m JOIN plans p ON p.id = m.plan_id
           ORDER BY m.name"""
    ).fetchall()
    return render_template("members.html", members=rows, today=today_str())


@app.route("/members/add", methods=["GET", "POST"])
def add_member():
    db = get_db()
    plans = db.execute("SELECT * FROM plans ORDER BY price").fetchall()
    if request.method == "POST":
        name = request.form["name"].strip()
        phone = request.form["phone"].strip()
        age = request.form.get("age") or None
        gender = request.form["gender"]
        join_date = request.form["join_date"] or today_str()
        plan_id = int(request.form["plan_id"])
        plan = db.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
        if not name or not phone or plan is None:
            flash("Name, phone and a valid plan are required.", "error")
            return render_template("member_form.html", plans=plans, member=None)
        join_d = date.fromisoformat(join_date)
        expiry = add_months(join_d, plan["duration_months"])
        db.execute(
            """INSERT INTO members (name, phone, age, gender, join_date,
                                    plan_id, expiry_date)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (name, phone, age, gender, join_date, plan_id, expiry.isoformat()),
        )
        db.commit()
        flash(f"Member {name} added. Membership expires {expiry.isoformat()}.", "success")
        return redirect(url_for("members"))
    return render_template("member_form.html", plans=plans, member=None, today=today_str())


@app.route("/members/<int:member_id>/edit", methods=["GET", "POST"])
def edit_member(member_id):
    db = get_db()
    member = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if member is None:
        flash("Member not found.", "error")
        return redirect(url_for("members"))
    plans = db.execute("SELECT * FROM plans ORDER BY price").fetchall()
    if request.method == "POST":
        name = request.form["name"].strip()
        phone = request.form["phone"].strip()
        age = request.form.get("age") or None
        gender = request.form["gender"]
        join_date = request.form["join_date"] or member["join_date"]
        plan_id = int(request.form["plan_id"])
        plan = db.execute("SELECT * FROM plans WHERE id = ?", (plan_id,)).fetchone()
        if not name or not phone or plan is None:
            flash("Name, phone and a valid plan are required.", "error")
            return render_template("member_form.html", plans=plans, member=member)
        expiry = add_months(date.fromisoformat(join_date), plan["duration_months"])
        db.execute(
            """UPDATE members SET name=?, phone=?, age=?, gender=?,
               join_date=?, plan_id=?, expiry_date=? WHERE id=?""",
            (name, phone, age, gender, join_date, plan_id,
             expiry.isoformat(), member_id),
        )
        db.commit()
        flash(f"Member {name} updated. New expiry {expiry.isoformat()}.", "success")
        return redirect(url_for("members"))
    return render_template("member_form.html", plans=plans, member=member)


@app.route("/members/<int:member_id>/delete", methods=["POST"])
def delete_member(member_id):
    db = get_db()
    member = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
    if member:
        db.execute("DELETE FROM members WHERE id = ?", (member_id,))
        db.commit()
        flash(f"Member {member['name']} deleted.", "success")
    return redirect(url_for("members"))


# ---------- plans ----------
@app.route("/plans", methods=["GET", "POST"])
def plans():
    db = get_db()
    if request.method == "POST":
        name = request.form["name"].strip()
        try:
            duration = int(request.form["duration_months"])
            price = float(request.form["price"])
        except (ValueError, KeyError):
            flash("Duration and price must be numbers.", "error")
            return redirect(url_for("plans"))
        if not name or duration <= 0 or price < 0:
            flash("Enter a plan name, a duration over 0 months and a price of 0 or more.", "error")
            return redirect(url_for("plans"))
        try:
            db.execute(
                "INSERT INTO plans (name, duration_months, price) VALUES (?, ?, ?)",
                (name, duration, price),
            )
            db.commit()
            flash(f"Plan {name} added.", "success")
        except sqlite3.IntegrityError:
            flash(f"A plan named {name} already exists.", "error")
        return redirect(url_for("plans"))
    rows = db.execute("SELECT * FROM plans ORDER BY price").fetchall()
    return render_template("plans.html", plans=rows)


@app.route("/plans/<int:plan_id>/delete", methods=["POST"])
def delete_plan(plan_id):
    db = get_db()
    in_use = db.execute(
        "SELECT COUNT(*) FROM members WHERE plan_id = ?", (plan_id,)
    ).fetchone()[0]
    if in_use:
        flash("That plan is in use by members and cannot be deleted.", "error")
    else:
        db.execute("DELETE FROM plans WHERE id = ?", (plan_id,))
        db.commit()
        flash("Plan deleted.", "success")
    return redirect(url_for("plans"))


# ---------- payments ----------
@app.route("/payments", methods=["GET", "POST"])
def payments():
    db = get_db()
    if request.method == "POST":
        member_id = int(request.form["member_id"])
        try:
            amount = float(request.form["amount"])
        except ValueError:
            flash("Amount must be a number.", "error")
            return redirect(url_for("payments"))
        pay_date = request.form["date"] or today_str()
        method = request.form["method"]
        member = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        if member is None or amount <= 0:
            flash("Choose a member and enter an amount over 0.", "error")
            return redirect(url_for("payments"))
        db.execute(
            "INSERT INTO payments (member_id, amount, date, method) VALUES (?, ?, ?, ?)",
            (member_id, amount, pay_date, method),
        )
        db.commit()
        flash(f"Payment of Rs {amount:,.0f} recorded for {member['name']}.", "success")
        return redirect(url_for("payments"))

    member_filter = request.args.get("member_id", type=int)
    members = db.execute("SELECT * FROM members ORDER BY name").fetchall()
    if member_filter:
        rows = db.execute(
            """SELECT pay.*, m.name AS member_name FROM payments pay
               JOIN members m ON m.id = pay.member_id
               WHERE pay.member_id = ? ORDER BY pay.date DESC, pay.id DESC""",
            (member_filter,),
        ).fetchall()
    else:
        rows = db.execute(
            """SELECT pay.*, m.name AS member_name FROM payments pay
               JOIN members m ON m.id = pay.member_id
               ORDER BY pay.date DESC, pay.id DESC"""
        ).fetchall()
    total = db.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE date LIKE ?",
        (date.today().strftime("%Y-%m") + "%",),
    ).fetchone()[0]
    return render_template(
        "payments.html", payments=rows, members=members,
        total_this_month=total, month_label=date.today().strftime("%B %Y"),
        member_filter=member_filter, today=today_str(),
    )


# ---------- attendance ----------
@app.route("/attendance", methods=["GET", "POST"])
def attendance():
    db = get_db()
    today = today_str()
    if request.method == "POST":
        member_id = int(request.form["member_id"])
        member = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        if member is None:
            flash("Member not found.", "error")
        else:
            try:
                db.execute(
                    "INSERT INTO attendance (member_id, date) VALUES (?, ?)",
                    (member_id, today),
                )
                db.commit()
                flash(f"{member['name']} checked in for {today}.", "success")
            except sqlite3.IntegrityError:
                flash(f"{member['name']} is already checked in today.", "error")
        return redirect(url_for("attendance"))

    members = db.execute("SELECT * FROM members ORDER BY name").fetchall()
    checked_in = db.execute(
        """SELECT a.*, m.name AS member_name, m.phone AS phone,
                  p.name AS plan_name
           FROM attendance a
           JOIN members m ON m.id = a.member_id
           JOIN plans p ON p.id = m.plan_id
           WHERE a.date = ? ORDER BY a.id""",
        (today,),
    ).fetchall()
    checked_ids = {row["member_id"] for row in checked_in}
    return render_template(
        "attendance.html", members=members, checked_in=checked_in,
        checked_ids=checked_ids, today=today,
    )


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="127.0.0.1", port=port, debug=False)

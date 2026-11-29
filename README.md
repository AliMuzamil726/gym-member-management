# Gym Member Management

A simple, real working web app for a local gym / fitness centre to manage members,
membership plans, fee payments, daily attendance and expiry reminders.

Built for a fictional demo gym in Multan, Pakistan. All sample data is fictional,
for demonstration only.

## Who it is for

Small gyms and fitness centres that still track members on paper or in spreadsheets
and want one simple system to:

- know who is a member and when their membership runs out,
- record fee payments and see how much was collected this month,
- check members in each day without double-counting,
- spot expiring and expired memberships before members walk away.

## Features

- **Dashboard** — total members, active members, revenue this month, check-ins today,
  memberships expiring within 7 days, already-expired memberships, and recent payments.
- **Members** — list, add, edit and delete members (name, phone, age, gender,
  join date, plan). Expiry date is calculated automatically from join date + plan duration.
- **Membership plans** — list and add plans (name, duration in months, price),
  e.g. Monthly, Quarterly, Yearly. A plan in use by members cannot be deleted.
- **Fee payments** — record a payment for a member (amount, date, method:
  Cash, JazzCash, Easypaisa, Bank Transfer, Card), payment history per member,
  and total collected this month.
- **Attendance check-in** — check a member in for today, with one check-in per
  member per day enforced (a duplicate is blocked), plus today's attendance list.

## Tech stack

- Python 3 + Flask 3.0.3
- SQLite (Python `sqlite3` standard library — no ORM, no extra database server)
- Jinja templates + plain CSS, no JavaScript framework

## How to run

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5000> in your browser.

The SQLite database (`gym.db`) is created automatically on first run and seeded
with 3 plans, 10 fictional members, sample payments and sample check-ins, so the
dashboard, expiry alerts and revenue figures show data straight away. `gym.db`
is ignored by git (see `.gitignore`).

To run on a different port:

```bash
PORT=5005 python app.py
```

## Screenshots

_Screenshots to be added._

<!-- Add screenshots here, e.g.:
![Dashboard](screenshots/dashboard.png)
![Members](screenshots/members.png)
-->

## Project structure

```
gym-member-management/
├── app.py                 # Single Flask app: routes, SQLite, seeding
├── requirements.txt       # Flask==3.0.3
├── .gitignore             # Ignores *.db, .env, __pycache__/, .venv/
├── README.md
├── static/
│   └── style.css
└── templates/
    ├── base.html          # Layout + navigation
    ├── dashboard.html
    ├── members.html
    ├── member_form.html   # Add / edit member
    ├── plans.html
    ├── payments.html
    └── attendance.html
```

## Author

**Ali Muzamil** — Python / Full-Stack Web Developer, Multan, Pakistan.
Rate: $15–25/hr. Target clients: local businesses.

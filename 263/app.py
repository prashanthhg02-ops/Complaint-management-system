import os
import secrets
import sqlite3
from pathlib import Path

from flask import Flask, abort, flash, g, redirect, render_template, request, url_for


BASE_DIR = Path(__file__).resolve().parent
STATUSES = ("Submitted", "In Progress", "Resolved", "Closed")
PRIORITIES = ("Low", "Medium", "High")
CATEGORIES = (
    "Facilities",
    "Service",
    "Billing",
    "Technology",
    "Safety",
    "Other",
)

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-key-change-me"),
    DATABASE=os.environ.get("COMPLAINTS_DATABASE", str(BASE_DIR / "complaints.db")),
)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def init_db():
    db = get_db()
    db.execute(
        """
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            reference TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            category TEXT NOT NULL,
            priority TEXT NOT NULL CHECK(priority IN ('Low', 'Medium', 'High')),
            subject TEXT NOT NULL,
            description TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Submitted'
                CHECK(status IN ('Submitted', 'In Progress', 'Resolved', 'Closed')),
            staff_notes TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    db.commit()


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


@app.get("/")
def dashboard():
    init_db()
    db = get_db()
    query = request.args.get("q", "").strip()
    status = request.args.get("status", "").strip()
    category = request.args.get("category", "").strip()

    clauses = []
    values = []
    if query:
        pattern = f"%{query}%"
        clauses.append(
            "(reference LIKE ? OR name LIKE ? OR email LIKE ? OR subject LIKE ?)"
        )
        values.extend((pattern, pattern, pattern, pattern))
    if status in STATUSES:
        clauses.append("status = ?")
        values.append(status)
    if category in CATEGORIES:
        clauses.append("category = ?")
        values.append(category)

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    complaints = db.execute(
        f"SELECT * FROM complaints {where} ORDER BY created_at DESC, id DESC",
        values,
    ).fetchall()
    counts = {
        row["status"]: row["count"]
        for row in db.execute(
            "SELECT status, COUNT(*) AS count FROM complaints GROUP BY status"
        ).fetchall()
    }
    return render_template(
        "dashboard.html",
        complaints=complaints,
        counts=counts,
        statuses=STATUSES,
        categories=CATEGORIES,
        query=query,
        selected_status=status,
        selected_category=category,
    )


@app.route("/complaints/new", methods=["GET", "POST"])
def new_complaint():
    init_db()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        category = request.form.get("category", "").strip()
        priority = request.form.get("priority", "").strip()
        subject = request.form.get("subject", "").strip()
        description = request.form.get("description", "").strip()

        errors = []
        if not name or len(name) > 100:
            errors.append("Enter a name (up to 100 characters).")
        if not email or len(email) > 254 or "@" not in email:
            errors.append("Enter a valid email address (up to 254 characters).")
        if category not in CATEGORIES:
            errors.append("Choose a valid category.")
        if priority not in PRIORITIES:
            errors.append("Choose a valid priority.")
        if not subject or len(subject) > 160:
            errors.append("Enter a subject (up to 160 characters).")
        if not description or len(description) > 5000:
            errors.append("Enter a description (up to 5,000 characters).")

        if errors:
            for error in errors:
                flash(error, "error")
            return render_template(
                "new.html",
                categories=CATEGORIES,
                priorities=PRIORITIES,
                form=request.form,
            ), 400

        reference = f"CMP-{secrets.token_hex(4).upper()}"
        cursor = get_db().execute(
            """
            INSERT INTO complaints
                (reference, name, email, category, priority, subject, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (reference, name, email, category, priority, subject, description),
        )
        get_db().commit()
        flash(f"Complaint submitted. Your reference is {reference}.", "success")
        return redirect(url_for("complaint_detail", complaint_id=cursor.lastrowid))

    return render_template(
        "new.html", categories=CATEGORIES, priorities=PRIORITIES, form={}
    )


@app.route("/complaints/<int:complaint_id>", methods=["GET", "POST"])
def complaint_detail(complaint_id):
    init_db()
    db = get_db()
    complaint = db.execute(
        "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
    ).fetchone()
    if complaint is None:
        abort(404)

    if request.method == "POST":
        status = request.form.get("status", "").strip()
        notes = request.form.get("staff_notes", "").strip()
        if status not in STATUSES:
            flash("Choose a valid status.", "error")
        elif len(notes) > 5000:
            flash("Staff notes must be 5,000 characters or fewer.", "error")
        else:
            db.execute(
                """
                UPDATE complaints
                SET status = ?, staff_notes = ?, updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                """,
                (status, notes, complaint_id),
            )
            db.commit()
            flash("Complaint updated.", "success")
            return redirect(url_for("complaint_detail", complaint_id=complaint_id))
        complaint = db.execute(
            "SELECT * FROM complaints WHERE id = ?", (complaint_id,)
        ).fetchone()

    return render_template(
        "detail.html", complaint=complaint, statuses=STATUSES
    )


with app.app_context():
    init_db()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")

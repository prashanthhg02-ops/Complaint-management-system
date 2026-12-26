# ClearDesk Complaint Management

A lightweight complaint register built with Flask and SQLite. It provides a complaint intake form, searchable/filterable dashboard, status workflow, and staff notes.

## Run locally

1. Create and activate a virtual environment.
2. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

3. Start the server:

   ```powershell
   python app.py
   ```

4. Open <http://127.0.0.1:5000>.

The SQLite database is created automatically as `complaints.db` next to `app.py`. Set `COMPLAINTS_DATABASE` to use another database file. Set `SECRET_KEY` to a strong random value before using flash messages outside local development.

## Features

- Submit complaints with contact details, category, priority, subject, and description.
- Assign each complaint a unique `CMP-...` reference.
- Search by reference, name, email, or subject; filter by status and category.
- Track status through Submitted, In Progress, Resolved, and Closed.
- Add staff notes and inspect complaint details.

## Tests

Run `python -m unittest discover -s tests`.

## Deployment note

This is a local-use starter application, not a production-ready public service. The dashboard and case updates have no user authentication or authorization. Add role-based access control, CSRF protection, secure secret management, and deployment hardening before exposing it to a network.

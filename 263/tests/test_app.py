import tempfile
import unittest
from pathlib import Path

from app import app


class ComplaintAppTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        app.config.update(
            TESTING=True,
            DATABASE=str(Path(self.temp_dir.name) / "test.db"),
            SECRET_KEY="test-secret",
        )
        self.client = app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def submit_complaint(self, **overrides):
        data = {
            "name": "Alex Customer",
            "email": "alex@example.com",
            "category": "Facilities",
            "priority": "High",
            "subject": "Broken hallway light",
            "description": "The light outside room 2 has been out since Monday.",
        }
        data.update(overrides)
        return self.client.post("/complaints/new", data=data, follow_redirects=True)

    def test_submit_and_update_complaint(self):
        response = self.submit_complaint()
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"CMP-", response.data)
        self.assertIn(b"Broken hallway light", response.data)

        with app.app_context():
            from app import get_db

            complaint = get_db().execute(
                "SELECT * FROM complaints"
            ).fetchone()
            complaint_id = complaint["id"]
            reference = complaint["reference"]
            self.assertEqual(complaint["status"], "Submitted")

        response = self.client.post(
            f"/complaints/{complaint_id}",
            data={"status": "In Progress", "staff_notes": "Facilities team notified."},
            follow_redirects=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Facilities team notified.", response.data)
        self.assertIn(reference.encode(), response.data)

        with app.app_context():
            from app import get_db

            updated = get_db().execute(
                "SELECT status, staff_notes FROM complaints WHERE id = ?",
                (complaint_id,),
            ).fetchone()
            self.assertEqual(updated["status"], "In Progress")
            self.assertEqual(updated["staff_notes"], "Facilities team notified.")

    def test_rejects_invalid_submission_and_status(self):
        response = self.submit_complaint(category="Unknown")
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Choose a valid category.", response.data)

        self.submit_complaint()
        with app.app_context():
            from app import get_db

            complaint_id = get_db().execute(
                "SELECT id FROM complaints"
            ).fetchone()["id"]
        response = self.client.post(
            f"/complaints/{complaint_id}",
            data={"status": "Invalid", "staff_notes": ""},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Choose a valid status.", response.data)

    def test_dashboard_searches_and_filters(self):
        self.submit_complaint()
        self.submit_complaint(
            name="Sam Person",
            email="sam@example.com",
            category="Billing",
            priority="Low",
            subject="Incorrect invoice",
            description="Please review this invoice.",
        )

        response = self.client.get("/?q=invoice&category=Billing")
        self.assertIn(b"Incorrect invoice", response.data)
        self.assertNotIn(b"Broken hallway light", response.data)

    def test_missing_complaint_returns_404(self):
        response = self.client.get("/complaints/999")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()

import re
import unittest

from app import create_app
from config import Config
from extensions import db
from models import Book, BorrowRequest, Donation, ExchangeRequest, ReturnRecord, User


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = True


class LibraryEndToEndTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(TestConfig)
        self.client = self.app.test_client()

    def _get_csrf(self, resp):
        match = re.search(rb'name="csrf_token"[^>]*value="([^"]+)"', resp.data)
        self.assertIsNotNone(match, "CSRF token not found in response")
        return match.group(1).decode("utf-8")

    def _login(self, identifier, password):
        resp = self.client.get("/login")
        csrf = self._get_csrf(resp)
        return self.client.post(
            "/login",
            data={"csrf_token": csrf, "identifier": identifier, "password": password},
            follow_redirects=True,
        )

    def _logout(self):
        resp = self.client.get("/")
        csrf = self._get_csrf(resp)
        return self.client.post("/logout", data={"csrf_token": csrf}, follow_redirects=True)

    def test_multilingual_home_and_catalog(self):
        for lang, expected in [("en", "Digital Public Library"), ("kn", "ಡಿಜಿಟಲ್"), ("hi", "डिजिटल")]:
            self.client.get(f"/set-language/{lang}", follow_redirects=True)
            r = self.client.get("/")
            self.assertEqual(r.status_code, 200)
            self.assertIn(expected.encode("utf-8"), r.data)
        self.client.get("/set-language/en", follow_redirects=True)

        r = self.client.get("/books/?q=Malgudi")
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Malgudi Days", r.data)
        self.assertEqual(self.client.get("/books/1").status_code, 200)

    def test_registration_rbac_donation_borrow_return_and_exchange(self):
        # 1. Register new member
        r = self.client.get("/register")
        csrf = self._get_csrf(r)
        r = self.client.post(
            "/register",
            data={
                "csrf_token": csrf,
                "full_name": "Test Student",
                "username": "teststudent",
                "email": "student@test.org",
                "password": "Password123",
                "confirm_password": "Password123",
            },
            follow_redirects=True,
        )
        self.assertEqual(r.status_code, 200)

        # 2. Login as member & verify RBAC
        r = self._login("student@test.org", "Password123")
        self.assertIn(b"Member Dashboard", r.data)
        self.assertEqual(self.client.get("/admin/dashboard").status_code, 403)
        self.assertEqual(self.client.get("/books/add").status_code, 403)

        # 3. Donate a book
        csrf = self._get_csrf(self.client.get("/donations/donate"))
        r = self.client.post(
            "/donations/donate",
            data={
                "csrf_token": csrf,
                "title": "Clean Architecture",
                "author": "Robert Martin",
                "category_id": 1,
                "language": "English",
                "condition": "New",
                "total_copies": 1,
                "donor_name": "Test Student",
                "donor_email": "student@test.org",
            },
            follow_redirects=True,
        )
        self.assertEqual(r.status_code, 200)
        self.assertIn(b"Clean Architecture", r.data)

        with self.app.app_context():
            don = Donation.query.order_by(Donation.id.desc()).first()
            don_id, don_book_id = don.id, don.book_id

        # 4. Librarian approves donation
        self._logout()
        self._login("librarian@library.org", "Librarian@123")
        csrf = self._get_csrf(self.client.get("/admin/dashboard"))
        self.client.post(
            f"/donations/{don_id}/review",
            data={"csrf_token": csrf, "decision": "approve"},
            follow_redirects=True,
        )
        with self.app.app_context():
            self.assertEqual(db.session.get(Book, don_book_id).availability_status, "available")

        # 5. Student borrows donated book
        self._logout()
        self._login("student@test.org", "Password123")
        csrf = self._get_csrf(self.client.get(f"/books/{don_book_id}"))
        self.client.post(f"/borrowing/request/{don_book_id}", data={"csrf_token": csrf}, follow_redirects=True)
        with self.app.app_context():
            br_id = BorrowRequest.query.filter_by(book_id=don_book_id).first().id

        # 6. Librarian approves borrow
        self._logout()
        self._login("librarian@library.org", "Librarian@123")
        csrf = self._get_csrf(self.client.get("/admin/dashboard"))
        self.client.post(
            f"/borrowing/{br_id}/review",
            data={"csrf_token": csrf, "decision": "approve"},
            follow_redirects=True,
        )
        with self.app.app_context():
            b = db.session.get(Book, don_book_id)
            self.assertEqual(b.available_copies, 0)
            self.assertEqual(b.availability_status, "borrowed")

        # 7. Student requests return & Librarian approves return
        self._logout()
        self._login("student@test.org", "Password123")
        csrf = self._get_csrf(self.client.get("/borrowing/history"))
        self.client.post(f"/borrowing/{br_id}/return", data={"csrf_token": csrf}, follow_redirects=True)
        with self.app.app_context():
            ret_id = ReturnRecord.query.filter_by(borrow_request_id=br_id).first().id

        self._logout()
        self._login("librarian@library.org", "Librarian@123")
        csrf = self._get_csrf(self.client.get("/admin/dashboard"))
        self.client.post(
            f"/borrowing/returns/{ret_id}/approve",
            data={"csrf_token": csrf, "decision": "approve"},
            follow_redirects=True,
        )
        with self.app.app_context():
            b = db.session.get(Book, don_book_id)
            self.assertEqual(b.available_copies, 1)
            self.assertEqual(b.availability_status, "available")

        # 8. Exchange workflow
        self._logout()
        self._login("student@test.org", "Password123")
        csrf = self._get_csrf(self.client.get("/exchange/"))
        self.client.post(
            "/exchange/add-book",
            data={
                "csrf_token": csrf,
                "title": "Deep Work",
                "author": "Cal Newport",
                "category_id": 1,
                "language": "English",
                "condition": "Like New",
            },
            follow_redirects=True,
        )
        with self.app.app_context():
            ex_book = Book.query.filter_by(title="Deep Work").first()
            self.assertIsNotNone(ex_book)
            ex_book_id = ex_book.id

        self._logout()
        csrf = self._get_csrf(self.client.get("/exchange/"))
        self.client.post(
            f"/exchange/request/{ex_book_id}",
            data={
                "csrf_token": csrf,
                "offered_book_title": "Atomic Habits",
                "offered_book_author": "James Clear",
                "offered_book_condition": "Good",
                "message": "Happy to swap!",
            },
            follow_redirects=True,
        )
        with self.app.app_context():
            ex = ExchangeRequest.query.filter_by(requested_book_id=ex_book_id).first()
            self.assertIsNotNone(ex)
            ex_id = ex.id

        self._logout()
        self._login("student@test.org", "Password123")
        csrf = self._get_csrf(self.client.get("/exchange/requests"))
        self.client.post(
            f"/exchange/requests/{ex_id}/respond",
            data={"csrf_token": csrf, "action": "accept"},
            follow_redirects=True,
        )
        csrf = self._get_csrf(self.client.get("/exchange/requests"))
        self.client.post(
            f"/exchange/requests/{ex_id}/respond",
            data={"csrf_token": csrf, "action": "complete"},
            follow_redirects=True,
        )
        with self.app.app_context():
            self.assertEqual(db.session.get(ExchangeRequest, ex_id).status, "completed")
            self.assertEqual(db.session.get(Book, ex_book_id).availability_status, "exchanged")


if __name__ == "__main__":
    unittest.main()

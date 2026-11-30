from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="member")  # admin, librarian, member
    phone = db.Column(db.String(30), default="")
    institution = db.Column(db.String(150), default="")
    bio = db.Column(db.Text, default="")
    preferred_language = db.Column(db.String(5), default="en")
    is_active_account = db.Column(db.Boolean, default=True, nullable=False)
    reset_token = db.Column(db.String(128), nullable=True, index=True)
    reset_token_expiry = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    # Relationships
    donated_books = db.relationship("Book", foreign_keys="Book.donor_id", back_populates="donor", lazy="dynamic")
    owned_books = db.relationship("Book", foreign_keys="Book.owner_id", back_populates="owner", lazy="dynamic")
    donations = db.relationship("Donation", foreign_keys="Donation.donor_id", back_populates="donor_user", lazy="dynamic")
    borrow_requests = db.relationship("BorrowRequest", foreign_keys="BorrowRequest.borrower_id", back_populates="borrower", lazy="dynamic")
    returns = db.relationship("ReturnRecord", foreign_keys="ReturnRecord.borrower_id", back_populates="borrower", lazy="dynamic")
    sent_exchanges = db.relationship("ExchangeRequest", foreign_keys="ExchangeRequest.requester_id", back_populates="requester", lazy="dynamic")
    received_exchanges = db.relationship("ExchangeRequest", foreign_keys="ExchangeRequest.owner_id", back_populates="owner", lazy="dynamic")
    notifications = db.relationship("Notification", back_populates="user", lazy="dynamic", cascade="all, delete-orphan")

    @property
    def is_active(self):
        return self.is_active_account

    @property
    def is_staff(self):
        return self.role in ("admin", "librarian")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def unread_notifications_count(self) -> int:
        return self.notifications.filter_by(is_read=False).count()

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.role})>"


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), unique=True, nullable=False)
    slug = db.Column(db.String(80), unique=True, nullable=False, index=True)
    description = db.Column(db.String(255), default="")
    icon = db.Column(db.String(64), default="fa-book")
    color = db.Column(db.String(20), default="#166534")

    books = db.relationship("Book", back_populates="category", lazy="dynamic")

    def __repr__(self) -> str:
        return f"<Category {self.name}>"


class Book(db.Model):
    __tablename__ = "books"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False, index=True)
    author = db.Column(db.String(150), nullable=False, index=True)
    isbn = db.Column(db.String(32), default="", index=True)
    category_id = db.Column(db.Integer, db.ForeignKey("categories.id"), nullable=False)
    cover_image = db.Column(db.String(255), default="images/covers/default_cover.svg")
    publisher = db.Column(db.String(150), default="")
    publication_year = db.Column(db.Integer, nullable=True)
    language = db.Column(db.String(50), default="English", index=True)
    description = db.Column(db.Text, default="")
    condition = db.Column(db.String(40), default="Good")  # New, Like New, Good, Fair
    availability_status = db.Column(
        db.String(30), nullable=False, default="available", index=True
    )  # available, borrowed, exchanged, pending_approval, unavailable
    total_copies = db.Column(db.Integer, default=1, nullable=False)
    available_copies = db.Column(db.Integer, default=1, nullable=False)
    donor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    donor_name = db.Column(db.String(120), default="Community Donor")
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    is_featured = db.Column(db.Boolean, default=False, nullable=False)
    is_for_exchange = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    category = db.relationship("Category", back_populates="books")
    donor = db.relationship("User", foreign_keys=[donor_id], back_populates="donated_books")
    owner = db.relationship("User", foreign_keys=[owner_id], back_populates="owned_books")
    donations = db.relationship("Donation", back_populates="book", lazy="dynamic", cascade="all, delete-orphan")
    borrow_requests = db.relationship("BorrowRequest", back_populates="book", lazy="dynamic", cascade="all, delete-orphan")
    returns = db.relationship("ReturnRecord", back_populates="book", lazy="dynamic", cascade="all, delete-orphan")

    @property
    def is_available_to_borrow(self) -> bool:
        return self.availability_status == "available" and self.available_copies > 0 and not self.is_for_exchange

    def __repr__(self) -> str:
        return f"<Book {self.title}>"


class Donation(db.Model):
    __tablename__ = "donations"

    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey("books.id"), nullable=False)
    donor_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    donor_name = db.Column(db.String(120), nullable=False)
    donor_email = db.Column(db.String(120), nullable=False)
    donor_phone = db.Column(db.String(30), default="")
    organization_name = db.Column(db.String(150), default="")
    notes = db.Column(db.Text, default="")
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)  # pending, approved, rejected
    reviewed_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    review_notes = db.Column(db.Text, default="")
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    reviewed_at = db.Column(db.DateTime, nullable=True)

    book = db.relationship("Book", back_populates="donations")
    donor_user = db.relationship("User", foreign_keys=[donor_id], back_populates="donations")
    reviewer = db.relationship("User", foreign_keys=[reviewed_by])

    def __repr__(self) -> str:
        return f"<Donation #{self.id} ({self.status})>"


class BorrowRequest(db.Model):
    __tablename__ = "borrow_requests"

    id = db.Column(db.Integer, primary_key=True)
    book_id = db.Column(db.Integer, db.ForeignKey("books.id"), nullable=False)
    borrower_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    status = db.Column(
        db.String(20), nullable=False, default="pending", index=True
    )  # pending, approved, rejected, returned, overdue
    request_date = db.Column(db.DateTime, default=utcnow, nullable=False)
    approved_at = db.Column(db.DateTime, nullable=True)
    borrow_date = db.Column(db.DateTime, nullable=True)
    due_date = db.Column(db.DateTime, nullable=True)
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    notes = db.Column(db.Text, default="")

    book = db.relationship("Book", back_populates="borrow_requests")
    borrower = db.relationship("User", foreign_keys=[borrower_id], back_populates="borrow_requests")
    approver = db.relationship("User", foreign_keys=[approved_by])
    return_record = db.relationship("ReturnRecord", back_populates="borrow_request", uselist=False, cascade="all, delete-orphan")

    @property
    def is_overdue(self) -> bool:
        if self.status in ("approved", "overdue") and self.due_date:
            return utcnow() > self.due_date
        return False

    @property
    def overdue_days(self) -> int:
        if self.is_overdue and self.due_date:
            return max(0, (utcnow() - self.due_date).days)
        return 0

    def __repr__(self) -> str:
        return f"<BorrowRequest #{self.id} ({self.status})>"


class ReturnRecord(db.Model):
    __tablename__ = "returns"

    id = db.Column(db.Integer, primary_key=True)
    borrow_request_id = db.Column(db.Integer, db.ForeignKey("borrow_requests.id"), nullable=False, unique=True)
    book_id = db.Column(db.Integer, db.ForeignKey("books.id"), nullable=False)
    borrower_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    return_request_date = db.Column(db.DateTime, default=utcnow, nullable=False)
    return_date = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)  # pending, approved, rejected
    is_overdue = db.Column(db.Boolean, default=False, nullable=False)
    overdue_days = db.Column(db.Integer, default=0, nullable=False)
    condition_on_return = db.Column(db.String(40), default="Good")
    approved_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    notes = db.Column(db.Text, default="")

    borrow_request = db.relationship("BorrowRequest", back_populates="return_record")
    book = db.relationship("Book", back_populates="returns")
    borrower = db.relationship("User", foreign_keys=[borrower_id], back_populates="returns")
    approver = db.relationship("User", foreign_keys=[approved_by])

    def __repr__(self) -> str:
        return f"<ReturnRecord #{self.id} ({self.status})>"


class ExchangeRequest(db.Model):
    __tablename__ = "exchange_requests"

    id = db.Column(db.Integer, primary_key=True)
    requester_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    requested_book_id = db.Column(db.Integer, db.ForeignKey("books.id"), nullable=False)
    offered_book_id = db.Column(db.Integer, db.ForeignKey("books.id"), nullable=True)
    offered_book_title = db.Column(db.String(200), nullable=False)
    offered_book_author = db.Column(db.String(150), default="")
    offered_book_condition = db.Column(db.String(40), default="Good")
    message = db.Column(db.Text, default="")
    status = db.Column(
        db.String(20), nullable=False, default="pending", index=True
    )  # pending, accepted, rejected, completed, cancelled
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    requester = db.relationship("User", foreign_keys=[requester_id], back_populates="sent_exchanges")
    owner = db.relationship("User", foreign_keys=[owner_id], back_populates="received_exchanges")
    requested_book = db.relationship("Book", foreign_keys=[requested_book_id])
    offered_book = db.relationship("Book", foreign_keys=[offered_book_id])

    def __repr__(self) -> str:
        return f"<ExchangeRequest #{self.id} ({self.status})>"


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(150), nullable=False)
    message = db.Column(db.Text, nullable=False)
    link = db.Column(db.String(255), default="")
    notification_type = db.Column(db.String(30), default="info")  # info, success, warning, exchange, borrow, donation
    is_read = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)

    user = db.relationship("User", back_populates="notifications")

    def __repr__(self) -> str:
        return f"<Notification #{self.id} for User #{self.user_id}>"

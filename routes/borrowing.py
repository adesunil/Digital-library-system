from datetime import datetime, timedelta, timezone
from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Book, BorrowRequest, ReturnRecord, User
from utils import create_notification, roles_required

borrowing_bp = Blueprint("borrowing", __name__, url_prefix="/borrowing")


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@borrowing_bp.route("/request/<int:book_id>", methods=["POST"])
@login_required
def request_borrow(book_id):
    book = Book.query.get_or_404(book_id)
    notes = request.form.get("notes", "").strip()

    if not book.is_available_to_borrow:
        flash("This book is currently not available for borrowing.", "warning")
        return redirect(url_for("books.detail", book_id=book.id))

    existing = BorrowRequest.query.filter(
        BorrowRequest.book_id == book.id,
        BorrowRequest.borrower_id == current_user.id,
        BorrowRequest.status.in_(["pending", "approved", "overdue"]),
    ).first()
    if existing:
        flash("You already have an active or pending borrow request for this book.", "info")
        return redirect(url_for("books.detail", book_id=book.id))

    borrow_req = BorrowRequest(
        book_id=book.id,
        borrower_id=current_user.id,
        status="pending",
        notes=notes,
    )
    db.session.add(borrow_req)

    staff_users = User.query.filter(User.role.in_(["admin", "librarian"])).all()
    for staff in staff_users:
        create_notification(
            user_id=staff.id,
            title="New Borrow Request",
            message=f"{current_user.full_name} requested to borrow '{book.title}'.",
            link=url_for("dashboard.admin_dashboard"),
            notification_type="borrow",
        )

    db.session.commit()
    flash(f"Borrow request submitted for '{book.title}'. Awaiting librarian approval.", "success")
    return redirect(url_for("borrowing.history"))


@borrowing_bp.route("/history")
@login_required
def history():
    if current_user.is_staff:
        borrows = BorrowRequest.query.order_by(BorrowRequest.request_date.desc()).all()
        returns = ReturnRecord.query.order_by(ReturnRecord.return_request_date.desc()).all()
    else:
        borrows = (
            BorrowRequest.query.filter_by(borrower_id=current_user.id)
            .order_by(BorrowRequest.request_date.desc())
            .all()
        )
        returns = (
            ReturnRecord.query.filter_by(borrower_id=current_user.id)
            .order_by(ReturnRecord.return_request_date.desc())
            .all()
        )

    # Sync overdue status automatically for display
    changed = False
    for br in borrows:
        if br.status == "approved" and br.due_date and _utcnow() > br.due_date:
            br.status = "overdue"
            changed = True
    if changed:
        db.session.commit()

    return render_template("borrowing/history.html", borrows=borrows, returns=returns)


@borrowing_bp.route("/<int:borrow_id>/review", methods=["POST"])
@login_required
@roles_required("admin", "librarian")
def review_borrow(borrow_id):
    br = BorrowRequest.query.get_or_404(borrow_id)
    decision = request.form.get("decision")

    if br.status != "pending":
        flash("This borrow request has already been processed.", "warning")
        return redirect(request.referrer or url_for("dashboard.admin_dashboard"))

    if decision == "approve":
        if br.book.available_copies <= 0:
            flash("No copies currently available to approve this borrow request.", "danger")
            return redirect(request.referrer or url_for("dashboard.admin_dashboard"))

        days = current_app.config.get("DEFAULT_BORROW_DAYS", 14)
        now = _utcnow()
        br.status = "approved"
        br.approved_at = now
        br.borrow_date = now
        br.due_date = now + timedelta(days=days)
        br.approved_by = current_user.id

        br.book.available_copies = max(0, br.book.available_copies - 1)
        if br.book.available_copies == 0:
            br.book.availability_status = "borrowed"

        create_notification(
            user_id=br.borrower_id,
            title="Borrow Request Approved",
            message=f"Your request for '{br.book.title}' is approved! Due date: {br.due_date.strftime('%Y-%m-%d')}.",
            link=url_for("borrowing.history"),
            notification_type="success",
        )
        flash(f"Approved borrow request #{br.id} for '{br.book.title}'.", "success")

    elif decision == "reject":
        br.status = "rejected"
        br.approved_by = current_user.id
        create_notification(
            user_id=br.borrower_id,
            title="Borrow Request Declined",
            message=f"Your request to borrow '{br.book.title}' was declined.",
            link=url_for("borrowing.history"),
            notification_type="warning",
        )
        flash(f"Rejected borrow request #{br.id}.", "info")
    else:
        flash("Invalid decision.", "danger")
        return redirect(request.referrer or url_for("dashboard.admin_dashboard"))

    db.session.commit()
    return redirect(request.referrer or url_for("dashboard.admin_dashboard"))


@borrowing_bp.route("/<int:borrow_id>/return", methods=["POST"])
@login_required
def request_return(borrow_id):
    br = BorrowRequest.query.get_or_404(borrow_id)
    if br.borrower_id != current_user.id and not current_user.is_staff:
        flash("You are not authorized to return this book.", "danger")
        return redirect(url_for("borrowing.history"))

    if br.status not in ("approved", "overdue"):
        flash("Only active borrowed books can be returned.", "warning")
        return redirect(url_for("borrowing.history"))

    if br.return_record:
        flash("A return request has already been submitted for this borrowing.", "info")
        return redirect(url_for("borrowing.history"))

    now = _utcnow()
    is_overdue = bool(br.due_date and now > br.due_date)
    overdue_days = max(0, (now - br.due_date).days) if is_overdue else 0
    condition = request.form.get("condition_on_return", "Good").strip()
    notes = request.form.get("notes", "").strip()

    ret = ReturnRecord(
        borrow_request_id=br.id,
        book_id=br.book_id,
        borrower_id=br.borrower_id,
        return_request_date=now,
        status="pending",
        is_overdue=is_overdue,
        overdue_days=overdue_days,
        condition_on_return=condition,
        notes=notes,
    )
    db.session.add(ret)

    staff_users = User.query.filter(User.role.in_(["admin", "librarian"])).all()
    for staff in staff_users:
        create_notification(
            user_id=staff.id,
            title="Book Return Requested",
            message=f"{br.borrower.full_name} requested to return '{br.book.title}'.",
            link=url_for("dashboard.admin_dashboard"),
            notification_type="borrow",
        )

    db.session.commit()
    flash(f"Return request submitted for '{br.book.title}'. Awaiting librarian confirmation.", "success")
    return redirect(url_for("borrowing.history"))


@borrowing_bp.route("/returns/<int:return_id>/approve", methods=["POST"])
@login_required
@roles_required("admin", "librarian")
def approve_return(return_id):
    ret = ReturnRecord.query.get_or_404(return_id)
    decision = request.form.get("decision", "approve")

    if ret.status != "pending":
        flash("This return request has already been processed.", "warning")
        return redirect(request.referrer or url_for("dashboard.admin_dashboard"))

    if decision == "approve":
        now = _utcnow()
        ret.status = "approved"
        ret.return_date = now
        ret.approved_by = current_user.id

        # Update borrow request status
        ret.borrow_request.status = "returned"

        # Automatically update book availability
        book = ret.book
        book.available_copies = min(book.total_copies, book.available_copies + 1)
        if book.available_copies > 0:
            book.availability_status = "available"

        create_notification(
            user_id=ret.borrower_id,
            title="Book Return Confirmed",
            message=f"Return of '{book.title}' has been approved. Thank you!",
            link=url_for("borrowing.history"),
            notification_type="success",
        )
        flash(f"Return #{ret.id} approved and '{book.title}' is now available again.", "success")
    elif decision == "reject":
        ret.status = "rejected"
        ret.approved_by = current_user.id
        create_notification(
            user_id=ret.borrower_id,
            title="Return Request Declined",
            message=f"Return request for '{ret.book.title}' requires follow-up with the librarian.",
            link=url_for("borrowing.history"),
            notification_type="warning",
        )
        flash(f"Return #{ret.id} rejected.", "info")
    else:
        flash("Invalid decision.", "danger")
        return redirect(request.referrer or url_for("dashboard.admin_dashboard"))

    db.session.commit()
    return redirect(request.referrer or url_for("dashboard.admin_dashboard"))

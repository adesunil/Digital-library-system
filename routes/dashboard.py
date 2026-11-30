from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import (
    Book,
    BorrowRequest,
    Category,
    Donation,
    ExchangeRequest,
    Notification,
    ReturnRecord,
    User,
)
from utils import roles_required

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def user_dashboard():
    total_donated = Donation.query.filter_by(donor_id=current_user.id).count()
    current_borrows = (
        BorrowRequest.query.filter(
            BorrowRequest.borrower_id == current_user.id,
            BorrowRequest.status.in_(["approved", "overdue"]),
        )
        .order_by(BorrowRequest.due_date.asc())
        .all()
    )
    returned_books = ReturnRecord.query.filter_by(
        borrower_id=current_user.id, status="approved"
    ).count()
    pending_borrows = BorrowRequest.query.filter_by(
        borrower_id=current_user.id, status="pending"
    ).count()
    pending_donations = Donation.query.filter_by(
        donor_id=current_user.id, status="pending"
    ).count()
    pending_requests = pending_borrows + pending_donations

    incoming_exchanges = (
        ExchangeRequest.query.filter_by(owner_id=current_user.id)
        .order_by(ExchangeRequest.created_at.desc())
        .limit(5)
        .all()
    )
    outgoing_exchanges = (
        ExchangeRequest.query.filter_by(requester_id=current_user.id)
        .order_by(ExchangeRequest.created_at.desc())
        .limit(5)
        .all()
    )
    exchange_count = ExchangeRequest.query.filter(
        (ExchangeRequest.owner_id == current_user.id)
        | (ExchangeRequest.requester_id == current_user.id)
    ).count()

    personal_books = (
        Book.query.filter(
            (Book.owner_id == current_user.id) | (Book.donor_id == current_user.id)
        )
        .order_by(Book.created_at.desc())
        .all()
    )

    recent_notifications = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(6)
        .all()
    )

    stats = {
        "total_donated": total_donated,
        "currently_borrowed": len(current_borrows),
        "returned_books": returned_books,
        "pending_requests": pending_requests,
        "exchange_requests": exchange_count,
    }

    return render_template(
        "dashboard/user_dashboard.html",
        stats=stats,
        current_borrows=current_borrows,
        incoming_exchanges=incoming_exchanges,
        outgoing_exchanges=outgoing_exchanges,
        personal_books=personal_books,
        recent_notifications=recent_notifications,
    )


@dashboard_bp.route("/admin/dashboard")
@login_required
@roles_required("admin", "librarian")
def admin_dashboard():
    stats = {
        "total_users": User.query.count(),
        "total_books": Book.query.filter(Book.availability_status != "pending_approval").count(),
        "total_donations": Donation.query.count(),
        "active_borrowings": BorrowRequest.query.filter(
            BorrowRequest.status.in_(["approved", "overdue"])
        ).count(),
        "pending_returns": ReturnRecord.query.filter_by(status="pending").count(),
        "pending_donations": Donation.query.filter_by(status="pending").count(),
        "pending_exchanges": ExchangeRequest.query.filter_by(status="pending").count(),
    }

    pending_donations = (
        Donation.query.filter_by(status="pending")
        .order_by(Donation.created_at.desc())
        .all()
    )
    pending_borrows = (
        BorrowRequest.query.filter_by(status="pending")
        .order_by(BorrowRequest.request_date.desc())
        .all()
    )
    pending_returns = (
        ReturnRecord.query.filter_by(status="pending")
        .order_by(ReturnRecord.return_request_date.desc())
        .all()
    )
    all_exchanges = (
        ExchangeRequest.query.order_by(ExchangeRequest.created_at.desc()).limit(15).all()
    )
    all_books = Book.query.order_by(Book.created_at.desc()).limit(25).all()
    all_users = User.query.order_by(User.created_at.desc()).all()

    # Analytics data for Chart.js
    categories = Category.query.order_by(Category.name.asc()).all()
    cat_labels = [c.name for c in categories]
    cat_counts = [
        c.books.filter(Book.availability_status != "pending_approval").count()
        for c in categories
    ]

    status_counts = {
        "Available": Book.query.filter_by(availability_status="available").count(),
        "Borrowed": Book.query.filter_by(availability_status="borrowed").count(),
        "Exchanged": Book.query.filter_by(availability_status="exchanged").count(),
        "Pending": Book.query.filter_by(availability_status="pending_approval").count(),
    }

    workflow_counts = {
        "Donations": Donation.query.count(),
        "Borrows": BorrowRequest.query.count(),
        "Returns": ReturnRecord.query.count(),
        "Exchanges": ExchangeRequest.query.count(),
    }

    chart_data = {
        "category_labels": cat_labels,
        "category_counts": cat_counts,
        "status_labels": list(status_counts.keys()),
        "status_counts": list(status_counts.values()),
        "workflow_labels": list(workflow_counts.keys()),
        "workflow_counts": list(workflow_counts.values()),
    }

    return render_template(
        "dashboard/admin_dashboard.html",
        stats=stats,
        pending_donations=pending_donations,
        pending_borrows=pending_borrows,
        pending_returns=pending_returns,
        all_exchanges=all_exchanges,
        all_books=all_books,
        all_users=all_users,
        chart_data=chart_data,
    )


@dashboard_bp.route("/admin/users/<int:user_id>/role", methods=["POST"])
@login_required
@roles_required("admin")
def update_user_role(user_id):
    user = User.query.get_or_404(user_id)
    new_role = request.form.get("role")
    if new_role not in ("admin", "librarian", "member"):
        flash("Invalid role selected.", "danger")
        return redirect(url_for("dashboard.admin_dashboard"))

    if user.id == current_user.id and new_role != "admin":
        flash("You cannot demote your own administrator account.", "warning")
        return redirect(url_for("dashboard.admin_dashboard"))

    user.role = new_role
    db.session.commit()
    flash(f"Updated role for {user.full_name} to {new_role}.", "success")
    return redirect(url_for("dashboard.admin_dashboard"))


@dashboard_bp.route("/admin/users/<int:user_id>/toggle", methods=["POST"])
@login_required
@roles_required("admin")
def toggle_user_status(user_id):
    user = User.query.get_or_404(user_id)
    if user.id == current_user.id:
        flash("You cannot deactivate your own account.", "warning")
        return redirect(url_for("dashboard.admin_dashboard"))

    user.is_active_account = not user.is_active_account
    db.session.commit()
    state = "activated" if user.is_active_account else "deactivated"
    flash(f"User {user.full_name} has been {state}.", "info")
    return redirect(url_for("dashboard.admin_dashboard"))

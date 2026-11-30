from flask import Blueprint, current_app, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Book, BorrowRequest, Category, Donation, ExchangeRequest, Notification, User

main_bp = Blueprint("main", __name__)


@main_bp.route("/")
def index():
    categories = Category.query.order_by(Category.name.asc()).all()
    featured_books = (
        Book.query.filter(Book.is_featured.is_(True), Book.availability_status != "pending_approval")
        .order_by(Book.created_at.desc())
        .limit(4)
        .all()
    )
    recent_books = (
        Book.query.filter(Book.availability_status != "pending_approval")
        .order_by(Book.created_at.desc())
        .limit(8)
        .all()
    )
    exchange_books = (
        Book.query.filter(Book.is_for_exchange.is_(True), Book.availability_status == "available")
        .order_by(Book.created_at.desc())
        .limit(4)
        .all()
    )

    stats = {
        "total_books": Book.query.filter(Book.availability_status != "pending_approval").count(),
        "total_members": User.query.count(),
        "total_donations": Donation.query.filter_by(status="approved").count(),
        "active_exchanges": ExchangeRequest.query.filter(
            ExchangeRequest.status.in_(["pending", "accepted", "completed"])
        ).count(),
        "total_borrows": BorrowRequest.query.count(),
    }

    return render_template(
        "index.html",
        categories=categories,
        featured_books=featured_books,
        recent_books=recent_books,
        exchange_books=exchange_books,
        stats=stats,
    )


@main_bp.route("/set-language/<lang>")
def set_language(lang):
    if lang in current_app.config["SUPPORTED_LANGUAGES"]:
        session["lang"] = lang
        if current_user.is_authenticated:
            current_user.preferred_language = lang
            db.session.commit()
    next_url = request.referrer or url_for("main.index")
    return redirect(next_url)


@main_bp.route("/notifications")
@login_required
def notifications():
    items = (
        Notification.query.filter_by(user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    return render_template("notifications.html", notifications=items)


@main_bp.route("/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
def mark_notification_read(notif_id):
    notif = Notification.query.filter_by(id=notif_id, user_id=current_user.id).first_or_404()
    notif.is_read = True
    db.session.commit()
    if request.headers.get("X-Requested-With") == "XMLHttpRequest":
        return jsonify({"ok": True})
    return redirect(notif.link or url_for("main.notifications"))


@main_bp.route("/notifications/read-all", methods=["POST"])
@login_required
def mark_all_notifications_read():
    Notification.query.filter_by(user_id=current_user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    return redirect(url_for("main.notifications"))

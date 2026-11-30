from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Book, Category, ExchangeRequest
from utils import create_notification, save_cover_image

exchange_bp = Blueprint("exchange", __name__, url_prefix="/exchange")


@exchange_bp.route("/")
def list_exchange():
    q = request.args.get("q", "").strip()
    query = Book.query.filter(
        Book.is_for_exchange.is_(True),
        Book.availability_status == "available",
    )
    if q:
        like_q = f"%{q}%"
        query = query.filter(
            (Book.title.ilike(like_q)) | (Book.author.ilike(like_q)) | (Book.description.ilike(like_q))
        )

    exchange_books = query.order_by(Book.created_at.desc()).all()
    categories = Category.query.order_by(Category.name.asc()).all()
    user_books = []
    if current_user.is_authenticated:
        user_books = Book.query.filter(
            Book.owner_id == current_user.id,
            Book.is_for_exchange.is_(True),
            Book.availability_status == "available",
        ).all()

    return render_template(
        "exchange/list.html",
        exchange_books=exchange_books,
        categories=categories,
        user_books=user_books,
        q=q,
    )


@exchange_bp.route("/add-book", methods=["POST"])
@login_required
def add_exchange_book():
    title = request.form.get("title", "").strip()
    author = request.form.get("author", "").strip()
    category_id = request.form.get("category_id", type=int)
    language = request.form.get("language", "English").strip() or "English"
    condition = request.form.get("condition", "Good").strip()
    description = request.form.get("description", "").strip()

    if not title or not author or not category_id:
        flash("Please provide book title, author, and category.", "danger")
        return redirect(url_for("exchange.list_exchange"))

    cover_path = "images/covers/default_cover.svg"
    if "cover_image" in request.files and request.files["cover_image"].filename:
        try:
            saved = save_cover_image(request.files["cover_image"])
            if saved:
                cover_path = saved
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("exchange.list_exchange"))

    book = Book(
        title=title,
        author=author,
        category_id=category_id,
        cover_image=cover_path,
        language=language,
        condition=condition,
        description=description,
        availability_status="available",
        total_copies=1,
        available_copies=1,
        donor_id=current_user.id,
        donor_name=current_user.full_name,
        owner_id=current_user.id,
        is_for_exchange=True,
    )
    db.session.add(book)
    db.session.commit()
    flash(f"'{book.title}' is now listed for community book exchange!", "success")
    return redirect(url_for("exchange.list_exchange"))


@exchange_bp.route("/request/<int:book_id>", methods=["POST"])
@login_required
def send_request(book_id):
    requested_book = Book.query.get_or_404(book_id)
    if not requested_book.is_for_exchange or requested_book.availability_status != "available":
        flash("This book is not currently available for exchange.", "warning")
        return redirect(url_for("exchange.list_exchange"))

    owner_id = requested_book.owner_id or requested_book.donor_id
    if not owner_id:
        flash("This book does not have an assigned exchange owner.", "warning")
        return redirect(url_for("exchange.list_exchange"))

    if owner_id == current_user.id:
        flash("You cannot send an exchange request for your own book.", "warning")
        return redirect(url_for("exchange.list_exchange"))

    offered_book_id = request.form.get("offered_book_id", type=int)
    offered_title = request.form.get("offered_book_title", "").strip()
    offered_author = request.form.get("offered_book_author", "").strip()
    offered_condition = request.form.get("offered_book_condition", "Good").strip()
    message = request.form.get("message", "").strip()

    if offered_book_id:
        offered_book = Book.query.filter_by(id=offered_book_id, owner_id=current_user.id).first()
        if offered_book:
            offered_title = offered_book.title
            offered_author = offered_book.author
            offered_condition = offered_book.condition

    if not offered_title:
        flash("Please select one of your books or enter the title of the book you are offering.", "danger")
        return redirect(request.referrer or url_for("exchange.list_exchange"))

    ex = ExchangeRequest(
        requester_id=current_user.id,
        owner_id=owner_id,
        requested_book_id=requested_book.id,
        offered_book_id=offered_book_id if offered_book_id else None,
        offered_book_title=offered_title,
        offered_book_author=offered_author,
        offered_book_condition=offered_condition,
        message=message,
        status="pending",
    )
    db.session.add(ex)

    create_notification(
        user_id=owner_id,
        title="New Book Exchange Request",
        message=f"{current_user.full_name} offered '{offered_title}' for your book '{requested_book.title}'.",
        link=url_for("exchange.requests_list"),
        notification_type="exchange",
    )

    db.session.commit()
    flash(f"Exchange request sent to {requested_book.owner.full_name if requested_book.owner else 'owner'}!", "success")
    return redirect(url_for("exchange.requests_list"))


@exchange_bp.route("/requests")
@login_required
def requests_list():
    incoming = (
        ExchangeRequest.query.filter_by(owner_id=current_user.id)
        .order_by(ExchangeRequest.created_at.desc())
        .all()
    )
    outgoing = (
        ExchangeRequest.query.filter_by(requester_id=current_user.id)
        .order_by(ExchangeRequest.created_at.desc())
        .all()
    )
    return render_template("exchange/requests.html", incoming=incoming, outgoing=outgoing)


@exchange_bp.route("/requests/<int:exchange_id>/respond", methods=["POST"])
@login_required
def respond_request(exchange_id):
    ex = ExchangeRequest.query.get_or_404(exchange_id)
    action = request.form.get("action")

    if action in ("accept", "reject") and ex.owner_id != current_user.id and not current_user.is_staff:
        flash("Only the book owner can accept or reject this request.", "danger")
        return redirect(url_for("exchange.requests_list"))

    if action == "cancel" and ex.requester_id != current_user.id and not current_user.is_staff:
        flash("Only the requester can cancel this request.", "danger")
        return redirect(url_for("exchange.requests_list"))

    if action == "accept" and ex.status == "pending":
        ex.status = "accepted"
        create_notification(
            user_id=ex.requester_id,
            title="Exchange Request Accepted!",
            message=f"{current_user.full_name} accepted your exchange for '{ex.requested_book.title}'.",
            link=url_for("exchange.requests_list"),
            notification_type="success",
        )
        flash("Exchange request accepted! Coordinate handover and mark completed when done.", "success")
    elif action == "reject" and ex.status == "pending":
        ex.status = "rejected"
        create_notification(
            user_id=ex.requester_id,
            title="Exchange Request Declined",
            message=f"Your exchange request for '{ex.requested_book.title}' was declined.",
            link=url_for("exchange.requests_list"),
            notification_type="warning",
        )
        flash("Exchange request declined.", "info")
    elif action == "complete" and ex.status == "accepted" and (
        ex.owner_id == current_user.id or ex.requester_id == current_user.id or current_user.is_staff
    ):
        ex.status = "completed"
        ex.requested_book.availability_status = "exchanged"
        if ex.offered_book:
            ex.offered_book.availability_status = "exchanged"
        other_id = ex.requester_id if current_user.id == ex.owner_id else ex.owner_id
        create_notification(
            user_id=other_id,
            title="Book Exchange Completed",
            message=f"The exchange for '{ex.requested_book.title}' has been marked as completed!",
            link=url_for("exchange.requests_list"),
            notification_type="success",
        )
        flash("Exchange marked as completed!", "success")
    elif action == "cancel" and ex.status == "pending":
        ex.status = "cancelled"
        flash("Exchange request cancelled.", "info")
    else:
        flash("Action not permitted for current exchange status.", "warning")

    db.session.commit()
    return redirect(request.referrer or url_for("exchange.requests_list"))

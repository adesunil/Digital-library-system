from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Book, BorrowRequest, Category
from utils import roles_required, save_cover_image

books_bp = Blueprint("books", __name__, url_prefix="/books")


@books_bp.route("/")
def catalog():
    q = request.args.get("q", "").strip()
    category_slug = request.args.get("category", "").strip()
    language = request.args.get("language", "").strip()
    author = request.args.get("author", "").strip()
    availability = request.args.get("availability", "").strip()

    query = Book.query.filter(Book.availability_status != "pending_approval")

    if q:
        like_q = f"%{q}%"
        query = query.filter(
            (Book.title.ilike(like_q))
            | (Book.author.ilike(like_q))
            | (Book.isbn.ilike(like_q))
            | (Book.description.ilike(like_q))
        )

    if category_slug:
        cat = Category.query.filter_by(slug=category_slug).first()
        if cat:
            query = query.filter(Book.category_id == cat.id)

    if language:
        query = query.filter(Book.language == language)

    if author:
        query = query.filter(Book.author.ilike(f"%{author}%"))

    if availability == "available":
        query = query.filter(Book.availability_status == "available", Book.available_copies > 0)
    elif availability == "borrowed":
        query = query.filter(Book.availability_status == "borrowed")
    elif availability == "exchange":
        query = query.filter(Book.is_for_exchange.is_(True), Book.availability_status == "available")

    books = query.order_by(Book.created_at.desc()).all()
    categories = Category.query.order_by(Category.name.asc()).all()
    languages = [row[0] for row in db.session.query(Book.language).distinct().all() if row[0]]
    authors = [row[0] for row in db.session.query(Book.author).distinct().order_by(Book.author.asc()).all() if row[0]]

    return render_template(
        "books/catalog.html",
        books=books,
        categories=categories,
        languages=languages,
        authors=authors,
        filters={
            "q": q,
            "category": category_slug,
            "language": language,
            "author": author,
            "availability": availability,
        },
    )


@books_bp.route("/<int:book_id>")
def detail(book_id):
    book = Book.query.get_or_404(book_id)
    if book.availability_status == "pending_approval":
        if not current_user.is_authenticated or (not current_user.is_staff and book.donor_id != current_user.id):
            abort(404)

    user_active_borrow = None
    user_exchange_books = []
    if current_user.is_authenticated:
        user_active_borrow = BorrowRequest.query.filter(
            BorrowRequest.book_id == book.id,
            BorrowRequest.borrower_id == current_user.id,
            BorrowRequest.status.in_(["pending", "approved", "overdue"]),
        ).first()
        user_exchange_books = Book.query.filter(
            Book.owner_id == current_user.id,
            Book.is_for_exchange.is_(True),
            Book.availability_status == "available",
        ).all()

    related_books = (
        Book.query.filter(
            Book.category_id == book.category_id,
            Book.id != book.id,
            Book.availability_status != "pending_approval",
        )
        .limit(4)
        .all()
    )

    return render_template(
        "books/detail.html",
        book=book,
        user_active_borrow=user_active_borrow,
        user_exchange_books=user_exchange_books,
        related_books=related_books,
    )


@books_bp.route("/add", methods=["GET", "POST"])
@login_required
@roles_required("admin", "librarian")
def add_book():
    categories = Category.query.order_by(Category.name.asc()).all()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        isbn = request.form.get("isbn", "").strip()
        category_id = request.form.get("category_id", type=int)
        publisher = request.form.get("publisher", "").strip()
        pub_year = request.form.get("publication_year", type=int)
        language = request.form.get("language", "English").strip() or "English"
        description = request.form.get("description", "").strip()
        condition = request.form.get("condition", "Good").strip()
        donor_name = request.form.get("donor_name", "").strip() or current_user.full_name
        total_copies = max(1, request.form.get("total_copies", type=int) or 1)
        is_featured = bool(request.form.get("is_featured"))
        is_for_exchange = bool(request.form.get("is_for_exchange"))

        if not title or not author or not category_id:
            flash("Title, author, and category are required.", "danger")
            return render_template("books/form.html", categories=categories, book=None)

        cover_path = "images/covers/default_cover.svg"
        if "cover_image" in request.files and request.files["cover_image"].filename:
            try:
                saved = save_cover_image(request.files["cover_image"])
                if saved:
                    cover_path = saved
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template("books/form.html", categories=categories, book=None)

        book = Book(
            title=title,
            author=author,
            isbn=isbn,
            category_id=category_id,
            cover_image=cover_path,
            publisher=publisher,
            publication_year=pub_year,
            language=language,
            description=description,
            condition=condition,
            availability_status="available",
            total_copies=total_copies,
            available_copies=total_copies,
            donor_id=current_user.id,
            donor_name=donor_name,
            owner_id=current_user.id if is_for_exchange else None,
            is_featured=is_featured,
            is_for_exchange=is_for_exchange,
        )
        db.session.add(book)
        db.session.commit()
        flash(f"Book '{book.title}' added to the catalog!", "success")
        return redirect(url_for("books.detail", book_id=book.id))

    return render_template("books/form.html", categories=categories, book=None)


@books_bp.route("/<int:book_id>/edit", methods=["GET", "POST"])
@login_required
def edit_book(book_id):
    book = Book.query.get_or_404(book_id)
    if not current_user.is_staff and book.owner_id != current_user.id:
        abort(403)

    categories = Category.query.order_by(Category.name.asc()).all()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        author = request.form.get("author", "").strip()
        category_id = request.form.get("category_id", type=int)

        if not title or not author or not category_id:
            flash("Title, author, and category are required.", "danger")
            return render_template("books/form.html", categories=categories, book=book)

        book.title = title
        book.author = author
        book.isbn = request.form.get("isbn", "").strip()
        book.category_id = category_id
        book.publisher = request.form.get("publisher", "").strip()
        book.publication_year = request.form.get("publication_year", type=int)
        book.language = request.form.get("language", "English").strip() or "English"
        book.description = request.form.get("description", "").strip()
        book.condition = request.form.get("condition", "Good").strip()

        if current_user.is_staff:
            book.donor_name = request.form.get("donor_name", "").strip() or book.donor_name
            new_total = max(1, request.form.get("total_copies", type=int) or book.total_copies)
            diff = new_total - book.total_copies
            book.total_copies = new_total
            book.available_copies = max(0, min(new_total, book.available_copies + diff))
            book.is_featured = bool(request.form.get("is_featured"))
            status = request.form.get("availability_status")
            if status in ("available", "borrowed", "exchanged", "unavailable"):
                book.availability_status = status

        if "cover_image" in request.files and request.files["cover_image"].filename:
            try:
                saved = save_cover_image(request.files["cover_image"])
                if saved:
                    book.cover_image = saved
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template("books/form.html", categories=categories, book=book)

        db.session.commit()
        flash(f"Book '{book.title}' updated successfully!", "success")
        return redirect(url_for("books.detail", book_id=book.id))

    return render_template("books/form.html", categories=categories, book=book)


@books_bp.route("/<int:book_id>/delete", methods=["POST"])
@login_required
def delete_book(book_id):
    book = Book.query.get_or_404(book_id)
    if not current_user.is_staff and book.owner_id != current_user.id:
        abort(403)

    title = book.title
    db.session.delete(book)
    db.session.commit()
    flash(f"Book '{title}' has been deleted.", "info")
    return redirect(url_for("books.catalog"))

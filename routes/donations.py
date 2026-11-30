from datetime import datetime, timezone
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from extensions import db
from models import Book, Category, Donation, User
from utils import create_notification, roles_required, save_cover_image

donations_bp = Blueprint("donations", __name__, url_prefix="/donations")


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@donations_bp.route("/donate", methods=["GET", "POST"])
@login_required
def donate():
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
        copies = max(1, request.form.get("total_copies", type=int) or 1)

        donor_name = request.form.get("donor_name", "").strip() or current_user.full_name
        donor_email = request.form.get("donor_email", "").strip() or current_user.email
        donor_phone = request.form.get("donor_phone", "").strip() or current_user.phone
        organization = request.form.get("organization_name", "").strip() or current_user.institution
        notes = request.form.get("notes", "").strip()

        if not title or not author or not category_id or not donor_name or not donor_email:
            flash("Please fill in all required book and donor fields.", "danger")
            return render_template("donations/donate.html", categories=categories)

        cover_path = "images/covers/default_cover.svg"
        if "cover_image" in request.files and request.files["cover_image"].filename:
            try:
                saved = save_cover_image(request.files["cover_image"])
                if saved:
                    cover_path = saved
            except ValueError as exc:
                flash(str(exc), "danger")
                return render_template("donations/donate.html", categories=categories)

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
            availability_status="pending_approval",
            total_copies=copies,
            available_copies=copies,
            donor_id=current_user.id,
            donor_name=donor_name,
        )
        db.session.add(book)
        db.session.flush()

        donation = Donation(
            book_id=book.id,
            donor_id=current_user.id,
            donor_name=donor_name,
            donor_email=donor_email,
            donor_phone=donor_phone,
            organization_name=organization,
            notes=notes,
            status="pending",
        )
        db.session.add(donation)

        # Notify librarians and admins
        staff_users = User.query.filter(User.role.in_(["admin", "librarian"])).all()
        for staff in staff_users:
            create_notification(
                user_id=staff.id,
                title="New Book Donation Submitted",
                message=f"{donor_name} donated '{title}' by {author}. Pending review.",
                link=url_for("dashboard.admin_dashboard"),
                notification_type="donation",
            )

        db.session.commit()
        flash("Thank you! Your book donation has been submitted for librarian approval.", "success")
        return redirect(url_for("donations.history"))

    return render_template("donations/donate.html", categories=categories)


@donations_bp.route("/history")
@login_required
def history():
    if current_user.is_staff:
        donations = Donation.query.order_by(Donation.created_at.desc()).all()
    else:
        donations = (
            Donation.query.filter_by(donor_id=current_user.id)
            .order_by(Donation.created_at.desc())
            .all()
        )
    return render_template("donations/history.html", donations=donations)


@donations_bp.route("/<int:donation_id>/review", methods=["POST"])
@login_required
@roles_required("admin", "librarian")
def review_donation(donation_id):
    donation = Donation.query.get_or_404(donation_id)
    decision = request.form.get("decision")
    review_notes = request.form.get("review_notes", "").strip()

    if donation.status != "pending":
        flash("This donation has already been reviewed.", "warning")
        return redirect(request.referrer or url_for("dashboard.admin_dashboard"))

    if decision == "approve":
        donation.status = "approved"
        donation.book.availability_status = "available"
        msg = f"Your donation '{donation.book.title}' was approved and added to the library catalog!"
        notif_type = "success"
    elif decision == "reject":
        donation.status = "rejected"
        donation.book.availability_status = "unavailable"
        msg = f"Your donation '{donation.book.title}' was declined. {review_notes}".strip()
        notif_type = "warning"
    else:
        flash("Invalid review decision.", "danger")
        return redirect(request.referrer or url_for("dashboard.admin_dashboard"))

    donation.reviewed_by = current_user.id
    donation.review_notes = review_notes
    donation.reviewed_at = _utcnow()

    if donation.donor_id:
        create_notification(
            user_id=donation.donor_id,
            title="Donation Status Updated",
            message=msg,
            link=url_for("donations.history"),
            notification_type=notif_type,
        )

    db.session.commit()
    flash(f"Donation #{donation.id} marked as {donation.status}.", "success")
    return redirect(request.referrer or url_for("dashboard.admin_dashboard"))

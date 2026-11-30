import re
import secrets
from datetime import datetime, timedelta, timezone
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from extensions import db
from models import User

auth_bp = Blueprint("auth", __name__)

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.user_dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip().lower()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        phone = request.form.get("phone", "").strip()
        institution = request.form.get("institution", "").strip()
        # Public registration always creates a member account for security;
        # admins can promote users to librarian/admin from the management panel.
        role = "member"

        errors = []
        if len(full_name) < 2:
            errors.append("Full name must be at least 2 characters.")
        if len(username) < 3 or not re.match(r"^[a-z0-9_.-]+$", username):
            errors.append("Username must be at least 3 characters (letters, numbers, _, ., -).")
        if not EMAIL_REGEX.match(email):
            errors.append("Please provide a valid email address.")
        if len(password) < 6:
            errors.append("Password must be at least 6 characters long.")
        if password != confirm_password:
            errors.append("Passwords do not match.")
        if User.query.filter_by(username=username).first():
            errors.append("Username is already taken.")
        if User.query.filter_by(email=email).first():
            errors.append("An account with this email already exists.")

        if errors:
            for err in errors:
                flash(err, "danger")
            return render_template("auth/register.html")

        user = User(
            full_name=full_name,
            username=username,
            email=email,
            role=role,
            phone=phone,
            institution=institution,
            preferred_language=session.get("lang", "en"),
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        flash("Registration successful! Please sign in with your credentials.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.user_dashboard"))

    if request.method == "POST":
        identifier = request.form.get("identifier", "").strip().lower()
        password = request.form.get("password", "")
        remember = bool(request.form.get("remember"))

        user = User.query.filter(
            (User.email == identifier) | (User.username == identifier)
        ).first()

        if not user or not user.check_password(password):
            flash("Invalid email/username or password.", "danger")
            return render_template("auth/login.html")

        if not user.is_active_account:
            flash("Your account has been deactivated. Please contact an administrator.", "danger")
            return render_template("auth/login.html")

        login_user(user, remember=remember)
        session["lang"] = user.preferred_language or session.get("lang", "en")
        flash(f"Welcome back, {user.full_name}!", "success")

        next_page = request.args.get("next")
        if next_page and next_page.startswith("/"):
            return redirect(next_page)
        if user.is_staff:
            return redirect(url_for("dashboard.admin_dashboard"))
        return redirect(url_for("dashboard.user_dashboard"))

    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out safely.", "info")
    return redirect(url_for("main.index"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    reset_link = None
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = User.query.filter_by(email=email).first()
        if user:
            token = secrets.token_urlsafe(32)
            user.reset_token = token
            user.reset_token_expiry = _utcnow() + timedelta(hours=1)
            db.session.commit()
            reset_link = url_for("auth.reset_password", token=token, _external=False)
            flash("Password reset link generated! Use the link below to reset your password.", "success")
        else:
            flash("If an account with that email exists, a reset link has been generated.", "info")
    return render_template("auth/forgot_password.html", reset_link=reset_link)


@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    user = User.query.filter_by(reset_token=token).first()
    if not user or not user.reset_token_expiry or user.reset_token_expiry < _utcnow():
        flash("This password reset link is invalid or has expired.", "danger")
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("auth/reset_password.html", token=token)
        if password != confirm:
            flash("Passwords do not match.", "danger")
            return render_template("auth/reset_password.html", token=token)

        user.set_password(password)
        user.reset_token = None
        user.reset_token_expiry = None
        db.session.commit()
        flash("Your password has been reset successfully. You can now sign in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset_password.html", token=token)


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        action = request.form.get("action", "update_profile")
        if action == "update_profile":
            full_name = request.form.get("full_name", "").strip()
            phone = request.form.get("phone", "").strip()
            institution = request.form.get("institution", "").strip()
            bio = request.form.get("bio", "").strip()
            pref_lang = request.form.get("preferred_language", "en")

            if len(full_name) < 2:
                flash("Full name must be at least 2 characters.", "danger")
            else:
                current_user.full_name = full_name
                current_user.phone = phone
                current_user.institution = institution
                current_user.bio = bio
                if pref_lang in ("en", "kn", "hi"):
                    current_user.preferred_language = pref_lang
                    session["lang"] = pref_lang
                db.session.commit()
                flash("Profile updated successfully!", "success")
        elif action == "change_password":
            current_pw = request.form.get("current_password", "")
            new_pw = request.form.get("new_password", "")
            confirm_pw = request.form.get("confirm_password", "")
            if not current_user.check_password(current_pw):
                flash("Current password is incorrect.", "danger")
            elif len(new_pw) < 6:
                flash("New password must be at least 6 characters.", "danger")
            elif new_pw != confirm_pw:
                flash("New passwords do not match.", "danger")
            else:
                current_user.set_password(new_pw)
                db.session.commit()
                flash("Password changed successfully!", "success")
        return redirect(url_for("auth.profile"))

    return render_template("auth/profile.html")

import os
import uuid
from functools import wraps
from flask import abort, current_app
from flask_login import current_user
from werkzeug.utils import secure_filename

from extensions import db
from models import Notification


def roles_required(*roles):
    """Decorator to restrict route access to specific user roles."""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                abort(401)
            if current_user.role not in roles:
                abort(403)
            return func(*args, **kwargs)

        return wrapper

    return decorator


def is_valid_image_bytes(header: bytes) -> bool:
    """Validate common image formats by checking magic byte signatures."""
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return True
    if header.startswith(b"\xff\xd8\xff"):
        return True
    if header.startswith((b"GIF87a", b"GIF89a")):
        return True
    if header.startswith(b"RIFF") and b"WEBP" in header[:16]:
        return True
    return False


def save_cover_image(file_storage) -> str | None:
    """Validate and save an uploaded book cover image, returning its relative static path."""
    if not file_storage or not file_storage.filename:
        return None

    filename = secure_filename(file_storage.filename)
    if "." not in filename:
        return None

    ext = filename.rsplit(".", 1)[1].lower()
    allowed = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp", "gif"})
    if ext not in allowed:
        raise ValueError("Unsupported file extension. Allowed: PNG, JPG, JPEG, WEBP, GIF.")

    header = file_storage.stream.read(32)
    file_storage.stream.seek(0)
    if not is_valid_image_bytes(header):
        raise ValueError("Invalid image file content.")

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    save_path = os.path.join(upload_dir, unique_name)
    file_storage.save(save_path)
    return f"uploads/covers/{unique_name}"


def create_notification(
    user_id: int,
    title: str,
    message: str,
    link: str = "",
    notification_type: str = "info",
    commit: bool = False,
) -> Notification:
    """Create an in-app notification for a user."""
    notif = Notification(
        user_id=user_id,
        title=title,
        message=message,
        link=link,
        notification_type=notification_type,
    )
    db.session.add(notif)
    if commit:
        db.session.commit()
    return notif

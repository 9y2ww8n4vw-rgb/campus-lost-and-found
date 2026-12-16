"""Security helpers: sessions, CSRF, rate limits, uploads and permissions."""

import functools
import hmac
import os
import re
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque
from urllib.parse import urlparse

from flask import abort, current_app, flash, g, redirect, request, session, url_for
from markupsafe import Markup

from models import Student

_hits = defaultdict(deque)
_hits_lock = threading.Lock()

MAX_IMAGE_BYTES = 5 * 1024 * 1024


# ---------------------------------------------------------------- CSRF
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


def csrf_field():
    return Markup(
        '<input type="hidden" name="csrf_token" value="%s">' % csrf_token()
    )


def check_csrf():
    supplied = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
    expected = session.get("_csrf")
    if not supplied or not expected or not hmac.compare_digest(supplied, expected):
        abort(400, description="Your security token expired. Reload the page and try again.")


# ---------------------------------------------------------------- rate limiting
def allow(action, maximum, window_seconds, subject=""):
    """Fixed-window limiter. Returns False when the caller is over the limit."""
    now = time.time()
    key = "%s|%s|%s" % (action, request.remote_addr or "local", subject)
    with _hits_lock:
        bucket = _hits.get(key)
        if bucket:
            while bucket and bucket[0] < now - window_seconds:
                bucket.popleft()
            if not bucket:
                # Drop finished buckets so this dictionary cannot grow forever.
                _hits.pop(key, None)
                bucket = None
        if bucket is not None and len(bucket) >= maximum:
            return False
        if bucket is None:
            bucket = _hits[key] = deque()
        bucket.append(now)
    return True


# ---------------------------------------------------------------- auth
def load_user():
    uid = session.get("student_id")
    g.user = Student.query.get(uid) if uid else None
    if g.user is not None and g.user.is_suspended:
        session.clear()
        g.user = None
        flash("This account is suspended. Contact student services.", "error")


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            flash("Log in to continue.", "info")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.get("user") is None:
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        if not g.user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def safe_next(target):
    """Only allow local paths, never a full URL (open-redirect protection)."""
    if not target:
        return None
    parsed = urlparse(target)
    if parsed.scheme or parsed.netloc or not target.startswith("/"):
        return None
    return target


# ---------------------------------------------------------------- uploads
_MAGIC = {
    ".png": lambda h: h.startswith(b"\x89PNG\r\n\x1a\n"),
    ".jpg": lambda h: h.startswith(b"\xff\xd8\xff"),
    ".jpeg": lambda h: h.startswith(b"\xff\xd8\xff"),
    ".webp": lambda h: h[:4] == b"RIFF" and h[8:12] == b"WEBP",
}


def save_image(file_storage, subdir):
    """Validate and store an uploaded image. Returns (relative_path, error)."""
    if file_storage is None or not file_storage.filename:
        return None, "Choose a photo."
    name = file_storage.filename
    ext = os.path.splitext(name)[1].lower()
    if ext not in _MAGIC:
        return None, "Use a JPG, PNG or WebP image."
    data = file_storage.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        return None, "The photo must be smaller than 5 MB."
    if len(data) < 100 or not _MAGIC[ext](data[:16]):
        return None, "That file is not a valid image."
    filename = uuid.uuid4().hex + ext
    folder = os.path.join(current_app.config["UPLOAD_ROOT"], subdir)
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, filename), "wb") as handle:
        handle.write(data)
    return "%s/%s" % (subdir, filename), None


def delete_image(relative_path):
    if not relative_path:
        return
    root = os.path.abspath(current_app.config["UPLOAD_ROOT"])
    absolute = os.path.abspath(os.path.join(root, relative_path))
    if absolute.startswith(os.path.join(root, "")) and os.path.isfile(absolute):
        try:
            os.remove(absolute)
        except OSError:
            current_app.logger.warning("Could not delete %s", absolute)


# ---------------------------------------------------------------- text
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_LONG_DIGITS = re.compile(r"\b\d{6,}\b")
_CARD = re.compile(r"\b(?:\d[ -]?){12,19}\d\b")


def clean_text(value, limit=1000):
    text = _CONTROL.sub("", (value or "").strip())
    return text[:limit]


def redact_cards(text):
    """Hide card-like numbers and long identifiers before rendering."""
    text = _CARD.sub("[number hidden]", text or "")
    return _LONG_DIGITS.sub("[number hidden]", text)


def mask_contact(text):
    return re.sub(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+", "[email hidden]", text or "")


def init_app(app):
    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["csrf_field"] = csrf_field

    @app.before_request
    def _protect():
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            check_csrf()

    @app.after_request
    def _headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline' "
            "https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
            "script-src 'self' https://cdn.socket.io; connect-src 'self' ws: wss:;",
        )
        return response

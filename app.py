"""Campus Lost & Found — Flask application factory."""

import os
import secrets

from flask import Flask, render_template, request
from flask_socketio import SocketIO
from sqlalchemy import event
from sqlalchemy.engine import Engine

from models import db
from seed import seed_categories


@event.listens_for(Engine, "connect")
def _sqlite_foreign_keys(dbapi_connection, connection_record):
    """SQLite needs this pragma on every connection for FK constraints to work."""
    if dbapi_connection.__class__.__module__.startswith("sqlite3"):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _secret_key(instance_path):
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    path = os.path.join(instance_path, "secret_key")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as handle:
            return handle.read().strip()
    key = secrets.token_hex(32)
    os.makedirs(instance_path, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(key)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass
    return key


socketio = SocketIO()


def _engine_options(database_uri):
    """Give the connection pool enough room for page and chat requests at once."""
    if database_uri.startswith("sqlite:///:memory:"):
        return {}
    return {"pool_size": 10, "max_overflow": 20, "pool_timeout": 15, "pool_recycle": 1800}


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)

    database_uri = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(app.instance_path, "campus.db")
    )
    app.config.update(
        SECRET_KEY=_secret_key(app.instance_path),
        SQLALCHEMY_DATABASE_URI=database_uri,
        SQLALCHEMY_ENGINE_OPTIONS=_engine_options(database_uri),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=6 * 1024 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
        PERMANENT_SESSION_LIFETIME=14 * 24 * 3600,
        UPLOAD_ROOT=os.path.join(app.instance_path, "uploads"),
        TEMPLATES_AUTO_RELOAD=True,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)
    from security import load_user, init_app as init_security

    init_security(app)
    app.before_request(load_user)

    from routes_public import bp as public_bp
    from routes_auth import bp as auth_bp
    from routes_reports import bp as reports_bp
    from routes_messages import bp as messages_bp
    from routes_admin import bp as admin_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(messages_bp)
    app.register_blueprint(admin_bp)

    from sockets import register_socket_events

    socketio.init_app(app)
    register_socket_events(socketio)

    @app.template_filter("date_long")
    def date_long(value):
        return value.strftime("%d %b %Y") if value else ""

    @app.template_filter("datetime_short")
    def datetime_short(value):
        return value.strftime("%d %b, %H:%M") if value else ""

    @app.template_filter("time_short")
    def time_short(value):
        return value.strftime("%H:%M") if value else ""

    @app.template_filter("relative")
    def relative(value):
        from datetime import datetime

        if not value:
            return ""
        seconds = (datetime.utcnow() - value).total_seconds()
        if seconds < 60:
            return "just now"
        if seconds < 3600:
            return "%d min ago" % (seconds // 60)
        if seconds < 86400:
            return "%d h ago" % (seconds // 3600)
        if seconds < 604800:
            return "%d d ago" % (seconds // 86400)
        return value.strftime("%d %b %Y")

    @app.context_processor
    def inject_globals():
        from flask import g

        from services import active_categories, unread_counts

        counts = unread_counts(g.user.id) if g.get("user") else {"notifications": 0, "messages": 0}
        return {
            "current_user": g.get("user"),
            "nav_categories": active_categories(),
            "unread": counts,
            "year": __import__("datetime").date.today().year,
        }

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def error_page(error):
        titles = {
            400: "That request could not be completed",
            403: "You do not have permission for this page",
            404: "Page not found",
            413: "That file is too large",
        }
        return (
            render_template(
                "error.html",
                code=getattr(error, "code", 400),
                title=titles.get(getattr(error, "code", 400), "Something went wrong"),
                message=getattr(error, "description", ""),
            ),
            getattr(error, "code", 400),
        )

    @app.cli.command("init-db")
    def init_db():
        """Create tables and the predefined containers."""
        db.create_all()
        seed_categories()
        print("Database ready. No student accounts or reports were added.")

    @app.cli.command("create-admin")
    def create_admin():
        """Create or promote an administrator. Reads environment variables."""
        import getpass

        from models import Administrator, Student
        from werkzeug.security import generate_password_hash

        index = os.environ.get("ADMIN_INDEX") or input("Admin index number: ").strip()
        name = os.environ.get("ADMIN_NAME") or input("Full name: ").strip()
        password = os.environ.get("ADMIN_PASSWORD")
        if not password:
            password = getpass.getpass("Password (min 10 characters): ")
        if len(password) < 10:
            raise SystemExit("Password must be at least 10 characters.")
        db.create_all()
        seed_categories()
        student = Student.query.filter_by(index_number=index).first()
        if student is None:
            student = Student(
                full_name=name,
                index_number=index,
                password_hash=generate_password_hash(password, method="pbkdf2:sha256:600000"),
                programme="Student Services",
            )
            db.session.add(student)
            db.session.flush()
        else:
            student.password_hash = generate_password_hash(password, method="pbkdf2:sha256:600000")
            student.full_name = name or student.full_name
        if student.administrator is None:
            db.session.add(Administrator(student_id=student.id))
        db.session.commit()
        print("Administrator ready: %s" % index)

    with app.app_context():
        db.create_all()
        _ensure_schema()
        seed_categories()

    return app


def _ensure_schema():
    """Add new columns to an existing SQLite database."""
    from sqlalchemy import inspect, text

    inspector = inspect(db.engine)
    tables = set(inspector.get_table_names())
    additions = {
        "students": {
            "cover_photo": "ALTER TABLE students ADD COLUMN cover_photo VARCHAR(255)",
            "show_phone": "ALTER TABLE students ADD COLUMN show_phone BOOLEAN NOT NULL DEFAULT 0",
            "show_whatsapp": "ALTER TABLE students ADD COLUMN show_whatsapp BOOLEAN NOT NULL DEFAULT 0",
            "show_index": "ALTER TABLE students ADD COLUMN show_index BOOLEAN NOT NULL DEFAULT 1",
        },
        "messages": {
            "image": "ALTER TABLE messages ADD COLUMN image VARCHAR(255)",
            "reply_to_id": "ALTER TABLE messages ADD COLUMN reply_to_id INTEGER",
            "edited_at": "ALTER TABLE messages ADD COLUMN edited_at DATETIME",
            "deleted_at": "ALTER TABLE messages ADD COLUMN deleted_at DATETIME",
        },
    }
    with db.engine.begin() as connection:
        for table, columns in additions.items():
            if table not in tables:
                continue
            existing = {column["name"] for column in inspector.get_columns(table)}
            for name, statement in columns.items():
                if name not in existing:
                    connection.execute(text(statement))


app = create_app()

if __name__ == "__main__":
    socketio.run(
        app,
        host="127.0.0.1",
        port=int(os.environ.get("CAMPUS_PORT", 5055)),
        debug=False,
        allow_unsafe_werkzeug=True,
    )

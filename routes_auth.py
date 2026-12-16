"""Student accounts: registration, login, profile, password reset."""

import hashlib
import re
import secrets
from datetime import datetime, timedelta

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

from models import Administrator, PasswordReset, Report, Student, db
from security import (
    allow,
    clean_text,
    delete_image,
    login_required,
    safe_next,
    save_image,
)

bp = Blueprint("auth", __name__)

INDEX_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9/.\-]{3,39}$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9 ()\-]{6,19}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")

MIN_PASSWORD = 8


def _hash_token(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _normalise_index(value):
    return clean_text(value, 40).upper().replace(" ", "")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if g.get("user"):
        return redirect(url_for("public.index"))
    form = {}
    if request.method == "POST":
        if not allow("register", 6, 3600):
            flash("Too many registration attempts. Try again later.", "error")
            return render_template("register.html", form=request.form), 429
        form = request.form
        full_name = clean_text(form.get("full_name"), 120)
        index_number = _normalise_index(form.get("index_number"))
        programme = clean_text(form.get("programme"), 120)
        phone = clean_text(form.get("phone"), 30)
        whatsapp = clean_text(form.get("whatsapp"), 30)
        email = clean_text(form.get("email"), 120).lower()
        password = form.get("password", "")
        confirm = form.get("confirm", "")

        errors = []
        if len(full_name) < 3:
            errors.append("Enter your full name.")
        if not INDEX_RE.match(index_number):
            errors.append("Enter a valid index number, for example UEB/CS/22/0147.")
        if len(programme) < 3:
            errors.append("Enter your programme of study.")
        if not PHONE_RE.match(phone):
            errors.append("Enter a valid telephone number.")
        if whatsapp and not PHONE_RE.match(whatsapp):
            errors.append("Enter a valid WhatsApp number.")
        if email and not EMAIL_RE.match(email):
            errors.append("Enter a valid email address.")
        if len(password) < MIN_PASSWORD:
            errors.append("Your password must have at least %d characters." % MIN_PASSWORD)
        if password != confirm:
            errors.append("Both passwords must match.")
        if not form.get("consent"):
            errors.append("Accept the university lost property rules to continue.")
        if Student.query.filter_by(index_number=index_number).first():
            errors.append("An account with this index number already exists.")

        photo_path = None
        upload = request.files.get("photo")
        if upload and upload.filename:
            photo_path, upload_error = save_image(upload, "avatars")
            if upload_error:
                errors.append(upload_error)

        if errors:
            for message in errors:
                flash(message, "error")
            return render_template("register.html", form=form), 400

        student = Student(
            full_name=full_name,
            index_number=index_number,
            programme=programme,
            phone=phone,
            whatsapp=whatsapp or phone,
            email=email,
            password_hash=generate_password_hash(password, method="pbkdf2:sha256:600000"),
            photo=photo_path,
        )
        db.session.add(student)
        db.session.commit()
        session.clear()
        session["student_id"] = student.id
        flash("Welcome to Campus Lost & Found. Your account is ready.", "success")
        return redirect(url_for("auth.dashboard"))

    return render_template("register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.get("user"):
        return redirect(url_for("public.index"))
    next_url = safe_next(request.args.get("next"))
    if request.method == "POST":
        index_number = _normalise_index(request.form.get("index_number"))
        password = request.form.get("password", "")
        next_url = safe_next(request.form.get("next")) or next_url
        if not allow("login", 12, 900, index_number):
            flash("Too many login attempts. Wait 15 minutes and try again.", "error")
            return render_template("login.html", next_url=next_url), 429
        student = Student.query.filter_by(index_number=index_number).first()
        if student and check_password_hash(student.password_hash, password):
            if student.is_suspended:
                flash("This account is suspended. Contact student services.", "error")
                return render_template("login.html", next_url=next_url), 403
            session.clear()
            session["student_id"] = student.id
            if request.form.get("remember"):
                session.permanent = True
            if student.is_admin:
                student.administrator.last_login_at = datetime.utcnow()
                db.session.commit()
            flash("You are logged in as %s." % student.first_name, "success")
            return redirect(next_url or url_for("auth.dashboard"))
        flash("The index number or password is not correct.", "error")
    return render_template("login.html", next_url=next_url)


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have logged out.", "success")
    return redirect(url_for("public.index"))


@bp.route("/dashboard")
@login_required
def dashboard():
    student = g.user
    mine = Report.query.filter_by(student_id=student.id)
    lost = mine.filter(Report.kind == "lost", Report.status != "removed").count()
    found = mine.filter(Report.kind == "found", Report.status != "removed").count()
    recovered = mine.filter(Report.status == "recovered").count()
    open_reports = mine.filter(Report.status == "open").order_by(Report.created_at.desc()).limit(4).all()
    recent = mine.filter(Report.status != "removed").order_by(Report.created_at.desc()).limit(4).all()

    from models import Claim, MatchSuggestion, Message, Notification
    from services import conversation_rows

    pending_claims = (
        Claim.query.join(Report, Claim.report_id == Report.id)
        .filter(Report.student_id == student.id, Claim.status == "pending")
        .count()
    )
    my_claims = Claim.query.filter_by(claimant_id=student.id).order_by(Claim.created_at.desc()).limit(5).all()
    unread_notifications = (
        Notification.query.filter_by(student_id=student.id, is_read=False)
        .order_by(Notification.created_at.desc())
        .limit(4)
        .all()
    )
    matches = []
    pairs = MatchSuggestion.query.join(
        Report, MatchSuggestion.lost_report_id == Report.id
    ).filter(Report.student_id == student.id, Report.status == "open").all()
    for pair in pairs[:3]:
        matches.append({"report": pair.found_report, "score": pair.score})
    if not matches:
        pairs = MatchSuggestion.query.join(
            Report, MatchSuggestion.found_report_id == Report.id
        ).filter(Report.student_id == student.id, Report.status == "open").all()
        for pair in pairs[:3]:
            matches.append({"report": pair.lost_report, "score": pair.score})

    conversations = conversation_rows(student.id)[:3]
    return render_template(
        "dashboard.html",
        lost=lost,
        found=found,
        recovered=recovered,
        recent=recent,
        open_reports=open_reports,
        pending_claims=pending_claims,
        my_claims=my_claims,
        notifications=unread_notifications,
        matches=matches,
        conversations=conversations,
    )


@bp.route("/profile")
@login_required
def profile():
    return redirect(url_for("public.student", student_id=g.user.id))


@bp.route("/profile/edit", methods=["GET", "POST"])
@login_required
def profile_edit():
    student = g.user
    if request.method == "POST":
        full_name = clean_text(request.form.get("full_name"), 120)
        programme = clean_text(request.form.get("programme"), 120)
        phone = clean_text(request.form.get("phone"), 30)
        whatsapp = clean_text(request.form.get("whatsapp"), 30)
        email = clean_text(request.form.get("email"), 120).lower()
        bio = clean_text(request.form.get("bio"), 300)
        errors = []
        if len(full_name) < 3:
            errors.append("Enter your full name.")
        if len(programme) < 3:
            errors.append("Enter your programme.")
        if not PHONE_RE.match(phone):
            errors.append("Enter a valid telephone number.")
        if whatsapp and not PHONE_RE.match(whatsapp):
            errors.append("Enter a valid WhatsApp number.")
        if email and not EMAIL_RE.match(email):
            errors.append("Enter a valid email address.")
        photo_path = student.photo
        upload = request.files.get("photo")
        if upload and upload.filename:
            photo_path, upload_error = save_image(upload, "avatars")
            if upload_error:
                errors.append(upload_error)
            else:
                delete_image(student.photo)
        cover_path = student.cover_photo
        cover = request.files.get("cover")
        if cover and cover.filename:
            cover_path, cover_error = save_image(cover, "covers")
            if cover_error:
                errors.append("Cover: " + cover_error)
            else:
                delete_image(student.cover_photo)
        if errors:
            for message in errors:
                flash(message, "error")
        else:
            student.full_name = full_name
            student.programme = programme
            student.phone = phone
            student.whatsapp = whatsapp
            student.email = email
            student.bio = bio
            student.photo = photo_path
            student.cover_photo = cover_path
            student.show_phone = bool(request.form.get("show_phone"))
            student.show_whatsapp = bool(request.form.get("show_whatsapp"))
            student.show_index = bool(request.form.get("show_index"))
            db.session.commit()
            flash("Your profile was updated.", "success")
            return redirect(url_for("public.student", student_id=student.id))
    return render_template("profile_edit.html")


@bp.route("/profile/password", methods=["GET", "POST"])
@login_required
def password():
    if request.method == "POST":
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        if not check_password_hash(g.user.password_hash, current):
            flash("Your current password is not correct.", "error")
        elif len(new) < MIN_PASSWORD:
            flash("The new password must have at least %d characters." % MIN_PASSWORD, "error")
        elif new != confirm:
            flash("The new passwords must match.", "error")
        elif check_password_hash(g.user.password_hash, new):
            flash("Choose a password you have not used before.", "error")
        else:
            g.user.password_hash = generate_password_hash(new, method="pbkdf2:sha256:600000")
            db.session.commit()
            flash("Your password was changed.", "success")
            return redirect(url_for("auth.profile"))
    return render_template("password.html")


@bp.route("/profile/delete", methods=["POST"])
@login_required
def delete_account():
    student = g.user
    if not check_password_hash(student.password_hash, request.form.get("password", "")):
        flash("Enter your password to delete the account.", "error")
        return redirect(url_for("auth.profile"))
    if student.is_admin and Administrator.query.count() <= 1:
        flash("You are the only administrator. Promote another administrator first.", "error")
        return redirect(url_for("auth.profile"))
    for report in Report.query.filter_by(student_id=student.id).all():
        delete_image(report.image)
    delete_image(student.photo)
    delete_image(student.cover_photo)
    session.clear()
    db.session.delete(student)
    db.session.commit()
    flash("Your account and your reports were deleted.", "success")
    return redirect(url_for("public.index"))


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    reset_link = None
    if request.method == "POST":
        if not allow("forgot", 5, 900):
            flash("Too many reset requests. Try again later.", "error")
            return render_template("forgot.html", reset_link=None), 429
        index_number = _normalise_index(request.form.get("index_number"))
        student = Student.query.filter_by(index_number=index_number).first()
        if student:
            token = secrets.token_urlsafe(32)
            db.session.add(
                PasswordReset(
                    student_id=student.id,
                    token_hash=_hash_token(token),
                    expires_at=datetime.utcnow() + timedelta(hours=1),
                )
            )
            db.session.commit()
            reset_link = url_for("auth.reset_password", token=token, _external=True)
        flash("If the account exists, a reset link was created.", "info")
    return render_template("forgot.html", reset_link=reset_link)


@bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    record = PasswordReset.query.filter_by(token_hash=_hash_token(token)).first()
    valid = record and not record.used_at and record.expires_at > datetime.utcnow()
    if not valid:
        flash("This reset link is invalid or has expired.", "error")
        return redirect(url_for("auth.forgot_password"))
    if request.method == "POST":
        new = request.form.get("new_password", "")
        confirm = request.form.get("confirm_password", "")
        if len(new) < MIN_PASSWORD:
            flash("The password must have at least %d characters." % MIN_PASSWORD, "error")
        elif new != confirm:
            flash("The passwords must match.", "error")
        else:
            record.student.password_hash = generate_password_hash(new, method="pbkdf2:sha256:600000")
            record.used_at = datetime.utcnow()
            db.session.commit()
            flash("Your password was reset. You can log in now.", "success")
            return redirect(url_for("auth.login"))
    return render_template("reset.html", token=token)

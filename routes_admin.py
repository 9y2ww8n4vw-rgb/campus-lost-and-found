"""Administrator dashboard: students, containers, reports, moderation and claims."""

from datetime import datetime

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy import or_

from models import (
    AbuseReport,
    Administrator,
    Category,
    Claim,
    ItemType,
    Report,
    Student,
    db,
)
from security import admin_required, clean_text
from services import category_counts, platform_stats, public_report
from search import apply_search

bp = Blueprint("admin", __name__, url_prefix="/admin")

REPORT_STATUSES = ["open", "recovered", "removed"]


@bp.route("/", strict_slashes=False)
@admin_required
def dashboard():
    stats = platform_stats()
    stats["claims_pending"] = Claim.query.filter_by(status="pending").count()
    stats["abuse_open"] = AbuseReport.query.filter_by(status="open").count()
    recent_reports = Report.query.order_by(Report.created_at.desc()).limit(8).all()
    open_abuse = (
        AbuseReport.query.filter_by(status="open").order_by(AbuseReport.created_at.desc()).limit(5).all()
    )
    pending_claims = (
        Claim.query.filter_by(status="pending").order_by(Claim.created_at.desc()).limit(5).all()
    )
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        recent_reports=recent_reports,
        open_abuse=open_abuse,
        pending_claims=pending_claims,
    )


@bp.route("/students")
@admin_required
def students():
    q = request.args.get("q", "").strip()
    query = Student.query
    if q:
        like = "%%%s%%" % q[:80]
        query = query.filter(
            or_(Student.full_name.ilike(like), Student.index_number.ilike(like), Student.programme.ilike(like))
        )
    rows = query.order_by(Student.created_at.desc()).limit(200).all()
    return render_template("admin/students.html", rows=rows, q=q, total=query.count())


@bp.route("/students/<int:student_id>/action", methods=["POST"])
@admin_required
def student_action(student_id):
    student = Student.query.get_or_404(student_id)
    action = request.form.get("action")
    if student.id == g.user.id:
        flash("You cannot change your own administrator account here.", "error")
        return redirect(url_for("admin.students"))
    if action == "suspend":
        student.is_suspended = True
        db.session.commit()
        flash("%s is suspended." % student.full_name, "success")
    elif action == "restore":
        student.is_suspended = False
        db.session.commit()
        flash("%s can log in again." % student.full_name, "success")
    elif action == "promote":
        if student.administrator is None:
            db.session.add(Administrator(student_id=student.id))
            db.session.commit()
            flash("%s is now an administrator." % student.full_name, "success")
    elif action == "demote":
        if Administrator.query.count() <= 1:
            flash("Keep at least one administrator.", "error")
        elif student.administrator is not None:
            db.session.delete(student.administrator)
            db.session.commit()
            flash("%s is now a student." % student.full_name, "success")
    else:
        abort(400)
    return redirect(url_for("admin.students"))


@bp.route("/categories", methods=["GET", "POST"])
@admin_required
def categories():
    if request.method == "POST":
        name = clean_text(request.form.get("name"), 80)
        slug = clean_text(request.form.get("slug"), 60).lower().replace(" ", "-")
        icon = clean_text(request.form.get("icon"), 30) or "box"
        description = clean_text(request.form.get("description"), 240)
        if len(name) < 3 or len(slug) < 3:
            flash("Give the container a name and a short code.", "error")
        elif Category.query.filter_by(slug=slug).first():
            flash("That short code is already used.", "error")
        else:
            category = Category(
                name=name,
                slug=slug,
                icon=icon,
                description=description,
                is_sensitive=bool(request.form.get("is_sensitive")),
                sort_order=(db.session.query(db.func.max(Category.sort_order)).scalar() or 0) + 1,
            )
            db.session.add(category)
            db.session.commit()
            flash("Container created. Add the item types next.", "success")
            return redirect(url_for("admin.category", category_id=category.id))
    rows = Category.query.order_by(Category.sort_order, Category.name).all()
    return render_template(
        "admin/categories.html", rows=rows, counts=category_counts()
    )


@bp.route("/categories/<int:category_id>", methods=["GET", "POST"])
@admin_required
def category(category_id):
    category = Category.query.get_or_404(category_id)
    if request.method == "POST":
        name = clean_text(request.form.get("name"), 80)
        description = clean_text(request.form.get("description"), 240)
        if len(name) < 3:
            flash("Give the container a name.", "error")
        else:
            category.name = name
            category.description = description
            category.icon = clean_text(request.form.get("icon"), 30) or category.icon
            category.is_sensitive = bool(request.form.get("is_sensitive"))
            category.is_active = bool(request.form.get("is_active"))
            db.session.commit()
            flash("Container updated.", "success")
            return redirect(url_for("admin.category", category_id=category.id))
    return render_template(
        "admin/category.html",
        category=category,
        counts=category_counts().get(category.id, {"total": 0, "open": 0, "recovered": 0}),
    )


@bp.route("/categories/<int:category_id>/types", methods=["POST"])
@admin_required
def add_type(category_id):
    category = Category.query.get_or_404(category_id)
    name = clean_text(request.form.get("name"), 80)
    slug = name.lower().replace("&", "and").replace("/", " ").replace(" ", "-")
    if len(name) < 2:
        flash("Enter an item type name.", "error")
    elif ItemType.query.filter_by(category_id=category.id, slug=slug).first():
        flash("That item type already exists in this container.", "error")
    else:
        db.session.add(
            ItemType(
                category_id=category.id,
                name=name,
                slug=slug,
                is_sensitive=bool(request.form.get("is_sensitive")),
            )
        )
        db.session.commit()
        flash("Item type added.", "success")
    return redirect(url_for("admin.category", category_id=category.id))


@bp.route("/types/<int:type_id>", methods=["POST"])
@admin_required
def type_action(type_id):
    item_type = ItemType.query.get_or_404(type_id)
    action = request.form.get("action")
    if action == "toggle_sensitive":
        item_type.is_sensitive = not item_type.is_sensitive
        db.session.commit()
        flash("Sensitive flag updated for %s." % item_type.name, "success")
    elif action == "delete":
        used = Report.query.filter_by(item_type_id=item_type.id).count()
        if used:
            flash("This item type has %d reports. Keep it, or deactivate the container instead." % used, "error")
        else:
            category_id = item_type.category_id
            db.session.delete(item_type)
            db.session.commit()
            flash("Item type removed.", "success")
            return redirect(url_for("admin.category", category_id=category_id))
    else:
        abort(400)
    return redirect(url_for("admin.category", category_id=item_type.category_id))


@bp.route("/reports")
@admin_required
def reports():
    query = Report.query
    kind = request.args.get("kind")
    if kind in ("lost", "found"):
        query = query.filter(Report.kind == kind)
    status = request.args.get("status")
    if status in REPORT_STATUSES:
        query = query.filter(Report.status == status)
    q = request.args.get("q", "").strip()
    if q:
        query = apply_search(query, q)
    rows = query.order_by(Report.created_at.desc()).limit(200).all()
    return render_template(
        "admin/reports.html",
        rows=rows,
        q=q,
        kind=kind or "",
        status=status or "",
        statuses=REPORT_STATUSES,
        total=query.count(),
        public_report=public_report,
    )


@bp.route("/reports/<int:report_id>/action", methods=["POST"])
@admin_required
def report_action(report_id):
    report = Report.query.get_or_404(report_id)
    action = request.form.get("action")
    note = clean_text(request.form.get("note"), 240)
    if action == "remove":
        report.status = "removed"
        report.moderation_note = note or "Removed by an administrator."
        db.session.commit()
        flash("Listing removed from public view.", "success")
    elif action == "restore":
        report.status = "open"
        report.moderation_note = ""
        db.session.commit()
        flash("Listing restored.", "success")
    else:
        abort(400)
    return redirect(request.referrer or url_for("admin.reports"))


@bp.route("/abuse")
@admin_required
def abuse():
    status = request.args.get("status", "open")
    query = AbuseReport.query
    if status in ("open", "dismissed", "actioned"):
        query = query.filter_by(status=status)
    rows = query.order_by(AbuseReport.created_at.desc()).limit(200).all()
    return render_template("admin/abuse.html", rows=rows, status=status)


@bp.route("/abuse/<int:abuse_id>/action", methods=["POST"])
@admin_required
def abuse_action(abuse_id):
    row = AbuseReport.query.get_or_404(abuse_id)
    action = request.form.get("action")
    if action == "dismiss":
        row.status = "dismissed"
        db.session.commit()
        flash("Report dismissed.", "success")
    elif action == "remove_listing":
        if row.target_report:
            row.target_report.status = "removed"
            row.target_report.moderation_note = "Removed after moderation review."
        row.status = "actioned"
        db.session.commit()
        flash("Listing removed and report closed.", "success")
    elif action == "suspend":
        target = row.target_student or (row.target_report.student if row.target_report else None)
        if target:
            if target.id == g.user.id:
                flash("You cannot suspend your own account.", "error")
            else:
                target.is_suspended = True
                row.status = "actioned"
                db.session.commit()
                flash("%s suspended." % target.full_name, "success")
        else:
            flash("No student is linked to this report.", "error")
    else:
        abort(400)
    return redirect(url_for("admin.abuse"))


@bp.route("/claims")
@admin_required
def claims():
    status = request.args.get("status", "pending")
    query = Claim.query
    if status in ("pending", "approved", "rejected"):
        query = query.filter_by(status=status)
    rows = query.order_by(Claim.created_at.desc()).limit(200).all()
    return render_template("admin/claims.html", rows=rows, status=status)


@bp.route("/recovered")
@admin_required
def recovered():
    rows = (
        Report.query.filter_by(status="recovered")
        .order_by(Report.updated_at.desc())
        .limit(200)
        .all()
    )
    return render_template("admin/recovered.html", rows=rows)

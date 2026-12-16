"""Report lifecycle: create, edit, delete, recover, claims and moderation."""

from datetime import date, datetime, timedelta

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
    Block,
    Category,
    Claim,
    Comment,
    ItemType,
    Notification,
    Report,
    SavedReport,
    Student,
    db,
)
from security import (
    allow,
    clean_text,
    delete_image,
    login_required,
    redact_cards,
    safe_next,
    save_image,
)
from services import (
    ABUSE_REASONS,
    comments_for,
    create_matches,
    notify,
    public_report,
    saved_report_ids,
)
from sockets import (
    broadcast_comment,
    broadcast_comment_removed,
    broadcast_post,
    broadcast_post_changed,
    broadcast_post_removed,
    notify_badge,
)

bp = Blueprint("reports", __name__)


def _form_context(report=None):
    return {
        "categories": Category.query.filter_by(is_active=True).order_by(Category.sort_order).all(),
        "item_types": ItemType.query.order_by(ItemType.name).all(),
        "reasons": ABUSE_REASONS,
        "report": report,
        "today": date.today().isoformat(),
    }


def _validate_report_form(kind):
    form = request.form
    title = clean_text(form.get("title"), 140)
    description = clean_text(form.get("description"), 1500)
    identifying = clean_text(form.get("identifying_info"), 800)
    location = clean_text(form.get("location"), 160)
    category = Category.query.filter_by(slug=form.get("category", ""), is_active=True).first()
    item_type = None
    if form.get("item_type", "").isdigit():
        item_type = ItemType.query.get(int(form.get("item_type")))
    if item_type and category and item_type.category_id != category.id:
        item_type = None

    errors = []
    if len(title) < 3:
        errors.append("Give the item a short, clear name.")
    if category is None:
        errors.append("Choose a category.")
    if item_type is None:
        errors.append("Choose the item type inside the category.")
    if len(description) < 15:
        errors.append("Describe the item in at least 15 characters.")
    if len(location) < 3:
        errors.append("Enter the location.")
    try:
        event_date = date.fromisoformat(form.get("event_date", ""))
    except ValueError:
        event_date = None
        errors.append("Choose a valid date.")
    if event_date:
        if event_date > date.today():
            errors.append("The date cannot be in the future.")
        elif event_date < date.today() - timedelta(days=365 * 10):
            errors.append("The date is too far in the past.")

    data = {
        "title": title,
        "description": description,
        "identifying_info": identifying,
        "location": location,
        "category": category,
        "item_type": item_type,
        "event_date": event_date,
        "kind": kind,
    }
    return data, errors


@bp.route("/reports/new/<kind>", methods=["GET", "POST"])
@login_required
def new(kind):
    if kind not in ("lost", "found"):
        abort(404)
    if request.method == "POST":
        if not allow("report-new", 20, 3600):
            flash("You have created many reports. Wait a moment and try again.", "error")
            return render_template("report_form.html", kind=kind, form=request.form, **_form_context()), 429
        data, errors = _validate_report_form(kind)
        image_path, upload_error = save_image(request.files.get("image"), "reports")
        if upload_error:
            errors.append("Photo: " + upload_error)
        if errors:
            for message in errors:
                flash(message, "error")
            return render_template("report_form.html", kind=kind, form=request.form, **_form_context()), 400

        report = Report(
            kind=kind,
            student_id=g.user.id,
            category_id=data["category"].id,
            item_type_id=data["item_type"].id,
            title=data["title"],
            description=data["description"],
            identifying_info=(
                redact_cards(data["identifying_info"])
                if data["category"].is_sensitive or data["item_type"].is_sensitive
                else data["identifying_info"]
            ),
            location=data["location"],
            event_date=data["event_date"],
            image=image_path,
            status="open",
        )
        db.session.add(report)
        db.session.flush()
        matches = create_matches(report)
        db.session.commit()
        broadcast_post(report)
        flash("Your %s report is live." % kind, "success")
        if matches:
            flash("We found %d possible match%s. Check your notifications." % (len(matches), "" if len(matches) == 1 else "es"), "info")
        return redirect(url_for("public.detail", report_id=report.id))

    return render_template("report_form.html", kind=kind, form={}, **_form_context())


@bp.route("/reports/<int:report_id>/edit", methods=["GET", "POST"])
@login_required
def edit(report_id):
    report = Report.query.get_or_404(report_id)
    if g.user.id != report.student_id and not g.user.is_admin:
        abort(403)
    if request.method == "POST":
        data, errors = _validate_report_form(report.kind)
        image_path = report.image
        upload = request.files.get("image")
        if upload and upload.filename:
            image_path, upload_error = save_image(upload, "reports")
            if upload_error:
                errors.append("Photo: " + upload_error)
        if errors:
            for message in errors:
                flash(message, "error")
            return render_template("report_form.html", kind=report.kind, form=request.form, **_form_context(report)), 400
        report.title = data["title"]
        report.description = data["description"]
        report.identifying_info = (
            redact_cards(data["identifying_info"])
            if data["category"].is_sensitive or data["item_type"].is_sensitive
            else data["identifying_info"]
        )
        report.location = data["location"]
        report.category_id = data["category"].id
        report.item_type_id = data["item_type"].id
        report.event_date = data["event_date"]
        if image_path != report.image:
            delete_image(report.image)
            report.image = image_path
        create_matches(report)
        db.session.commit()
        broadcast_post_changed(report)
        flash("Your report was updated.", "success")
        return redirect(url_for("public.detail", report_id=report.id))
    return render_template("report_form.html", kind=report.kind, form={}, **_form_context(report))


@bp.route("/reports/<int:report_id>/delete", methods=["POST"])
@login_required
def delete(report_id):
    report = Report.query.get_or_404(report_id)
    if g.user.id != report.student_id and not g.user.is_admin:
        abort(403)
    report_id = report.id
    delete_image(report.image)
    db.session.delete(report)
    db.session.commit()
    broadcast_post_removed(report_id)
    flash("The report was deleted.", "success")
    return redirect(url_for("auth.profile"))


@bp.route("/reports/<int:report_id>/recover", methods=["POST"])
@login_required
def recover(report_id):
    report = Report.query.get_or_404(report_id)
    if g.user.id != report.student_id and not g.user.is_admin:
        abort(403)
    if report.status == "recovered":
        flash("This item is already marked as recovered.", "info")
        return redirect(url_for("public.detail", report_id=report.id))
    report.status = "recovered"
    pending = Claim.query.filter_by(report_id=report.id, status="pending").all()
    for claim in pending:
        claim.status = "rejected"
        notify(
            claim.claimant_id,
            "claim",
            "Report marked as recovered",
            "The reporter marked \"%s\" as recovered, so claims are closed." % report.title,
            url_for("public.detail", report_id=report.id),
        )
    db.session.commit()
    broadcast_post_changed(report)
    flash("Marked as recovered. Thank you for closing the report.", "success")
    return redirect(url_for("public.detail", report_id=report.id))


@bp.route("/reports/<int:report_id>/claim", methods=["POST"])
@login_required
def claim(report_id):
    report = Report.query.get_or_404(report_id)
    if report.kind != "found" or report.student_id == g.user.id:
        abort(400)
    if report.status != "open":
        flash("This item is no longer open for claims.", "error")
        return redirect(url_for("public.detail", report_id=report.id))
    if not allow("claim", 10, 86400):
        flash("You have sent too many claims today.", "error")
        return redirect(url_for("public.detail", report_id=report.id))
    proof = clean_text(request.form.get("proof"), 1000)
    if len(proof) < 20:
        flash("Describe the item in at least 20 characters so the finder can check it.", "error")
        return redirect(url_for("public.detail", report_id=report.id) + "#claim")
    existing = Claim.query.filter_by(report_id=report.id, claimant_id=g.user.id).first()
    if existing:
        flash("You already sent a claim for this item.", "info")
        return redirect(url_for("public.detail", report_id=report.id))
    db.session.add(Claim(report_id=report.id, claimant_id=g.user.id, proof=proof))
    notify(
        report.student_id,
        "claim",
        "New ownership claim",
        "%s sent proof for \"%s\"." % (g.user.full_name, report.title),
        url_for("public.detail", report_id=report.id) + "#claims",
    )
    db.session.commit()
    flash("Your claim was sent to the finder. Keep the proof private until you meet.", "success")
    return redirect(url_for("public.detail", report_id=report.id))


@bp.route("/claims/<int:claim_id>", methods=["POST"])
@login_required
def claim_review(claim_id):
    claim_row = Claim.query.get_or_404(claim_id)
    report = claim_row.report
    if g.user.id != report.student_id and not g.user.is_admin:
        abort(403)
    action = request.form.get("action")
    if action == "approve":
        if report.status == "recovered":
            flash("This report is already recovered.", "info")
            return redirect(url_for("public.detail", report_id=report.id) + "#claims")
        claim_row.status = "approved"
        claim_row.reviewed_at = datetime.utcnow()
        report.status = "recovered"
        others = Claim.query.filter(
            Claim.report_id == report.id, Claim.id != claim_row.id, Claim.status == "pending"
        ).all()
        for other in others:
            other.status = "rejected"
            notify(
                other.claimant_id,
                "claim",
                "Claim not approved",
                "The finder selected another owner for \"%s\"." % report.title,
                url_for("public.detail", report_id=report.id),
            )
        notify(
            claim_row.claimant_id,
            "claim",
            "Your claim was approved",
            "The finder approved your claim for \"%s\". Message them to collect it." % report.title,
            url_for("public.detail", report_id=report.id),
        )
        db.session.commit()
        broadcast_post_changed(report)
        flash("Claim approved. The item is now marked as recovered.", "success")
    elif action == "reject":
        claim_row.status = "rejected"
        claim_row.reviewed_at = datetime.utcnow()
        notify(
            claim_row.claimant_id,
            "claim",
            "Claim not approved",
            "The finder could not confirm your claim for \"%s\"." % report.title,
            url_for("public.detail", report_id=report.id),
        )
        db.session.commit()
        flash("Claim rejected. The student was notified.", "success")
    else:
        abort(400)
    return redirect(url_for("public.detail", report_id=report.id) + "#claims")


@bp.route("/reports/<int:report_id>/report", methods=["POST"])
@login_required
def report_abuse(report_id):
    report = Report.query.get_or_404(report_id)
    if not allow("abuse", 10, 86400):
        flash("Too many moderation reports today.", "error")
        return redirect(url_for("public.detail", report_id=report.id))
    reason = request.form.get("reason", "")
    if reason not in ABUSE_REASONS:
        flash("Choose a valid reason.", "error")
        return redirect(url_for("public.detail", report_id=report.id))
    details = clean_text(request.form.get("details"), 1000)
    db.session.add(
        AbuseReport(
            reporter_id=g.user.id,
            target_report_id=report.id,
            reason=reason,
            details=details,
        )
    )
    for admin in _admins():
        notify(
            admin.id,
            "moderation",
            "New listing report",
            "%s reported: %s" % (g.user.full_name, reason),
            url_for("admin.abuse"),
        )
    db.session.commit()
    flash("Thank you. An administrator will review this report.", "success")
    return redirect(url_for("public.detail", report_id=report.id))


@bp.route("/students/<int:student_id>/report", methods=["POST"])
@login_required
def report_student(student_id):
    student = Student.query.get_or_404(student_id)
    if student.id == g.user.id:
        abort(400)
    if not allow("abuse", 10, 86400):
        flash("Too many moderation reports today.", "error")
        return redirect(url_for("public.student", student_id=student.id))
    reason = request.form.get("reason", "")
    if reason not in ABUSE_REASONS:
        flash("Choose a valid reason.", "error")
        return redirect(url_for("public.student", student_id=student.id))
    db.session.add(
        AbuseReport(
            reporter_id=g.user.id,
            target_student_id=student.id,
            reason=reason,
            details=clean_text(request.form.get("details"), 1000),
        )
    )
    for admin in _admins():
        notify(
            admin.id,
            "moderation",
            "New account report",
            "%s reported a student: %s" % (g.user.full_name, reason),
            url_for("admin.abuse"),
        )
    db.session.commit()
    flash("Thank you. An administrator will review this report.", "success")
    return redirect(url_for("public.student", student_id=student.id))


@bp.route("/students/<int:student_id>/block", methods=["POST"])
@login_required
def block(student_id):
    student = Student.query.get_or_404(student_id)
    if student.id == g.user.id:
        abort(400)
    action = request.form.get("action", "block")
    existing = Block.query.filter_by(blocker_id=g.user.id, blocked_id=student.id).first()
    if action == "block" and existing is None:
        db.session.add(Block(blocker_id=g.user.id, blocked_id=student.id))
        db.session.commit()
        flash("You blocked %s. They can no longer message you." % student.first_name, "success")
    elif action == "unblock" and existing is not None:
        db.session.delete(existing)
        db.session.commit()
        flash("You unblocked %s." % student.first_name, "success")
    return redirect(request.referrer or url_for("public.student", student_id=student.id))


def _admins():
    from models import Administrator

    return Student.query.join(Administrator).all()


# ---------------------------------------------------------------- social actions
@bp.route("/report/<int:report_id>/comment", methods=["POST"])
@login_required
def comment(report_id):
    report = Report.query.get_or_404(report_id)
    if report.status == "removed":
        abort(404)
    sensitive = report.is_sensitive or (report.item_type and report.item_type.is_sensitive)
    if sensitive and g.user.id != report.student_id and not g.user.is_admin:
        flash("Comments are closed on this protected report.", "error")
        return redirect(url_for("public.detail", report_id=report.id))
    if not allow("comment", 30, 3600):
        flash("You have posted many comments. Wait a moment and try again.", "error")
        return redirect(url_for("public.detail", report_id=report.id) + "#comments")
    body = clean_text(request.form.get("body"), 1000)
    if len(body) < 2:
        flash("Write a comment first.", "error")
        return redirect(url_for("public.detail", report_id=report.id) + "#comments")
    row = Comment(report_id=report.id, student_id=g.user.id, body=body)
    db.session.add(row)
    if report.student_id != g.user.id:
        notify(
            report.student_id,
            "comment",
            "New comment on your report",
            "%s: %s" % (g.user.full_name, body[:120]),
            url_for("public.detail", report_id=report.id) + "#comments",
        )
    db.session.commit()
    broadcast_comment(report.id, row.id)
    if report.student_id != g.user.id:
        notify_badge(report.student_id)
    flash("Your comment was added.", "success")
    return redirect(url_for("public.detail", report_id=report.id) + "#comments")


@bp.route("/comment/<int:comment_id>/delete", methods=["POST"])
@login_required
def comment_delete(comment_id):
    row = Comment.query.get_or_404(comment_id)
    allowed = (
        g.user.id == row.student_id
        or g.user.id == row.report.student_id
        or g.user.is_admin
    )
    if not allowed:
        abort(403)
    report_id = row.report_id
    comment_id = row.id
    db.session.delete(row)
    db.session.commit()
    broadcast_comment_removed(report_id, comment_id)
    flash("Comment removed.", "success")
    return redirect(url_for("public.detail", report_id=report_id) + "#comments")


@bp.route("/report/<int:report_id>/save", methods=["POST"])
@login_required
def save(report_id):
    report = Report.query.get_or_404(report_id)
    if report.status == "removed" and not (g.user.is_admin or g.user.id == report.student_id):
        abort(404)
    existing = SavedReport.query.filter_by(student_id=g.user.id, report_id=report.id).first()
    if existing:
        db.session.delete(existing)
        flash("Removed from your saved items.", "success")
    else:
        db.session.add(SavedReport(student_id=g.user.id, report_id=report.id))
        flash("Saved to your items.", "success")
    db.session.commit()
    back = safe_next(request.form.get("next")) or url_for("public.detail", report_id=report.id)
    return redirect(back)


@bp.route("/saved")
@login_required
def saved():
    rows = (
        SavedReport.query.filter_by(student_id=g.user.id)
        .order_by(SavedReport.created_at.desc())
        .all()
    )
    reports = [row.report for row in rows if row.report and row.report.status != "removed"]
    return render_template(
        "saved.html",
        reports=reports,
        comments=comments_for(reports),
        saved=saved_report_ids(g.user.id, reports),
        public_report=public_report,
        reasons=ABUSE_REASONS,
    )


@bp.route("/my-reports")
@login_required
def my_reports():
    reports = (
        Report.query.filter_by(student_id=g.user.id)
        .order_by(Report.created_at.desc())
        .all()
    )
    visible = [r for r in reports if r.status != "removed"]
    return render_template(
        "my_reports.html",
        reports=visible,
        comments=comments_for(visible),
        saved=saved_report_ids(g.user.id, visible),
        public_report=public_report,
        reasons=ABUSE_REASONS,
    )

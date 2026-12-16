"""Private conversations, notifications and unread state."""

from datetime import datetime

from flask import (
    Blueprint,
    abort,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)
from sqlalchemy import or_

from models import Conversation, Message, MessageHide, Notification, Report, Student, db
from security import allow, clean_text, delete_image, login_required, save_image
from services import (
    add_message,
    conversation_for,
    conversation_rows,
    hidden_message,
    is_blocked,
    mark_conversation_read,
    public_report,
    visible_messages,
)
from sockets import broadcast_message, broadcast_message_changed

bp = Blueprint("messages", __name__)


def _load_conversation(conversation_id):
    convo = Conversation.query.get_or_404(conversation_id)
    if not convo.includes(g.user.id):
        abort(403)
    return convo


def _reply_target(convo, value):
    """Return a reply message from the same conversation, or None."""
    try:
        reply_id = int(value)
    except (TypeError, ValueError):
        return None
    message = Message.query.get(reply_id)
    if message is None or message.conversation_id != convo.id:
        return None
    return message


def _open_conversation(convo):
    """Mark the other student's messages as read while the chat is open."""
    return mark_conversation_read(g.user.id, convo.id)


@bp.route("/messages")
@login_required
def inbox():
    rows = conversation_rows(g.user.id)
    active_id = request.args.get("c", type=int)
    active = None
    if active_id:
        candidate = Conversation.query.get(active_id)
        if candidate and candidate.includes(g.user.id):
            active = candidate
    if active is None and rows:
        active = rows[0]["conversation"]
    messages = []
    report = None
    other = None
    if active:
        if _open_conversation(active):
            # The rows were counted before the messages were marked as read.
            for row in rows:
                if row["conversation"].id == active.id:
                    row["unread"] = 0
        messages = visible_messages(active.id, g.user.id)
        other = active.other(g.user.id)
        if active.report and active.report.status != "removed":
            report = active.report
    return render_template(
        "messages.html",
        rows=rows,
        active=active,
        messages=messages,
        other=other,
        report=report,
        public_report=public_report,
        blocked=bool(other and is_blocked(g.user.id, other.id)),
    )


@bp.route("/messages/<int:conversation_id>")
@login_required
def conversation(conversation_id):
    convo = _load_conversation(conversation_id)
    _open_conversation(convo)
    rows = conversation_rows(g.user.id)
    messages = visible_messages(convo.id, g.user.id)
    other = convo.other(g.user.id)
    report = convo.report if convo.report and convo.report.status != "removed" else None
    return render_template(
        "messages.html",
        rows=rows,
        active=convo,
        messages=messages,
        other=other,
        report=report,
        public_report=public_report,
        blocked=is_blocked(g.user.id, other.id),
    )


@bp.route("/messages/with/<int:student_id>", methods=["POST"])
@login_required
def with_student(student_id):
    student = Student.query.get_or_404(student_id)
    if student.id == g.user.id:
        return redirect(url_for("public.student", student_id=student.id))
    if student.is_suspended:
        abort(404)
    if is_blocked(g.user.id, student.id):
        flash("You cannot message this student.", "error")
        return redirect(url_for("public.student", student_id=student.id))
    convo = conversation_for(g.user.id, student.id)
    db.session.commit()
    return redirect(url_for("messages.conversation", conversation_id=convo.id))


@bp.route("/messages/start/<int:report_id>", methods=["POST"])
@login_required
def start(report_id):
    report = Report.query.get_or_404(report_id)
    if report.status == "removed":
        abort(404)
    if report.student_id == g.user.id:
        flash("This is your own report. Use messages to reply to other students.", "info")
        return redirect(url_for("messages.inbox"))
    if is_blocked(g.user.id, report.student_id):
        flash("You cannot message this student.", "error")
        return redirect(url_for("public.detail", report_id=report.id))
    convo = conversation_for(g.user.id, report.student_id, report.id)
    body = clean_text(request.form.get("body"), 2000)
    if body:
        if not allow("message", 30, 60, str(g.user.id)):
            flash("Slow down. You can send 30 messages a minute.", "error")
        else:
            add_message(convo, g.user.id, body)
    db.session.commit()
    return redirect(url_for("messages.conversation", conversation_id=convo.id))


@bp.route("/messages/<int:conversation_id>/read", methods=["POST"])
@login_required
def read(conversation_id):
    """Mark the messages as read while the student still has the chat open."""
    convo = _load_conversation(conversation_id)
    updated = _open_conversation(convo)
    if request.headers.get("X-Chat") == "1":
        return jsonify({"ok": True, "read": updated})
    return redirect(url_for("messages.conversation", conversation_id=convo.id))


@bp.route("/messages/<int:conversation_id>/send", methods=["POST"])
@login_required
def send(conversation_id):
    convo = _load_conversation(conversation_id)
    # The chat script posts with this header so it can show the result without a page reload.
    wants_json = request.headers.get("X-Chat") == "1"

    def failed(message, status=200):
        if wants_json:
            return jsonify({"ok": False, "error": message}), status
        flash(message, "error")
        return redirect(url_for("messages.conversation", conversation_id=convo.id))

    other = convo.other(g.user.id)
    if is_blocked(g.user.id, other.id):
        return failed("This conversation is blocked.")
    body = clean_text(request.form.get("body"), 2000)
    upload = request.files.get("image")
    image = None
    if upload is not None and upload.filename:
        image, upload_error = save_image(upload, "messages")
        if upload_error:
            return failed(upload_error)
    if not body and not image:
        return failed("Write a message or add a photo.")
    if not allow("message", 30, 60, str(g.user.id)):
        return failed("Slow down. You can send 30 messages a minute.")
    reply = _reply_target(convo, request.form.get("reply_to"))
    message = add_message(
        convo, g.user.id, body, image=image, reply_to_id=reply.id if reply else None
    )
    db.session.commit()
    payload = broadcast_message(g.user, convo, message)
    if wants_json:
        return jsonify({"ok": True, "message": payload})
    return redirect(url_for("messages.conversation", conversation_id=convo.id))


@bp.route("/messages/message/<int:message_id>")
@login_required
def message_partial(message_id):
    """One chat bubble, rendered for the signed-in student."""
    message = Message.query.get_or_404(message_id)
    convo = message.conversation
    if convo is None or not convo.includes(g.user.id):
        abort(404)
    if hidden_message(message.id, g.user.id):
        return "", 200
    return render_template(
        "_message.html", message=message, me=g.user.id, other=convo.other(g.user.id)
    )


@bp.route("/messages/<int:message_id>/edit", methods=["POST"])
@login_required
def edit(message_id):
    message = Message.query.get_or_404(message_id)
    convo = message.conversation
    if convo is None or not convo.includes(g.user.id):
        abort(404)
    if message.sender_id != g.user.id:
        abort(403)
    wants_json = request.headers.get("X-Chat") == "1"

    def failed(text, status=200):
        if wants_json:
            return jsonify({"ok": False, "error": text}), status
        flash(text, "error")
        return redirect(url_for("messages.conversation", conversation_id=convo.id))

    if message.deleted_at is not None:
        return failed("This message was deleted.")
    body = clean_text(request.form.get("body"), 2000)
    if not body:
        return failed("Write a message before you save.")
    message.body = body
    message.edited_at = datetime.utcnow()
    convo.updated_at = datetime.utcnow()
    db.session.commit()
    broadcast_message_changed(message)
    if wants_json:
        return jsonify({"ok": True})
    return redirect(url_for("messages.conversation", conversation_id=convo.id))


@bp.route("/messages/<int:message_id>/delete", methods=["POST"])
@login_required
def delete(message_id):
    message = Message.query.get_or_404(message_id)
    convo = message.conversation
    if convo is None or not convo.includes(g.user.id):
        abort(404)
    wants_json = request.headers.get("X-Chat") == "1"
    scope = (request.form.get("scope") or "me").strip().lower()

    if scope == "all":
        # WhatsApp rule: only the sender can remove a message for both students.
        if message.sender_id != g.user.id:
            if wants_json:
                return jsonify({"ok": False, "error": "You can only delete this message for yourself."}), 403
            abort(403)
        if message.deleted_at is None:
            delete_image(message.image)
            message.image = None
            message.body = ""
            message.deleted_at = datetime.utcnow()
            convo.updated_at = datetime.utcnow()
            db.session.commit()
            broadcast_message_changed(message)
        if wants_json:
            return jsonify({"ok": True, "scope": "all"})
        flash("The message was deleted for everyone.", "success")
        return redirect(url_for("messages.conversation", conversation_id=convo.id))

    # "Delete for me": either student can remove it from their own view.
    if not hidden_message(message.id, g.user.id):
        db.session.add(MessageHide(message_id=message.id, student_id=g.user.id))
        db.session.commit()
    if wants_json:
        return jsonify({"ok": True, "scope": "me"})
    flash("The message was deleted for you.", "success")
    return redirect(url_for("messages.conversation", conversation_id=convo.id))


@bp.route("/notifications")
@login_required
def notifications():
    items = (
        Notification.query.filter_by(student_id=g.user.id)
        .order_by(Notification.created_at.desc())
        .limit(100)
        .all()
    )
    return render_template("notifications.html", items=items)


@bp.route("/notifications/<int:notification_id>")
@login_required
def notification_open(notification_id):
    item = Notification.query.get_or_404(notification_id)
    if item.student_id != g.user.id:
        abort(403)
    item.is_read = True
    db.session.commit()
    return redirect(item.link or url_for("messages.notifications"))


@bp.route("/notifications/read-all", methods=["POST"])
@login_required
def read_all():
    Notification.query.filter_by(student_id=g.user.id, is_read=False).update({"is_read": True})
    db.session.commit()
    flash("All notifications are marked as read.", "success")
    return redirect(url_for("messages.notifications"))

"""Shared application services: categories, notifications, messaging, stats."""

from datetime import datetime

from sqlalchemy import func, or_
from sqlalchemy.orm import joinedload

from models import (
    Block,
    Category,
    Claim,
    Comment,
    Conversation,
    ItemType,
    MatchSuggestion,
    Message,
    MessageHide,
    Notification,
    Report,
    SavedReport,
    Student,
    db,
)
from search import match_score

ABUSE_REASONS = [
    "Suspicious or fraudulent report",
    "Inappropriate photo or language",
    "Shares private information",
    "Spam or duplicate report",
    "Harassment or threat",
]


# ---------------------------------------------------------------- presentation
def public_report(report, viewer):
    """Return display fields, hiding private and sensitive information."""
    owner = viewer is not None and viewer.id == report.student_id
    admin = viewer is not None and viewer.is_admin
    trusted = owner or admin
    sensitive = report.is_sensitive or (report.item_type and report.item_type.is_sensitive)

    title = report.title
    description = report.description
    location = report.location
    image = report.image

    if sensitive and not trusted:
        title = report.item_type.name if report.item_type else report.category.name
        description = (
            "This report involves a personal document. Details and the photo stay private. "
            "Message the reporter and describe the item to prove it is yours."
        )
        image = None
    return {
        "report": report,
        "title": title,
        "description": description,
        "location": location,
        "image": image,
        "sensitive_hidden": bool(sensitive and not trusted),
        "identifying_info": report.identifying_info if trusted else "",
    }


def category_counts():
    """Real report counts per category. Missing categories count as zero."""
    rows = (
        db.session.query(Report.category_id, Report.status, func.count(Report.id))
        .group_by(Report.category_id, Report.status)
        .all()
    )
    counts = {}
    for category_id, status, total in rows:
        if status == "removed":
            continue
        entry = counts.setdefault(category_id, {"open": 0, "recovered": 0, "total": 0})
        entry["total"] += total
        if status == "recovered":
            entry["recovered"] += total
        elif status == "open":
            entry["open"] += total
    return counts


def active_categories():
    return (
        Category.query.filter_by(is_active=True)
        .order_by(Category.sort_order, Category.name)
        .all()
    )


def comments_for(reports):
    """Return visible comments for a list of reports, grouped by report id."""
    ids = [report.id for report in reports]
    if not ids:
        return {}
    rows = (
        Comment.query.filter(Comment.report_id.in_(ids), Comment.is_hidden.is_(False))
        .order_by(Comment.created_at.asc())
        .all()
    )
    grouped = {}
    for comment in rows:
        grouped.setdefault(comment.report_id, []).append(comment)
    return grouped


def saved_report_ids(student_id, reports=None):
    if not student_id:
        return set()
    query = SavedReport.query.filter_by(student_id=student_id)
    if reports is not None:
        ids = [report.id for report in reports]
        if not ids:
            return set()
        query = query.filter(SavedReport.report_id.in_(ids))
    return {row.report_id for row in query.all()}


def potential_matches(student_id, limit=3):
    """Matches for the signed-in student, newest first."""
    pairs = (
        MatchSuggestion.query.join(Report, MatchSuggestion.lost_report_id == Report.id)
        .filter(Report.student_id == student_id, Report.status == "open")
        .order_by(MatchSuggestion.created_at.desc())
        .all()
    )
    rows = [{"report": pair.found_report, "score": pair.score} for pair in pairs]
    if not rows:
        pairs = (
            MatchSuggestion.query.join(Report, MatchSuggestion.found_report_id == Report.id)
            .filter(Report.student_id == student_id, Report.status == "open")
            .order_by(MatchSuggestion.created_at.desc())
            .all()
        )
        rows = [{"report": pair.lost_report, "score": pair.score} for pair in pairs]
    return [row for row in rows if row["report"] and row["report"].status != "removed"][:limit]


def type_counts(category_id):
    rows = (
        db.session.query(Report.item_type_id, func.count(Report.id))
        .filter(Report.category_id == category_id, Report.status != "removed")
        .group_by(Report.item_type_id)
        .all()
    )
    return {type_id: total for type_id, total in rows}


def report_link(report_id):
    return "/report/%d" % report_id


def conversation_link(conversation_id):
    return "/messages/%d" % conversation_id


# ---------------------------------------------------------------- notifications
def notify(student_id, kind, title, body="", link=""):
    db.session.add(
        Notification(
            student_id=student_id, kind=kind, title=title[:140], body=body[:300], link=link[:300]
        )
    )


def unread_counts(student_id):
    notifications = (
        db.session.query(func.count(Notification.id))
        .filter(Notification.student_id == student_id, Notification.is_read.is_(False))
        .scalar()
        or 0
    )
    messages = (
        db.session.query(func.count(Message.id))
        .join(Conversation, Message.conversation_id == Conversation.id)
        .filter(
            Message.sender_id != student_id,
            Message.read_at.is_(None),
            or_(
                Conversation.student_a_id == student_id,
                Conversation.student_b_id == student_id,
            ),
        )
        .scalar()
        or 0
    )
    return {"notifications": notifications, "messages": messages}


# ---------------------------------------------------------------- messaging
def is_blocked(a_id, b_id):
    return (
        Block.query.filter(
            or_(
                (Block.blocker_id == a_id) & (Block.blocked_id == b_id),
                (Block.blocker_id == b_id) & (Block.blocked_id == a_id),
            )
        ).first()
        is not None
    )


def conversation_for(a_id, b_id, report_id=None):
    low, high = sorted((a_id, b_id))
    convo = Conversation.query.filter_by(student_a_id=low, student_b_id=high).first()
    if convo is None:
        convo = Conversation(student_a_id=low, student_b_id=high, report_id=report_id)
        db.session.add(convo)
        db.session.flush()
    elif report_id and convo.report_id is None:
        convo.report_id = report_id
    return convo


def mark_conversation_read(student_id, conversation_id):
    """Mark the other student's messages as read, and their message notifications.

    Returns the number of messages that changed.
    """
    updated = Message.query.filter(
        Message.conversation_id == conversation_id,
        Message.sender_id != student_id,
        Message.read_at.is_(None),
    ).update({Message.read_at: datetime.utcnow()}, synchronize_session=False)
    noticed = (
        Notification.query.filter_by(
            student_id=student_id,
            kind="message",
            is_read=False,
            link=conversation_link(conversation_id),
        ).update({"is_read": True}, synchronize_session=False)
    )
    if updated or noticed:
        db.session.commit()
    return updated


def add_message(convo, sender_id, body, image=None, reply_to_id=None):
    body = (body or "")[:2000]
    message = Message(
        conversation_id=convo.id,
        sender_id=sender_id,
        body=body,
        image=image,
        reply_to_id=reply_to_id,
    )
    convo.updated_at = datetime.utcnow()
    db.session.add(message)
    db.session.flush()
    recipient = convo.other(sender_id)
    if recipient and not is_blocked(sender_id, recipient.id):
        notify(
            recipient.id,
            "message",
            "New message from %s" % convo.other(sender_id).first_name,
            body[:160] if body else "Sent you a photo",
            conversation_link(convo.id),
        )
    return message


def _hidden_ids(student_id):
    """Subquery of message ids that one student deleted for themselves."""
    return db.session.query(MessageHide.message_id).filter(
        MessageHide.student_id == student_id
    )


def visible_messages(conversation_id, student_id):
    """All messages in a conversation, without the ones hidden for this student."""
    return (
        Message.query.filter(
            Message.conversation_id == conversation_id,
            ~Message.id.in_(_hidden_ids(student_id)),
        )
        .order_by(Message.created_at, Message.id)
        .all()
    )


def blocked_student_ids(student_id):
    """Ids of the students who blocked this student, or who this student blocked."""
    ids = set()
    rows = Block.query.filter(
        or_(Block.blocker_id == student_id, Block.blocked_id == student_id)
    ).all()
    for row in rows:
        ids.add(row.blocked_id if row.blocker_id == student_id else row.blocker_id)
    return ids


def hidden_message(message_id, student_id):
    return (
        MessageHide.query.filter_by(message_id=message_id, student_id=student_id).first()
        is not None
    )


def conversation_rows(student_id):
    """The inbox list: last visible message and unread count for each conversation.

    Two grouped queries replace loading every message of every conversation.
    """
    conversations = (
        Conversation.query.filter(
            or_(
                Conversation.student_a_id == student_id,
                Conversation.student_b_id == student_id,
            )
        )
        .options(
            joinedload(Conversation.student_a),
            joinedload(Conversation.student_b),
        )
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    if not conversations:
        return []
    blocked = blocked_student_ids(student_id)
    shown = [convo for convo in conversations if convo.other(student_id).id not in blocked]
    if not shown:
        return []
    ids = [convo.id for convo in shown]
    hidden = _hidden_ids(student_id)
    # Message ids grow with time, so the highest id is the newest message.
    newest_ids = (
        db.session.query(func.max(Message.id))
        .filter(Message.conversation_id.in_(ids), ~Message.id.in_(hidden))
        .group_by(Message.conversation_id)
    )
    newest = Message.query.filter(Message.id.in_(newest_ids)).all()
    last_by_conversation = {row.conversation_id: row for row in newest}
    unread_rows = (
        db.session.query(Message.conversation_id, func.count(Message.id))
        .filter(
            Message.conversation_id.in_(ids),
            Message.sender_id != student_id,
            Message.read_at.is_(None),
            ~Message.id.in_(hidden),
        )
        .group_by(Message.conversation_id)
        .all()
    )
    unread_by_conversation = {convo_id: total for convo_id, total in unread_rows}
    return [
        {
            "conversation": convo,
            "other": convo.other(student_id),
            "last": last_by_conversation.get(convo.id),
            "unread": unread_by_conversation.get(convo.id, 0),
        }
        for convo in shown
    ]


# ---------------------------------------------------------------- matching
def create_matches(report):
    """Compare a new report with open reports of the opposite kind."""
    if report.kind not in ("lost", "found"):
        return []
    opposite = "found" if report.kind == "lost" else "lost"
    candidates = Report.query.filter(
        Report.kind == opposite,
        Report.status == "open",
        Report.category_id == report.category_id,
        Report.student_id != report.student_id,
        Report.id != report.id,
    ).all()

    created = []
    for other in candidates:
        lost, found = (report, other) if report.kind == "lost" else (other, report)
        score = match_score(lost, found)
        if score < 40:
            continue
        existing = MatchSuggestion.query.filter_by(
            lost_report_id=lost.id, found_report_id=found.id
        ).first()
        if existing:
            continue
        suggestion = MatchSuggestion(
            lost_report_id=lost.id, found_report_id=found.id, score=score
        )
        db.session.add(suggestion)
        db.session.flush()
        for owner, own_report, other_report in (
            (lost.student, lost, found),
            (found.student, found, lost),
        ):
            notify(
                owner.id,
                "match",
                "Possible match for %s" % own_report.title,
                "A %s report for \"%s\" looks similar (%d%% match). Check it and confirm yourself."
                % ("found" if own_report.kind == "lost" else "lost", other_report.title, score),
                report_link(other_report.id),
            )
        created.append(suggestion)
    return created


# ---------------------------------------------------------------- stats
def platform_stats():
    students = Student.query.count()
    lost = Report.query.filter_by(kind="lost").filter(Report.status != "removed").count()
    found = Report.query.filter_by(kind="found").filter(Report.status != "removed").count()
    recovered = Report.query.filter_by(status="recovered").count()
    open_reports = Report.query.filter_by(status="open").count()
    return {
        "students": students,
        "lost": lost,
        "found": found,
        "recovered": recovered,
        "open": open_reports,
        "categories": Category.query.filter_by(is_active=True).count(),
    }


def claim_counts(student_id):
    return {
        "pending": Claim.query.filter_by(claimant_id=student_id, status="pending").count()
    }

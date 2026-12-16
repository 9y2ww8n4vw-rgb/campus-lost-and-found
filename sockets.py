"""SocketIO events and helpers for live chat, posts and comments."""

from flask import request, session, url_for
from flask_socketio import emit, join_room

from models import Conversation, Message, Student, db
from security import allow, clean_text
from services import add_message, is_blocked, mark_conversation_read

# In-memory presence: student_id -> set of socket ids
_online = {}
_socketio = None


def _emit(event, payload, room):
    if _socketio is not None:
        _socketio.emit(event, payload, room=room)


def _viewing(student_id, conversation_id):
    """True when one of this student's open pages is on the chat room."""
    if _socketio is None:
        return False
    sockets = _online.get(student_id) or set()
    if not sockets:
        return False
    rooms = getattr(_socketio.server.manager, "rooms", {}).get("/", {})
    members = rooms.get("convo_%d" % conversation_id) or {}
    return any(sid in members for sid in sockets)


def broadcast_message(sender, convo, message):
    """Send a new message, with or without a photo, to both students."""
    payload = {
        "id": message.id,
        "conversation_id": convo.id,
        "sender_id": sender.id,
        "sender_name": sender.full_name,
        "body": message.body or "",
        "image": url_for("public.media", filename=message.image) if message.image else "",
        "reply_to": message.reply_to_id or 0,
        "time": message.created_at.strftime("%H:%M"),
        "created_at": message.created_at.isoformat(),
    }
    for room in (
        "convo_%d" % convo.id,
        "user_%d" % convo.student_a_id,
        "user_%d" % convo.student_b_id,
    ):
        _emit("new_message", payload, room)
    recipient = convo.other(sender.id)
    if recipient is not None:
        # The student has the chat open, so the message is already seen.
        # Mark it read now: a later page change must not show it as unread.
        if _viewing(recipient.id, convo.id):
            mark_conversation_read(recipient.id, convo.id)
        _emit("notification_badge", {"messages": 1}, "user_%d" % recipient.id)
        _emit(
            "message_preview",
            {
                "conversation_id": convo.id,
                "name": sender.full_name,
                "initials": sender.initials,
                "body": message.body or "",
                "photo": bool(message.image),
                "time": payload["time"],
            },
            "user_%d" % recipient.id,
        )
    return payload


def broadcast_message_changed(message):
    """Tell both students that a message was edited or deleted."""
    convo = message.conversation
    if convo is None:
        return
    payload = {"id": message.id, "conversation_id": convo.id}
    for room in (
        "convo_%d" % convo.id,
        "user_%d" % convo.student_a_id,
        "user_%d" % convo.student_b_id,
    ):
        _emit("message_changed", payload, room)


def broadcast_post(report):
    _emit("new_post", {"id": report.id, "kind": report.kind}, "feed")


def broadcast_post_changed(report):
    _emit("post_changed", {"id": report.id}, "feed")


def broadcast_post_removed(report_id):
    _emit("post_removed", {"id": report_id}, "feed")


def broadcast_comment(report_id, comment_id):
    _emit("new_comment", {"report_id": report_id, "comment_id": comment_id}, "feed")


def broadcast_comment_removed(report_id, comment_id):
    _emit("comment_removed", {"report_id": report_id, "comment_id": comment_id}, "feed")


def notify_badge(student_id):
    _emit("notification_badge", {"notifications": 1}, "user_%d" % student_id)


def register_socket_events(socketio):
    global _socketio
    _socketio = socketio

    def current():
        uid = session.get("student_id")
        return Student.query.get(uid) if uid else None

    @socketio.on("connect")
    def connect():
        user = current()
        if user is None or user.is_suspended:
            return False
        join_room("user_%d" % user.id)
        join_room("feed")
        if user.is_admin:
            join_room("admins")
        _online.setdefault(user.id, set()).add(request.sid)
        emit("presence", {"student_id": user.id, "online": True}, broadcast=True)

    @socketio.on("disconnect")
    def disconnect():
        user = current()
        if user is None:
            return
        sockets = _online.get(user.id, set())
        sockets.discard(request.sid)
        if not sockets:
            _online.pop(user.id, None)
            emit("presence", {"student_id": user.id, "online": False}, broadcast=True)

    @socketio.on("joinConversation")
    def join_conversation_legacy(data):
        join_conversation(data)

    @socketio.on("join_conversation")
    def join_conversation(data):
        user = current()
        if user is None:
            return
        convo = Conversation.query.get((data or {}).get("conversation_id"))
        if convo and convo.includes(user.id):
            join_room("convo_%d" % convo.id)

    @socketio.on("send_message")
    def send_message(data):
        user = current()
        if user is None:
            return
        data = data or {}
        convo = Conversation.query.get(data.get("conversation_id"))
        if convo is None or not convo.includes(user.id):
            emit("chat_error", {"message": "Conversation not found."})
            return
        other = convo.other(user.id)
        if is_blocked(user.id, other.id):
            emit("chat_error", {"message": "This conversation is blocked."})
            return
        body = clean_text(data.get("body"), 2000)
        reply_id = data.get("reply_to")
        reply = None
        if reply_id and str(reply_id).isdigit():
            reply = Message.query.get(int(reply_id))
            if reply is None or reply.conversation_id != convo.id:
                reply = None
        if not body:
            return
        if not allow("socket-message", 30, 60, str(user.id)):
            emit("chat_error", {"message": "Slow down. You can send 30 messages a minute."})
            return
        message = add_message(
            convo, user.id, body, reply_to_id=reply.id if reply else None
        )
        db.session.commit()
        broadcast_message(user, convo, message)

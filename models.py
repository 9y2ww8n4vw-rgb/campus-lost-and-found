"""Relational data model for Campus Lost & Found."""

from datetime import datetime

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint

db = SQLAlchemy()


def utcnow():
    return datetime.utcnow()


class Student(db.Model):
    __tablename__ = "students"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    index_number = db.Column(db.String(40), nullable=False, unique=True, index=True)
    programme = db.Column(db.String(120), nullable=False, default="")
    phone = db.Column(db.String(30), nullable=False, default="")
    whatsapp = db.Column(db.String(30), nullable=False, default="")
    email = db.Column(db.String(120), nullable=False, default="")
    password_hash = db.Column(db.String(255), nullable=False)
    photo = db.Column(db.String(255))
    cover_photo = db.Column(db.String(255))
    bio = db.Column(db.String(300), nullable=False, default="")
    show_phone = db.Column(db.Boolean, nullable=False, default=False)
    show_whatsapp = db.Column(db.Boolean, nullable=False, default=False)
    show_index = db.Column(db.Boolean, nullable=False, default=True)
    is_suspended = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    reports = db.relationship(
        "Report", back_populates="student", lazy="dynamic", passive_deletes=True
    )
    administrator = db.relationship(
        "Administrator", back_populates="student", uselist=False, cascade="all, delete-orphan"
    )

    @property
    def is_admin(self):
        return self.administrator is not None

    @property
    def initials(self):
        parts = [p for p in self.full_name.split() if p]
        if not parts:
            return "?"
        if len(parts) == 1:
            return parts[0][:2].upper()
        return (parts[0][0] + parts[-1][0]).upper()

    @property
    def first_name(self):
        return self.full_name.split()[0] if self.full_name else "Student"

    def __repr__(self):
        return "<Student %s>" % self.index_number


class Administrator(db.Model):
    __tablename__ = "administrators"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    last_login_at = db.Column(db.DateTime)

    student = db.relationship("Student", back_populates="administrator")


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    slug = db.Column(db.String(60), nullable=False, unique=True)
    name = db.Column(db.String(80), nullable=False)
    icon = db.Column(db.String(30), nullable=False, default="box")
    description = db.Column(db.String(240), nullable=False, default="")
    is_sensitive = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    sort_order = db.Column(db.Integer, nullable=False, default=0)

    item_types = db.relationship(
        "ItemType",
        back_populates="category",
        order_by="ItemType.name",
        cascade="all, delete-orphan",
    )


class ItemType(db.Model):
    __tablename__ = "item_types"
    __table_args__ = (UniqueConstraint("category_id", "slug", name="uq_item_type_category_slug"),)

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(80), nullable=False)
    slug = db.Column(db.String(80), nullable=False)
    is_sensitive = db.Column(db.Boolean, nullable=False, default=False)

    category = db.relationship("Category", back_populates="item_types")


class Report(db.Model):
    __tablename__ = "reports"

    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(10), nullable=False, index=True)  # lost | found
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    item_type_id = db.Column(
        db.Integer, db.ForeignKey("item_types.id", ondelete="SET NULL"), index=True
    )
    title = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text, nullable=False)
    identifying_info = db.Column(db.Text, nullable=False, default="")
    location = db.Column(db.String(160), nullable=False)
    event_date = db.Column(db.Date, nullable=False, index=True)
    image = db.Column(db.String(255), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="open", index=True)
    moderation_note = db.Column(db.String(240), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    student = db.relationship("Student", back_populates="reports")
    category = db.relationship("Category")
    item_type = db.relationship("ItemType")

    @property
    def ref(self):
        return "%s-%04d" % ("LF" if self.kind == "lost" else "FD", self.id)

    @property
    def is_sensitive(self):
        return bool(self.category and self.category.is_sensitive)


class Comment(db.Model):
    __tablename__ = "comments"

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(
        db.Integer, db.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    body = db.Column(db.String(1000), nullable=False)
    is_hidden = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    report = db.relationship(
        "Report", backref=db.backref("comments", cascade="all, delete-orphan")
    )
    student = db.relationship("Student")


class SavedReport(db.Model):
    __tablename__ = "saved_reports"
    __table_args__ = (UniqueConstraint("student_id", "report_id", name="uq_saved_pair"),)

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    report_id = db.Column(
        db.Integer, db.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    student = db.relationship("Student")
    report = db.relationship("Report")


class Conversation(db.Model):
    __tablename__ = "conversations"
    __table_args__ = (
        UniqueConstraint("student_a_id", "student_b_id", name="uq_conversation_pair"),
    )

    id = db.Column(db.Integer, primary_key=True)
    student_a_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    student_b_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    report_id = db.Column(db.Integer, db.ForeignKey("reports.id", ondelete="SET NULL"))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    student_a = db.relationship("Student", foreign_keys=[student_a_id])
    student_b = db.relationship("Student", foreign_keys=[student_b_id])
    report = db.relationship("Report")
    messages = db.relationship(
        "Message", back_populates="conversation", cascade="all, delete-orphan",
        order_by="Message.created_at",
    )

    def other(self, student_id):
        return self.student_b if self.student_a_id == student_id else self.student_a

    def includes(self, student_id):
        return student_id in (self.student_a_id, self.student_b_id)


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer, db.ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sender_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    body = db.Column(db.String(2000), nullable=False, default="")
    image = db.Column(db.String(255))
    reply_to_id = db.Column(db.Integer, db.ForeignKey("messages.id", ondelete="SET NULL"))
    edited_at = db.Column(db.DateTime)
    deleted_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)
    read_at = db.Column(db.DateTime)

    conversation = db.relationship("Conversation", back_populates="messages")
    sender = db.relationship("Student")

    @property
    def reply_to(self):
        if not self.reply_to_id:
            return None
        return Message.query.get(self.reply_to_id)


class MessageHide(db.Model):
    """A message removed from one student's chat view ("delete for me")."""

    __tablename__ = "message_hides"
    __table_args__ = (UniqueConstraint("message_id", "student_id", name="uq_message_hide"),)

    id = db.Column(db.Integer, primary_key=True)
    message_id = db.Column(
        db.Integer, db.ForeignKey("messages.id", ondelete="CASCADE"), nullable=False, index=True
    )
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Claim(db.Model):
    __tablename__ = "claims"
    __table_args__ = (UniqueConstraint("report_id", "claimant_id", name="uq_claim_once"),)

    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(
        db.Integer, db.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    claimant_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    proof = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    reviewed_at = db.Column(db.DateTime)

    report = db.relationship("Report", backref=db.backref("claims", cascade="all, delete-orphan"))
    claimant = db.relationship("Student")


class Notification(db.Model):
    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    kind = db.Column(db.String(30), nullable=False, default="info")
    title = db.Column(db.String(140), nullable=False)
    body = db.Column(db.String(300), nullable=False, default="")
    link = db.Column(db.String(300), nullable=False, default="")
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    student = db.relationship("Student")


class AbuseReport(db.Model):
    __tablename__ = "abuse_reports"

    id = db.Column(db.Integer, primary_key=True)
    reporter_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    target_student_id = db.Column(db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"))
    target_report_id = db.Column(db.Integer, db.ForeignKey("reports.id", ondelete="CASCADE"))
    reason = db.Column(db.String(60), nullable=False)
    details = db.Column(db.String(1000), nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="open", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    reporter = db.relationship("Student", foreign_keys=[reporter_id])
    target_student = db.relationship("Student", foreign_keys=[target_student_id])
    target_report = db.relationship("Report")


class Block(db.Model):
    __tablename__ = "blocks"
    __table_args__ = (UniqueConstraint("blocker_id", "blocked_id", name="uq_block_pair"),)

    id = db.Column(db.Integer, primary_key=True)
    blocker_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    blocked_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    blocked = db.relationship("Student", foreign_keys=[blocked_id])


class PasswordReset(db.Model):
    __tablename__ = "password_resets"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.Integer, db.ForeignKey("students.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash = db.Column(db.String(128), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    student = db.relationship("Student")


class MatchSuggestion(db.Model):
    __tablename__ = "match_suggestions"
    __table_args__ = (
        UniqueConstraint("lost_report_id", "found_report_id", name="uq_match_pair"),
    )

    id = db.Column(db.Integer, primary_key=True)
    lost_report_id = db.Column(
        db.Integer, db.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    found_report_id = db.Column(
        db.Integer, db.ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    lost_report = db.relationship("Report", foreign_keys=[lost_report_id])
    found_report = db.relationship("Report", foreign_keys=[found_report_id])

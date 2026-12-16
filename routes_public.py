"""Public pages: home, containers, listings, search and item details."""

from datetime import date

from flask import (
    Blueprint,
    abort,
    current_app,
    g,
    render_template,
    request,
    send_from_directory,
    url_for,
)
from sqlalchemy import or_

from models import Block, Category, Claim, Conversation, ItemType, Message, Report, Student, db
from search import apply_search, fuzzy_matches
from services import (
    ABUSE_REASONS,
    active_categories,
    category_counts,
    comments_for,
    conversation_for,
    is_blocked,
    platform_stats,
    potential_matches,
    public_report,
    saved_report_ids,
    type_counts,
)

bp = Blueprint("public", __name__)

SORTS = {"newest": "newest", "oldest": "oldest", "date": "event"}


def _visible(query):
    return query.filter(Report.status != "removed")


def _listing_filters(query, with_search=True):
    args = request.args
    kind = args.get("kind")
    if kind in ("lost", "found"):
        query = query.filter(Report.kind == kind)

    category = args.get("category")
    if category:
        category_row = Category.query.filter_by(slug=category).first()
        if category_row:
            query = query.filter(Report.category_id == category_row.id)

    type_id = args.get("type", "").strip()
    if type_id.isdigit():
        query = query.filter(Report.item_type_id == int(type_id))

    status = args.get("status", "open")
    if status in ("open", "recovered"):
        query = query.filter(Report.status == status)
    elif status != "all":
        query = query.filter(Report.status == "open")

    location = args.get("location", "").strip()
    if location:
        query = query.filter(Report.location.ilike("%%%s%%" % location[:80]))

    date_from = args.get("date_from", "").strip()
    date_to = args.get("date_to", "").strip()
    try:
        if date_from:
            query = query.filter(Report.event_date >= date.fromisoformat(date_from))
        if date_to:
            query = query.filter(Report.event_date <= date.fromisoformat(date_to))
    except ValueError:
        pass

    q = args.get("q", "").strip()
    if q and with_search:
        query = apply_search(query, q)
    return query, q


def _sort(query):
    sort = request.args.get("sort", "newest")
    if sort == "oldest":
        return query.order_by(Report.created_at.asc())
    if sort == "date":
        return query.order_by(Report.event_date.desc())
    return query.order_by(Report.created_at.desc())


def _filter_context():
    category = request.args.get("category", "")
    types = []
    if category:
        row = Category.query.filter_by(slug=category).first()
        if row:
            types = row.item_types
    return {
        "filter_args": request.args,
        "filter_categories": active_categories(),
        "filter_types": types,
        "filter_type": request.args.get("type", ""),
    }


@bp.route("/")
def index():
    counts = category_counts()
    stats = platform_stats()
    viewer = g.get("user")
    feed = request.args.get("feed", "all")
    if feed not in ("lost", "found", "all"):
        feed = "all"
    page = max(1, request.args.get("page", 1, type=int) or 1)
    per_page = 8
    query = _visible(Report.query)
    blocked_ids = []
    if viewer:
        blocked_ids = [row.blocked_id for row in Block.query.filter_by(blocker_id=viewer.id).all()]
        if blocked_ids:
            query = query.filter(~Report.student_id.in_(blocked_ids))
    if feed in ("lost", "found"):
        query = query.filter(Report.kind == feed)
    total = query.count()
    posts = (
        query.order_by(Report.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    grouped = comments_for(posts)
    saved = saved_report_ids(viewer.id, posts) if viewer else set()
    recent_query = _visible(Report.query)
    if blocked_ids:
        recent_query = recent_query.filter(~Report.student_id.in_(blocked_ids))
    recent = recent_query.order_by(Report.created_at.desc()).limit(5).all()
    return render_template(
        "index.html",
        categories=active_categories(),
        counts=counts,
        stats=stats,
        posts=posts,
        comments=grouped,
        saved=saved,
        feed=feed,
        page=page,
        total=total,
        has_more=page * per_page < total,
        recent=recent,
        matches=potential_matches(viewer.id) if viewer else [],
        item_types=ItemType.query.order_by(ItemType.name).all(),
        today=date.today().isoformat(),
        public_report=public_report,
    )


@bp.route("/containers")
def categories():
    q = request.args.get("q", "").strip().lower()
    counts = category_counts()
    rows = []
    for category in active_categories():
        haystack = " ".join(
            [category.name, category.description]
            + [item.name for item in category.item_types]
        ).lower()
        if q and q not in haystack:
            continue
        rows.append(category)
    return render_template("containers.html", categories=rows, counts=counts, q=q, total=len(rows))


@bp.route("/containers/<slug>")
def category(slug):
    category = Category.query.filter_by(slug=slug, is_active=True).first()
    if category is None:
        abort(404)
    query, q = _listing_filters(Report.query.filter(Report.category_id == category.id))
    query = _sort(query)
    reports = query.limit(60).all()
    total = query.count()
    counts = type_counts(category.id)
    all_counts = category_counts().get(category.id, {"total": 0, "open": 0, "recovered": 0})
    visible = Report.query.filter(
        Report.category_id == category.id, Report.status != "removed"
    )
    kind_counts = {
        "lost": visible.filter(Report.kind == "lost").count(),
        "found": visible.filter(Report.kind == "found").count(),
    }
    kind = request.args.get("kind", "")
    if kind not in ("lost", "found"):
        kind = ""
    base_args = {k: v for k, v in request.args.items() if k != "kind"}
    kind_links = {
        "all": url_for("public.category", slug=category.slug, **base_args),
        "lost": url_for("public.category", slug=category.slug, kind="lost", **base_args),
        "found": url_for("public.category", slug=category.slug, kind="found", **base_args),
    }
    return render_template(
        "category.html",
        category=category,
        reports=reports,
        total=total,
        q=q,
        type_counts=counts,
        container_counts=all_counts,
        kind_counts=kind_counts,
        kind_links=kind_links,
        active_kind=kind,
        public_report=public_report,
        filter_categories=[],
        filter_types=category.item_types,
        filter_type=request.args.get("type", ""),
        filter_args=request.args,
    )


@bp.route("/lost")
def lost():
    query, q = _listing_filters(Report.query.filter(Report.kind == "lost"))
    query = _sort(query)
    total = query.count()
    reports = query.limit(60).all()
    return _render_listing("lost", reports, total, q)


@bp.route("/found")
def found():
    query, q = _listing_filters(Report.query.filter(Report.kind == "found"))
    query = _sort(query)
    total = query.count()
    reports = query.limit(60).all()
    return _render_listing("found", reports, total, q)


def _render_listing(kind, reports, total, q):
    return render_template(
        "listing.html",
        kind=kind,
        reports=reports,
        total=total,
        q=q,
        public_report=public_report,
        **_filter_context(),
    )


@bp.route("/search")
def search():
    query, q = _listing_filters(Report.query)
    query = _sort(query)
    total = query.count()
    reports = query.limit(60).all()
    fuzzy_used = False
    if q and not reports:
        fuzzy_query, _ = _listing_filters(Report.query, with_search=False)
        candidates = fuzzy_query.order_by(Report.created_at.desc()).limit(600).all()
        reports = fuzzy_matches(q, candidates)
        total = len(reports)
        fuzzy_used = bool(reports)
    return render_template(
        "search.html",
        reports=reports,
        total=total,
        q=q,
        fuzzy_used=fuzzy_used,
        public_report=public_report,
        show_kind=True,
        **_filter_context(),
    )


@bp.route("/media/<path:filename>")
def media(filename):
    """Serve uploads. Sensitive report photos need the reporter or an administrator."""
    root = current_app.config["UPLOAD_ROOT"]
    if filename.startswith("avatars/") or filename.startswith("covers/"):
        return send_from_directory(root, filename, max_age=86400)
    if filename.startswith("messages/"):
        viewer = g.get("user")
        message = Message.query.filter_by(image=filename).first()
        if viewer is None or message is None or not message.conversation.includes(viewer.id):
            abort(404)
        return send_from_directory(root, filename, max_age=3600)
    report = Report.query.filter_by(image=filename).first()
    viewer = g.get("user")
    if report is None:
        abort(404)
    privileged = bool(viewer and (viewer.is_admin or viewer.id == report.student_id))
    if report.status == "removed" and not privileged:
        abort(404)
    sensitive = report.is_sensitive or (report.item_type and report.item_type.is_sensitive)
    if sensitive and not privileged:
        abort(403)
    return send_from_directory(root, filename, max_age=3600)


@bp.route("/post/<int:report_id>/card")
def post_card_partial(report_id):
    """Return one post card for the live feed, rendered for this viewer."""
    report = Report.query.get_or_404(report_id)
    viewer = g.get("user")
    if report.status == "removed" and not (viewer and (viewer.is_admin or viewer.id == report.student_id)):
        abort(404)
    return render_template(
        "_realtime_post.html",
        report=report,
        viewer=viewer,
        comments=comments_for([report]).get(report.id, []),
        saved=saved_report_ids(viewer.id, [report]) if viewer else set(),
        public_report=public_report,
    )


@bp.route("/comment/<int:comment_id>/card")
def comment_card_partial(comment_id):
    """Return one comment row for a live post or item page."""
    from models import Comment

    comment = Comment.query.get_or_404(comment_id)
    report = comment.report
    viewer = g.get("user")
    if comment.is_hidden:
        abort(404)
    if report is None or report.status == "removed":
        abort(404)
    return render_template("_realtime_comment.html", comment=comment, report=report, viewer=viewer)


@bp.route("/report/<int:report_id>")
def detail(report_id):
    report = Report.query.get_or_404(report_id)
    viewer = g.get("user")
    if report.status == "removed" and not (viewer and (viewer.is_admin or viewer.id == report.student_id)):
        abort(404)
    view = public_report(report, viewer)

    related = (
        _visible(Report.query)
        .filter(
            Report.id != report.id,
            Report.kind == report.kind,
            Report.category_id == report.category_id,
        )
        .order_by(Report.created_at.desc())
        .limit(3)
        .all()
    )

    conversation = None
    blocked = False
    own_claim = None
    claims = []
    is_owner = bool(viewer and viewer.id == report.student_id)
    if viewer and not is_owner:
        conversation = Conversation.query.filter(
            or_(
                (Conversation.student_a_id == min(viewer.id, report.student_id))
                & (Conversation.student_b_id == max(viewer.id, report.student_id))
            )
        ).first()
        blocked = is_blocked(viewer.id, report.student_id)
        own_claim = Claim.query.filter_by(report_id=report.id, claimant_id=viewer.id).first()
    if is_owner or (viewer and viewer.is_admin):
        claims = (
            Claim.query.filter_by(report_id=report.id)
            .order_by(Claim.created_at.desc())
            .all()
        )

    matches = []
    if is_owner:
        from models import MatchSuggestion

        pairs = MatchSuggestion.query.filter(
            or_(
                MatchSuggestion.lost_report_id == report.id,
                MatchSuggestion.found_report_id == report.id,
            )
        ).order_by(MatchSuggestion.score.desc()).all()
        for pair in pairs:
            other = pair.found_report if pair.lost_report_id == report.id else pair.lost_report
            if other and other.status != "removed":
                matches.append({"report": other, "score": pair.score})

    return render_template(
        "item.html",
        report=report,
        view=view,
        related=related,
        conversation=conversation,
        blocked=blocked,
        own_claim=own_claim,
        claims=claims,
        is_owner=is_owner,
        matches=matches,
        comments=comments_for([report]).get(report.id, []),
        saved=bool(viewer and report.id in saved_report_ids(viewer.id, [report])),
        can_comment=bool(
            viewer
            and report.status != "removed"
            and (not view["sensitive_hidden"] or is_owner or viewer.is_admin)
        ),
        reasons=ABUSE_REASONS,
        public_report=public_report,
    )


@bp.route("/student/<int:student_id>")
def student(student_id):
    student = Student.query.get_or_404(student_id)
    viewer = g.get("user")
    if student.is_suspended and not (viewer and viewer.is_admin):
        abort(404)

    reports = (
        _visible(Report.query)
        .filter_by(student_id=student.id)
        .order_by(Report.created_at.desc())
        .all()
    )
    tab = request.args.get("tab", "posts")
    if tab not in ("posts", "lost", "found", "recovered", "about"):
        tab = "posts"
    if tab == "lost":
        shown = [r for r in reports if r.kind == "lost" and r.status != "recovered"]
    elif tab == "found":
        shown = [r for r in reports if r.kind == "found" and r.status != "recovered"]
    elif tab == "recovered":
        shown = [r for r in reports if r.status == "recovered"]
    elif tab == "about":
        shown = []
    else:
        shown = reports

    grouped = comments_for(shown)
    saved = saved_report_ids(viewer.id, shown) if viewer else set()
    is_owner = bool(viewer and viewer.id == student.id)
    privileged = bool(viewer and (viewer.is_admin or is_owner))
    can_see_index = privileged or bool(viewer and student.show_index)
    can_see_phone = privileged or bool(viewer and student.show_phone)
    can_see_whatsapp = privileged or bool(viewer and student.show_whatsapp)
    blocked = bool(viewer and not is_owner and is_blocked(viewer.id, student.id))
    contact_allowed = bool(viewer and not is_owner and not blocked and not student.is_suspended)

    counts = {
        "posts": len(reports),
        "lost": len([r for r in reports if r.kind == "lost" and r.status != "recovered"]),
        "found": len([r for r in reports if r.kind == "found" and r.status != "recovered"]),
        "recovered": len([r for r in reports if r.status == "recovered"]),
    }
    return render_template(
        "student.html",
        student=student,
        reports=shown,
        counts=counts,
        tab=tab,
        blocked=blocked,
        contact_allowed=contact_allowed,
        is_owner=is_owner,
        can_see_index=can_see_index,
        can_see_phone=can_see_phone,
        can_see_whatsapp=can_see_whatsapp,
        comments=grouped,
        saved=saved,
        reasons=ABUSE_REASONS,
        public_report=public_report,
    )


@bp.route("/about")
def about():
    return render_template("about.html", stats=platform_stats(), categories=active_categories())

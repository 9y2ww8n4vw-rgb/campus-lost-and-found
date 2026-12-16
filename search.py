"""Search, spelling tolerance and lost/found matching."""

import re
from datetime import timedelta
from difflib import SequenceMatcher

from sqlalchemy import String, cast, or_

from models import Category, ItemType, Report, Student

SYNONYMS = {
    "id": ["identification", "identity", "card"],
    "phone": ["mobile", "smartphone", "handset"],
    "laptop": ["computer", "notebook", "macbook"],
    "earphones": ["earbuds", "headphones", "airpods"],
    "headphones": ["earphones", "earbuds"],
    "earbuds": ["earphones", "headphones"],
    "charger": ["adapter", "cable"],
    "bag": ["backpack", "sack", "rucksack"],
    "backpack": ["bag", "rucksack"],
    "keys": ["key", "keyholder"],
    "key": ["keys"],
    "wallet": ["purse", "cardholder"],
    "purse": ["wallet"],
    "atm": ["bank", "debit", "card"],
    "nhis": ["health", "insurance"],
    "health": ["medical", "hospital", "nhis"],
    "shoes": ["sneakers", "footwear", "slippers"],
    "sneakers": ["shoes", "footwear"],
    "sports": ["sport", "gym", "football"],
    "maths": ["math", "calculator"],
    "index": ["student", "identification"],
}

STOP_WORDS = {"the", "a", "an", "my", "i", "lost", "found", "and", "of", "in", "on", "at", "near"}


def _singular(word):
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith("es") and len(word) > 4:
        return word[:-2]
    if word.endswith("s") and not word.endswith("ss") and len(word) > 3:
        return word[:-1]
    return word


def tokenize(text):
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return [w for w in words if w not in STOP_WORDS]


def expand_query(text):
    """Return one list of variants for each meaningful query word."""
    groups = []
    for word in tokenize(text)[:8]:
        variants = {word, _singular(word)}
        variants.update(SYNONYMS.get(word, []))
        variants.update(SYNONYMS.get(_singular(word), []))
        groups.append(sorted(variants))
    return groups


def _field_clause(value):
    like = "%%%s%%" % value
    return or_(
        Report.title.ilike(like),
        Report.description.ilike(like),
        Report.location.ilike(like),
        Report.category.has(Category.name.ilike(like)),
        Report.item_type.has(ItemType.name.ilike(like)),
        Report.student.has(Student.full_name.ilike(like)),
        cast(Report.event_date, String).like(like),
    )


def apply_search(query, text):
    for variants in expand_query(text):
        query = query.filter(or_(*[_field_clause(v) for v in variants]))
    return query


def fuzzy_matches(text, candidates, limit=60):
    """Fallback for typos: compare the query with real records already in the database."""
    needle_words = tokenize(text)
    needle = " ".join(needle_words)
    if len(needle) < 4:
        return []
    scored = []
    for report in candidates[:600]:
        haystack = " ".join(
            [
                report.title,
                report.category.name if report.category else "",
                report.item_type.name if report.item_type else "",
                report.location,
            ]
        )
        haystack = " ".join(tokenize(haystack))
        haystack_words = haystack.split()
        ratio = SequenceMatcher(None, needle, haystack).ratio()
        overlap = len(set(needle_words) & set(haystack_words)) / max(1, len(needle_words))
        word_scores = []
        for word in needle_words:
            best = max(
                (SequenceMatcher(None, word, candidate).ratio() for candidate in haystack_words),
                default=0.0,
            )
            word_scores.append(best)
        typo_score = sum(word_scores) / max(1, len(word_scores))
        score = max(ratio, overlap, typo_score)
        if score >= 0.72:
            scored.append((score, report))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [report for _, report in scored[:limit]]


def _similarity(a, b):
    return SequenceMatcher(None, " ".join(tokenize(a)), " ".join(tokenize(b))).ratio()


def match_score(lost, found):
    """Score two open reports. Never decides ownership: a human must confirm."""
    if lost.kind == found.kind or lost.category_id != found.category_id:
        return 0
    score = 25  # same category
    score += int(_similarity(lost.title, found.title) * 30)
    score += int(_similarity(lost.location, found.location) * 20)
    lost_words, found_words = set(tokenize(lost.description)), set(tokenize(found.description))
    if lost_words and found_words:
        score += int(15 * len(lost_words & found_words) / len(lost_words | found_words))
    days = abs((lost.event_date - found.event_date).days)
    if days <= 3:
        score += 10
    elif days <= 14:
        score += 5
    return min(score, 100)


def date_after(days):
    from datetime import date

    return date.today() - timedelta(days=days)

"""Keyword-to-category mapping: the fallback classifier.

Used when AI_ENABLED is false, when the trained model file is missing, or when
the model's confidence is below AI_MIN_CONFIDENCE. It is deliberately simple:
count keyword hits per category, highest count wins, ties broken by TIE_BREAK_ORDER.

It exists so category assignment degrades instead of disappearing - the app
never depends on scikit-learn being present to accept feedback.
"""

import re

from app.models.feedback import FeedbackCategory

KEYWORDS: dict[FeedbackCategory, tuple[str, ...]] = {
    FeedbackCategory.CROWDING: (
        "crowd", "overcrowd", "packed", "full", "no space", "no room", "standing",
        "squeeze", "squeezed", "capacity", "sardine", "jammed", "heaving",
        "too many people", "no seats", "overloaded", "crush",
    ),
    FeedbackCategory.PUNCTUALITY: (
        "late", "delay", "delayed", "on time", "never turned up", "did not turn up",
        "waited", "waiting", "wait", "early", "cancelled", "schedule", "scheduled",
        "timetable", "punctual", "behind schedule", "bunching", "frequency",
        "never arrives", "missed my connection",
    ),
    FeedbackCategory.CLEANLINESS: (
        "dirty", "filthy", "litter", "rubbish", "clean", "cleanliness", "smell",
        "smelled", "smelly", "stain", "stained", "gum", "hygiene", "unhygienic",
        "dust", "dusty", "grubby", "odour", "odor", "sick", "bins", "graffiti",
        "sticky", "crumbs", "swept",
    ),
    FeedbackCategory.SERVICE_DRIVER: (
        "driver", "rude", "polite", "staff", "conductor", "aggressive", "shouted",
        "unhelpful", "attitude", "courteous", "unprofessional", "braking",
        "speeding", "careless", "abrupt", "dismissive",
    ),
    FeedbackCategory.ROUTE_STOP: (
        "stop", "route", "diversion", "diverted", "shelter", "terminus",
        "terminates", "signage", "stop sign", "roadworks", "detour",
        "does not serve", "no longer connects", "route map",
    ),
}


# Comments routinely mention a stop while complaining about something else
# ("waited at the stop", "packed at the stop", "driver skipped our stop"), so
# "stop" is a noisy token and ROUTE_STOP loses every tie. The case study's own
# example - "Driver skipped the university stop." -> Service/Driver - is exactly
# this case. Earlier entries win.
TIE_BREAK_ORDER: tuple[FeedbackCategory, ...] = (
    FeedbackCategory.SERVICE_DRIVER,
    FeedbackCategory.CLEANLINESS,
    FeedbackCategory.CROWDING,
    FeedbackCategory.PUNCTUALITY,
    FeedbackCategory.ROUTE_STOP,
)


def _normalise(comment: str) -> str:
    return re.sub(r"\s+", " ", comment.lower()).strip()


def score_categories(comment: str) -> dict[FeedbackCategory, int]:
    text = _normalise(comment)
    return {
        category: sum(1 for keyword in keywords if keyword in text)
        for category, keywords in KEYWORDS.items()
    }


def classify_by_rules(comment: str | None) -> FeedbackCategory | None:
    """Best-matching category, or None when nothing matches or two tie."""
    if not comment or not comment.strip():
        return None

    scores = score_categories(comment)
    best_score = max(scores.values())
    if best_score == 0:
        return None

    winners = [category for category, score in scores.items() if score == best_score]
    if len(winners) == 1:
        return winners[0]
    return min(winners, key=TIE_BREAK_ORDER.index)

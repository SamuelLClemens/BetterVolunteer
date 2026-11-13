"""The numbers and words of filling a launch metro (slice SU1; data/supply.json, DRAFT): the switch for outreach emails, the floors under which a count of people is never shown, and the words that place a nonprofit under a cause. A file that cannot be read means OFF and the strictest floors."""

import logging
from dataclasses import dataclass, field
from functools import cache

from apps.core import data
from apps.nearme.places import fold

logger = logging.getLogger(__name__)
HEBREW_PREFIXES = (
    "הולבמכש"  # one letter a Hebrew word may carry in front: the, and, to, in, from, as, that
)
STRICT_FLOOR = 10  # what a person count is hidden under when the file cannot be read


@dataclass(frozen=True)
class Settings:
    enabled: bool = False
    count_floor: int = STRICT_FLOOR
    demand_floor: int = STRICT_FLOOR
    shortlist_size: int = 200
    invites_per_day: int = 0
    propose_per_market: int = 2
    launch_metros: dict = field(default_factory=dict)
    score_weights: dict = field(default_factory=dict)
    enriched_cap: int = 200
    kinds: tuple = ()
    priority_causes: tuple = ()
    cause_points: dict = field(default_factory=dict)
    page_points: int = 0
    address_points: int = 0
    revenue_points: tuple = ()
    causes: dict = field(default_factory=dict)


@cache
def settings():
    try:
        raw = data.load("supply")
        return Settings(
            enabled=raw["enabled"] is True,
            count_floor=max(int(raw["count_floor"]), 1),
            demand_floor=max(int(raw["demand_floor"]), 1),
            shortlist_size=int(raw["shortlist_size"]),
            invites_per_day=int(raw["invites_per_day"]),
            propose_per_market=int(raw["propose_per_market"]),
            launch_metros={k: tuple(v) for k, v in raw["launch_metros"].items()},
            score_weights=dict(raw["score_weights"]),
            enriched_cap=int(raw["enriched_cap"]),
            kinds=tuple(raw["kinds"]),
            priority_causes=tuple(raw["priority_causes"]),
            cause_points=dict(raw["cause_points"]),
            page_points=int(raw["page_points"]),
            address_points=int(raw["address_points"]),
            revenue_points=tuple((int(a), int(b)) for a, b in raw["revenue_points"]),
            causes={slug: tuple(words) for slug, words in raw["causes"].items()},
        )
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        logger.warning("data/supply.json cannot be read: outreach stays off", exc_info=True)
        return Settings()


def enabled():
    """True only when the owner's switch is on (legal items 125 to 128 first)."""
    return settings().enabled


def person_floor():
    """The count of people under which nothing is shown: the larger of the two floors of the file."""
    s = settings()
    return max(s.count_floor, s.demand_floor)


def shown(count):
    """A count of people as a staff page may print it: "fewer than 10" under the floor, else the number."""
    floor = settings().count_floor
    return f"fewer than {floor}" if count < floor else str(count)


def counted(count):
    """A count of people as the metro score may use it: nothing under the floor."""
    return count if count >= settings().count_floor else 0


# --- Causes ---------------------------------------------------------------------------------


def _hebrew(word):
    return "\u0590" <= word[:1] <= "\u05ff"


_compiled = {}  # id of a Settings -> (that Settings, its causes in a fast form)


def _compile(s):
    """Each cause as (exact words, phrases, stems): the words a Hebrew text may write with one prefix letter are listed with each prefix, so matching a text is a set test and a startswith."""
    out = {}
    for slug, keywords in s.causes.items():
        words, phrases, stems = set(), [], []
        for keyword in keywords:
            star = keyword.endswith("*")
            word = fold(keyword[:-1] if star else keyword)
            if not star and " " in word:
                phrases.append(f" {word} ")
                continue
            forms = [word, *(p + word for p in HEBREW_PREFIXES)] if _hebrew(word) else [word]
            (stems.extend if star else words.update)(forms)
        out[slug] = (words, tuple(phrases), tuple(stems))
    return out


def causes_in(*texts):
    """The cause slugs the texts name, strongest first: a priority cause before another, then the file's order. A keyword is a whole word or phrase, or (trailing *) the start of a word. Deterministic."""
    s = settings()
    kept = _compiled.get(id(s))
    if kept is None or kept[0] is not s:
        kept = _compiled[id(s)] = (s, _compile(s))
    folded = fold(" ".join(t for t in texts if t))
    tokens = set(folded.split())
    phrase = f" {folded} "
    found = [
        slug
        for slug, (words, phrases, stems) in kept[1].items()
        if words & tokens
        or any(p in phrase for p in phrases)
        or (stems and any(t.startswith(stems) for t in tokens))
    ]
    order = {slug: i for i, slug in enumerate(s.causes)}
    rank = {slug: i for i, slug in enumerate(s.priority_causes)}
    return sorted(found, key=lambda c: (rank.get(c, len(rank)), order[c]))


def cause_points(slugs):
    """What the matched causes add to a shortlist score: the best cause's points, plus a little for each further one."""
    s = settings()
    if not slugs:
        return 0
    first = s.cause_points["priority" if slugs[0] in s.priority_causes else "other"]
    extra = min(len(slugs) - 1, s.cause_points["extra_matches_max"])
    return first + extra * s.cause_points["extra_match"]


def revenue_score(revenue):
    """Points for a yearly revenue: the highest tier it reaches, none when unknown."""
    if not revenue:
        return 0
    return next(
        (pts for floor, pts in sorted(settings().revenue_points, reverse=True) if revenue >= floor),
        0,
    )

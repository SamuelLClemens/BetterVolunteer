"""How many opportunities each filter value would give, with every OTHER filter applied (so a value shows what choosing it adds, not zero because another value is chosen). One query per filter; the skills filter appears only once enough of the market's opportunities name a skill."""

from django.db.models import Count, Exists, OuterRef, Q

from apps.events import calfilter, causes, skills
from apps.events.models import NEEDS, EventCause, RoleSkill

from . import config, options, query


def _tallies(rows, find, scope, wanted):
    """{filter: {value: count}} for the filters in `wanted` ([(name, [values])]) by one conditional count per value, all in ONE query over `rows`."""
    parts = {
        f"{name}__{i}": Count("pk", filter=query.value_q(find, scope, name, value))
        for name, values in wanted
        for i, value in enumerate(values)
    }
    if not parts:
        return {}
    got = rows.order_by().aggregate(**parts)
    return {
        name: {value: got[f"{name}__{i}"] for i, value in enumerate(values)}
        for name, values in wanted
    }


def _grouped(rows, model, column, link):
    """{key: count of opportunities} by one grouped query over the rows (causes and skills have many values)."""
    pairs = model.objects.filter(**{f"{link}__in": rows.order_by().values("pk")})
    found = pairs.values(column).annotate(n=Count(link, distinct=True))
    return {row[column]: row["n"] for row in found}


def skills_share(market):
    """(opportunities that name a skill, all upcoming opportunities) in the market."""
    rows = query.base(market).order_by()
    named = Exists(RoleSkill.objects.filter(role__event=OuterRef("pk")))
    total = rows.count()
    return rows.filter(Q(named)).count(), total


def skills_shown(market):
    """True once the owner's share (20 percent, DRAFT) of the market's upcoming opportunities name a skill."""
    named, total = skills_share(market)
    return total > 0 and named / total >= config.settings().skills_min_share


def _offered(items, chosen):
    """The values worth offering: one with no result is left out, unless it is already chosen (so it can be taken off)."""
    kept = {chosen} if isinstance(chosen, str) else set(chosen or ())
    return [item for item in items if item[2] or item[0] in kept]


def facets(find, scope, with_skills):
    """{filter: [(value, label, count)]} for every filter the page draws. A filter's count leaves its own filter out, so a filter that is not in use shares its rows with all the other unused ones and they are counted in one query; each filter in use needs its own."""

    def rows(*skip):
        return query.apply(query.base(find.market), find, scope, skip=skip)

    singles = [
        ("commit", options.COMMITS),
        ("length", [p for p in calfilter.LENGTHS if p[0]]),
        ("need", NEEDS),
        ("part", [p for p in calfilter.PARTS if p[0]]),
        ("dow", options.dows(find.market)),
        ("good", options.good_for()),
        ("lang", options.languages()),
    ]

    def in_use(name):
        return bool(getattr(find, name))

    shared = [(name, [k for k, _x in pairs]) for name, pairs in singles if not in_use(name)]
    got = _tallies(rows(), find, scope, shared)
    for name, pairs in singles:
        if in_use(name):
            got |= _tallies(rows(name), find, scope, [(name, [k for k, _x in pairs])])
    out = {name: [(k, label, got[name].get(k, 0)) for k, label in pairs] for name, pairs in singles}
    found = _grouped(rows("cause"), EventCause, "cause", "event")
    out["cause"] = [(slug, label, found.get(slug, 0)) for slug, label in causes.choices()]
    if with_skills:
        named = _grouped(rows("skill"), RoleSkill, "skill", "role__event")
        out["skill"] = [(key, label, named.get(key, 0)) for key, label in skills.choices()]
    unplaced = not (find.online or find.near_on)
    for name in [
        n
        for n in out
        if n in ("commit", "length", "need", "part", "dow", "good", "lang", "cause", "skill")
    ]:
        out[name] = _offered(out[name], getattr(find, name, None))
    out["online"] = (rows() if unplaced else rows("online", "near")).filter(remote=True).count()
    return out

"""Verify (CS3): compare the source's selected rows with the target, table by table: row counts, a digest of the keys, a digest of every stored value, each member's verified hours, and every foreign key on the target. It reads both databases and writes nothing to either; what it returns (and the record it can be saved as) holds counts and digests only."""

from django.db.models import Sum

from . import plan, rows

HOURS = "hours.hourentry"


def _table(src, tgt, spec, selection, keys, exact):
    model = spec.model
    chosen = selection.ids[spec.label]
    there = set(model._base_manager.using(tgt).values_list("pk", flat=True))
    found = chosen & there
    extra = len(there - chosen)
    source_keys, target_keys = (
        rows.key_digest(chosen),
        rows.key_digest(found if not exact else there),
    )
    a = rows.digest(
        f"{o.pk}|{rows.canon(o, keys, 'source')}" for o in rows.fetch(src, model, chosen)
    )
    b = rows.digest(
        f"{o.pk}|{rows.canon(o, keys, 'target')}" for o in rows.fetch(tgt, model, found)
    )
    row = {
        "source": len(chosen),
        "target": len(found),
        "extra_in_target": extra,
        "keys_source": source_keys,
        "keys_target": target_keys,
        "values_source": a,
        "values_target": b,
    }
    row["ok"] = (
        row["source"] == row["target"]
        and source_keys == target_keys
        and a == b
        and (extra == 0 or not exact)
    )
    return row


def _register(src, tgt, spec, country, exact):
    model = spec.model
    own_src = plan.register_rows(src, country)
    own_tgt = plan.register_rows(tgt, country)
    n_src, n_tgt = own_src.count(), own_tgt.count()
    a = rows.digest(rows.canon(o) for o in own_src.iterator(chunk_size=2000))
    b = rows.digest(rows.canon(o) for o in own_tgt.iterator(chunk_size=2000))
    extra = model._base_manager.using(tgt).count() - n_tgt
    return {
        "source": n_src,
        "target": n_tgt,
        "extra_in_target": extra,
        "keys_source": "",
        "keys_target": "",
        "values_source": a,
        "values_target": b,
        "ok": n_src == n_tgt and a == b and (extra == 0 or not exact),
    }


def hours(src, tgt, found, selection):
    """Each selected member's verified minutes on the source (their selected entries) and on the target."""
    model = found[HOURS].model
    chosen = selection.ids[HOURS]

    def total(alias):
        out = {}
        for part in rows.chunks(sorted(chosen)):
            query = model._base_manager.using(alias).filter(pk__in=part, status="verified")
            for user, minutes in query.values_list("user_id").annotate(m=Sum("minutes")):
                out[user] = out.get(user, 0) + minutes
        return out

    a, b = total(src), total(tgt)
    bad = sorted(k for k in a.keys() | b.keys() if a.get(k, 0) != b.get(k, 0))
    return {
        "members": len(a),
        "minutes_source": sum(a.values()),
        "minutes_target": sum(b.values()),
        "mismatched_members": bad,
    }


def dangling(tgt, found):
    """Rows on the target whose foreign key points at nothing: {model.field: count}."""
    out = {}
    for spec in found.values():
        if not spec.copied or spec.kind == "register":
            continue
        for link in spec.links:
            parent = found[link.target].model
            query = spec.model._base_manager.using(tgt).filter(**{f"{link.attname}__isnull": False})
            n = query.exclude(
                **{f"{link.attname}__in": parent._base_manager.using(tgt).values("pk")}
            ).count()
            if n:
                out[f"{spec.label}.{link.attname}"] = n
    return out


def run(src, tgt, found, selection, keys, exact=True, with_registry=True):
    tables, problems = {}, []
    for label in plan.copy_order(found):
        spec = found[label]
        if spec.kind == "register":
            if not with_registry:
                continue
            tables[label] = _register(src, tgt, spec, selection.country, exact)
        else:
            tables[label] = _table(src, tgt, spec, selection, keys, exact)
        if not tables[label]["ok"]:
            problems.append(f"{label}: counts, keys or values differ")
    member_hours = hours(src, tgt, found, selection)
    if (
        member_hours["mismatched_members"]
        or member_hours["minutes_source"] != member_hours["minutes_target"]
    ):
        problems.append("verified hours differ for some members")
    loose = dangling(tgt, found)
    problems += [f"dangling reference: {key} ({n})" for key, n in loose.items()]
    return {
        "country": selection.country,
        "exact": exact,
        "tables": tables,
        "hours": {**member_hours, "mismatched_members": len(member_hours["mismatched_members"])},
        "hours_mismatched_keys": member_hours["mismatched_members"][:20],
        "dangling": loose,
        "dual_members": len(selection.dual),
        "left_on_source_mixed": dict(selection.mixed),
        "problems": problems,
        "ok": not problems,
    }

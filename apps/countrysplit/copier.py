"""The copy (CS3): every selected row of one country goes from the source database to the target in dependency order, with its own primary key, inside ONE transaction on the target (all of it or none of it). It only ever reads the source. It refuses a target that already holds member data it did not put there, and a second run finds every row in place and writes nothing."""

from django.core.management.base import CommandError
from django.db import connections, transaction

from . import plan, rows


def _register_lines(alias, country):
    yield from plan.register_rows(alias, country).iterator(chunk_size=2000)


def _register_digest(alias, country):
    return rows.digest(rows.canon(o) for o in _register_lines(alias, country))


def survey(src, tgt, found, selection, keys, with_registry=True):
    """What the target already holds, row by row, before anything is written: {label: (rows to move, rows already there)}, a list of problems (empty means the copy may go on), and the keys present."""
    problems, counts, present = [], {}, {}
    for label in plan.copy_order(found):
        spec = found[label]
        model = spec.model
        if spec.kind == "register":
            if not with_registry:
                continue
            own = plan.register_rows(src, selection.country).count()
            there = model._base_manager.using(tgt).count()
            if there == 0:
                counts[label] = (own, 0)
            elif (
                _register_digest(src, selection.country) == _register_digest(tgt, selection.country)
                and there == own
            ):
                counts[label] = (own, own)
            else:
                problems.append(
                    f"{label}: the target already holds {there} register rows that are not this copy"
                )
            continue
        chosen = selection.ids[label]
        target_pks = set(model._base_manager.using(tgt).values_list("pk", flat=True))
        extra = target_pks - chosen
        if extra:
            problems.append(
                f"{label}: the target holds {len(extra)} row(s) that are not part of this copy"
            )
        same = target_pks & chosen
        differ = sum(
            rows.canon(a, keys, "source") != rows.canon(b, keys, "target")
            for a, b in zip(rows.fetch(src, model, same), rows.fetch(tgt, model, same), strict=True)
        )
        if differ:
            problems.append(
                f"{label}: {differ} row(s) in the target have the same key but other contents"
            )
        present[label] = target_pks
        counts[label] = (len(chosen), len(same))
    return counts, problems, present


def sealed_rows(found, selection, src):
    """How many selected authenticator rows hold an encrypted secret (they need both keys)."""
    from .keys import sealed_keys  # noqa: PLC0415

    model = found["mfa.authenticator"].model
    kinds = (
        model._base_manager.using(src)
        .filter(pk__in=selection.ids["mfa.authenticator"])
        .values_list("type", flat=True)
    )
    return sum(1 for kind in kinds if sealed_keys(kind))


def run(src, tgt, found, selection, keys, present, with_registry=True):
    """Write the missing rows. Returns {label: rows written}."""
    written = {}
    labels = []
    with transaction.atomic(using=tgt):
        for label in plan.copy_order(found):
            spec = found[label]
            model = spec.model
            if spec.kind == "register":
                if not with_registry or model._base_manager.using(tgt).exists():
                    continue
                batch, total = [], 0
                for obj in _register_lines(src, selection.country):
                    batch.append(obj)
                    if len(batch) >= 2000:
                        total += rows.insert(tgt, model, batch)
                        batch = []
                written[label] = total + rows.insert(tgt, model, batch)
                continue
            missing = selection.ids[label] - present[label]
            objs = list(rows.fetch(src, model, missing))
            if label == "mfa.authenticator":
                for obj in objs:
                    obj.data = keys.reseal(obj.type, obj.data)
            written[label] = rows.insert(tgt, model, objs)
            labels.append(label)
        rows.reset_sequences(tgt, [label for label in labels if found[label].kind != "register"])
        try:
            connections[tgt].check_constraints()
        except Exception as error:
            raise CommandError(
                "a copied row points at a row that is not there: nothing was written"
            ) from error
    return written


def report(found, selection, counts, src):
    """The lines a run prints: counts and nothing else (no name, address or value)."""
    out = [f"{'table':34}{'to move':>10}{'already there':>15}"]
    for label, (move, there) in counts.items():
        out.append(f"{label:34}{move:>10}{there:>15}")
    out.append("")
    out.append(
        f"members who also have rows that stay on the source (an account on each site, each with its own history): {len(selection.dual)}"
    )
    for label, n in sorted(selection.mixed.items()):
        out.append(f"rows tied to both countries, left on the source and not copied: {label} {n}")
    staff = (
        found[plan.USER]
        .model._base_manager.using(src)
        .filter(pk__in=selection.ids[plan.USER], is_staff=True)
        .count()
    )
    out.append(
        f"staff accounts among the members to copy (flags kept; groups and permissions are not copied): {staff}"
    )
    for label, (n, why) in plan.held_counts(src).items():
        out.append(f"not moved: {label} ({n} rows on the source): {why}")
    return out

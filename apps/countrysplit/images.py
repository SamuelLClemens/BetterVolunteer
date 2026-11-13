"""Pictures (CS3): list, then copy, exactly the objects the moving rows point at from the source bucket to the target bucket, then check size and checksum of each. The default only lists. The target must be a private bucket (public access prevention enforced) and each copy is a plain `gcloud storage cp` with no access setting, so an object is never made public. Nothing in the source bucket is changed."""

from django.core.management.base import CommandError

from . import gcloud, rows


def wanted(alias, found, selection):
    """[(row key, object name, size the row says)] for every moving picture row whose file still exists (a removed picture has no key)."""
    model = found["media.image"].model
    query = (
        model._base_manager.using(alias).filter(pk__in=selection.ids["media.image"]).exclude(key="")
    )
    return sorted(
        (pk, f"images/{key}.jpg", size) for pk, key, size in query.values_list("pk", "key", "size")
    )


def private(bucket):
    info = gcloud.describe(bucket, bucket=True)
    value = gcloud.pick(info, "public_access_prevention", "publicAccessPrevention")
    if value is None:
        value = (info.get("iamConfiguration") or {}).get("publicAccessPrevention")
    return str(value).lower() == "enforced"


def survey(source, target, items):
    """Which wanted objects are in the source, which are already in the target, which are missing from the source."""
    have_src = gcloud.names(f"{source}/images/")
    have_tgt = gcloud.names(f"{target}/images/")
    missing = [i for i in items if f"{source}/{i[1]}" not in have_src]
    todo = [
        i for i in items if f"{source}/{i[1]}" in have_src and f"{target}/{i[1]}" not in have_tgt
    ]
    there = [i for i in items if f"{target}/{i[1]}" in have_tgt]
    return missing, todo, there


def copy(source, target, todo):
    for _pk, name, _size in todo:
        gcloud.run("storage", "cp", f"{source}/{name}", f"{target}/{name}")
    return len(todo)


def check(source, target, items):
    """Problems found comparing each wanted object in both buckets (size, crc32c, md5) and with the size the row records."""
    problems = []
    for _pk, name, size in items:
        a, b = gcloud.describe(f"{source}/{name}"), gcloud.describe(f"{target}/{name}")
        fa, fb = gcloud.fingerprint(a), gcloud.fingerprint(b)
        if fa != fb:
            problems.append(f"{name}: size or checksum differs between the buckets")
        elif fa[0] != size:
            problems.append(f"{name}: the object is {fa[0]} bytes, the row says {size}")
    return problems


def refuse_unless_ready(source, target):
    if source.rstrip("/") == target.rstrip("/"):
        raise CommandError("the source and the target bucket are the same: refusing")
    if not private(target):
        raise CommandError(
            f"the target bucket {target} does not enforce public access prevention: refusing"
        )


def digest_of(items):
    return rows.digest(f"{pk}|{name}|{size}" for pk, name, size in items)

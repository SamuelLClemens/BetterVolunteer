"""Reading, comparing and writing rows exactly as stored (CS3): primary keys are kept, `auto_now` clocks are not touched (an insert that skips `pre_save`), and a row has one canonical text so two databases can be compared by digest."""

import datetime
import decimal
import hashlib
import json

from django.core.management.color import no_style
from django.db import connections

CHUNK = 400


def chunks(items, size=CHUNK):
    items = list(items)
    for start in range(0, len(items), size):
        yield items[start : start + size]


def fetch(alias, model, pks):
    """The rows with these keys, in key order, read in chunks (a database cannot take thousands of keys at once)."""
    for part in chunks(sorted(pks, key=str)):
        yield from model._base_manager.using(alias).filter(pk__in=part).order_by("pk")


def _plain(value):
    if isinstance(value, datetime.datetime):
        if value.tzinfo is not None:
            value = value.astimezone(datetime.UTC)
        return value.isoformat()
    if isinstance(value, datetime.date | datetime.time | decimal.Decimal):
        return str(value)
    if isinstance(value, bytes | memoryview):
        return bytes(value).hex()
    if isinstance(value, dict | list):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    return value


def values(obj):
    """Every stored column of a row, by name, in a form two databases agree on."""
    return {f.attname: _plain(f.value_from_object(obj)) for f in obj._meta.concrete_fields}


def canon(obj, keys=None, side="source"):
    """One text for a row. An authenticator's sealed parts are opened with the key of its own side first, so a row re-sealed for the new site equals its original."""
    row = values(obj)
    if obj._meta.label_lower == "mfa.authenticator" and plan_needs_keys(row):
        if keys is None or not (keys.source and keys.target):
            row["data"] = "not compared: no keys"
        else:
            row["data"] = json.dumps(
                keys.plain(side, row["type"], obj.data), sort_keys=True, ensure_ascii=False
            )
    return json.dumps(row, sort_keys=True, ensure_ascii=False, default=str)


def plan_needs_keys(row):
    from .keys import sealed_keys  # noqa: PLC0415

    return bool(sealed_keys(row.get("type")))


def digest(lines):
    h = hashlib.sha256()
    for line in lines:
        h.update(line.encode())
        h.update(b"\n")
    return h.hexdigest()


def key_digest(pks):
    return digest(sorted(str(p) for p in pks))


def insert(alias, model, objs):
    """Insert rows with their own keys and values, unchanged. `raw=True` is what loaddata uses: no `pre_save`, so an `auto_now` column keeps its stored time."""
    objs = list(objs)
    if not objs:
        return 0
    fields = list(model._meta.concrete_fields)
    size = connections[alias].ops.bulk_batch_size(fields, objs) or len(objs)
    for part in chunks(objs, max(1, min(size, 500))):
        model._base_manager.using(alias)._insert(part, fields=fields, using=alias, raw=True)
    return len(objs)


def reset_sequences(alias, labels):
    """After rows arrive with their own keys, the next new row must not reuse one (PostgreSQL counters do not follow an explicit key; SQLite needs nothing)."""
    from django.apps import apps  # noqa: PLC0415

    connection = connections[alias]
    models = [apps.get_model(label) for label in labels]
    with connection.cursor() as cursor:
        for sql in connection.ops.sequence_reset_sql(no_style(), models):
            cursor.execute(sql)

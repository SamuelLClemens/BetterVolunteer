"""What a search with no results offers instead (FD1): a wider radius that has results, the nearest options with every other filter dropped, online roles, and a way to remove one filter."""

from copy import copy
from dataclasses import dataclass, field

from . import cards, query

NEAREST, NEAREST_KM = (
    3,
    1500,
)  # three opportunities, however far (the near-me empty state's own numbers)


@dataclass
class Rescue:
    wider: list = field(
        default_factory=list
    )  # [(radius, count, address)]: the next radius that has results
    nearest: list = field(default_factory=list)  # cards
    online: int = 0
    online_address: str = ""
    remove: list = field(default_factory=list)  # [(label, address)]: one filter removed each


def _nearest_ids(find):
    rows = query.base(find.market)
    if find.place:
        rows = rows.filter(query._circle(find.place, NEAREST_KM)).order_by(
            query.flat_distance(find.place), "starts_at", "id"
        )
    else:
        rows = rows.order_by("ongoing", "starts_at", "id")
    return list(rows.values_list("pk", flat=True)[:NEAREST])


def build(find, scope, user, online):
    out = Rescue(online=online, online_address=find.query(online="1", near=None, within=None))
    if find.near_on:
        for radius in find.radii:
            if radius <= find.within:
                continue
            wider = copy(find)
            wider.within = radius
            count = query.apply(query.base(find.market), wider, scope).order_by().count()
            if count:
                out.wider.append((radius, count, find.query(within=str(radius))))
                break
    bare = copy(find)
    bare.online = False
    bare.near_on = find.place is not None
    out.nearest = cards.for_ids(_nearest_ids(bare), bare, user)
    out.remove = find.active_labels()
    return out

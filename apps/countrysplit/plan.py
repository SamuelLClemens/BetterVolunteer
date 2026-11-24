"""Which rows move to a country's own database (CS3, docs/MASTER-PLAN.md 6.5), worked out from the models themselves, so a model a later slice adds is placed by its foreign keys with no list to forget. A model with a `country` or `market` column is a ROOT; a model that points at a root (directly or through another model that does) is ANCHORED; the rest that point at a member are OWNED. A member, a picture or a person who an anchored row points at is PULLED in, so no reference ever dangles and nothing is changed or set to empty. A row that points at the country and at another country at once is MIXED: it is counted, reported and left where it is."""

from collections import Counter
from dataclasses import dataclass, field

from django.apps import apps

USER, IMAGE, REGISTER = "accounts.user", "media.image", "orgs.registryentry"
COLUMNS = ("country", "market")
# Framework tables each site makes for itself: never copied.
SYSTEM = frozenset(
    {
        "contenttypes.contenttype",
        "auth.permission",
        "auth.group",
        "sessions.session",
        "admin.logentry",
        "sandbox.sandboxemail",  # SB1: the sandbox Outbox exists only under the sandbox and test settings
    }
)
# Rows that belong to neither country: they stay where they are and are listed in every run.
GLOBAL = {
    "pages.contactmessage": "messages from the public contact form have no country",
    "accounts.invitation": "pilot invitation list; the waiting-list rows of the country do move",
    "notify.emailday": "the day's email counter of the site that sends the email",
}
# Rows whose files cannot move: they stay in the United States database and bucket (legal item 98).
HELD = {
    "orgs.claimdocument": "proof letters sit in the United States claim bucket; Israel has no document step",
}


@dataclass
class Link:
    """One foreign key: the column, the model it points at, whether it may be empty, and whether it pulls the target in."""

    attname: str
    target: str
    null: bool
    pull: bool = False


@dataclass
class Spec:
    label: str
    model: type
    kind: str
    links: list = field(default_factory=list)
    column: str = ""

    @property
    def copied(self):
        return self.kind not in ("system", "global", "held")


def _fixed(label):
    if label in SYSTEM:
        return "system"
    if label in GLOBAL:
        return "global"
    if label in HELD:
        return "held"
    return {USER: "user", IMAGE: "image", REGISTER: "register"}.get(label, "")


def specs():
    """Every concrete model with its kind and links (rebuilt on each call: cheap, and always the models that exist now)."""
    found = {}
    for model in apps.get_models():
        meta = model._meta
        if meta.proxy or not meta.managed:
            continue
        label = meta.label_lower
        column = next((c for c in COLUMNS if c in {f.name for f in meta.concrete_fields}), "")
        links = [
            Link(f.attname, f.related_model._meta.label_lower, f.null)
            for f in meta.concrete_fields
            if f.is_relation and f.related_model is not model
        ]
        kind = _fixed(label) or ("country" if column else "")
        found[label] = Spec(label, model, kind, links, column)
    changed = True
    while changed:  # a model that points at a root, or at an anchored model, is anchored
        changed = False
        for spec in found.values():
            if not spec.kind and any(
                found[ln.target].kind in ("country", "anchored")
                for ln in spec.links
                if ln.target in found
            ):
                spec.kind, changed = "anchored", True
    for spec in found.values():
        spec.links = [ln for ln in spec.links if ln.target in found and found[ln.target].copied]
        if not spec.kind:
            spec.kind = "owned" if spec.links else "unclassified"
        for ln in spec.links:
            target = found[ln.target].kind
            ln.pull = target == "image" or (
                target == "user" and spec.kind in ("country", "anchored", "image")
            )
    return found


def copy_order(found):
    """The models that move, parents before children (Kahn's algorithm; a model's own key to itself does not count)."""
    todo = {s.label: {ln.target for ln in s.links} for s in found.values() if s.copied}
    order = []
    while todo:
        ready = sorted(k for k, deps in todo.items() if not deps - set(order))
        if not ready:
            raise RuntimeError(f"foreign keys form a loop among {sorted(todo)}")
        order += ready
        for k in ready:
            del todo[k]
    return order


@dataclass
class Selection:
    country: str
    ids: dict = field(default_factory=dict)  # label -> set of primary keys that move
    mixed: Counter = field(
        default_factory=Counter
    )  # label -> rows tied to both countries, left where they are
    dual: set = field(default_factory=set)  # members who also have rows that stay
    unclassified: list = field(default_factory=list)  # models nobody placed (they stop a real copy)

    def count(self, label):
        return len(self.ids.get(label, ()))


def _rows(alias, spec):
    cols = [ln.attname for ln in spec.links] + ([spec.column] if spec.column else [])
    for row in (
        spec.model._base_manager.using(alias).values_list("pk", *cols).iterator(chunk_size=2000)
    ):
        yield row[0], dict(zip(cols, row[1:], strict=True))


def _decide(spec, row, ids, cc):
    """'yes', 'no' (belongs elsewhere) or 'mixed' (tied to this country and to another) for one row, given its parents' selections."""
    present = [
        row[ln.attname] in ids[ln.target]
        for ln in spec.links
        if not ln.pull and row[ln.attname] is not None
    ]
    if spec.kind == "country":
        if row[spec.column] == cc:
            return "yes" if all(present) else "mixed"
        return "mixed" if any(present) else "no"
    if not any(present):
        return "no"
    return "yes" if all(present) else "mixed"


def select(alias, country, found=None):
    """The rows of `country` in the database `alias`: its own, their dependants, and every member and picture they touch."""
    found = found or specs()
    order = copy_order(found)
    users = set(
        found[USER]
        .model._base_manager.using(alias)
        .filter(country=country)
        .values_list("pk", flat=True)
    )
    images, selection = set(), None
    for _ in range(8):
        size = (len(users), len(images))
        selection = Selection(
            country, unclassified=sorted(k for k, s in found.items() if s.kind == "unclassified")
        )
        ids = selection.ids
        for label in order:
            spec = found[label]
            if spec.kind == "register":
                ids[label] = (
                    set()
                )  # a whole register is filtered by country, never listed key by key
                continue
            ids[label] = chosen = set()
            if spec.kind == "user":
                chosen |= users
                continue
            for pk, row in _rows(alias, spec):
                if spec.kind == "image":
                    verdict = "yes" if pk in images or row["owner_id"] in users else "no"
                else:
                    verdict = _decide(spec, row, ids, country)
                if verdict == "yes":
                    chosen.add(pk)
                    for ln in spec.links:
                        if ln.pull and row[ln.attname] is not None:
                            (users if found[ln.target].kind == "user" else images).add(
                                row[ln.attname]
                            )
                else:
                    if verdict == "mixed":
                        selection.mixed[label] += 1
                    for ln in spec.links:
                        if found[ln.target].kind == "user" and row[ln.attname] in users:
                            selection.dual.add(row[ln.attname])
        if (len(users), len(images)) == size:
            break
    else:
        raise RuntimeError("the selection of rows did not settle")
    selection.dual &= selection.ids[USER]
    return selection


def register_rows(alias, country):
    """The register entries of the country, as a queryset ordered by key (read in chunks by the caller)."""
    model = apps.get_model(REGISTER)
    return model._base_manager.using(alias).filter(country=country).order_by("identifier")


def held_counts(alias):
    """Rows that stay where they are, by model, with the reason (shown in every run)."""
    out = {}
    for label, why in {**GLOBAL, **HELD}.items():
        model = apps.get_model(label)
        out[label] = (model._base_manager.using(alias).count(), why)
    return out

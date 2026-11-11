"""Shared fixtures for organization tests: synthetic people at example.com and organizations in each state."""

import pytest
from django.urls import reverse
from django.utils import translation

from apps.orgs import services
from apps.orgs.models import Membership, RegistryEntry, RegistryKind, RegistryStatus

DETAILS = {
    "kind": "nonprofit",
    "name": "City Shelter",
    "summary": "Beds and meals",
    "description": "We run a shelter.",
    "country": "US",
    "city": "Austin",
    "website": "",
}


PDF = (
    b"%PDF-1.4\n% synthetic test letter\n"  # the first bytes of a PDF: enough for the content check
)
CHURCH = {**DETAILS, "name": "Hillside Chapel", "country": "other"}  # in no register (G1c)


def make_user(django_user_model, name):
    return django_user_model.objects.create_user(f"{name}@example.com", display_name=name.title())


@pytest.fixture(autouse=True)
def english():
    """A page request leaves its language active; reverse() must start from English in every test."""
    translation.activate("en")
    yield
    translation.deactivate()


@pytest.fixture
def owner(db, django_user_model):
    return make_user(django_user_model, "olive")


@pytest.fixture
def admin_user(db, django_user_model):
    return make_user(django_user_model, "adam")


@pytest.fixture
def coordinator(db, django_user_model):
    return make_user(django_user_model, "cora")


@pytest.fixture
def staff_user(db, django_user_model):
    return make_user(django_user_model, "sam")


@pytest.fixture
def stranger(db, django_user_model):
    return make_user(django_user_model, "stan")


@pytest.fixture
def org(owner, admin_user, coordinator, staff_user):
    """An approved nonprofit with one person in every role."""
    org = services.register(owner, DETAILS)
    for user, role in ((admin_user, "admin"), (coordinator, "coordinator"), (staff_user, "staff")):
        Membership.objects.create(org=org, user=user, role=role)
    services.review(org, "approved", None)
    return org


@pytest.fixture
def private_folder(settings, tmp_path):
    """A test's own folder for claim documents, so the file system tells the truth about what was stored."""
    settings.STORAGES = {
        **settings.STORAGES,
        "claim_documents": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": str(tmp_path)},
        },
    }
    return tmp_path


def stored(folder):
    """The names of the files kept for the reviewer."""
    return sorted(path.name for path in (folder / "claims").glob("*"))


@pytest.fixture
def waiting(owner, admin_user, coordinator, staff_user):
    """A church that registered by hand and waits for the reviewer, with one person in every role."""
    org = services.register(owner, CHURCH)
    for user, role in ((admin_user, "admin"), (coordinator, "coordinator"), (staff_user, "staff")):
        Membership.objects.create(org=org, user=user, role=role)
    return org


@pytest.fixture
def other_org(stranger):
    """Someone else's organization, to prove one organization's people cannot touch another's."""
    org = services.register(stranger, {**DETAILS, "name": "Corner Cafe", "kind": "business"})
    services.review(org, "approved", None)
    return org


def url(name, org=None, **kwargs):
    return reverse(f"orgs:{name}", kwargs={"org": org.slug, **kwargs} if org else kwargs)


# --- Synthetic registry rows: example names and fake numbers, never real organizations ---------

EIN = "99-0000001"  # in the fake US list, active
EIN_OTHER = "990000002"  # in the fake US list, active
EIN_MISSING = "99-0000099"  # valid shape, not in any list
AMUTA = "58-999001-9"  # in the fake Israeli list, registered
AMUTA_STRUCK_OFF = "589990027"  # in the fake Israeli list, struck off
AMUTA_MISSING = "589990035"  # valid number, not in the list


def _entry(country, identifier, name, city, status, kind, name_alt=""):
    return RegistryEntry(
        country=country,
        identifier=identifier,
        name=name,
        name_alt=name_alt,
        city=city,
        status=status,
        kind=kind,
        loaded_at="2026-10-01",
    )


@pytest.fixture
def us_registry(db):
    active, charity = RegistryStatus.ACTIVE, RegistryKind.PUBLIC_CHARITY
    RegistryEntry.objects.bulk_create(
        [
            _entry("US", "990000001", "Example Food Bank Inc", "Austin, TX", active, charity),
            _entry("US", EIN_OTHER, "Example Youth League", "Dallas, TX", active, charity),
        ]
    )


@pytest.fixture
def il_registry(db):
    kind = RegistryKind.ASSOCIATION
    RegistryEntry.objects.bulk_create(
        [
            _entry(
                "IL", "589990019", 'עמותת דוגמה (ע"ר)', "חיפה", RegistryStatus.ACTIVE, kind,
                "Example Association (R.A.)",
            ),
            _entry("IL", AMUTA_STRUCK_OFF, 'עמותה ישנה (ע"ר)', "חיפה", RegistryStatus.INACTIVE, kind),
        ]
    )  # fmt: skip


@pytest.fixture
def switches(tmp_path, monkeypatch):
    """Set the R3 switches and numbers for one test (a copy of data/enrichment.json in a temporary folder)."""
    import json  # noqa: PLC0415

    from apps.orgs.enrich import config  # noqa: PLC0415

    def put(**changes):
        data = json.loads(config.SOURCE.read_text(encoding="utf-8")) | changes
        path = tmp_path / "enrichment.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        monkeypatch.setattr(config, "SOURCE", path)
        config.settings.cache_clear()

    yield put
    config.settings.cache_clear()

"""Shared fixtures for audience tests: one owner (Iris) and the eight viewers of docs/MASTER-PLAN.md section 19 (visitor, member, connection, listed connection, employer, nonprofit, owner, staff), all synthetic people at example.com, with the owner's list "Family"."""

from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.audience import limits
from apps.audience.models import (
    CHOSEN,
    CONNECTED,
    CONNECTIONS,
    ONLY_ME,
    PUBLIC,
    Connection,
    ConnectionList,
    ListEntry,
)
from apps.orgs.tests.conftest import (  # noqa: F401  (an approved nonprofit with a coordinator, a business with its owner)
    admin_user,
    coordinator,
    english,
    make_user,
    org,
    other_org,
    owner,
    staff_user,
    stranger,
)

VIEWERS = ("visitor", "member", "connection", "listed", "employer", "nonprofit", "owner", "staff")
SEES = {  # each viewer and the audiences whose items they see
    "visitor": {PUBLIC},
    "member": {PUBLIC},
    "connection": {PUBLIC, CONNECTIONS},
    "listed": {PUBLIC, CONNECTIONS, CHOSEN},
    "employer": {PUBLIC},  # running a business that hires opens nothing by itself
    "nonprofit": {PUBLIC},  # nor does running a nonprofit
    "owner": {PUBLIC, CONNECTIONS, CHOSEN, ONLY_ME},
    "staff": {PUBLIC},  # staff have no back door
}


def connect(a, b):
    """Two members connected, written straight to the table (the request and its answer are tested in test_connections)."""
    return Connection.objects.create(asker=a, asked=b, state=CONNECTED)


@pytest.fixture
def world(db, django_user_model, request):
    """Iris owns the items. Cody is her connection, Lisa her connection on her list Family; Mona is a member she does not know; the coordinator runs an approved nonprofit; the stranger runs a business that may hire (an employer); Sid is site staff."""
    for name in ("org", "other_org"):  # the coordinator's nonprofit and the stranger's business
        request.getfixturevalue(name)
    runs_nonprofit, runs_business = (
        request.getfixturevalue(n) for n in ("coordinator", "stranger")
    )
    iris = make_user(django_user_model, "iris")
    cody, lisa, mona = (make_user(django_user_model, n) for n in ("cody", "lisa", "mona"))
    sid = make_user(django_user_model, "sid")
    sid.is_staff = True
    sid.save(update_fields=["is_staff"])
    connect(iris, cody)
    connect(lisa, iris)  # who asked first makes no difference
    family = ConnectionList.objects.create(owner=iris, name="Family")
    ListEntry.objects.create(connection_list=family, person=lisa)
    viewers = {
        "visitor": AnonymousUser(),
        "member": mona,
        "connection": cody,
        "listed": lisa,
        "employer": runs_business,
        "nonprofit": runs_nonprofit,
        "owner": iris,
        "staff": sid,
    }
    return SimpleNamespace(family=family, viewers=viewers, **viewers)


@pytest.fixture
def numbers(monkeypatch):
    """Set the DRAFT numbers of data/audience.json for one test: numbers(asks_per_day=2)."""

    def setter(**changes):
        current = limits.limits()
        values = {name: changes.get(name, getattr(current, name)) for name in vars(current)}
        monkeypatch.setattr(limits, "limits", lambda: limits.Limits(**values))

    return setter

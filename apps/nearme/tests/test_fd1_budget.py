"""FD1 query budget: the Find page at 10,000 synthetic upcoming opportunities must answer in 300 ms of server time (DRAFT). Skipped unless FD1_BUDGET=1, because it is meant for PostgreSQL (set DATABASE_URL; see the memory note on the local pgserver) and seeds a large table. It prints each state's median in milliseconds and the number of queries."""

import json
import os
import random
import statistics
import time
from datetime import timedelta

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from apps.events.models import Event, EventCause, Role, RoleSkill
from apps.nearme import places
from apps.nearme.find import options

from .conftest import make_org

pytestmark = [
    pytest.mark.django_db,
    pytest.mark.skipif(not os.environ.get("FD1_BUDGET"), reason="set FD1_BUDGET=1 on PostgreSQL"),
]
BUDGET_MS = 300
TOTAL = int(os.environ.get("FD1_BUDGET_N", "10000"))
CAUSES = ["food", "animals", "education", "environment", "health", "seniors", "children", "arts"]
ZONES = ["America/New_York", "America/Chicago", "America/Denver", "America/Los_Angeles"]


def seed(owner, django_user_model):
    rng = random.Random(7)  # noqa: S311  (synthetic data, not security)
    cities = sorted(places._data()["US"]["cities"], key=lambda row: -row[4])[:300]
    orgs = [  # one person may run only five organisations
        make_org(
            django_user_model.objects.create_user(f"budget{n}@example.com"),
            f"Budget Org {n}",
            "Austin",
        )
        for n in range(40)
    ]
    now = timezone.now()
    skills = ["tutoring", "teaching", "food", "translation"]
    rows = []
    for n in range(TOTAL):
        names, _state, lat, lng, _pop = cities[min(int(rng.expovariate(0.02)), 299)]
        start = now + timedelta(days=rng.randint(1, 90), hours=rng.randint(0, 23))
        ongoing, remote = rng.random() < 0.03, rng.random() < 0.05
        rows.append(
            Event(
                org=orgs[n % 40], title=f"Budget day {n % 25}", starts_at=start,
                ends_at=start + timedelta(hours=rng.choice([1, 2, 3, 5])), country="US",
                timezone=rng.choice(ZONES), venue_name="Hall", address="1 Main", city=names[0],
                latitude=0 if remote else lat, longitude=0 if remote else lng, ongoing=ongoing,
                remote=remote, good_for=options.pack(rng.sample(["groups", "access"], rng.randint(0, 2))),
                spoken=options.pack(rng.sample(["en", "es", "he"], rng.randint(0, 2))),
                need=rng.choice(["", "general", "physical"]),
            )
        )  # fmt: skip
    Event.objects.bulk_create(rows, batch_size=2000)
    ids = list(Event.objects.values_list("pk", flat=True))
    EventCause.objects.bulk_create(
        [EventCause(event_id=pk, cause=rng.choice(CAUSES)) for pk in ids]
        + [EventCause(event_id=pk, cause="food") for pk in ids[::7]],
        batch_size=5000,
        ignore_conflicts=True,
    )
    chosen = ids[::3]
    Role.objects.bulk_create([Role(event_id=pk, name="Helper") for pk in chosen], batch_size=5000)
    role_ids = list(Role.objects.values_list("pk", flat=True))
    RoleSkill.objects.bulk_create(
        [RoleSkill(role_id=rid, skill=rng.choice(skills)) for rid in role_ids], batch_size=5000
    )
    with connection.cursor() as cursor:
        cursor.execute("ANALYZE")


STATES = {
    "plain": {},
    "place": {"near": "Austin", "within": "25"},
    "place and cause": {"near": "New York", "within": "50", "cause": ["food", "animals"]},
    "weekend morning": {"dow": "weekend", "part": "morning"},
    "everything": {
        "near": "Chicago",
        "within": "50",
        "cause": "food",
        "dow": "weekday",
        "part": "evening",
        "commit": "repeating",
        "length": "short",
        "good": "access",
        "lang": "en",
    },  # fmt: skip
    "nothing matches (rescue)": {
        "near": "Missoula",
        "within": "5",
        "cause": "arts",
        "part": "evening",
    },
    "month": {"view": "month"},
}


def test_the_find_page_stays_inside_the_budget(client, owner, django_user_model, monkeypatch):
    from apps.nearme.find import config

    monkeypatch.setattr(config, "settings", lambda: config.Settings(skills_min_share=0.2))
    seed(owner, django_user_model)
    client.cookies["bv_market"] = "US"
    url = reverse("nearme:find")
    report = {}
    for label, query in STATES.items():
        client.get(url, {"tab": "opportunities", **query})  # warm the places file and the plans
        times = []
        for _ in range(9):
            with CaptureQueriesContext(connection) as queries:
                begun = time.perf_counter()
                response = client.get(url, {"tab": "opportunities", **query})
                times.append((time.perf_counter() - begun) * 1000)
            assert response.status_code == 200
        report[label] = (round(statistics.median(times)), len(queries))
    print("\nFD1 BUDGET", json.dumps({"opportunities": TOTAL, "ms and queries": report}))
    worst = max(ms for ms, _n in report.values())
    assert worst <= BUDGET_MS, report

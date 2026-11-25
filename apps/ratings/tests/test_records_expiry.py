"""RT1: a red flag disappears 24 months after it was posted (a data value, not a column), a rating does not, the purge deletes what no longer shows, and records about someone now under 18 disappear too."""

from datetime import UTC, date, datetime, timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from apps.quests import minors
from apps.ratings import config, records
from apps.ratings.models import VolunteerRecord

from .conftest import make_record

pytestmark = pytest.mark.django_db
NOW = datetime(2026, 11, 25, 12, 0, tzinfo=UTC)


@pytest.fixture
def now(monkeypatch):
    monkeypatch.setattr(timezone, "now", lambda: NOW)


def posted(record, when):
    VolunteerRecord.objects.filter(pk=record.pk).update(created_at=when)
    record.refresh_from_db()


@pytest.mark.parametrize(
    ("when", "stands"),
    [
        (records.add_months(NOW, -23), True),
        (records.add_months(NOW, -24) + timedelta(seconds=1), True),
        (records.add_months(NOW, -24), False),
        (records.add_months(NOW, -30), False),
    ],
)
def test_a_red_flag_stands_for_24_months_then_disappears_everywhere(
    now, rt_on, served, org, coordinator, volunteer, when, stands
):
    flag = make_record(org, volunteer, coordinator)
    posted(flag, when)
    assert records.may_read(volunteer, flag) is stands
    assert records.may_read(coordinator, flag) is stands
    assert (flag in records.about(volunteer)) is stands
    assert (flag in records.of_org(org)) is stands
    assert records.live().filter(pk=flag.pk).exists() is stands


def test_a_rating_never_ends(now, rt_on, served, org, coordinator, volunteer):
    rating = make_record(org, volunteer, coordinator, kind="rating")
    posted(rating, records.add_months(NOW, -120))
    assert records.may_read(volunteer, rating) and records.may_read(coordinator, rating)


def test_the_end_day_is_worked_out_and_never_stored(
    now, rt_on, served, org, coordinator, volunteer
):
    flag = make_record(org, volunteer, coordinator)
    assert records.ends_on(flag) == date(2028, 11, 25)
    assert records.ends_on(make_record(org, volunteer, coordinator, kind="rating")) is None
    assert records.add_months(datetime(2026, 8, 31, tzinfo=UTC), 6) == datetime(
        2027, 2, 28, tzinfo=UTC
    )
    assert not [
        f for f in VolunteerRecord._meta.get_fields() if "expire" in f.name or "ends" in f.name
    ]


def test_the_months_are_a_data_value(now, rt_on, served, org, coordinator, volunteer, monkeypatch):
    data = {**config._data(), "flag_months": 12}
    monkeypatch.setattr(config, "_data", lambda: data)
    young = make_record(org, volunteer, coordinator, reason="lateness")
    posted(young, records.add_months(NOW, -11))
    old = make_record(org, volunteer, coordinator, reason="no_show")
    posted(old, records.add_months(NOW, -13))
    assert records.may_read(coordinator, young) and not records.may_read(coordinator, old)


def test_the_purge_deletes_ended_flags_only_and_the_command_says_so(
    now, rt_on, served, org, coordinator, volunteer
):
    rating = make_record(org, volunteer, coordinator, kind="rating")
    posted(rating, records.add_months(NOW, -60))
    standing = make_record(org, volunteer, coordinator, reason="lateness")
    posted(standing, records.add_months(NOW, -5))
    ended = make_record(org, volunteer, coordinator, reason="no_show")
    posted(ended, records.add_months(NOW, -25))
    out = StringIO()
    call_command("purge_ratings", stdout=out)
    assert out.getvalue().strip() == "1 ended red flags and 0 records about people under 18 deleted"
    assert set(VolunteerRecord.objects.values_list("pk", flat=True)) == {rating.pk, standing.pk}
    again = StringIO()
    call_command("purge_ratings", stdout=again)
    assert again.getvalue().startswith("0 ended red flags")


def test_records_about_someone_now_under_18_disappear_and_the_purge_deletes_them(
    rt_on, served, org, coordinator, volunteer, monkeypatch
):
    flag = make_record(org, volunteer, coordinator)
    rating = make_record(org, volunteer, coordinator, kind="rating")
    monkeypatch.setattr(minors, "is_minor", lambda user: user.pk == volunteer.pk)
    assert not records.may_read(volunteer, flag) and not records.may_read(coordinator, rating)
    assert records.about(volunteer) == [] and records.of_org(org) == []
    assert records.removed_for(volunteer) == []
    assert records.purge() == (0, 2)
    assert not VolunteerRecord.objects.exists()

"""Date of birth at sign-up (BVA-16): the boxes, the 18+ rule with the teen switch OFF, the 16 and 17 path only with it ON, a missing or impossible date, and old accounts without a date."""

import json
import re
from datetime import date
from pathlib import Path

import pytest
from django.core import mail

from apps.accounts import age
from apps.accounts.models import User
from apps.core import markets
from apps.quests import minors

JOIN = "/en/join/"
PASSKEY_JOIN = "/en/accounts/signup/passkey/"
ROOT = Path(__file__).resolve().parents[3]


def boxes(day, month, year):
    return {
        "birth_date_day": str(day),
        "birth_date_month": str(month),
        "birth_date_year": str(year),
    }


def years_ago(years, extra_days=0):
    """A date `years` whole years before the market's today (and `extra_days` later), for a clear-cut age."""
    today = markets.today(markets.DEFAULT_MARKET)
    born = today.replace(year=today.year - years, day=15 if today.day == 29 else today.day)
    return born if not extra_days else date.fromordinal(born.toordinal() + extra_days)


def post(client, email, born, tick=True, path=JOIN):
    data = {"email": email, "door": "member", **boxes(born.day, born.month, born.year)}
    if tick:
        data["confirm_age"] = "on"
    return client.post(path, data)


@pytest.fixture
def teens_on(monkeypatch):
    monkeypatch.setattr(age, "teens_enabled", lambda: True)


def errors_of(response):
    return re.findall(r"<li>([^<]+)</li>", response.content.decode())


# --- The switch and the file -----------------------------------------------------------------------


def test_the_teen_switch_is_off_in_the_shipped_file():
    data = json.loads((ROOT / "data" / "age.json").read_text(encoding="utf-8"))
    assert data["teens_enabled"] is False
    assert age.teens_enabled() is False
    assert age.min_age() == 18


# --- The form --------------------------------------------------------------------------------------


@pytest.mark.django_db
def test_the_page_asks_for_day_month_and_year_in_labelled_boxes(client):
    html = client.get(JOIN).content.decode()
    assert "<legend>Date of birth</legend>" in html
    for part in ("day", "month", "year"):
        assert f'name="birth_date_{part}"' in html
        assert f'autocomplete="bday-{part}"' in html
        assert f'<label for="id_birth_date_{part}">' in html
    assert html.count('inputmode="numeric"') >= 3
    assert "only to check that you are old enough" in html
    # keyboard order: email, date of birth, city, the tick
    order = [
        html.index(f'name="{name}"') for name in ("email", "birth_date_day", "city", "confirm_age")
    ]
    assert order == sorted(order)


@pytest.mark.django_db
def test_the_tick_stays_required_in_the_page_while_the_switch_is_off(client):
    html = client.get(JOIN).content.decode()
    assert re.search(r'<input[^>]*name="confirm_age"[^>]*required', html)


@pytest.mark.django_db
def test_the_passkey_join_page_asks_the_date_too(client):
    assert 'name="birth_date_year"' in client.get(PASSKEY_JOIN).content.decode()


# --- Switch OFF: exactly 18 and over ---------------------------------------------------------------


@pytest.mark.django_db
def test_a_valid_adult_date_joins_and_is_stored(client, invited, code_sent):
    response = post(client, invited, date(1987, 7, 3))
    assert response["Location"].endswith("/accounts/confirm-email/")
    client.post(response["Location"], {"code": code_sent()})
    user = User.objects.get(email=invited)
    assert user.birth_date == date(1987, 7, 3)
    assert user.adult_confirmed_at is not None
    assert age.is_minor(user) is False


@pytest.mark.django_db
@pytest.mark.parametrize("years", [10, 16, 17])
def test_under_18_is_refused_with_the_switch_off(client, invited, years):
    response = post(client, invited, years_ago(years))
    assert response.status_code == 200
    assert "Better Volunteer is for people aged 18 and over." in errors_of(response)
    assert not User.objects.filter(email=invited).exists()
    assert mail.outbox == []


@pytest.mark.django_db
def test_the_day_before_the_eighteenth_birthday_is_refused_and_the_day_itself_joins(
    client, invited, code_sent
):
    response = post(client, invited, years_ago(18, extra_days=1))
    assert response.status_code == 200 and not User.objects.filter(email=invited).exists()
    assert post(client, invited, years_ago(18))["Location"].endswith("/accounts/confirm-email/")


@pytest.mark.django_db
def test_the_passkey_sign_up_refuses_under_18_too(client, invited):
    response = post(client, invited, years_ago(17), path=PASSKEY_JOIN)
    assert response.status_code == 200 and not User.objects.filter(email=invited).exists()


@pytest.mark.django_db
def test_an_adult_still_needs_the_tick(client, invited):
    response = post(client, invited, years_ago(30), tick=False)
    assert response.status_code == 200
    assert errors_of(response).count("Better Volunteer is for people aged 18 and over.") == 1
    assert not User.objects.filter(email=invited).exists()


# --- A missing, partial or impossible date ----------------------------------------------------------


@pytest.mark.django_db
def test_a_missing_date_is_asked_for(client, invited):
    response = client.post(JOIN, {"email": invited, "door": "member", "confirm_age": "on"})
    assert response.status_code == 200
    assert "Enter your date of birth." in errors_of(response)
    assert not User.objects.filter(email=invited).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("day", "month", "year"),
    [
        (31, 2, 1990),  # no such day
        (1, 13, 1990),  # no such month
        (0, 5, 1990),
        (1, 1, 90),  # a two digit year
        ("x", 1, 1990),
        (1, 1, 1800),  # too old to be real
        (5, "", 1990),  # one box left empty
    ],
)
def test_an_impossible_date_is_refused_in_plain_words(client, invited, day, month, year):
    response = client.post(
        JOIN, {"email": invited, "door": "member", "confirm_age": "on", **boxes(day, month, year)}
    )
    assert response.status_code == 200
    assert "Enter a real date: the day, the month and a four digit year." in errors_of(response)
    assert not User.objects.filter(email=invited).exists()


@pytest.mark.django_db
def test_a_date_in_the_future_is_refused(client, invited):
    future = date.fromordinal(markets.today(markets.DEFAULT_MARKET).toordinal() + 400)
    response = post(client, invited, future)
    assert "A date of birth cannot be in the future." in errors_of(response)


# --- Switch ON: the 16 and 17 path exists only here ----------------------------------------------------


@pytest.mark.django_db
def test_a_seventeen_year_old_joins_without_the_tick_only_with_the_switch_on(
    client, invited, code_sent, teens_on
):
    html = client.get(JOIN).content.decode()
    assert not re.search(r'<input[^>]*name="confirm_age"[^>]*required', html)
    response = post(client, invited, years_ago(17), tick=False)
    assert response["Location"].endswith("/accounts/confirm-email/")
    client.post(response["Location"], {"code": code_sent()})
    user = User.objects.get(email=invited)
    assert user.birth_date == years_ago(17)
    assert user.adult_confirmed_at is None  # no adult confirmation was given, so none is recorded
    assert age.is_minor(user) is True
    assert minors.is_minor(user) is True  # the feature rules read the same age


@pytest.mark.django_db
def test_with_the_switch_on_under_16_is_still_refused_in_words_that_name_the_age(
    client, invited, teens_on
):
    response = post(client, invited, years_ago(15), tick=False)
    assert "Better Volunteer is for people aged 16 and over." in errors_of(response)
    assert not User.objects.filter(email=invited).exists()


@pytest.mark.django_db
def test_with_the_switch_on_an_adult_still_needs_the_tick(client, invited, teens_on):
    response = post(client, invited, years_ago(30), tick=False)
    assert errors_of(response).count("Better Volunteer is for people aged 18 and over.") == 1
    assert not User.objects.filter(email=invited).exists()


def test_age_is_counted_in_whole_years_from_the_birthday():
    assert age.age_on(date(2008, 12, 10), date(2026, 12, 9)) == 17
    assert age.age_on(date(2008, 12, 10), date(2026, 12, 10)) == 18
    assert age.age_on(date(2008, 2, 29), date(2026, 2, 28)) == 17  # a leap day counts from 1 March
    assert age.age_on(date(2008, 2, 29), date(2026, 3, 1)) == 18
    assert age.problem(date(2008, 12, 11), date(2026, 12, 10)) == "too_young"
    assert age.problem(date(2008, 12, 10), date(2026, 12, 10)) is None
    assert age.problem(date(2026, 12, 11), date(2026, 12, 10)) == "future"
    assert age.problem(date(1890, 1, 1), date(2026, 12, 10)) == "implausible"


# --- Accounts from before the date --------------------------------------------------------------------


@pytest.mark.django_db
def test_an_account_without_a_date_still_signs_in_and_is_an_adult(client, member, code_sent):
    assert member.birth_date is None
    response = client.post("/en/login/", {"email": member.email})
    client.post(response["Location"], {"code": code_sent()})
    assert client.get("/en/home/").status_code == 200
    assert age.is_minor(member) is False
    assert minors.is_minor(member) is False

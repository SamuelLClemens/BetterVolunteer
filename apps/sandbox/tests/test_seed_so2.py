"""The SO2 seed (recaps, kudos, day chat, following and the calm list): the made-up data holds what `docs/TESTING.md` promises, the two chats stand in the states the test list names (read only and open, seeded with every switch ON as the sandbox forces them), each new person has three hours and nobody who existed before gets one, the seed makes no notice and no extra recap although its check-outs are saved with recaps on, it is safe to run twice, and the Clock's lines do not change."""

import ast
from dataclasses import replace
from io import StringIO
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db.models import Sum

from apps.belonging import calm, chat, config, follows, people
from apps.belonging.models import ChatMessage, DayOutcome, Kudos, OrgFollow, Recap
from apps.benefits import config as benefits
from apps.events.models import Event
from apps.hours.models import HourEntry
from apps.notify.models import Notice
from apps.sandbox.people import BY_KEY, PEOPLE

pytestmark = pytest.mark.django_db
NEW = ("remy", "ines", "omar")
DAYS = ("Evening coat sort", "Pantry open house")


@pytest.fixture
def forced(monkeypatch):
    """Every switch as the sandbox forces them ON (the test settings read the data file unforced); listed first in a test so that the seed runs with them on."""
    for name in (
        "recaps_enabled",
        "kudos_enabled",
        "chat_enabled",
        "follows_enabled",
        "going_enabled",
        "calm_enabled",
    ):
        monkeypatch.setattr(config, name, lambda: True)


def person(key):
    return get_user_model().objects.get(email=BY_KEY[key].email)


def day(title):
    return Event.objects.get(title=title)


def test_the_new_people_are_a_test_person_and_two_supporting_cast():
    assert "remy" in {one.key for one in PEOPLE}
    assert {"ines", "omar"} <= set(BY_KEY) and not {"ines", "omar"} & {one.key for one in PEOPLE}


def test_the_finished_day_holds_the_recap_the_number_and_a_read_only_chat(forced, seeded):
    done = day("Evening coat sort")
    assert chat.window(done).state == chat.READ_ONLY
    assert ChatMessage.objects.filter(event=done).count() == 3
    assert (DayOutcome.objects.get(event=done).count, DayOutcome.objects.get(event=done).what) == (
        46,
        "coats sorted",
    )
    assert Recap.objects.filter(event=done).count() == 3
    assert sorted(Kudos.objects.filter(receiver=person("remy")).values_list("kind", flat=True)) == [
        "teammate",
        "thanks",
    ]
    shared = {row.user_id: row.shared_with for row in Recap.objects.filter(event=done)}
    assert shared[person("ines").pk] == "connections"
    assert shared[person("remy").pk] == shared[person("omar").pk] == "only_me"


def test_the_running_day_has_an_open_chat_and_the_three_signed_up(forced, seeded):
    running = day("Pantry open house")
    assert chat.window(running).state == chat.OPEN
    assert ChatMessage.objects.filter(event=running).count() == 2
    assert {row.user.email for row in running.signups.select_related("user")} == {
        BY_KEY[key].email for key in NEW
    }
    here = (
        running.checkins.get()
    )  # Remy checked in without location 40 minutes ago and has not checked out
    assert (
        here.user == person("remy")
        and here.is_open
        and not Recap.objects.filter(event=running).exists()
    )


def test_remy_met_the_others_and_follows_the_pantry(forced, seeded):
    cards = people.met_on(person("remy"), day("Evening coat sort"))
    assert sorted(card.name for card in cards) == ["Ines Ortiz", "Omar Haddad"]
    assert OrgFollow.objects.filter(
        user=person("remy"), org__name="Brooklyn Neighbors Pantry"
    ).exists()


def test_going_shows_after_remy_chooses_it(forced, seeded):
    running = day("Pantry open house")
    assert follows.going_count(person("remy"), running) == 0
    follows.set_going(person("remy"), True)
    assert follows.going_count(person("remy"), running) == 2


def test_the_calm_list_of_remy_holds_each_kind_of_item_and_ends(forced, seeded, web):
    page = calm.build(person("remy"), "US")
    text = " ".join(entry.text for entry in page.entries)
    for words in (
        "Evening coat sort",
        "Ines Ortiz volunteered with Brooklyn Neighbors Pantry",
        "reports: 46 coats sorted",
        "posted a volunteer day: Pantry open house",
    ):
        assert words in text
    web.force_login(person("remy"))
    html = web.get("/en/calm/").content.decode()
    assert html.rstrip().endswith("</html>") and "You are caught up" in html


def test_each_new_person_has_three_hours_and_nobody_else_got_any(forced, seeded):
    emails = [BY_KEY[key].email for key in NEW]
    for key in NEW:
        total = HourEntry.objects.filter(user=person(key), status="verified").aggregate(
            minutes=Sum("minutes")
        )["minutes"]
        assert total == 180  # under the eight hours that make a member Active
    on_these_days = HourEntry.objects.filter(event__title__in=DAYS)
    assert on_these_days.count() == 3 and not on_these_days.exclude(user__email__in=emails).exists()


def test_the_seed_makes_no_notice_and_no_recap_beyond_its_own(forced, seeded):
    assert not Notice.objects.filter(kind="recap_ready").exists()  # its check-outs are 27 hours old
    assert Recap.objects.count() == 3


def test_the_seed_is_safe_to_run_twice(forced, seeded):
    counts = (Recap.objects.count(), ChatMessage.objects.count(), HourEntry.objects.count())
    notices = Notice.objects.count()
    call_command("seed_sandbox", verbosity=0)
    assert (Recap.objects.count(), ChatMessage.objects.count(), HourEntry.objects.count()) == counts
    assert Notice.objects.count() == notices


def test_the_seed_does_not_touch_the_benefit_engine_and_the_clock_lines_stay(
    forced, db, sandbox, monkeypatch
):
    source = (Path(__file__).parent.parent / "seeds" / "s78_belonging.py").read_text(
        encoding="utf-8"
    )
    imported = {
        node.module for node in ast.walk(ast.parse(source)) if isinstance(node, ast.ImportFrom)
    }
    engine = ("apps.benefits", "apps.levels", "apps.rewards", "apps.quests")
    assert not [name for name in imported if name and name.startswith(engine)]
    base = benefits.settings()  # the real sandbox forces both switches ON before it seeds; so do we
    monkeypatch.setattr(
        benefits, "settings", lambda: replace(base, enabled=True, pool_enabled=True)
    )
    call_command("seed_sandbox", verbosity=0)
    out = StringIO()
    call_command("allocate_benefits", stdout=out)  # the Clock lines of docs/TESTING.md, step 4
    assert "Expired 0, returned 0, released 4, held 6." in out.getvalue()
    assert "Ledger replay matches every offer." in out.getvalue()

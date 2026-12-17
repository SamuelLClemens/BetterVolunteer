"""BV-UI5: the day page in the new look: a summary card with one filled action, the details as a fact list, an organisation link of full tap size, no other country named."""

import re
from datetime import timedelta
from pathlib import Path

from django.urls import reverse
from django.utils import timezone

from apps.events import services
from apps.events.models import SignUp

from .conftest import detail_url, make_day

CSS = (Path(__file__).resolve().parents[1] / "static" / "events" / "events.css").read_text()


def head(html):
    """The summary card: from the day head to the first section after it."""
    return html.split('<section class="day-head"')[1].split("</section>")[0]


def page(client, day):
    return client.get(detail_url(day)).content.decode()


def test_head_has_org_link_title_and_a_date_block(client, day):
    top = head(page(client, day))
    assert 'class="org-line"' in top and 'class="date-block"' in top
    assert 'class="day-summary"' in top and "Pantry shift" in top


def test_signed_out_has_exactly_one_filled_action(client, day):
    top = head(page(client, day))
    assert top.count("btn-primary") == 1 and "Log in to join" in top


def test_signed_in_before_joining_has_one_filled_action(client, day, volunteer):
    client.force_login(volunteer)
    top = head(page(client, day))
    assert top.count("btn-primary") == 1 and "Join this volunteer day" in top


def test_signed_in_after_joining_has_one_filled_action(client, day, volunteer):
    client.force_login(volunteer)
    services.join(volunteer, day)
    top = head(page(client, day))
    assert top.count("btn-primary") == 1 and "Add to my calendar" in top


def test_a_full_day_says_full_and_offers_only_the_waiting_list(
    client, org, volunteer, second_volunteer
):
    full = make_day(org, capacity=1)
    SignUp.objects.create(event=full, user=second_volunteer)
    client.force_login(volunteer)
    top = head(page(client, full))
    assert top.count("btn-primary") == 1 and "Join the waiting list" in top
    assert "This volunteer day is full." in top
    assert 'class="mark' not in top


def test_a_past_day_says_it_has_ended_and_has_no_action(client, org):
    past = make_day(org, starts_at=timezone.now() - timedelta(days=3))
    top = head(page(client, past))
    assert top.count("btn-primary") == 0 and "This volunteer day has ended." in top


def test_a_cancelled_day_says_so(client, org):
    gone = make_day(org, status="cancelled")
    top = head(page(client, gone))
    assert "This volunteer day was cancelled." in top and top.count("btn-primary") == 0


def test_details_are_the_shared_fact_list(client, day):
    html = page(client, day)
    assert 'class="fact-list"' in html and "day-facts" not in html
    assert html.count('class="fact-row"') >= 3
    for label in ("When", "Where", "Places"):
        assert f"<dt>{label}</dt>" in html


def test_links_in_the_page_are_full_size_targets():
    assert re.search(r"\.org-line \{[^}]*min-block-size: var\(--tap\)", CSS)
    assert re.search(r"\.fact-link \{[^}]*min-block-size: var\(--tap\)", CSS)
    assert re.search(r"\.crew-panel \.crew-note a \{[^}]*min-block-size: var\(--tap\)", CSS)


def test_css_has_logical_properties_only_and_tokens_for_sizes():
    for physical in (
        "margin-left",
        "margin-right",
        "padding-left",
        "padding-right",
        "text-align: left",
    ):
        assert physical not in CSS
    assert (
        "font-size: 1" not in CSS
        and "--fs-" not in CSS.split("/* The day page")[1].split(".day-body {")[0]
    )


def test_no_inline_style_or_script_in_the_head(client, day):
    top = head(page(client, day))
    assert "style=" not in top and "<script" not in top


def test_page_names_no_other_country(client, day):
    html = page(client, day)
    assert "Israel" not in html.split('<section class="day-head"')[1].split("</main>")[0]


def test_hebrew_page_keeps_the_same_parts(client, day):
    html = client.get(
        reverse("events:detail", kwargs={"pk": day.pk}).replace("/en/", "/he/")
    ).content.decode()
    assert 'dir="rtl"' in html and 'class="day-summary"' in html and 'class="fact-list"' in html


def test_day_with_roles_gives_a_visitor_log_in_at_the_top_and_a_member_choose_a_role(
    client, day, volunteer
):
    """BV-FIND2: the top button of a day with roles says what it does; a visitor is not sent down the page first."""
    from apps.events.models import Role

    Role.objects.create(event=day, name="Helper")
    top = head(page(client, day))
    assert "Log in to join" in top and "Choose a role" not in top
    client.force_login(volunteer)
    top = head(page(client, day))
    assert 'href="#roles"' in top and "Choose a role" in top

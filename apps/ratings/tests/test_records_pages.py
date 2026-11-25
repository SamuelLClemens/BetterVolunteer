"""RT1 pages: the nonprofit's team page and the rate and flag forms, and the volunteer's page. Who will see a record is said before anything is saved, every page is a 404 while the switch is off, and the volunteer reads, answers and asks for a review."""

import pytest
from django.urls import reverse
from django.utils import translation

from apps.hours.tests.conftest import member_of
from apps.notify import services as notices
from apps.notify.kinds import RECORD_ABOUT_YOU
from apps.notify.models import Notice
from apps.ratings import answering, recording
from apps.ratings.models import VolunteerRecord

from .conftest import GOOD, SENTENCE, make_record

pytestmark = pytest.mark.django_db
TAB = "Ratings and red flags"
WHO_SEES = (
    "The volunteer. They read it first",
    "The owners, admins and coordinators of your nonprofit",
    "Better Volunteer staff, only if the volunteer asks them to review it",
    "Nobody else: not other nonprofits, not businesses or employers, not other members, and never the public",
)


def url(name, org=None, **kwargs):
    return reverse(f"ratings:{name}", kwargs={"org": org.slug, **kwargs} if org else kwargs)


def text_of(client, address):
    response = client.get(address)
    assert response.status_code == 200, address
    return response.content.decode()


def test_every_page_is_a_404_while_the_switch_is_off(client, served, org, coordinator, volunteer):
    record = make_record(org, volunteer, coordinator)
    client.force_login(coordinator)
    uid = {"user_id": volunteer.pk}
    for name, kwargs in (
        ("records", {}),
        ("rate_volunteer", uid),
        ("flag_volunteer", uid),
        ("edit_flag", {"pk": record.pk}),
    ):
        assert client.get(url(name, org, **kwargs)).status_code == 404, name
    assert client.post(url("withdraw_record", org, pk=record.pk)).status_code == 404
    client.force_login(volunteer)
    assert client.get(url("about_me")).status_code == 404
    for name in ("record_reply", "record_appeal"):
        assert client.post(url(name, pk=record.pk), {"reply": "x"}).status_code == 404
    record.refresh_from_db()
    assert (record.reply, record.appealed_at) == ("", None)


def test_the_tab_shows_to_owners_admins_and_coordinators_only(
    client, rt_on, served, org, owner, admin_user, coordinator, staff_user
):
    address = url("volunteers", org)  # the Endorsements page carries the tabs
    for person in (owner, admin_user, coordinator):
        client.force_login(person)
        assert TAB in text_of(client, address)
    client.force_login(staff_user)
    assert TAB not in text_of(client, address)


def test_the_tab_and_the_link_are_gone_while_the_switch_is_off(
    client, served, org, coordinator, volunteer
):
    client.force_login(coordinator)
    assert TAB not in text_of(client, url("volunteers", org))
    client.force_login(volunteer)
    assert "From nonprofits" not in text_of(client, url("mine"))


def test_the_feedback_page_links_to_the_volunteers_page_while_the_switch_is_on(
    client, rt_on, served, volunteer
):
    client.force_login(volunteer)
    assert url("about_me") in text_of(client, url("mine"))


def test_the_forms_say_who_will_see_it_before_anything_is_saved(
    client, rt_on, served, org, coordinator, volunteer
):
    record = make_record(org, volunteer, coordinator)
    client.force_login(coordinator)
    uid = {"user_id": volunteer.pk}
    for name, kwargs in (
        ("rate_volunteer", uid),
        ("flag_volunteer", uid),
        ("edit_flag", {"pk": record.pk}),
    ):
        text = text_of(client, url(name, org, **kwargs))
        for line in WHO_SEES:
            assert line in text, (name, line)
    flag_form = text_of(client, url("flag_volunteer", org, **uid))
    assert "disappears by itself 24 months after it is posted" in flag_form
    assert "report it to the police now" in flag_form


def test_the_team_page_lists_what_was_recorded_and_the_volunteers(
    client, rt_on, zebra, served, org, coordinator, volunteer
):
    make_record(org, volunteer, coordinator, reason="lateness", reply=SENTENCE)
    make_record(org, volunteer, coordinator, kind="rating")
    client.force_login(coordinator)
    text = text_of(client, url("records", org))
    for words in ("Zebra lateness", SENTENCE, "Overall 4.5 out of 5", "Vera"):
        assert words in text, words
    assert url("rate_volunteer", org, user_id=volunteer.pk) in text
    assert url("flag_volunteer", org, user_id=volunteer.pk) in text


def test_a_coordinator_rates_through_the_page(client, rt_on, served, org, coordinator, volunteer):
    client.force_login(coordinator)
    response = client.post(
        url("rate_volunteer", org, user_id=volunteer.pk), {key: "5" for key in GOOD}
    )
    assert response.status_code == 302 and response["Location"] == url("records", org)
    assert VolunteerRecord.objects.get().scores == {key: 5 for key in GOOD}
    assert Notice.objects.filter(user=volunteer, kind=RECORD_ABOUT_YOU).count() == 1


def test_the_rating_page_refuses_too_few_marks_and_saves_nothing(
    client, rt_on, served, org, coordinator, volunteer
):
    client.force_login(coordinator)
    few = {key: "5" for key in list(GOOD)[:5]}
    response = client.post(url("rate_volunteer", org, user_id=volunteer.pk), few)
    assert response.status_code == 200
    assert "Rate at least 6 of the 10 categories." in response.content.decode()
    assert not VolunteerRecord.objects.exists()


def test_a_coordinator_raises_changes_and_takes_back_a_flag_through_the_pages(
    client, rt_on, served, org, coordinator, volunteer
):
    client.force_login(coordinator)
    done = client.post(url("flag_volunteer", org, user_id=volunteer.pk), {"reason": "lateness"})
    assert done.status_code == 302
    flag = VolunteerRecord.objects.get()
    assert flag.reason == "lateness"
    client.post(url("edit_flag", org, pk=flag.pk), {"reason": "no_show"})
    flag.refresh_from_db()
    assert flag.reason == "no_show" and flag.edited_at is not None
    client.post(url("withdraw_record", org, pk=flag.pk))
    assert not VolunteerRecord.objects.exists()


def test_the_flag_page_refuses_a_reason_that_is_not_on_the_list(
    client, rt_on, served, org, coordinator, volunteer
):
    client.force_login(coordinator)
    response = client.post(url("flag_volunteer", org, user_id=volunteer.pk), {"reason": "nonsense"})
    assert response.status_code == 200 and not VolunteerRecord.objects.exists()


def test_a_person_who_is_not_on_the_volunteer_list_is_a_404_on_the_forms(
    client, rt_on, served, org, coordinator, second_volunteer
):
    client.force_login(coordinator)
    for name in ("rate_volunteer", "flag_volunteer"):
        assert client.get(url(name, org, user_id=second_volunteer.pk)).status_code == 404


def test_the_volunteer_reads_answers_and_asks_for_a_review(
    client, rt_on, zebra, served, org, coordinator, volunteer
):
    record = make_record(org, volunteer, coordinator, reason="harassment")
    client.force_login(volunteer)
    page = client.get(url("about_me"))
    text = page.content.decode()
    assert "City Shelter" in text and "Zebra harassment" in text and "disappears on" in text
    assert "no-store" in page["Cache-Control"]
    assert client.post(url("record_reply", pk=record.pk), {"reply": SENTENCE}).status_code == 302
    record.refresh_from_db()
    assert record.reply == SENTENCE
    assert SENTENCE in text_of(client, url("about_me"))
    client.post(url("record_appeal", pk=record.pk))
    record.refresh_from_db()
    assert record.appealed_at is not None
    assert "Staff are reviewing this" in text_of(client, url("about_me"))
    client.force_login(coordinator)  # the team reads the answer and sees the request
    seen = text_of(client, url("records", org))
    assert SENTENCE in seen and "asked Better Volunteer staff to review" in seen


def test_an_answer_over_the_limit_is_refused_with_a_message(
    client, rt_on, served, org, coordinator, volunteer
):
    record = make_record(org, volunteer, coordinator)
    client.force_login(volunteer)
    response = client.post(url("record_reply", pk=record.pk), {"reply": "x" * 601}, follow=True)
    assert "characters or fewer" in response.content.decode()
    record.refresh_from_db()
    assert record.reply == ""


def test_the_volunteer_reads_what_staff_decided(
    client, rt_on, zebra, served, org, coordinator, volunteer, django_user_model
):
    staff = django_user_model.objects.create_user("sol@example.com", is_staff=True)
    kept = make_record(org, volunteer, coordinator, reason="lateness")
    gone = make_record(org, volunteer, coordinator, reason="no_show")
    for record in (kept, gone):
        answering.appeal(volunteer, record)
    answering.decide(staff, kept, "upheld", "The dates match the sign-in sheet.")
    answering.decide(staff, gone, "removed", "One late day is not a pattern.")
    client.force_login(volunteer)
    text = text_of(client, url("about_me"))
    assert (
        "Staff reviewed this and kept it." in text and "The dates match the sign-in sheet." in text
    )
    assert "Removed after your request" in text and "One late day is not a pattern." in text
    assert "Zebra no_show" not in text  # a removed record's words are not shown again


def test_the_notice_names_neither_the_nonprofit_nor_the_reason(
    rt_on, served, org, coordinator, volunteer
):
    recording.flag(member_of(org, coordinator), volunteer, "harassment")
    notice = Notice.objects.get(user=volunteer, kind=RECORD_ABOUT_YOU)
    shown = notices.show(notice)
    assert shown.title == "A nonprofit recorded something about you"
    assert shown.url == url("about_me")
    words = f"{shown.title} {shown.body} {notice.facts}"
    assert org.name not in words and "arass" not in words


def test_the_volunteers_page_renders_in_another_language(
    client, rt_on, served, org, coordinator, volunteer
):
    make_record(org, volunteer, coordinator)
    client.force_login(volunteer)
    with translation.override("he"):
        address = url("about_me")
    assert address.startswith("/he/") and client.get(address).status_code == 200

"""Page tests: who may read, write and answer on every ratings page (a visitor, an outsider, each team role, the owner), the flows end to end, and what a profile shows."""

import re

from django.urls import reverse

from apps.accounts import services as accounts
from apps.profiles import services as profiles
from apps.ratings import endorse, services
from apps.ratings.models import Endorsement, Review

from .conftest import member_of, verified


def url(name, org=None, **kwargs):
    return reverse(f"ratings:{name}", kwargs={"org": org.slug, **kwargs} if org else kwargs)


# --- Reading reviews ---------------------------------------------------------------------------


def test_anyone_reads_reviews_and_the_nonprofit_page_shows_them(client, org, volunteer, served):
    services.save_review(volunteer, org, 5, "Warm welcome", {"safety": 4})
    page = client.get(url("reviews", org)).content.decode()
    assert "Warm welcome" in page and "Verified volunteer" in page and "Vera" in page
    assert "vera@example.com" not in page
    assert "Reply from" not in page
    assert (
        "Warm welcome"
        in client.get(reverse("orgs:page", kwargs={"org": org.slug})).content.decode()
    )


def test_hidden_reviews_and_unapproved_or_business_pages_show_nothing(
    client, org, volunteer, served, other_org, pending_org
):
    review = services.save_review(volunteer, org, 1, "Rude staff")
    Review.objects.filter(pk=review.pk).update(status="hidden")
    assert "Rude staff" not in client.get(url("reviews", org)).content.decode()
    assert client.get(url("reviews", other_org)).status_code == 404  # a business
    assert client.get(url("reviews", pending_org)).status_code == 404  # not approved


def test_a_review_is_plain_text(client, org, volunteer, served):
    services.save_review(volunteer, org, 5, "<script>alert(1)</script>")
    assert "<script>alert(1)" not in client.get(url("reviews", org)).content.decode()


# --- Writing ------------------------------------------------------------------------------------


def test_writing_needs_an_account_then_verified_hours(client, org, stranger, volunteer, served):
    assert client.get(url("write", org)).status_code == 302  # to log in
    client.force_login(stranger)
    page = client.get(url("write", org)).content.decode()
    assert "cannot review this nonprofit yet" in page and 'name="stars"' not in page
    client.post(url("write", org), {"stars": "5"})
    assert not Review.objects.exists()

    client.force_login(volunteer)
    page = client.get(url("write", org)).content.decode()
    assert 'name="stars"' in page and "Rate the people who verified your hours" in page
    response = client.post(url("write", org), {"stars": "4", "body": "Great", "safety": "5"})
    assert response.status_code == 302
    review = Review.objects.get()
    assert (review.stars, review.body, review.safety, review.impact) == (4, "Great", 5, None)
    assert re.search(r'value="4"[^>]*checked', client.get(url("write", org)).content.decode())


def test_links_and_missing_stars_are_explained_in_place(client, org, volunteer, served):
    client.force_login(volunteer)
    page = client.post(
        url("write", org), {"stars": "5", "body": "see https://spam.example"}
    ).content.decode()
    assert "Reviews are plain text." in page
    assert (
        "This field is required" in client.post(url("write", org), {"body": "x"}).content.decode()
    )
    assert not Review.objects.exists()


def test_the_team_cannot_review_its_own_nonprofit(client, org, owner, coordinator, served):
    verified(owner, org, coordinator)  # even with verified hours of their own
    client.force_login(owner)
    assert "team" in client.get(url("write", org)).content.decode()
    client.post(url("write", org), {"stars": "5"})
    assert not Review.objects.exists()


def test_withdrawing_is_a_post_and_removes_the_review(client, org, volunteer, served):
    services.save_review(volunteer, org, 3)
    client.force_login(volunteer)
    assert client.get(url("delete", org)).status_code == 405
    client.post(url("delete", org))
    assert not Review.objects.exists()


def test_reports_need_an_account_and_never_hide(client, org, volunteer, served, stranger):
    review = services.save_review(volunteer, org, 1, "Awful")
    target = url("report", org, pk=review.pk)
    assert client.post(target, {"reason": "abusive"}).status_code == 302  # to log in
    assert not review.reports.exists()
    client.force_login(stranger)
    assert "Report this review" in client.get(url("reviews", org)).content.decode()
    client.post(target, {"reason": "abusive", "note": "Insult"})
    review.refresh_from_db()
    assert review.reports.count() == 1 and review.is_published


# --- Private ratings of coordinators -------------------------------------------------------------


def test_a_volunteer_rates_a_coordinator_privately(client, org, volunteer, served, coordinator):
    client.force_login(volunteer)
    page = client.get(url("write", org)).content.decode()
    assert "Cora" in page
    client.post(url("rate", org), {"coordinator": coordinator.pk, "approve": "1", "note": "Kind"})
    assert services.my_ratings(volunteer, org)[coordinator.pk].approve is True
    assert "Kind" not in client.get(url("reviews", org)).content.decode()
    client.post(url("rate", org), {"coordinator": coordinator.pk})  # no choice: nothing changes
    assert services.my_ratings(volunteer, org)[coordinator.pk].approve is True


def test_the_team_pages_belong_to_the_team_and_notes_carry_no_names(
    client, org, volunteer, served, coordinator, owner, staff_user, stranger, rival
):
    services.rate_coordinator(volunteer, org, coordinator.pk, False, "Slow to reply")
    page_url = url("feedback", org)
    assert client.get(page_url).status_code == 302  # a visitor logs in
    for outsider in (stranger, rival.memberships.first().user):
        client.force_login(outsider)
        assert client.get(page_url).status_code == 404
    client.force_login(owner)
    page = client.get(page_url).content.decode()
    assert "Slow to reply" in page and "Cora" in page and "Vera" not in page
    client.force_login(coordinator)
    page = client.get(page_url).content.decode()
    assert "Slow to reply" in page and "about you only" in page
    client.force_login(staff_user)
    page = client.get(page_url).content.decode()
    assert "Slow to reply" not in page and "Only owners, admins and coordinators can read" in page


def test_replying_is_for_owners_and_admins_and_once(
    client, org, volunteer, served, owner, coordinator
):
    review = services.save_review(volunteer, org, 3, "Fine")
    target = url("reply", org, pk=review.pk)
    client.force_login(coordinator)
    client.post(target, {"reply": "Thanks"})
    review.refresh_from_db()
    assert review.reply == ""
    client.force_login(owner)
    client.post(target, {"reply": "Thank you for helping"})
    client.post(target, {"reply": "A second try"})
    review.refresh_from_db()
    assert review.reply == "Thank you for helping"
    assert "Reply from City Shelter" in client.get(url("reviews", org)).content.decode()


# --- Endorsements ---------------------------------------------------------------------------------


def test_the_whole_endorsement_flow_and_what_a_profile_shows(
    client, org, volunteer, served, coordinator, staff_user, stranger
):
    people = url("volunteers", org)
    client.force_login(stranger)
    assert client.get(people).status_code == 404
    client.force_login(staff_user)
    page = client.get(people).content.decode()
    assert "Vera" in page and "Only owners, admins and coordinators" in page
    assert (
        client.post(url("endorse", org, user_id=volunteer.pk), {"skills": ["reliable"]}).status_code
        == 403
    )

    client.force_login(coordinator)
    assert "Endorse" in client.get(people).content.decode()
    target = url("endorse", org, user_id=volunteer.pk)
    assert client.get(target).status_code == 200
    client.post(target, {"skills": ["reliable", "teamwork"], "recommendation": "Dependable."})
    endorsement = Endorsement.objects.get()
    assert endorsement.status == "pending"

    # nothing is public until Vera accepts, even with a public profile
    profiles.set_visibility(volunteer, "public")
    handle = profiles.profile_for(volunteer).handle
    profile_url = reverse("profiles:detail", kwargs={"handle": handle})
    assert "Dependable." not in client.get(profile_url).content.decode()

    client.force_login(volunteer)
    waiting = client.get(reverse("ratings:mine")).content.decode()
    assert "Dependable." in waiting and "Accept it for my profile" in waiting
    assert "Endorsements are waiting" in client.get(reverse("profiles:me")).content.decode()
    client.post(
        reverse("ratings:answer", kwargs={"pk": endorsement.pk}),
        {"action": "accept", "version": endorse.version_of(endorsement)},
    )
    shown = client.get(profile_url).content.decode()
    assert "Dependable." in shown and "Reliable" in shown and "Cora, Coordinator" in shown
    assert "City Shelter" not in shown  # the nonprofit is never named on a profile

    profiles.set_visibility(volunteer, "private")
    client.logout()
    assert client.get(profile_url).status_code == 404


def test_a_stale_accept_is_refused_and_only_the_volunteer_answers(
    client, org, volunteer, served, coordinator, stranger
):
    endorsement = endorse.endorse(member_of(org, coordinator), volunteer, ["reliable"], "One")
    seen = endorse.version_of(endorsement)
    endorse.endorse(member_of(org, coordinator), volunteer, ["reliable"], "Two")
    target = reverse("ratings:answer", kwargs={"pk": endorsement.pk})
    client.force_login(stranger)
    assert client.post(target, {"action": "accept", "version": seen}).status_code == 404
    client.force_login(volunteer)
    client.post(target, {"action": "accept", "version": seen})
    endorsement.refresh_from_db()
    assert endorsement.status == "pending"


def test_only_people_with_verified_hours_here_can_be_endorsed(
    client, org, coordinator, second_volunteer
):
    client.force_login(coordinator)
    assert client.get(url("endorse", org, user_id=second_volunteer.pk)).status_code == 404


def test_a_business_has_no_volunteer_pages(client, other_org, stranger):
    client.force_login(stranger)  # the owner of the business
    assert client.get(url("volunteers", other_org)).status_code == 404


def test_the_nonprofit_navigation_gains_a_volunteers_item(client, org, coordinator):
    client.force_login(coordinator)
    page = client.get(reverse("orgs:dashboard", kwargs={"org": org.slug})).content.decode()
    assert (
        reverse("volunteers:list", kwargs={"org": org.slug}) in page
    )  # NP2: the item opens the volunteer list


def test_my_reviews_page_lists_where_i_can_review(client, org, volunteer, served):
    client.force_login(volunteer)
    page = client.get(reverse("ratings:mine")).content.decode()
    assert "City Shelter" in page and "Write a review" in page
    assert reverse("ratings:mine") in client.get(reverse("home:index")).content.decode()


def test_my_data_export_holds_everything_i_wrote_and_was_given(org, volunteer, served, coordinator):
    services.save_review(volunteer, org, 5, "Lovely")
    services.rate_coordinator(volunteer, org, coordinator.pk, True, "Kind")
    endorse.endorse(member_of(org, coordinator), volunteer, ["reliable"], "Solid")
    data = accounts.export_data(volunteer)
    assert data["reviews"]["reviews"][0]["text"] == "Lovely"
    assert data["reviews"]["coordinator_ratings_given"][0]["note"] == "Kind"
    assert data["endorsements"]["about_me"][0]["recommendation"] == "Solid"
    assert (
        accounts.export_data(coordinator)["reviews"]["coordinator_ratings_received"][0]["note"]
        == "Kind"
    )


def test_deleting_an_account_removes_its_reviews_ratings_and_endorsements(
    org, volunteer, served, coordinator
):
    services.save_review(volunteer, org, 5)
    services.rate_coordinator(volunteer, org, coordinator.pk, True)
    endorse.endorse(member_of(org, coordinator), volunteer, ["reliable"])
    volunteer.delete()
    assert not Review.objects.exists() and not Endorsement.objects.exists()
    assert not coordinator.ratings_received.exists()


def test_the_pages_render_in_hebrew_right_to_left(client, org, volunteer, served, coordinator):
    services.save_review(volunteer, org, 4, "טוב")
    client.force_login(volunteer)
    for name in ("reviews", "write"):
        page = client.get(f"/he/o/{org.slug}/{'reviews' if name == 'reviews' else 'review'}/")
        assert page.status_code == 200 and 'dir="rtl"' in page.content.decode()
    assert client.get("/he/feedback/").status_code == 200

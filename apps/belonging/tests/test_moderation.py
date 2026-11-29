"""Staff and the data of this slice (SO2): the three decisions about a reported chat message (hide it, hide its author's sending everywhere, mark it reviewed) settle the open reports they cover and delete nothing; the admin offers them as actions with the reported text; a member's recaps, kudos, follows and going choice are not in the admin at all (Settings > Privacy promises our team does not see them); and "Download my data" holds the member's own part and no other person's name."""

import json

import pytest
from django.contrib.auth.models import Permission
from django.urls import reverse

from apps.accounts import services as accounts
from apps.belonging import moderation
from apps.belonging.models import ChatMessage, ChatReport, Kudos, OrgFollow, Recap
from apps.messaging import hiding

from .conftest import finish, join_day, make_user

pytestmark = pytest.mark.django_db


def staff_client(client, django_user_model, superuser=True):
    """A staff account signed in; unless `superuser`, it holds only the view permission on this slice's tables."""
    user = make_user(django_user_model, "stella")
    user.is_staff, user.is_superuser = True, superuser
    user.save(update_fields=["is_staff", "is_superuser"])
    if not superuser:
        views = Permission.objects.filter(
            content_type__app_label="belonging", codename__startswith="view_"
        )
        user.user_permissions.add(*views)
    client.force_login(user)
    return client


@pytest.fixture
def reported(chat_on, clock, day, volunteer, second_volunteer, third):
    """Vera's message, reported by Walt and by Xena."""
    join_day(day, volunteer, second_volunteer, third)
    message = ChatMessage.objects.create(event=day, author=volunteer, body="a rude thing")
    ChatReport.objects.create(reporter=second_volunteer, message=message, reason="unkind")
    ChatReport.objects.create(reporter=third, message=message, reason="unsafe")
    return message


def test_hiding_a_message_settles_every_open_report_about_it_and_deletes_nothing(
    reported, staff_user, second_volunteer
):
    moderation.hide_message(ChatReport.objects.first(), staff_user)
    reported.refresh_from_db()
    assert reported.hidden_at is not None and reported.hidden_by == staff_user
    assert set(ChatReport.objects.values_list("outcome", flat=True)) == {"hidden"}
    assert ChatMessage.objects.count() == 1 and ChatReport.objects.count() == 2


def test_hiding_the_author_holds_their_sending_everywhere(reported, staff_user, volunteer):
    assert moderation.hide_author(ChatReport.objects.first(), staff_user) is True
    assert hiding.is_hidden(volunteer)
    assert set(ChatReport.objects.values_list("outcome", flat=True)) == {"hidden"}


def test_marking_one_report_reviewed_leaves_the_others_open(reported, staff_user):
    first = ChatReport.objects.first()
    moderation.reviewed(first, staff_user)
    first.refresh_from_db()
    assert first.outcome == "reviewed" and first.settled_by == staff_user
    assert ChatReport.objects.filter(settled_at__isnull=True).count() == 1
    moderation.reviewed(first, staff_user)  # the first decision stands
    assert ChatReport.objects.filter(outcome="reviewed").count() == 1


def test_the_admin_lists_the_reports_with_the_text_and_takes_the_three_actions(
    client, django_user_model, reported, volunteer
):
    admin_client = staff_client(client, django_user_model)
    changelist = reverse("admin:belonging_chatreport_changelist")
    page = admin_client.get(changelist).content.decode()
    assert "a rude thing" in page and "unkind" in page
    ids = list(ChatReport.objects.values_list("pk", flat=True))
    admin_client.post(changelist, {"action": "mark_reviewed", "_selected_action": ids[:1]})
    assert ChatReport.objects.filter(outcome="reviewed").count() == 1
    admin_client.post(changelist, {"action": "hide_the_message", "_selected_action": ids})
    reported.refresh_from_db()
    assert reported.hidden_at is not None
    admin_client.post(changelist, {"action": "hide_the_authors_sending", "_selected_action": ids})
    assert hiding.is_hidden(volunteer)


def test_nothing_in_the_admin_can_be_added_or_deleted(client, django_user_model, reported):
    admin_client = staff_client(client, django_user_model)
    for name in ("chatreport", "dayoutcome"):
        assert admin_client.get(reverse(f"admin:belonging_{name}_add")).status_code == 403
    report = ChatReport.objects.first()
    assert (
        admin_client.get(reverse("admin:belonging_chatreport_delete", args=[report.pk])).status_code
        == 403
    )


def test_a_members_private_tables_are_not_in_the_admin(
    client, django_user_model, recaps_on, clock, day, volunteer, org
):
    from django.contrib import admin  # noqa: PLC0415

    from apps.belonging.models import ChatMessage, Kudos, OrgFollow, Preference  # noqa: PLC0415

    finish(volunteer, day)
    OrgFollow.objects.create(user=volunteer, org=org)
    for model in (Recap, Kudos, OrgFollow, Preference, ChatMessage):
        assert not admin.site.is_registered(model), model.__name__
    staff = staff_client(client, django_user_model)
    for name in ("recap", "kudos", "orgfollow", "preference", "chatmessage"):
        assert staff.get(f"/en/admin/belonging/{name}/").status_code == 404, name
    assert (
        staff.get(reverse("admin:belonging_dayoutcome_changelist")).status_code == 200
    )  # the team's public claim


def test_download_my_data_holds_the_members_own_part_and_no_other_persons_name(
    all_on, clock, day, volunteer, second_volunteer, org
):
    from .conftest import findable  # noqa: PLC0415

    for person in (volunteer, second_volunteer):
        finish(person, day)
    findable(volunteer, second_volunteer)
    Kudos.objects.create(giver=second_volunteer, receiver=volunteer, event=day, kind="teammate")
    Kudos.objects.create(giver=volunteer, receiver=second_volunteer, event=day, kind="thanks")
    OrgFollow.objects.create(user=volunteer, org=org)
    ChatMessage.objects.create(event=day, author=volunteer, body="from Vera")
    data = accounts.export_for(volunteer) if hasattr(accounts, "export_for") else None
    if data is None:
        from apps.belonging import export  # noqa: PLC0415

        data = {"belonging": export.export(volunteer)}
    mine = data["belonging"]
    assert [row["kind"] for row in mine["kudos_received"]] == ["Great teammate"]
    assert [row["kind"] for row in mine["kudos_given"]] == ["Thank you"]
    assert mine["following"][0]["nonprofit"] == org.name
    assert mine["chat_messages"][0]["text"] == "from Vera" and mine["recaps"][0]["day"] == day.title
    assert "Walt" not in json.dumps(mine) and "secret" not in json.dumps(mine).lower()


def test_staff_who_may_only_view_are_offered_no_action(client, django_user_model, reported):
    viewer = staff_client(client, django_user_model, superuser=False)
    changelist = reverse("admin:belonging_chatreport_changelist")
    assert viewer.get(changelist).status_code == 200
    ids = list(ChatReport.objects.values_list("pk", flat=True))
    viewer.post(changelist, {"action": "hide_the_message", "_selected_action": ids})
    reported.refresh_from_db()
    assert (
        reported.hidden_at is None
        and not ChatReport.objects.filter(settled_at__isnull=False).exists()
    )

"""A member's skills three ways on the profile (OP1): declared, endorsed (accepted only) and used (verified days on a role that asked for the skill)."""

from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from apps.events.models import Role, RoleSkill, SignUp
from apps.events.tests.conftest import make_day
from apps.hours.models import HourEntry
from apps.profiles import skilllist


def test_declaring_keeps_valid_skills_and_the_alert_choice(volunteer):
    skilllist.save(volunteer, ["driving", "driving", "not-a-skill", "first-aid"], True)
    assert skilllist.declared(volunteer) == ["driving", "first-aid"]
    assert skilllist.view(volunteer)["alerts"] is True
    skilllist.save(volunteer, [], True)
    assert (
        skilllist.declared(volunteer) == [] and skilllist.view(volunteer)["alerts"] is False
    )  # nothing to be told about


def test_used_skills_count_verified_days_only(org, volunteer):
    day = make_day(org, starts_at=timezone.now() - timedelta(days=5))
    role = Role.objects.create(event=day, name="Driver")
    RoleSkill.objects.create(role=role, skill="driving")
    RoleSkill.objects.create(role=role, skill="first-aid", required=False)
    SignUp.objects.create(event=day, user=volunteer, role=role)
    entry = HourEntry.objects.create(
        user=volunteer,
        org=org,
        event=day,
        worked_on=timezone.now().date(),
        minutes=60,
        status="pending",
    )
    assert skilllist.used(volunteer) == {}  # pending hours never count
    entry.status, entry.decided_at = "verified", timezone.now()
    entry.save()
    assert skilllist.used(volunteer) == {"driving": 1, "first-aid": 1}


def test_a_day_without_a_role_adds_no_used_skill(org, volunteer):
    day = make_day(org)
    SignUp.objects.create(event=day, user=volunteer)
    HourEntry.objects.create(
        user=volunteer, org=org, event=day, worked_on=timezone.now().date(), minutes=60,
        status="verified", decided_at=timezone.now(),
    )  # fmt: skip
    assert skilllist.used(volunteer) == {}


def test_the_owner_saves_skills_from_the_profile_and_a_visitor_cannot(client, volunteer):
    url = reverse("profiles:skills")
    assert client.post(url, {"skills": ["driving"]}).status_code == 302
    assert not skilllist.declared(volunteer)  # sent to log in, nothing saved
    client.force_login(volunteer)
    client.post(url, {"skills": ["driving"], "alerts": "1"})
    assert skilllist.declared(volunteer) == ["driving"]
    page = client.get(reverse("profiles:me")).content.decode()
    assert "Declared" in page and "Driving and delivery" in page and "Used on verified days" in page


def test_a_public_profile_shows_the_three_lists_and_a_private_one_nothing(client, volunteer):
    from apps.profiles import services

    skilllist.save(volunteer, ["driving"], False)
    profile = services.profile_for(volunteer)
    assert (
        client.get(reverse("profiles:detail", kwargs={"handle": profile.handle})).status_code == 404
    )
    services.set_visibility(volunteer, "public")
    page = client.get(
        reverse("profiles:detail", kwargs={"handle": profile.handle})
    ).content.decode()
    assert "Driving and delivery" in page and "Declare your skills" not in page

"""Free WhatsApp invitations (WA1): the address is correctly encoded and holds only the public page address (no name, email, code or phone number), nothing shows while the switch is off, and a day that is cancelled, over or not approved is never offered."""

from datetime import timedelta
from urllib.parse import parse_qs, unquote, urlparse

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.events.models import SignUp
from apps.social import waconfig
from apps.social.wa import address, day_invite, site_invite

from .conftest import make_day


@pytest.fixture
def wa_on(monkeypatch):
    monkeypatch.setattr(waconfig, "enabled", lambda: True)


def text_of(link):
    parts = urlparse(link)
    assert (parts.scheme, parts.netloc, parts.path) == ("https", "wa.me", "/")
    query = parse_qs(parts.query, keep_blank_values=True)
    assert list(query) == ["text"]  # no phone number, no other field
    return query["text"][0]


def test_the_switch_is_off_in_the_data_file():
    assert waconfig.enabled() is False


def test_address_encodes_everything_unsafe():
    link = address("A & B? 100% #1 + ü\nline: https://x.org/a?b=c")
    assert link.startswith("https://wa.me/?text=")
    body = link.split("?text=", 1)[1]
    assert not any(c in body for c in " &?#+\n:/=")
    assert unquote(body) == "A & B? 100% #1 + ü\nline: https://x.org/a?b=c"


def test_site_invite_holds_only_the_public_address(rf, volunteer):
    request = rf.get("/")
    request.user = volunteer
    invite = site_invite(request)
    text = text_of(invite["whatsapp"])
    assert text == invite["text"]
    assert invite["url"] in text and invite["url"] == "http://testserver" + reverse("pages:home")
    for private in (volunteer.email, volunteer.display_name or "@", volunteer.email.split("@")[0]):
        assert private not in invite["whatsapp"] and private not in text
    assert "?" not in invite["url"]  # no query: no code, no name


def test_day_invite_names_the_public_day_only(rf, org, volunteer):
    day = make_day(org, title="Pantry & Co: 50% off?")
    request = rf.get("/")
    request.user = volunteer
    invite = day_invite(request, day)
    text = text_of(invite["whatsapp"])
    assert "Pantry & Co: 50% off?" in text
    assert invite["url"] == "http://testserver" + day.get_absolute_url()
    assert volunteer.email not in invite["whatsapp"]
    assert "?" not in invite["url"]


def test_long_title_is_shortened(rf, org):
    day = make_day(org, title="x" * 110)
    request = rf.get("/")
    request.user = type("Anon", (), {"is_authenticated": False})()
    assert "x" * 81 not in text_of(day_invite(request, day)["whatsapp"])


def test_a_day_that_cannot_be_joined_is_not_offered(rf, org):
    request = rf.get("/")
    cancelled = make_day(org, status="cancelled")
    past = make_day(org, starts_at=timezone.now() - timedelta(days=5))
    assert day_invite(request, cancelled) is None
    assert day_invite(request, past) is None


def test_buttons_hidden_while_off_and_shown_while_on(client, org, volunteer, monkeypatch):
    day = make_day(org)
    client.force_login(volunteer)
    page = reverse("events:detail", kwargs={"pk": day.pk})
    assert "wa.me" not in client.get(page).content.decode()
    assert "wa.me" not in client.get(reverse("home:index")).content.decode()
    monkeypatch.setattr(waconfig, "enabled", lambda: True)
    body = client.get(page).content.decode()
    assert "Invite via WhatsApp" in body and "https://wa.me/?text=" in body
    home = client.get(reverse("home:index")).content.decode()
    assert "Invite via WhatsApp" in home and "https://wa.me/?text=" in home


def test_a_visitor_sees_the_day_button_on_a_public_day(client, org, wa_on):
    day = make_day(org)
    body = client.get(reverse("events:detail", kwargs={"pk": day.pk})).content.decode()
    assert "Invite via WhatsApp" in body


def test_no_button_on_an_ended_day(client, org, wa_on):
    day = make_day(org, starts_at=timezone.now() - timedelta(days=5))
    body = client.get(reverse("events:detail", kwargs={"pk": day.pk})).content.decode()
    assert "wa.me" not in body


def test_the_day_button_comes_after_the_facts_and_the_roles(client, org, wa_on):
    """BVA-06: a visitor deciding whether to join reads the details first; the invitation to a friend follows them, in the day's own column."""
    day = make_day(org)
    body = client.get(reverse("events:detail", kwargs={"pk": day.pk})).content.decode()
    assert body.index('id="details-title"') < body.index("wa-invite-day")
    assert 'class="section wa-invite day-body"' in body


def test_the_home_button_comes_after_now_and_next(client, volunteer, org, wa_on):
    SignUp.objects.create(event=make_day(org), user=volunteer)
    client.force_login(volunteer)
    body = client.get(reverse("home:index")).content.decode()
    assert body.index("Invite via WhatsApp") > body.index('id="next-title"')

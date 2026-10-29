"""Account rules tests: who may join, where people start, and that only the authenticator app is a second step after a code or link."""

import time

import pytest

from apps.accounts import services
from apps.accounts.adapter import AccountAdapter
from apps.accounts.models import Invitation, User
from apps.accounts.signals import SESSION_KEY


@pytest.mark.django_db
def test_invited_addresses_may_join_in_any_letter_case(invited):
    assert services.may_join("Ada@Example.com ")
    assert not services.may_join("stranger@example.com")


@pytest.mark.django_db
def test_invitations_are_stored_in_lower_case():
    assert Invitation.objects.create(email=" New@Example.COM ").email == "new@example.com"


@pytest.mark.django_db
def test_existing_accounts_follow_the_normal_flow_even_without_an_invitation(member):
    assert services.may_join(member.email)


@pytest.mark.django_db
def test_an_open_site_lets_everyone_join(settings):
    settings.INVITE_ONLY = False
    assert services.may_join("stranger@example.com")


@pytest.mark.django_db
def test_members_start_at_home_and_new_organizers_register_theirs_first():
    nonprofit = User.objects.create_user("np@example.com", start="nonprofit")
    assert services.start_url(nonprofit) == "/en/home/"  # until they have an organization
    assert services.after_join_url(nonprofit) == "/en/o/new/?kind=nonprofit"


def test_only_the_authenticator_app_is_a_second_step_after_an_emailed_code():
    stages = AccountAdapter().get_login_stages()
    assert (
        "allauth.mfa.stages.AuthenticateStage" not in stages
    )  # allauth's would also ask for a passkey
    assert "apps.accounts.stages.AuthenticateStage" in stages


@pytest.mark.django_db
def test_new_passkeys_are_named_in_order(member):
    from allauth.mfa.adapter import get_adapter
    from allauth.mfa.models import Authenticator

    adapter = get_adapter()
    assert adapter.generate_authenticator_name(member, Authenticator.Type.WEBAUTHN) == "Passkey 1"


def test_signed_in_recently_follows_the_window(rf, settings):
    settings.RECENT_SIGN_IN_SECONDS = 300
    request = rf.get("/")
    request.session = {}
    assert not services.signed_in_recently(request)  # no record counts as old
    request.session = {SESSION_KEY: time.time() - 10}
    assert services.signed_in_recently(request)
    request.session = {SESSION_KEY: time.time() - 301}
    assert not services.signed_in_recently(request)

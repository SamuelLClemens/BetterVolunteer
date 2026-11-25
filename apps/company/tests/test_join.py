"""Joining by work email: the link goes only to an address at a checked domain, the address is never kept, a link works for the account that asked, and one person has one team."""

import logging
import re
import time

import pytest
from django.conf import settings
from django.core import signing
from django.core.mail import EmailMessage

from apps.company import join
from apps.company.models import Employee, WorkDomain
from apps.orgs import services as orgs

pytestmark = pytest.mark.django_db
LINK = re.compile(r"/o/([^/]+)/join/([^/\s]+)/")


def token_in(message):
    return LINK.search(message.body).group(2)


def test_the_link_goes_to_the_typed_address_at_a_checked_domain(
    shop, domain, volunteer, english, mailoutbox
):
    join.ask(volunteer, shop, " Vera@Acme.example.com ")
    assert len(mailoutbox) == 1
    message = mailoutbox[0]
    assert message.to == ["vera@acme.example.com"]
    assert LINK.search(message.body).group(1) == shop.slug
    assert "We do not keep this address" in message.body
    assert "Corner Shop" in message.subject


def test_an_address_at_a_subdomain_is_accepted(shop, domain, volunteer, mailoutbox):
    join.ask(volunteer, shop, "vera@mail.acme.example.com")
    assert mailoutbox[0].to == ["vera@mail.acme.example.com"]


@pytest.mark.parametrize(
    "address", ["vera@gmail.com", "vera@evilacme.example.com", "vera@acme.example.com.evil.net"]
)
def test_an_address_at_another_domain_gets_no_link(shop, domain, volunteer, mailoutbox, address):
    with pytest.raises(orgs.RuleError):
        join.ask(volunteer, shop, address)
    assert mailoutbox == []


@pytest.mark.parametrize("address", ["", "not an address", "vera@", "@acme.example.com"])
def test_a_bad_address_gets_no_link(shop, domain, volunteer, mailoutbox, address):
    with pytest.raises(orgs.RuleError):
        join.ask(volunteer, shop, address)
    assert mailoutbox == []


def test_a_business_with_no_checked_domain_sends_nothing(shop, volunteer, mailoutbox):
    WorkDomain.objects.create(business=shop, domain="acme.example.com", checked=False)
    with pytest.raises(orgs.RuleError):
        join.ask(volunteer, shop, "vera@acme.example.com")
    assert mailoutbox == []


def test_confirming_makes_the_place_and_nothing_counts_yet(shop, domain, volunteer, mailoutbox):
    join.ask(volunteer, shop, "vera@acme.example.com")
    place = join.confirm(volunteer, shop, token_in(mailoutbox[0]))
    assert (place.business, place.member, place.counting_since) == (shop, volunteer, None)


def test_the_work_address_is_kept_nowhere(shop, domain, volunteer, mailoutbox):
    join.ask(volunteer, shop, "vera@acme.example.com")
    join.confirm(volunteer, shop, token_in(mailoutbox[0]))
    rows = list(Employee.objects.values()) + list(WorkDomain.objects.values())
    assert "vera@acme" not in str(rows)
    assert {f.name for f in Employee._meta.get_fields()} == {
        "id",
        "business",
        "member",
        "joined_at",
        "counting_since",
    }


def test_a_link_made_for_another_account_is_refused(
    shop, domain, volunteer, second_volunteer, mailoutbox
):
    join.ask(volunteer, shop, "vera@acme.example.com")
    with pytest.raises(orgs.RuleError):
        join.confirm(second_volunteer, shop, token_in(mailoutbox[0]))
    assert Employee.objects.count() == 0


def test_a_link_for_another_business_is_refused(shop, second_shop, domain, volunteer, mailoutbox):
    join.ask(volunteer, shop, "vera@acme.example.com")
    with pytest.raises(orgs.RuleError):
        join.confirm(volunteer, second_shop, token_in(mailoutbox[0]))


def test_a_damaged_or_old_link_is_refused(shop, domain, volunteer):
    with pytest.raises(orgs.RuleError):
        join.confirm(volunteer, shop, "not-a-token")

    class Aged(signing.TimestampSigner):
        def timestamp(self):
            return signing.b62_encode(int(time.time()) - 3 * 24 * 3600)

    payload = {"u": volunteer.pk, "b": shop.pk, "d": "acme.example.com"}
    old = Aged(key=settings.SECRET_KEY, salt=join.SALT).sign_object(payload)
    with pytest.raises(orgs.RuleError):
        join.confirm(volunteer, shop, old)
    assert Employee.objects.count() == 0


def test_a_domain_staff_unchecked_after_the_link_went_out_no_longer_lets_it_in(
    shop, domain, volunteer, mailoutbox
):
    join.ask(volunteer, shop, "vera@acme.example.com")
    WorkDomain.objects.update(checked=False)
    with pytest.raises(orgs.RuleError):
        join.confirm(volunteer, shop, token_in(mailoutbox[0]))


def test_one_person_has_one_team(shop, second_shop, domain, volunteer, mailoutbox):
    WorkDomain.objects.create(business=second_shop, domain="bakery.example.com", checked=True)
    join.ask(volunteer, shop, "vera@acme.example.com")
    join.confirm(volunteer, shop, token_in(mailoutbox[0]))
    with pytest.raises(orgs.RuleError):
        join.ask(volunteer, second_shop, "vera@bakery.example.com")
    assert len(mailoutbox) == 1
    assert Employee.objects.get().business == shop


def test_confirming_twice_changes_nothing(shop, domain, volunteer, mailoutbox):
    join.ask(volunteer, shop, "vera@acme.example.com")
    token = token_in(mailoutbox[0])
    first = join.confirm(volunteer, shop, token)
    second = join.confirm(volunteer, shop, token)
    assert first.pk == second.pk and Employee.objects.count() == 1


def test_one_member_may_ask_only_so_often(shop, domain, volunteer, company_switch, mailoutbox):
    company_switch(join_tries_per_day=2, address_tries_per_day=10)
    join.ask(volunteer, shop, "a@acme.example.com")
    join.ask(volunteer, shop, "b@acme.example.com")
    with pytest.raises(orgs.RuleError):
        join.ask(volunteer, shop, "c@acme.example.com")
    assert len(mailoutbox) == 2


def test_one_address_receives_only_so_many_links(
    shop, domain, volunteer, second_volunteer, company_switch, mailoutbox
):
    company_switch(address_tries_per_day=1)
    join.ask(volunteer, shop, "victim@acme.example.com")
    with pytest.raises(orgs.RuleError):
        join.ask(second_volunteer, shop, "victim@acme.example.com")
    assert len(mailoutbox) == 1


def test_a_failed_send_is_reported_and_the_address_is_not_logged(
    shop, domain, volunteer, monkeypatch, caplog
):
    def boom(self, *args, **kwargs):
        raise OSError("down")

    monkeypatch.setattr(EmailMessage, "send", boom)
    with caplog.at_level(logging.DEBUG), pytest.raises(orgs.RuleError):
        join.ask(volunteer, shop, "vera@acme.example.com")
    assert "vera@acme" not in caplog.text

"""Work email domains: what a person may type, what can never be claimed, who may claim, and that only a domain staff checked lets anyone join."""

import pytest

from apps.company import domains
from apps.company.models import WorkDomain
from apps.orgs import services as orgs

pytestmark = pytest.mark.django_db


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("acme.com", "acme.com"),
        ("  ACME.com ", "acme.com"),
        ("https://www.acme.com/about?x=1", "acme.com"),
        ("name@acme.com", "acme.com"),
        ("@acme.co.il", "acme.co.il"),
        ("http://user@acme.com:8080/x", "acme.com"),
        ("mail.acme.com.", "mail.acme.com"),
        ("", ""),
        ("acme", ""),
        ("acme..com", ""),
        ("-acme.com", ""),
        ("acme.c", ""),
        ("acme.123", ""),
        ("a b.com", ""),
        ("x" * 64 + ".com", ""),
    ],
)
def test_what_a_person_types_becomes_a_bare_domain(typed, expected):
    assert domains.normalize(typed) == expected


def test_an_owner_claims_a_domain_and_it_waits_for_staff(shop, shop_owner):
    row = domains.claim(shop_owner, shop, "https://www.Widgets.example.com/")
    assert (row.domain, row.checked) == ("widgets.example.com", False)
    assert domains.checked(shop) == []  # nobody can join by it yet
    assert domains.matching(shop, "widgets.example.com") == ""


def test_an_admin_may_claim_but_staff_and_strangers_may_not(shop, admin_user, staff_user, stranger):
    domains.claim(admin_user, shop, "acme.example.com")
    for who in (staff_user, stranger):
        with pytest.raises(orgs.RuleError):
            domains.claim(who, shop, "other.example.com")
    assert WorkDomain.objects.count() == 1


def test_a_nonprofit_or_an_unapproved_business_cannot_claim(org, owner, django_user_model):
    with pytest.raises(orgs.RuleError):
        domains.claim(owner, org, "city-shelter.example.com")
    boss = django_user_model.objects.create_user("pending@example.com")
    pending = orgs.register(
        boss,
        {
            "kind": "business",
            "name": "Newco",
            "summary": "",
            "description": "",
            "country": "US",
            "city": "Austin",
            "website": "",
        },
    )
    with pytest.raises(orgs.RuleError):
        domains.claim(boss, pending, "newco.example.com")


@pytest.mark.parametrize(
    "typed", ["gmail.com", "someone@outlook.com", "https://co.il", "example.com"]
)
def test_public_providers_and_shared_names_can_never_be_claimed(shop, shop_owner, typed):
    with pytest.raises(orgs.RuleError):
        domains.claim(shop_owner, shop, typed)
    assert WorkDomain.objects.count() == 0


def test_a_domain_that_is_not_one_is_refused(shop, shop_owner):
    with pytest.raises(orgs.RuleError):
        domains.claim(shop_owner, shop, "not a domain")


def test_one_business_holds_a_domain_at_a_time(shop, shop_owner, second_shop):
    domains.claim(shop_owner, shop, "acme.example.com")
    with pytest.raises(orgs.RuleError):
        domains.claim(shop_owner, second_shop, "ACME.example.com")
    assert WorkDomain.objects.count() == 1


def test_a_business_may_claim_only_so_many(shop, shop_owner, company_switch):
    company_switch(max_domains=2)
    domains.claim(shop_owner, shop, "one.example.com")
    domains.claim(shop_owner, shop, "two.example.com")
    with pytest.raises(orgs.RuleError):
        domains.claim(shop_owner, shop, "three.example.com")


def test_release_removes_only_this_businesses_claim(shop, shop_owner, second_shop):
    mine = domains.claim(shop_owner, shop, "acme.example.com")
    theirs = domains.claim(shop_owner, second_shop, "other.example.com")
    domains.release(shop_owner, shop, theirs.pk)  # another business's row: nothing happens
    assert WorkDomain.objects.count() == 2
    domains.release(shop_owner, shop, mine.pk)
    assert list(WorkDomain.objects.values_list("domain", flat=True)) == ["other.example.com"]


def test_only_a_checked_domain_matches_an_address_host(shop, domain):
    assert domains.matching(shop, "acme.example.com") == "acme.example.com"
    assert domains.matching(shop, "Mail.ACME.example.com") == "acme.example.com"  # a subdomain
    assert domains.matching(shop, "evilacme.example.com") == ""
    assert domains.matching(shop, "acme.example.com.evil.net") == ""
    assert domains.matching(shop, "") == ""
    WorkDomain.objects.update(checked=False)
    assert domains.matching(shop, "acme.example.com") == ""

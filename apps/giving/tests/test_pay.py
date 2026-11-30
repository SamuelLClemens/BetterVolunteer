"""The money donation scaffold (BZ8b): shipped OFF, the page and calls exist only while every layer of the gate is open, a fake provider only, the receipt wording is a placeholder, no card data is stored and no hours become money."""

import json
from dataclasses import replace

import pytest
from django.urls import reverse

from apps.core import launch
from apps.giving import config, pay, receipt
from apps.giving.models import Donation
from apps.measures import impact_config
from apps.sponsors import payments
from apps.sponsors.models import Payment
from apps.sponsors.tests.fakes import FakeProvider

pytestmark = pytest.mark.django_db
URL = "/en/donate/money/"
BASE_LAUNCH = launch.numbers()
BASE_IMPACT = impact_config.settings()


class FakeWallet(FakeProvider):
    """Test code only: takes a wallet answer and says paid when the details say so."""

    def __init__(self):
        super().__init__()
        self.finished = []

    def wallet_methods(self):
        return [{"supportedMethods": "https://pay.example.test/wallet"}]

    def complete_wallet(self, *, reference, amount, currency, details):
        self.finished.append(details)
        return payments.WalletResult(paid=bool((details or {}).get("ok")))


@pytest.fixture
def provider():
    fake = FakeWallet()
    payments._registry.clear()
    payments.register(fake)
    yield fake
    payments._registry.clear()


@pytest.fixture
def pay_on(monkeypatch, provider):
    """Force every layer open against the fake provider; the data files stay untouched."""
    monkeypatch.setattr(config, "pay_switch", lambda: True)
    monkeypatch.setattr(launch, "numbers", lambda: replace(BASE_LAUNCH, money_donations_open=True))
    monkeypatch.setattr(
        impact_config, "settings", lambda: replace(BASE_IMPACT, donate_enabled=True)
    )
    return provider


@pytest.fixture
def member(client, django_user_model):
    user = django_user_model.objects.create_user("donor@example.com", password="x")
    client.force_login(user)
    return user


def test_shipped_off_in_the_data_files():
    assert config.pay_switch() is False
    data = json.loads((config.SOURCE).read_text(encoding="utf-8"))
    assert data["donation_pay_enabled"] is False
    assert pay.closed_reasons()


def test_closed_gate_is_a_404_and_creates_nothing(client, member):
    for name in ("donate_money", "donate_checkout", "wallet_start", "wallet_finish"):
        call = client.get if name == "donate_money" else client.post
        assert call(reverse(f"giving:{name}")).status_code == 404, name
    assert Donation.objects.count() == 0 and Payment.objects.count() == 0


@pytest.mark.parametrize("layer", ["switch", "launch", "donate", "provider"])
def test_each_layer_alone_keeps_the_page_and_button_away(
    client, member, pay_on, monkeypatch, layer
):
    assert client.get(URL).status_code == 200
    if layer == "switch":
        monkeypatch.setattr(config, "pay_switch", lambda: False)
    elif layer == "launch":
        monkeypatch.setattr(
            launch, "numbers", lambda: replace(BASE_LAUNCH, money_donations_open=False)
        )
    elif layer == "donate":
        monkeypatch.setattr(
            impact_config, "settings", lambda: replace(BASE_IMPACT, donate_enabled=False)
        )
    else:
        payments._registry.clear()
    assert client.get(URL).status_code == 404
    assert layer in pay.closed_reasons()


def test_the_page_offers_the_wallet_button_hidden_and_with_the_receipt_placeholder(
    client, member, pay_on
):
    page = client.get(URL)
    html = page.content.decode()
    assert 'id="wallet-pay"' in html and " hidden" in html
    assert "<script>" not in html
    assert receipt.wording("US") in html
    assert "payment=(self)" in page["Permissions-Policy"]


def test_a_provider_without_wallet_support_shows_no_wallet_button(
    client, member, pay_on, monkeypatch
):
    class Plain(FakeProvider):
        pass

    payments._registry.clear()
    payments.register(Plain())
    html = client.get(URL).content.decode()
    assert (
        "wallet-pay" not in html and "payment=(self)" not in client.get(URL)["Permissions-Policy"]
    )


def test_the_permissions_policy_is_unchanged_while_the_gate_is_off(client, member):
    reply = client.get("/en/")
    assert (
        "payment=()" in reply["Permissions-Policy"]
        and "payment=(self)" not in reply["Permissions-Policy"]
    )


def test_checkout_sends_to_the_provider_page_and_records_a_pending_donation(client, member, pay_on):
    reply = client.post(reverse("giving:donate_checkout"), {"amount": "12.50"})
    assert reply.status_code == 302 and reply["Location"].startswith("https://pay.example.test/")
    donation = Donation.objects.get()
    assert (donation.payment.amount, donation.payment.currency) == (1250, "USD")
    assert (donation.payment.status, donation.receipt_wording) == (Payment.PENDING, "placeholder")
    assert pay_on.calls[0]["amount"] == 1250


@pytest.mark.parametrize("text", ["", "abc", "-5", "1e3", "10.555", "0.50", "99999"])
def test_a_bad_amount_is_refused_and_nothing_is_recorded(client, member, pay_on, text):
    assert client.post(reverse("giving:donate_checkout"), {"amount": text}).status_code == 400
    assert Payment.objects.count() == 0


def test_wallet_flow_marks_paid_only_on_the_provider_answer(client, member, pay_on):
    started = client.post(
        reverse("giving:wallet_start"), json.dumps({"amount": "5"}), content_type="application/json"
    )
    data = started.json()
    assert data["value"] == "5.00" and data["currency"] == "USD"
    finish = reverse("giving:wallet_finish")
    bad = client.post(
        finish,
        json.dumps({"reference": data["reference"], "details": {"ok": False}}),
        content_type="application/json",
    )
    assert bad.json() == {"paid": False}
    assert Payment.objects.get(reference=data["reference"]).status == Payment.FAILED


def test_wallet_paid_and_no_card_data_is_stored(client, member, pay_on):
    started = client.post(
        reverse("giving:wallet_start"), json.dumps({"amount": "5"}), content_type="application/json"
    ).json()
    done = client.post(
        reverse("giving:wallet_finish"),
        json.dumps(
            {"reference": started["reference"], "details": {"ok": True, "token": "NOT-STORED-1234"}}
        ),
        content_type="application/json",
    )
    assert done.json() == {"paid": True}
    assert Payment.objects.get(reference=started["reference"]).status == Payment.PAID
    stored = [str(v) for row in Payment.objects.values() for v in row.values()]
    stored += [str(v) for row in Donation.objects.values() for v in row.values()]
    assert not any("NOT-STORED" in v for v in stored)


def test_another_member_cannot_finish_my_payment(client, member, pay_on, django_user_model):
    started = client.post(
        reverse("giving:wallet_start"), json.dumps({"amount": "5"}), content_type="application/json"
    ).json()
    other = django_user_model.objects.create_user("other@example.com", password="x")
    client.force_login(other)
    reply = client.post(
        reverse("giving:wallet_finish"),
        json.dumps({"reference": started["reference"], "details": {"ok": True}}),
        content_type="application/json",
    )
    assert reply.status_code == 404
    assert Payment.objects.get(reference=started["reference"]).status == Payment.PENDING


def test_a_visitor_who_is_signed_out_is_sent_to_sign_in(client, pay_on):
    assert client.get(URL).status_code == 302


def test_the_receipt_wording_is_a_placeholder_that_claims_nothing():
    for country in ("US", "IL"):
        text = receipt.wording(country).lower()
        assert "no statement about tax" in text
        assert "deductible" not in text and "501(c)" not in text

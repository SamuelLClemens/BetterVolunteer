"""The Donate page and the Donate item of the site menu: open to everyone, honest that money cannot be given yet, no payment field and no tax claim."""

import pytest

PAGE = "/en/donate/"


def test_a_visitor_sees_both_ways_and_is_asked_to_join(client):
    response = client.get(PAGE)
    html = response.content.decode()
    assert response.status_code == 200
    assert "Donate your benefits" in html and "Open to members now" in html
    assert (
        "Donate money" in html and "Not open yet" in html and "We cannot accept money yet" in html
    )
    assert 'href="/en/join/?next=%2Fen%2Fdonate%2F"' in html


def test_the_page_asks_for_no_payment_and_makes_no_tax_claim(client):
    html = client.get(PAGE).content.decode()
    body = html.split('id="page-title"')[1]
    for field in ("cardnumber", "card-number", 'type="password"', "iban", "routing", "paypal"):
        assert field not in body.lower()
    assert "tax-deductible" not in body.lower() and "501(c)" not in body
    assert "not tax receipts" in body and "no tax receipt" in body


def test_a_member_is_sent_to_the_switch_on_the_rewards_page(member_with, client):
    member_with(0)
    html = client.get(PAGE).content.decode()
    assert (
        'href="/en/rewards/#donate"' in html and "/en/join/" not in html.split('id="page-title"')[1]
    )


def test_donate_is_in_the_header_and_the_phone_bar_for_a_visitor(client):
    html = client.get("/en/").content.decode()
    assert 'class="is-emphasis"' in html and 'href="/en/donate/"' in html
    bar = html.split('class="bottombar"')[1].split("</nav>")[0]
    assert 'href="/en/donate/"' in bar


def test_donate_is_in_the_header_and_the_account_menu_for_a_member(member_with, client):
    member_with(0)
    html = client.get("/en/calendar/").content.decode()
    assert 'class="is-emphasis"' in html
    menu = html.split('class="account-list"')[1].split("</ul>")[0]
    assert 'href="/en/donate/"' in menu
    bar = html.split('class="bottombar"')[1].split("</nav>")[0]
    assert 'href="/en/donate/"' not in bar  # five tabs are enough on a phone


@pytest.mark.parametrize("code", ["he", "ar"])
def test_the_page_lays_out_right_to_left(client, code):
    assert 'dir="rtl"' in client.get(f"/{code}/donate/").content.decode()


def test_the_page_uses_no_inline_style_or_script(client):
    html = client.get(PAGE).content.decode()
    assert " style=" not in html and "<script>" not in html and " onclick=" not in html


def test_a_post_is_not_allowed(client):
    assert client.post(PAGE).status_code == 405

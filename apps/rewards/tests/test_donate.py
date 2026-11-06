"""The Donate page and the Donate item of the menus (L3): the page offers what works, donating benefits to members, and says plainly that the site takes no money; visitors are shown Donate in the menus only once money works, members keep Donate benefits in their account menu; no payment field and no tax claim."""

import pytest

PAGE = "/en/donate/"


def test_a_visitor_sees_the_one_way_that_works_and_is_asked_to_join(client):
    response = client.get(PAGE)
    html = response.content.decode()
    assert response.status_code == 200
    assert "Donate your benefits" in html and "Open to members now" in html
    assert "Better Volunteer does not take money" in html
    assert "Donate money" not in html and "Not open yet" not in html
    assert 'href="/en/waitlist/?as=member">Request an invitation</a>' in html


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


@pytest.mark.django_db
def test_a_visitor_is_not_shown_donate_while_money_cannot_be_given(client):
    html = client.get("/en/").content.decode()
    assert 'class="is-emphasis"' not in html and 'href="/en/donate/"' not in html


def test_a_member_has_donate_benefits_in_the_account_menu_and_no_header_pill(member_with, client):
    member_with(0)
    html = client.get("/en/calendar/").content.decode()
    assert 'class="is-emphasis"' not in html
    menu = html.split('class="account-list"')[1].split("</ul>")[0]
    assert 'href="/en/donate/"' in menu and "Donate benefits" in menu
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

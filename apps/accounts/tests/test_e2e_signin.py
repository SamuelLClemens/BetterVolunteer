"""Sign-in by emailed code, end to end in the test mail backend (BVA-10): the code is read from the outbox, the session is proven, and each limit refuses after its set count. Runs on PostgreSQL in CI. Counts are recorded in docs/OPS.md."""

import pytest

from . import e2e_flow as flow


@pytest.fixture
def seeded(db):
    return flow.seed_member()


def test_the_seed_is_on_a_reserved_test_domain():
    assert flow.MEMBER_EMAIL.endswith("@example.test")
    assert flow.WAITLIST_EMAIL.endswith("@example.test")


def test_a_member_signs_in_with_the_emailed_code_and_the_session_holds(client, seeded):
    flow.reset()
    done = flow.sign_in(client)
    assert done.status_code == 302 and done["Location"] == flow.HOME
    assert flow.session_proof(client) == (True, 302)  # page opens; after log out it redirects


def test_the_code_for_one_address_stops_after_three_a_minute(client, seeded):
    answers, sent = flow.code_per_address(client)
    assert answers == [(302, False)] * 3 + [(200, True)]  # allauth shows the refusal on a 200 page
    assert sent == 3  # the refused try sent no email


def test_the_code_for_one_visitor_stops_after_twenty_a_minute(client, seeded):
    answers = flow.code_per_visitor(client)
    assert answers[:20] == [(302, False)] * 20
    assert answers[20:] == [(200, True)] * 2


def test_the_code_is_cancelled_after_three_wrong_guesses(client, seeded):
    answers, right_code_still_works = flow.wrong_codes(client)
    assert answers[:2] == [(200, False)] * 2  # two wrong guesses are answered on the code page
    assert answers[2][0] == 302  # the third cancels the pending sign-in
    assert right_code_still_works is False  # the right code no longer signs in


def test_passkey_start_has_no_limit_today(client, seeded):
    # Measured 2026-12-10: allauth sets no rate limit on this unauthenticated options request (it holds no
    # account data). If a limit is added, change this test and the table in docs/OPS.md.
    assert set(flow.passkey_start(client)) == {200}

"""Tests for the temporary X-Forwarded-For diagnostic: it logs counts and kinds, never an address, and never changes a response."""

import logging

import pytest
from django.test import RequestFactory

from apps.accounts.tests.client_address import PROXY, prod_value
from apps.core import xff_diagnostic as diag

# Well-known public resolver addresses stand in for visitors and Google's own hops; no real visitor appears here.
VISITOR, HOP, OTHER_V6 = "8.8.8.8", "1.1.1.1", "2606:4700:4700::1111"
RUNAPP = "bv-web-abc123-ew.a.run.app"


@pytest.fixture
def lines(settings, caplog):
    settings.MIDDLEWARE = ["apps.core.xff_diagnostic.XffDiagnostic", *settings.MIDDLEWARE]
    settings.ALLOWED_HOSTS = ["bettervolunteer.org", RUNAPP, "testserver"]
    caplog.set_level(logging.INFO, logger="bv.xffdiag")
    return lambda: [r.getMessage() for r in caplog.records if r.name == "bv.xffdiag"]


def get(client, header=None, path="/en/", host="bettervolunteer.org"):
    extra = {} if header is None else {"HTTP_X_FORWARDED_FOR": header}
    return client.get(path, REMOTE_ADDR=PROXY, HTTP_HOST=host, **extra)


@pytest.mark.parametrize(
    ("value", "kind"),
    [
        ("169.254.1.1", "ll"),
        ("10.0.0.1", "priv"),
        ("127.0.0.1", "lo"),
        ("8.8.8.8", "pub4"),
        (OTHER_V6, "pub6"),
        ("100.64.0.1", "other"),
        ("junk", "bad"),
        ("", "bad"),
    ],
)
def test_kinds(value, kind):
    assert diag.kind_of(value) == kind


def test_host_names():
    def host(name):
        return diag.host_of(RequestFactory().get("/", HTTP_HOST=name))

    assert host("bettervolunteer.org") == "main"
    assert host("bettervolunteer.org:443") == "main"
    assert host(RUNAPP) == "runapp"
    assert host("www.bettervolunteer.org") == "www"
    assert host("evil.example") == "other"


def test_one_entry_as_a_front_end_that_appends_only_the_visitor(client, lines):
    assert get(client, VISITOR).status_code == 200
    (line,) = lines()
    assert "n=1 rem=ll eq=0 k=pub4 d1=1 d2=0 d3=0" in line
    assert "host=main" in line


def test_three_entries_are_counted_from_the_end(client, lines):
    get(client, f"{OTHER_V6}, {VISITOR}, {HOP}")
    (line,) = lines()
    assert "n=3 rem=ll eq=0 k=pub4+pub4+pub6 d1=1 d2=1 d3=1" in line


def test_no_header_and_a_header_that_is_the_connection_address(client, lines):
    get(client)
    get(client, PROXY)
    first, second = lines()
    assert "n=0 rem=ll eq=0 k=none" in first
    assert "n=1 rem=ll eq=1 k=ll" in second


def test_junk_header_changes_nothing_for_the_visitor(client, lines):
    assert get(client, f"junk, , {VISITOR}").status_code == 200
    (line,) = lines()
    assert "n=3" in line and "k=pub4+bad+bad" in line


def test_no_address_ever_reaches_the_log(client, lines):
    for header in (VISITOR, f"{OTHER_V6}, {VISITOR}, {HOP}", PROXY):
        get(client, header)
    text = "\n".join(lines())
    assert text
    for address in (VISITOR, HOP, OTHER_V6, PROXY):
        assert address not in text


def test_distinct_numbers_follow_the_position(client, lines):
    for written in ("8.8.4.4", "9.9.9.9", "149.112.112.112"):
        get(client, f"{written}, {VISITOR}, {HOP}")
    assert "d1=1 d2=1 d3=3 seen=3" in lines()[-1]
    get(client, "8.8.4.4, 149.112.112.112, 208.67.222.222")
    assert "d1=2 d2=2 d3=3 seen=4" in lines()[-1]


def test_every_request_is_logged_while_traffic_is_low_then_one_line_in_every_batch(
    client, lines, monkeypatch
):
    monkeypatch.setattr(diag, "FULL", 10)
    for _ in range(30):
        get(client, VISITOR)
    found = lines()
    assert len(found) == 11  # requests 1 to 10, then request 25
    assert "why=shape" in found[0] and "seen=1 " in found[0]
    assert all("why=every" in line for line in found[1:])
    assert "seen=10 " in found[9] and "seen=25 " in found[10]


def test_a_short_lived_instance_reports_how_many_visitors_it_saw(client, lines):
    for written in (VISITOR, "8.8.4.4", "9.9.9.9"):
        get(client, written)
    found = lines()
    assert len(found) == 3
    assert "d1=3 d2=0 d3=0 seen=3 " in found[-1]


def test_a_run_app_request_answered_by_the_redirect_is_still_counted(client, lines, settings):
    settings.WEBAUTHN_RP_ID = "bettervolunteer.org"  # the redirect is off without a main address
    response = get(client, VISITOR, host=RUNAPP)
    assert response.status_code == 301
    assert (
        "host=runapp n=1" in lines()[0]
    )  # the diagnostic is outermost, so it sees the request first


def test_each_front_door_is_counted_on_its_own(client, lines):
    for written in ("8.8.4.4", "9.9.9.9"):
        get(client, f"{written}, {VISITOR}", host=RUNAPP)
    get(client, VISITOR)
    first, second, main = lines()
    assert "host=runapp n=2" in first and "d1=1 d2=1 d3=0 seen=1 " in first
    assert "d1=1 d2=2 d3=0 seen=2 " in second and "why=every" in second
    assert "host=main n=1" in main and "d1=1 d2=0 d3=0 seen=1 " in main


@pytest.mark.parametrize("host", ["bettervolunteer.org", RUNAPP])
def test_a_busy_front_door_falls_back_to_sampling(client, lines, monkeypatch, host):
    monkeypatch.setattr(diag, "FULL", 1)
    monkeypatch.setattr(diag, "EVERY", 1000)
    for _ in range(5):
        get(client, VISITOR, host=host)
    assert len(lines()) == 1


def test_odd_headers_cannot_grow_the_log_or_the_memory(client, lines, monkeypatch):
    monkeypatch.setattr(diag, "MAX_SHAPES", 2)
    monkeypatch.setattr(diag, "CAP", 2)
    monkeypatch.setattr(diag, "FULL", 1)
    monkeypatch.setattr(diag, "EVERY", 1000)
    for count in range(1, 7):
        get(client, ", ".join(f"9.9.9.{n}" for n in range(count)))
    assert len(lines()) == 2
    monkeypatch.setattr(diag, "EVERY", 1)
    get(client, "9.9.9.9")
    assert "d1=2 " in lines()[-1]  # the set stopped growing at the cap


def test_static_files_and_the_health_check_are_not_counted(client, lines):
    get(client, VISITOR, "/health")
    get(client, VISITOR, "/static/none.css")
    assert lines() == []


def test_a_failing_diagnostic_never_fails_a_request(client, lines, monkeypatch):
    def boom(self, request):
        raise RuntimeError

    monkeypatch.setattr(diag.XffDiagnostic, "note", boom)
    assert get(client, VISITOR).status_code == 200


def test_production_wires_it_first_and_turns_the_log_on():
    assert prod_value("settings.MIDDLEWARE[0]") == "apps.core.xff_diagnostic.XffDiagnostic"
    assert prod_value('settings.LOGGING["loggers"]["bv.xffdiag"]["level"]') == "INFO"

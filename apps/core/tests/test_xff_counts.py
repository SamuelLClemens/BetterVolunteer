"""Tests for the temporary reader scripts/xff_counts.py: a wrong reading would set the wrong proxy count, so its decision rule is pinned."""

import importlib.util

from apps.accounts.tests.client_address import ROOT

spec = importlib.util.spec_from_file_location("xff_counts", ROOT / "scripts" / "xff_counts.py")
reader = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reader)

LINE = "xffdiag host=main n=1 rem=ll eq=0 k=pub4 d1=12 d2=0 d3=0 seen=40 up=300 why=every"


def entry(text, stamp="2026-11-05T12:00:00.123456789Z"):
    return {"textPayload": text, "timestamp": stamp, "labels": {"instanceId": "abc"}}


def test_a_line_is_read_into_numbers_and_other_lines_are_ignored():
    got = reader.parse(entry(LINE))
    assert (got["host"], got["n"], got["d1"], got["seen"], got["up"]) == ("main", 1, 12, 40, 300)
    assert got["instance"] == "abc" and got["at"].minute == 0
    assert reader.parse(entry("GET /en/ 200")) is None
    assert reader.parse({"jsonPayload": {}}) is None


def test_the_place_that_matches_the_visitors_is_the_count():
    assert reader.position((340, 0, 0), 337) == "place 1 (ALLAUTH_TRUSTED_PROXY_COUNT = 1)"
    assert reader.position((2, 335, 0), 337) == "place 2 (ALLAUTH_TRUSTED_PROXY_COUNT = 2)"
    assert reader.position((1, 2, 3), 337) == "none of the three places"
    assert reader.position((0, 0, 0), 337) == "no header seen"
    assert reader.position((1, 1, 3), 3) == "place 3 (ALLAUTH_TRUSTED_PROXY_COUNT = 3)"


def test_shapes_keep_the_first_and_last_time_of_each():
    first, later = reader.parse(entry(LINE)), reader.parse(entry(LINE, "2026-11-05T13:00:00Z"))
    other = reader.parse(entry(LINE.replace("n=1", "n=2"), "2026-11-05T12:30:00Z"))
    table = reader.shapes([first, later, other])
    assert len(table) == 2
    assert table["host=main n=1 rem=ll eq=0 k=pub4"] == (first["at"], later["at"])


def test_a_request_is_matched_to_its_front_door():
    def door(url):
        return reader.host_class({"httpRequest": {"requestUrl": url}})

    assert door("https://bettervolunteer.org/en/") == "main"
    assert door("https://bv-web-rxerhqbh6a-ew.a.run.app/en/") == "runapp"
    assert door("https://www.bettervolunteer.org/en/") == "www"
    assert door("") == "other"


def test_static_files_and_the_health_check_are_left_out_of_the_visitor_count():
    def request(url):
        return {"httpRequest": {"requestUrl": url}}

    assert reader.is_page(request("https://bettervolunteer.org/en/waitlist/"))
    assert not reader.is_page(request("https://bettervolunteer.org/static/app.css"))
    assert not reader.is_page(request("https://bettervolunteer.org/health"))


def test_the_first_request_of_a_cold_started_instance_is_counted_for_it():
    line = reader.parse(
        entry(LINE.replace("up=300", "up=0").replace("seen=40", "seen=1"), "2026-11-05T12:00:08Z")
    )

    def served(stamp, url="https://bettervolunteer.org/en/", instance="abc"):
        return {
            "timestamp": stamp,
            "labels": {"instanceId": instance},
            "httpRequest": {"requestUrl": url, "remoteIp": "8.8.8.8"},
        }

    requests = [
        served(
            "2026-11-05T12:00:00Z"
        ),  # received 8 s before the app finished booting: this instance's first request
        served("2026-11-05T11:58:00Z"),  # two minutes earlier: an older process, not this one
        served("2026-11-05T12:00:00Z", instance="other"),
        served("2026-11-05T12:00:00Z", url="https://bettervolunteer.org/static/app.css"),
        served("2026-11-05T12:00:30Z"),  # after the line: not yet counted by the diagnostic
    ]
    assert len(reader.served(requests, "abc", "main", line)) == 1

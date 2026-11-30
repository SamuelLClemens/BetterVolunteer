"""What a searcher can never read (TL1, RT1): ratings, red flags and reliability numbers never reach a business or a nonprofit through results, the search page, the write path or any serialised output; talent search never reads the ratings tables; and records are never exported to an organization."""

import dataclasses
import json
import re
from pathlib import Path

from django.urls import reverse

from apps.accounts import services as accounts
from apps.professional import parts
from apps.ratings.models import CoordinatorRating, VolunteerRecord
from apps.talent import search
from apps.talent.search import Filters

from .conftest import endorsement, opt_in, verified_day

SECRETS = ("ZEBRAREPLY", "ZEBRADECISION", "ZEBRANOTE")
# RT1's words: its kinds, its score names and a flag reason. "reliability" is the score; "Reliable" is a skill a member may be
# endorsed for and choose to show (PLAN item 439), so the tests endorse it and prove the score still never travels.
WORDS = ("rating", "flag", "reliability", "punctuality", "lateness")
TALENT = Path(__file__).resolve().parents[1]


def rated(org, member, author):
    """A rating and a red flag about the member, and a coordinator's rating, each carrying a word that must never travel."""
    for kind in ("rating", "flag"):
        VolunteerRecord.objects.create(
            org=org,
            volunteer=member,
            author=author,
            author_role="owner",
            kind=kind,
            reason="lateness" if kind == "flag" else "",
            scores={} if kind == "flag" else {"reliability": 1, "punctuality": 1},
            reply="ZEBRAREPLY",
            decision_note="ZEBRADECISION",
        )
    CoordinatorRating.objects.create(
        org=org, coordinator=author, volunteer=member, approve=False, note="ZEBRANOTE"
    )


def results_part(response):
    page = response.content.decode()
    start = page.index('class="talent-results"')
    end = page.index("</section>", start)  # the whole results section, past every nested list
    return re.sub(r"<[^>]+>", " ", page[start:end]).lower()


def test_no_rating_flag_or_reliability_reaches_a_searcher(
    client, member, employer, recruiter, owner, org, other_org, both_on, messaging_on
):
    verified_day(org, member, minutes=600, skill="teaching", causes=("food",))
    rated(org, member, owner)
    endorsement(org, owner, member, skills=("reliable", "teamwork"))
    opt_in(member, work=True, nonprofits=True, parts=parts.KEYS, area=True, name=True)
    for viewer, organization in ((employer, other_org), (recruiter, org)):
        client.force_login(viewer)
        response = client.get(reverse("talent:find", args=[organization.slug]))
        assert response.status_code == 200
        page = response.content.decode()
        assert all(secret not in page for secret in SECRETS)
        shown = results_part(response)
        assert member.display_name.lower() in shown  # the sweep looked at a real result
        assert "reliable" in shown  # the endorsed skill the member chose to show (item 439)
        assert all(word not in shown for word in WORDS)


def test_a_result_holds_only_the_record_and_never_a_score(
    member, employer, owner, org, other_org, both_on
):
    verified_day(org, member, minutes=600, skill="teaching")
    rated(org, member, owner)
    endorsement(org, owner, member, skills=("reliable",))
    opt_in(member, work=True, parts=parts.KEYS)
    results, _more = search.find(other_org, "employer", employer, Filters())
    assert len(results) == 1
    assert {f.name for f in dataclasses.fields(search.Result)} == {
        "ref",
        "name",
        "area",
        "record",
        "declared",
    }
    dumped = repr(results[0]).lower()
    assert all(secret.lower() not in dumped for secret in SECRETS)
    assert all(word not in dumped for word in WORDS)


def test_the_members_own_export_carries_no_rating_and_no_organization_can_export(
    member, owner, org, both_on
):
    rated(org, member, owner)
    opt_in(member, work=True, parts=parts.KEYS)
    exported = json.dumps(accounts._exporters["talent"](member)).lower()
    assert all(secret.lower() not in exported for secret in SECRETS)
    assert all(word not in exported for word in WORDS)


def test_talent_search_never_reads_the_ratings_tables():
    for path in TALENT.rglob("*.py"):
        if "tests" in path.parts or "migrations" in path.parts:
            continue
        source = path.read_text()
        assert "apps.ratings" not in source and "VolunteerRecord" not in source, path
        assert "CoordinatorRating" not in source, path


def test_there_is_no_download_of_any_kind(client, employer, other_org, both_on):
    from apps.talent import urls

    names = {pattern.name for pattern in urls.urlpatterns}
    assert names == {"mine", "save", "find", "write"}
    client.force_login(employer)
    response = client.get(reverse("talent:find", args=[other_org.slug]), {"format": "csv"})
    assert response["Content-Type"].startswith("text/html")
    assert "attachment" not in response.get("Content-Disposition", "")
    main = response.content.decode().lower().split("<main")[-1].split("</main>")[0]
    targets = re.findall(r'(?:href|action)="([^"]*)"', main) + re.findall(
        r"\bdownload\b(?==)", main
    )
    for word in ("csv", "export", "download", "json"):
        assert not [t for t in targets if word in t], targets

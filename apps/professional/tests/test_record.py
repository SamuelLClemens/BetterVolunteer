"""What the professional record counts (G11): verified hours only, split by the skill a day asked for and by cause, endorsements and recommendations the member accepted, never the nonprofit beside a recommendation, and only the parts asked for."""

from dataclasses import fields

from apps.professional import parts, record

from .conftest import endorsement, verified_day


def test_hours_are_split_by_skill_and_cause_and_the_lines_may_exceed_the_total(volunteer, org):
    verified_day(org, volunteer, minutes=120, skill="driving", causes=("food", "housing"))
    verified_day(org, volunteer, minutes=60, skill="driving", causes=("food",), days_ago=2)
    hours = record.hours_of(volunteer)
    assert (hours.minutes, hours.days, hours.nonprofits) == (180, 2, 1)
    assert [minutes for _label, minutes in hours.skills] == [180]
    assert [minutes for _label, minutes in hours.causes] == [180, 120]  # food, then housing
    assert sum(m for _l, m in hours.causes) > hours.minutes  # a day counts under each cause


def test_pending_and_declined_hours_never_count(volunteer, org):
    from apps.hours.models import HourEntry  # noqa: PLC0415

    entry = verified_day(org, volunteer, skill="driving", causes=("food",))
    HourEntry.objects.filter(pk=entry.pk).update(status="pending")
    hours = record.hours_of(volunteer)
    assert hours.is_empty and not hours.skills and not hours.causes


def test_a_day_without_a_role_has_hours_but_no_skill(volunteer, org):
    verified_day(org, volunteer, minutes=60, causes=("food",))
    hours = record.hours_of(volunteer)
    assert hours.minutes == 60 and hours.skills == () and len(hours.causes) == 1


def test_only_the_parts_asked_for_are_built(volunteer, org, coordinator, all_on):
    verified_day(org, volunteer, skill="driving")
    endorsement(org, coordinator, volunteer, words="Warm and steady.")
    only_hours = record.build(volunteer, [parts.HOURS])
    assert only_hours.hours and only_hours.skills is None
    assert only_hours.recommendations is None and only_hours.recognition is None
    everything = record.build(volunteer, parts.KEYS, name="Vera")
    assert everything.skills and everything.recommendations and everything.recognition
    assert everything.name == "Vera"


def test_a_recommendation_shows_the_words_the_first_name_and_the_role_never_the_nonprofit(
    volunteer, org, coordinator, all_on
):
    endorsement(org, coordinator, volunteer, words="Warm and steady.")
    ((text, who, role),) = record.build(volunteer, [parts.RECOMMENDATIONS]).recommendations
    assert (text, who) == ("Warm and steady.", "Cora") and role
    assert org.name not in f"{text}{who}{role}"


def test_a_declined_recommendation_never_shows(volunteer, org, coordinator, all_on):
    endorsement(org, coordinator, volunteer, status="declined", words="Secret words.")
    built = record.build(volunteer, parts.KEYS)
    assert not built.recommendations and not built.skills


def test_recommendations_are_left_out_while_their_switch_is_off(
    volunteer, org, coordinator, switches
):
    endorsement(org, coordinator, volunteer, words="Warm and steady.")
    assert record.build(volunteer, parts.KEYS).recommendations is None
    assert parts.RECOMMENDATIONS not in parts.available()


def test_the_record_carries_no_rating_flag_or_reliability_number():
    """RT1: the one door to those is apps.ratings.records, which this app never imports."""
    from pathlib import Path  # noqa: PLC0415

    names = {field.name for field in fields(record.Record) + fields(record.Hours)}
    assert not names & {"rating", "ratings", "flags", "flag", "reliability", "score"}
    folder = Path(record.__file__).parent
    imports = "".join(
        line
        for path in folder.glob("*.py")
        for line in path.read_text().splitlines(keepends=True)
        if line.startswith(("import ", "from "))
    )
    assert "ratings.records" not in imports and "ratings import records" not in imports
    assert "VolunteerRecord" not in imports

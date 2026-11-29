"""Who sees an entry and its photos (JR1): sharing follows PV1 exactly (Only me, a chosen list, connections, public), a hidden entry shows to nobody but its author, a photo is fetched only when the author ticked that everyone shown agreed, and a photo tied to a no-photos day is never served."""

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.audience.models import CHOSEN, CONNECTIONS, ONLY_ME, PUBLIC, ConnectionList, ListEntry
from apps.media import services as media
from apps.memories import rules, services
from apps.memories.services import JournalError

from .conftest import connect, make_user, photo

pytestmark = pytest.mark.django_db


@pytest.fixture
def people(django_user_model, volunteer, second_volunteer):
    """Vera writes. Walt is her connection, Cody her connection on the list Family, Mona knows nobody."""
    cody = make_user(django_user_model, "cody")
    mona = make_user(django_user_model, "mona")
    connect(volunteer, second_volunteer)
    connect(volunteer, cody)
    family = ConnectionList.objects.create(owner=volunteer, name="Family")
    ListEntry.objects.create(connection_list=family, person=cody)
    return {
        "walt": second_volunteer,
        "cody": cody,
        "mona": mona,
        "visitor": AnonymousUser(),
        "family": family,
    }


def shared(user, how, people=None, lists=()):
    entry = services.create(user, "A shared memory")
    services.share(entry, how, lists)
    return entry


def seen_by(entry, who):
    return rules.may_view(who, entry)


def test_a_new_entry_is_seen_by_nobody_else(sharing_on, volunteer, people):
    entry = services.create(volunteer, "Mine")
    assert seen_by(entry, volunteer)
    assert not any(seen_by(entry, people[name]) for name in ("walt", "cody", "mona", "visitor"))


@pytest.mark.parametrize(
    ("how", "walt", "cody", "mona", "visitor"),
    [
        (ONLY_ME, False, False, False, False),
        (CHOSEN, False, True, False, False),
        (CONNECTIONS, True, True, False, False),
        (PUBLIC, True, True, True, True),
    ],
)
def test_sharing_follows_the_audience_rule(
    sharing_on, volunteer, people, how, walt, cody, mona, visitor
):
    entry = services.create(volunteer, "Hello")
    services.share(entry, how, [people["family"].pk] if how == CHOSEN else [])
    assert seen_by(entry, people["walt"]) is walt
    assert seen_by(entry, people["cody"]) is cody
    assert seen_by(entry, people["mona"]) is mona
    assert seen_by(entry, people["visitor"]) is visitor
    assert seen_by(entry, volunteer)


def test_nothing_is_shared_while_the_sharing_switch_is_off(journal_on, volunteer, people):
    with pytest.raises(JournalError):
        services.share(services.create(volunteer, "Hi"), CONNECTIONS)


def test_an_entry_shared_earlier_is_closed_when_the_switch_goes_off(
    sharing_on, monkeypatch, volunteer, people
):
    entry = shared(volunteer, PUBLIC)
    monkeypatch.setattr("apps.memories.config.sharing_enabled", lambda: False)
    assert not seen_by(entry, people["mona"]) and seen_by(entry, volunteer)


def test_a_hidden_entry_shows_to_its_author_only(sharing_on, volunteer, people):
    from django.utils import timezone

    entry = shared(volunteer, PUBLIC)
    entry.hidden_at = timezone.now()
    entry.save()
    assert not seen_by(entry, people["mona"]) and not seen_by(entry, people["visitor"])
    assert seen_by(entry, volunteer)


def test_a_minor_and_an_adult_do_not_see_each_other(sharing_on, minor, volunteer, people):
    entry = shared(volunteer, PUBLIC)
    minor(people["mona"].email)
    assert not seen_by(entry, people["mona"])


def test_a_choice_pv1_does_not_offer_is_refused(sharing_on, volunteer):
    with pytest.raises(JournalError):
        services.share(services.create(volunteer, "Hi"), "everyone-on-earth")


def test_going_back_to_only_me_clears_the_tick(all_on, volunteer, people):
    entry = services.create(volunteer, "Hi")
    services.add_photo(entry, photo())
    services.share(entry, PUBLIC, agreed=True)
    entry.refresh_from_db()
    assert entry.photos_agreed
    services.share(entry, ONLY_ME)
    entry.refresh_from_db()
    assert not entry.photos_agreed and entry.audience == ONLY_ME


# the photos


def with_photo(user, how=PUBLIC, agreed=True, day=None):
    entry = services.create(user, "With a photo", day_id=day.pk if day else None)
    image = services.add_photo(entry, photo())
    services.share(entry, how, agreed=agreed)
    return entry, image


def test_a_photo_is_served_to_its_owner_only_while_only_me(all_on, volunteer, people):
    entry = services.create(volunteer, "Hi")
    image = services.add_photo(entry, photo())
    assert media.find(image.key, volunteer) is not None
    assert media.find(image.key, people["walt"]) is None
    assert media.find(image.key, people["visitor"]) is None


def test_a_shared_photo_is_served_by_the_audience_rule(all_on, volunteer, people):
    _, image = with_photo(volunteer, CONNECTIONS)
    assert media.find(image.key, people["walt"]) is not None
    assert media.find(image.key, people["mona"]) is None
    assert media.find(image.key, people["visitor"]) is None


def test_a_public_photo_is_served_to_a_visitor(all_on, volunteer, people):
    _, image = with_photo(volunteer, PUBLIC)
    assert media.find(image.key, people["visitor"]) is not None


def test_sharing_a_photo_needs_the_tick(all_on, volunteer):
    entry = services.create(volunteer, "Hi")
    services.add_photo(entry, photo())
    with pytest.raises(JournalError):
        services.share(entry, PUBLIC)
    entry.refresh_from_db()
    assert entry.audience == ONLY_ME


def test_adding_a_photo_to_a_shared_entry_needs_the_tick(all_on, volunteer):
    entry = shared(volunteer, PUBLIC)
    with pytest.raises(JournalError):
        services.add_photo(entry, photo())
    services.add_photo(entry, photo(), agreed=True)
    entry.refresh_from_db()
    assert entry.photos_agreed and entry.photos.count() == 1


def test_a_hidden_entry_serves_no_photo_to_others(all_on, volunteer, people):
    from django.utils import timezone

    entry, image = with_photo(volunteer, PUBLIC)
    entry.hidden_at = timezone.now()
    entry.save()
    assert media.find(image.key, people["mona"]) is None
    assert media.find(image.key, volunteer) is not None


def test_a_photo_stops_when_photos_go_off(all_on, monkeypatch, volunteer, people):
    _, image = with_photo(volunteer, PUBLIC)
    monkeypatch.setattr("apps.memories.config.photos_enabled", lambda: False)
    assert media.find(image.key, people["mona"]) is None


def test_a_no_photos_mark_added_later_stops_serving_photos(all_on, volunteer, people, vera_day):
    from apps.memories.models import NoPhotos

    entry, image = with_photo(volunteer, PUBLIC, day=vera_day)
    assert media.find(image.key, people["mona"]) is not None
    NoPhotos.objects.create(event=vera_day)
    assert media.find(image.key, people["mona"]) is None


def test_sharing_words_with_photos_on_a_no_photos_day_is_refused(all_on, volunteer, vera_day):
    entry = services.create(volunteer, "Hi", day_id=vera_day.pk)
    services.add_photo(entry, photo())
    from apps.memories.models import NoPhotos

    NoPhotos.objects.create(event=vera_day)
    with pytest.raises(JournalError):
        services.share(entry, PUBLIC, agreed=True)


def test_a_minors_photos_stay_only_me(all_on, minor, volunteer):
    from apps.memories import config

    entry = services.create(volunteer, "Hi")
    services.add_photo(entry, photo())
    minor(volunteer.email)
    # the minors switch is off, so the journal itself is closed to a minor
    assert not config.minors_enabled()
    with pytest.raises(JournalError):
        services.share(entry, PUBLIC, agreed=True)


def test_a_minor_cannot_use_the_journal_at_all(journal_on, minor, volunteer):
    minor(volunteer.email)
    with pytest.raises(JournalError):
        services.create(volunteer, "Hi")

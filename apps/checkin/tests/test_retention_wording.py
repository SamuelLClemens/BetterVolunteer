"""BV2-7c: the retention sentences on the consent screen and in the privacy draft state the number the purge really uses, and the old open-ended sentence is gone."""

import json
import re

from django.conf import settings

from apps.pages import drafts


def _consent_source():
    return (settings.BASE_DIR / "apps/checkin/templates/checkin/consent.html").read_text("utf-8")


def _days():
    data = json.loads((settings.BASE_DIR / "data/checkin.json").read_text("utf-8"))
    return data["location_retention_days"]


def test_consent_screen_names_the_retention_number_in_the_setting():
    found = re.findall(
        r"Location results are removed (\d+) days after you check out", _consent_source()
    )
    assert found == [str(_days())]


def test_consent_screen_no_longer_says_results_are_kept_until_the_account_is_deleted():
    assert "They are kept until you delete your account" not in _consent_source()


def test_privacy_draft_names_the_same_number_and_keeps_the_account_sentence():
    page = json.loads(drafts.DRAFTS.read_text("utf-8"))["pages"]["privacy"]
    section = next(s for s in page["sections"] if s["heading"] == "How long we keep it")
    text = " ".join(section["body"])
    assert f"ocation results are removed {_days()} days after you check out" in text
    assert "Your account and records stay until you delete your account." in text


def test_every_locale_carries_the_number():
    for po in (settings.BASE_DIR / "apps/checkin/locale").glob("*/LC_MESSAGES/django.po"):
        text = po.read_text("utf-8")
        assert "kept until you delete your account" not in text, po
        assert f"removed {_days()} days after you check out" in text, po

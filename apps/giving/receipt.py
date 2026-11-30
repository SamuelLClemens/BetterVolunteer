"""Receipt wording of a money donation: a PLACEHOLDER. What a receipt or acknowledgement must say, and about tax, is for Omer Hanegbi or Omri Siri (legal items 567 and 587); until they answer, every donor sees only that no receipt wording exists yet, and no sentence here claims or denies a tax benefit."""

from django.utils.translation import gettext as _

PLACEHOLDER = "placeholder"


def wording(country):
    """The text shown after a gift. `country` is accepted so each country can get its own wording once counsel gives it; today both read the same placeholder."""
    return _(
        "Thank you. This page does not issue a tax receipt, and Better Volunteer makes no statement about tax treatment. Receipt wording is still being reviewed."
    )


def issued(donation):
    """No receipt is issued by the site while the wording is a placeholder."""
    return donation.receipt_wording != PLACEHOLDER

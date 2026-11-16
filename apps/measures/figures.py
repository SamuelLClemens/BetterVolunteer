"""Every measure of section 13 for one country, counted once from the stored rows: each key maps to {metro id: value}. A country is read alone, so no figure ever adds the United States to Israel."""

from . import days, hours, people


def for_country(country, win):
    opportunities, posting = days.opportunities(country, win)
    return {
        "north_star": hours.north_star(country, win),
        "opportunities": opportunities,
        "posting": posting,
        "show_up": days.show_up(country, win),
        "second_day": hours.second_day(country, win),
        "spots": days.spots(country, win),
        "redemptions": people.redemptions(country, win),
        "repeat": people.repeat_redemptions(country, win),
        "pilot_nonprofits": people.claimed_nonprofits(country),
        "pilot_businesses": people.pledged_businesses(country),
        "pilot_members": people.active_members(country, win),
        "pilot_auto": hours.auto_share(country, win),
        "pilot_verify": hours.verify_time(country, win),
        "pilot_fraud": hours.fraud_share(country, win),
    }

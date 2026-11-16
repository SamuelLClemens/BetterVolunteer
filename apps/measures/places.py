"""Where a figure belongs: the launch metro of a volunteer day, a nonprofit, a pledged business or a verified entry, by the city rules of SU1 (apps/orgs/metros.py). A remote day is in no metro, and a place outside every listed metro is counted nowhere."""

from apps.orgs import metros


def of_org(country, city, claim_city):
    """The metro of a nonprofit or a business: its own city, else the city its register entry gave."""
    return metros.metro_id_of(country, city) or metros.metro_id_of(country, claim_city)


def of_day(country, city, remote, org_city, claim_city):
    """The metro of a volunteer day: none for a remote day, else the day's city, else its nonprofit's."""
    if remote:
        return ""
    return metros.metro_id_of(country, city) or of_org(country, org_city, claim_city)


def of_entry(country, event_id, city, remote, org_city, claim_city):
    """The metro of a verified entry: the day it was spent on when it has one, else its nonprofit's place."""
    if event_id is None:
        return of_org(country, org_city, claim_city)
    return of_day(country, city, remote, org_city, claim_city)

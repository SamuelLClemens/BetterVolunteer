"""Where a register entry sits for browsing (L7): a US state read from the "City, ST" the loads write, or, where a register gives no region (Israel), the first letter of the city."""

import re

# The places a US register gives a two-letter code for: states, the District of Columbia, territories and military mail.
US_REGIONS = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina", "SD": "South Dakota",
    "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont", "VA": "Virginia",
    "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
    "AS": "American Samoa", "GU": "Guam", "MP": "Northern Mariana Islands", "PR": "Puerto Rico",
    "VI": "U.S. Virgin Islands", "AA": "Armed Forces Americas", "AE": "Armed Forces Europe",
    "AP": "Armed Forces Pacific",
}  # fmt: skip
UNKNOWN = "-"  # the region of an entry whose city text gives none; the page calls it "Not given"
STATE_SUFFIX = re.compile(
    r"(?:^|, )([A-Z]{2})$"
)  # how `base.place` writes a US place: "Austin, TX", or just "TX" when the register gave no city


def us_region(city):
    """The state code a US place ends with ("Austin, TX" gives TX), or UNKNOWN when the register gave no state."""
    found = STATE_SUFFIX.search(city or "")
    return found.group(1) if found else UNKNOWN


def us_city(city):
    """The city part of a US place ("Austin, TX" gives Austin); empty when only a state was given."""
    return STATE_SUFFIX.sub("", city or "")


def letter_region(city):
    """The first letter of the city, upper-cased, for a register that gives no state or district; UNKNOWN for a city that starts with no letter."""
    for char in str(city or ""):
        if char.isalpha():
            return char.upper()
    return UNKNOWN

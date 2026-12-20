"""Ukrainian: a month with a day takes the genitive (E), Django's own file uses the nominative (BV-LANG4)."""

MONTH_DAY_FORMAT = "j E"
DATE_FORMAT = "j E Y р."  # no leading zero on the day

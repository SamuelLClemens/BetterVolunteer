# After-good socials (slice SO3)

A partner business hosts a social after a volunteer day; the people who were on the day see it, and the recap lets a crew ask its own. Four switches, all OFF (`data/socials.json`: `socials_enabled`, `alcohol_enabled`, `sponsored_enabled`, `minors_enabled`; legal items 358 to 365, owner questions 366 to 369); the sandbox forces them ON.

- A business (approved, live pledge) proposes a social for a day in its own country; the nonprofit's team accepts or declines first (`hosting.py`, `manageviews.py`). Nobody else sees a proposal.
- A member sees it only on the day page or the recap, only if they were on the day, are an adult and have not said Not for me (`member.py`, `access.py`). It is never an ad elsewhere.
- Answers are private: a business sees counts of people only, never under 10 (`apps/measures/rules.py`). Answers are in "Download my data" and deleted 30 days after the social (`purge.py`).
- Crew invites are in-app notices only (`invites.py`, kind `social_invite`). Switch off: no query, no page, no notice.

## Entry points
- Rules: `hosting.py` (propose, cancel, accept), `replies.py` (Going, Not for me, size limit), `member.py` (what a member sees), `invites.py` (ask the crew).
- Pages: `views.py`, `manageviews.py`; parts for other apps are `{% social_panel event %}`, `{% social_recap event %}` and `{% socials_link org %}` in `templatetags/socials_parts.py`.
- Purge: `manage.py purge_socials` (also run by `notify_openings`).

## Change recipes
- Numbers → `data/socials.json`. Notice words → `apps/notify/socialkinds.py`. Notes for the next slice: `NOTES.md`.

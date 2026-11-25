# Crews and bring a buddy (slice SO1)

Small private groups (2 to 12 people: friends, family, coworkers, classmates) that sign up for a volunteer day together, and one held place for a friend. Both are OFF (`data/crews.json`: `crews_enabled`, `buddy_enabled`; legal items 197 to 203, owner questions 204 to 207); the sandbox forces them ON.

- A crew is invited by a link and its page is members-only (404 to everyone else); its level grows from the verified hours its members worked together on the days it signed up for (`level.py`).
- A crew sign-up joins the member who presses and holds a place for every other member for 24 hours, never past the day's start (`signup.py`, `holds.py`); each takes their own place with one tap or lets it lapse. A buddy share holds one place for a friend the same way (`buddy.py`).
- A held place counts against the day's places only while it is held and its time has not passed (`apps/events/capacity.py`, `holds.annotate_held` in the list queries). Both switches off: no query, no page, no notice.
- Days with roles are not built (owner question 207); no age rule is built (`apps/quests/minors.py` says nobody is a minor).

## Entry points
- `rules.py` crews: start, join by link, leave, leader. `signup.py` the crew sign-up. `buddy.py` share and claim. `holds.py` live count, lapse, confirm, release.
- Pages: `views.py` (crews), `dayviews.py` (actions on a day's page), `buddyviews.py`; the day page part is `{% crew_panel event %}` and `{% crew_hold event %}` in `templatetags/crew_parts.py`.
- Lapse: `manage.py lapse_holds` (also run by `notify_openings` once a switch is on).

## Change recipes
- Numbers (sizes, hold hours, level hours) → `data/crews.json`. Notice words → `apps/notify/crewkinds.py`. Notes for the next slice: `NOTES.md`.

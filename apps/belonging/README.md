# Recaps, kudos, day chat, follows and the calm list (slice SO2)

What happens after a volunteer day and around it. Every part is OFF (`data/belonging.json`: six `*_enabled` switches and `minors_enabled`; legal items 208 to 217, owner questions 218 to 222); the sandbox forces the six switches ON.

- A recap is made when a check-out is saved (`signals.py`, `recaps.py`), inside two hours of the check-out; only its member opens it (`recapviews.py`, `recappage.py`). The team reports one number for a finished day (`outcomes.py`, `teamviews.py`). Kudos come from a fixed list to people met on the day (`kudos.py`, `people.py`).
- The day chat is for the people signed up: posting opens 48 hours before the start and stops when the day ends, it stays readable 72 hours, then closes (`chat.py`, `chatviews.py`). Staff hide in the admin (`moderation.py`, `admin.py`). `manage.py purge_chat`, also run by `notify_openings`, deletes old messages.
- A member follows nonprofits and may show connections they are going (`follows.py`, `followviews.py`). The calm list (`calm.py`) ends with "You are caught up".
- Every part asks `access.py` first: the switch, a signed-in member, never a minor (`apps/quests/minors.py`, called through the module). No age is stored.

## Entry points
- Other apps' pages draw their parts only through `templatetags/belonging_parts.py`: `{% belonging_panel event %}` (day page), `{% follow_button org %}` (nonprofit page), `{% outcome_link event org %}` (team's day page), `{% privacy_row %}` (Settings > Privacy).
- Notice `recap_ready`: `apps/notify/belongingkinds.py`. Download my data: `export.py`.

## Change recipes
- Numbers, kudos kinds and chat reasons → `data/belonging.json`. Notes for the next slice: `NOTES.md`.

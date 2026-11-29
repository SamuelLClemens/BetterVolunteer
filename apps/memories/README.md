# The journal and photos (slice JR1)

A member's private journal of the days they volunteered. Every part is OFF (`data/memories.json`: four `*_enabled` switches and `minors_enabled`; legal item 150, owner and legal questions 310 to 316); the sandbox forces the first four ON.

- An entry is Only me when written. The member may tie it to a day or nonprofit where they have verified hours (`rules.py`, `services.py`).
- Photos are re-encoded without location data by `apps.media`; a day marked No photos, or with a cause in `no_photo_causes`, refuses them.
- Sharing uses the PV1 audience choice; a photo goes beyond Only me only with the tick "Everyone shown agreed".
- Reports: `reporting.py`, `moderation.py`, admin `admin.py`. Photo reports use `safety:report_image`.
- Every part asks `access.py` first: the switch, a signed-in member, never a minor.

## Entry points
- Pages: `/memories/` (`views.py`, `urls.py`; docs/SITEMAP.md). Other apps draw parts through `templatetags/memories_parts.py`: the Settings row and the home card.
- Calm list source: `apps/belonging/calm.py`. Download my data: `export.py`.

Notes for the next session: `NOTES.md`. Tests: `uv run pytest apps/memories`.

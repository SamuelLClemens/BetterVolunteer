# Talent search (TL1)

Members who opt in are found by approved businesses and nonprofits.

- `models.py`: `Openness` (the two flags, the parts each side sees, area and name, an opaque reference), `Contact` (a message or an invitation), `OrgDay` (a business's daily count).
- `choices.py`: save a member's choices; a minor's flags stay off; the reference changes when a flag turns off.
- `search.py`: who may search, the four filters (skill, cause, verified hours, area) and the results, built only from G11's `record.build` with the parts chosen for that side.
- `contact.py`: messages (daily cap per business) and invitations (weekly cap per member), with messaging's rules and silent block.
- `views.py`, `urls.py`: `/talent/`, `/talent/save/`, `/talent/find/<slug>/`, `/talent/find/<slug>/write/`.
- `export.py`: the member's own copy in "Download my data".
- `config.py`, `data/talent.json`: the two switches and the DRAFT numbers.

Switches (docs/SWITCHES.md): `employer_search_enabled` and `nonprofit_search_enabled` are OFF
(legal items 147 and 148, owner and legal items 430 to 438).

Tests: `uv run pytest apps/talent`. Slice notes: `NOTES.md`.

# Professional side (G11)

The professional side of a member's profile and the record link.

- `parts.py`: the four parts (hours, endorsements, recommendations, badges and level).
- `record.py`: builds a part from verified hours, accepted endorsements and badges.
- `access.py`: the audience of each part (PV1) and who may see it.
- `links.py`: make, revoke and open a record link; only the token's SHA-256 is stored.
- `views.py`, `urls.py`: `/professional/`, `/u/<handle>/professional/`, `/record/<token>/`.
- `config.py`, `data/professional.json`: the DRAFT switches and numbers.

Switches (docs/SWITCHES.md): `page_enabled` is ON; `view_enabled`,
`recommendations_enabled` and `record_link_enabled` are OFF (legal items 330 to 334).

Tests: `uv run pytest apps/professional`. Slice notes: `NOTES.md`.

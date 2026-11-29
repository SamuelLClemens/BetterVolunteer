# Slice G11 notes: the professional side and the record link

## What was built
- A separate app with two tables, `PartAudience` (one audience per part and member; no row means Only me) and `RecordLink`. The shared profile editor is untouched except one `{% professional_row %}` line on Settings > Privacy.
- Four parts: verified hours by skill and cause, endorsed skills, accepted recommendations, badges and level. Each part has its own audience, read by `apps.audience.services.can_see` (PV1): staff have no back door, blocks apply, and a minor's Public becomes Connections.
- A record link is made for chosen parts with an expiry the member sets (at most `link_max_days`) and can be revoked. The token comes from `secrets.token_urlsafe(24)`; only its SHA-256 is stored, so the address is shown once, in the POST response.

## Rules the tests hold
- An expired, revoked, unknown, off-switch, withdrawn or minor's link all answer the same 404 page.
- A hidden (declined) recommendation never appears: `endorse.public_view` returns accepted ones only.
- No rating, flag or reliability number is built, drawn or imported (RT1); `test_record.py` checks the source and the pages.
- A recommendation shows the first name and role, never the nonprofit.
- The record link page sends `Referrer-Policy: no-referrer`, `noindex` and no cache.

## Switches (`data/professional.json`, DRAFT)
- `page_enabled` ON. `view_enabled`, `recommendations_enabled`, `record_link_enabled` OFF; all three are ON in the sandbox (`data/sandbox/overrides.json`).
- Legal items 330 to 334, owner items 335 to 337 in docs/PLAN.md.

## Choices and limits
- A volunteer day counts toward every skill its role asks for, so the skill lines may exceed the total (owner item 336).
- Hours by skill come from the role's required skills; a day without a role counts only toward the total.
- Not built: talent search (TL1), a company's view, certificates and credentials (PS1), a count of who opened a link (item 333 (b)).
- `is_minor` is False for everyone today, so the minor rules are tested with a patch.

## Tests
- `uv run pytest apps/professional` (record, access, links, pages).

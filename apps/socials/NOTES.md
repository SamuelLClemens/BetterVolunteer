# Notes: after-good socials (SO3)

Built 2026-11-30 by a build session (Sonnet, chosen by the owner by starting the session). All four switches are OFF (`data/socials.json`); the sandbox forces them ON (`data/sandbox/overrides.json`). Legal items 358 to 365 and owner questions 366 to 369 are in `docs/PLAN.md`.

## What it does
- Hosting (`hosting.py`): `partner(org)` is an approved business with a live pledge (`pledges.current(org).live`). `create` refuses a day of another country, a start before the day ends or later than 72 hours after it, one under 2 hours from now, a size outside 4 to 40, a web address, a domain name or an @ in the place or the one line, and alcohol while its switch is off. One live social for each business and day (a database constraint). `decide` is for the nonprofit's owner, admins and the roles that run days; accepting needs the start to be ahead. `cancel` is the business's.
- What a member sees (`member.for_event`): a signed-in adult who is signed up for the day or checked in to it, only an accepted social, only before it starts, only while the business is still a partner, never one the member declined (Not for me hides it for good). Alcohol socials are hidden while that switch is off. The perk shows as "Sponsored" only while its switch is on and never to a member who bought ad-free.
- Answers (`replies.answer`): "going" is checked against the size limit inside one transaction with the social row locked. `going_count` is the only number that leaves the app, and the pages show it through `apps/measures/rules.count` (under 10 reads "Fewer than 10").
- Crew (`invites.invite`): from the recap a member of a crew that signed up for the day (`CrewDay`) asks the other adults of the crew who were on the day. One in-app notice for each person and social (`notices.send` dedups on the key). The page says only that the crew is asked.
- Privacy: `Reply` is not in the admin, is in `accounts.export_data` for its own member only, goes with the account, and `purge.py` deletes replies 30 days after the social starts (`manage.py purge_socials`, run by `notify_openings` while socials are on). `Social` is read-only in the admin.
- Draw: other apps load `socials_parts`; nothing else of this app is imported by them.

## Not built, and why
- A notice to the nonprofit or the business on a proposal or an answer (owner question 369): the team page is the place.
- Email or push for a crew invite (item 365).
- More than one social for a day, or a business without a pledge (owner question 367).
- Any age rule: `apps/quests/minors.py` `is_minor` says nobody is a minor today; every entry asks it after the switch (items 86, 362).
- A list of who is going, anywhere (item 363).

## For the next slices
- A reply count that a business sees must go through `apps/measures/rules.count`; do not add a second path.
- If an age band is added, `member.py` and `replies.py` already refuse a minor when `minors_enabled` is off; check `access.py` first.

## Traps found
- Tests monkeypatch `apps.socials.config.<name>`; a fixture that imports the switch by name would not see it, so modules call `config.<name>()`.
- `CheckIn` has the constraint `checkin_open_until_checked_out`: a test check-in needs `checked_out_at` and methods.
- "Fewer than 10" also appears in intro text, so a test that looks for the count reads "People coming: ...".
- A test of an admin page cannot use `admin_user` here (it is an organization member); test the ModelAdmin methods with `rf`.

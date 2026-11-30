# giving: what a business pledges to members (BZ4; OFF)

One record for every promise a business makes, staff approval, the level rule and the guards that keep hours out of money. No member receives anything here; BZ5 to BZ9 build on it. Paths: `docs/SITEMAP.md`.

- Switch: `pledges_enabled` in `data/giving.json` (DRAFT, OFF; items 560, 561, 574, 575). Off: every page answers 404 and the business page shows nothing.
- Record (`models.py`): `GivingPledge` of kind item, service, gift_card, discount_total or donation (closed list: no cash, no points, no hours); `PledgeLine` is the add-only log.
- Rules (`services.py`): owners and admins of an approved business make and change pledges; staff approve or reject (admin, superusers); a change to an approved pledge returns it to waiting.
- Text screen (`screen.py`): refuses wording that ties money to hours or promises cash or points.
- Page part (`public.py`, `_public.html`): approved, unexpired pledges under "Stated by the business", drawn by `apps/bizpage/public.py` `extras`.
- Engine: `benefits.Offer.level_rule` (up or exact, `gate.level_fails`) and `claim_mode` (paced or open, unread until BZ5).
- Guards: `tests/test_no_hours_to_money.py` (rule 1: no hours field or per-hour wording; rule 8: the engine, gate, ranking and tiers never read a pledge).
- Money donations (BZ8b, OFF, no provider): `pay.py`, `donations.py`, `payviews.py`, `receipt.py`, `Donation`; steps in `docs/DONATE.md`.
- Notes for the next slices: `NOTES.md`.

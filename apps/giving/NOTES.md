# giving: notes for the next slices (BZ5 to BZ9)

- `GivingPledge.offer` (one to one) links the `benefits.Offer` made for an item or service (BZ5, below); `claim_mode` "open" is read from BZ5 on.
- Rule 1 (item 561): no hours field, rate or "per hour" anywhere in this app; `tests/test_no_hours_to_money.py` scans its models, forms and templates. A new field named for hours or a rate fails the build.
- Rule 8: the engine, gate, ranking and tiers never read a pledge or a donation. Keep new code in `apps/benefits` and `apps/bizpage/tiers.py` free of `apps.giving`.
- Amounts are stated by the business and never checked or moved by the site; a gift card's units are worked out from total and face value.
- An audience of all members stores level 0; "level_up" and "level_exact" need a level from 1 to the top of the ladder.
- Approval is superuser-only in the admin (like offers); editing an approved pledge sends it back to waiting.
- Open for Omer Hanegbi or Omri Siri: items 560, 561, 574, 575. Owner questions 576, 577, 580 (limits `max_units`, `max_open_pledges` are DRAFT).
- BZ8b scaffold: `donation_pay_enabled` needs `money_donations_open`, `donate_enabled` and a registered provider too; the fake provider lives in test code only. Open for Omer Hanegbi or Omri Siri: items 587, 588, 589. Never ON in the sandbox.

## BZ5: free items and services (grants_enabled; items 562, 573, 575)

- Approval of an item or service pledge makes one `benefits.Offer` (`grant.make_offer`): state approved at once (staff just approved the pledge), `claim_mode` "open", `value_per_unit` 0 (no amount is stated for these kinds), one per member, all stock released at once. Switch off or another kind: no offer.
- Once the offer exists, the number, level, place, dates, kind and sizes cannot change (members claimed under them); a change of title or terms pauses the offer (pending) until staff approve again; withdraw or reject ends it (the daily `close` returns unclaimed units, claimed vouchers stay good).
- Sizes: `PledgeOption` rows (label, units) must add up to the pledge's units. The claim picks one; `Reservation.option_label` keeps it (additive). A size is counted under the member lock then the offer row lock, so the last unit of a size is never given twice.
- Benefits reads only `claim_mode` (rule 8): `gate.refusal` adds the minor check for open offers (no minor claims a free item); the generic `benefits:claim` refuses open offers (`use_form`) so the size is always picked on `/rewards/free/`. Giving draws the Claim form on the wall through `{% grant_claim offer %}`.
- A member whose level moved past an exact level keeps the unit already claimed but sees no Claim. Counts of claims a business sees go through `grant.claimed_cell` (floor of 10).
- Dates: a pledge with no last day stays open `grant_days` (90, DRAFT) and a claimed unit is usable `grant_use_by_days` (30, DRAFT) after it ends; the founder confirms both.

## BZ7: a discount total (discount_totals_enabled; items 565, 578)

- New optional pledge fields (additive migration 0004): `extra_percent` (1 to 100, the business's own percent beyond the base discount; the form never names a rate) and `member_limit_minor` (stated only, never counted per member). Only kind discount_total may set them.
- The Scan amount (G3 `Redemption.purchase_cents`) is the bill before the discount, so "recorded so far" = bills in the pledge's currency and dates x `extra_percent` / 100: extra discounts only, the base is not counted (item 578 default). Worked out on each read in `discount.py`, stored nowhere; a scan with no amount adds nothing; with no percent stated the figure is Not measured.
- The team sees it only from 10 members (distinct members, `rules.FLOOR`), else the floor's words; never a figure per member. The public sees the stated total, percent, limit, last day and Open or Fully used, never the recorded figure. At the cap the team page asks them to raise the total (Change: it goes back to staff), end it (Withdraw) or keep giving members the base discount.
- Off: the words show as BZ4 had them and nothing else; no page of its own exists, so there is no 404 to add. Open: items 565, 578; owner question 576.

## BZ8a: a donation pledge (donation_pledges_enabled; items 566 to 568)

- Additive migration 0005: `cadence` (once or yearly; required for a donation while the switch is on) and `show_name` (opt in to being named). Only kind donation may set them. The amount stays the stated total; no field takes a payment.
- Private: `public.listing` leaves donation pledges out while the switch is on. `public.supports` is true only for an approved donation pledge with `show_name` and a `paid_outside` line, which only a superuser adds (`services.mark_paid`, admin action). It never shows an amount or the cadence.
- The team page says "Pledged: nothing has been received yet" until then. No Pay control; `pay.is_open` and `money_donations_open` are untouched. Open: items 566 to 568; owner question 579.

## BZ6: a gift card amount (gift_amounts_enabled; items 563, 564, 580, 582)

- Approval of a gift card pledge makes one paced `gift_card` Offer (`grant.make_offer`): units = total // face value (worked out in `services._fill`), `value_per_unit` = the face value in whole money, one per member, the engine's daily release. The total and the face value lock once an offer exists (`grant.LOCKED`); withdraw and make a new pledge.
- The gate treats every cash kind alike, without reading any pledge: the order is fewest benefits in the window, then the earlier account (no hours, owner question 582), no early window for higher levels (`gate.opens_for(..., cash)`), never a minor, never in benefits-safe mode, and always inside `cash_yearly_cap` (null = nobody, in production).
- The sandbox forces the switch and sets a made-up cap (100 USD, 400 ILS a year) through `set.benefits` in `data/sandbox/overrides.json`; `data/benefits.json` stays null. Setting the real cap is the owner's decision (item 155).
- The team page (`gift.team_view`) shows the cards and the remainder after saving; the form has no live preview (no inline script). No card code or number is stored anywhere: the business hands over a card it issues itself against the D3 voucher.
- Open: items 563, 564, 580; owner question 582.

## BZ9: prize draws (individual winners; OFF)
- A draw pledge (`GivingPledge.draw`) gives exactly one item, service or gift card (`services._draw_terms`). Approval makes no offer: `grant.make_offer` opens the `Draw` instead (`draw.open_for`), with a seed from `secrets` and its SHA-256 commitment shown from the start; `grant.stop` cancels an open draw.
- One entry per member (`DrawEntry`, unique), and the row holds nothing else: no hours, level, claims or donations, so nothing can weigh it. Entry checks (`draw.entry_refusal`) are the gate's own: active, not under review, the level and area rule, never staff, the business's own team or a minor, and for a gift card never benefits-safe mode and inside the yearly cap.
- At the close (`draw.run`, from `run_due` in `notify_openings`) the list is frozen in entry order and its count and SHA-256 fingerprint recorded; round N picks `HMAC-SHA256(seed, "draw:N:fingerprint") mod remaining` from the list minus earlier rounds' members. The seed is shown only after the draw (page and admin), so anyone with the list can repeat it.
- The member drawn has `draw_accept_days` to answer. Decline or no answer passes to the next round, up to `draw_rounds`; then the draw is unclaimed. Accepting makes a one-unit open offer and claims it for the member in the same transaction (`draw._prize`, `engine.claim_offer`); a refusal by the full gate rolls it back and leaves the answer open. The offer has no pledge link, so it is on no list (`grant.listed`, the wall).
- The team page shows the state, the count only from 10 (`rules.count`) and the winner's chosen name only after acceptance (`draw.team_view`).
- Entry lists are deleted `draw_keep_days` after the close once the draw is finished (`draw.purge`); the count and fingerprint stay. `_draw_numbers` refuses a keep period shorter than the accept days times the rounds.
- Sandbox: `apps/sandbox/seeds/s90_draws.py` (one open draw with 12 neighbours, one drawn for Sam; the made-up seed is searched so the published method lands on Sam).
- Open: items 570 to 572, 581, 621, 622. Not built: more than one winner (`winners_count` is fixed at 1 by a check constraint), the identity check at entry (item 581 b).


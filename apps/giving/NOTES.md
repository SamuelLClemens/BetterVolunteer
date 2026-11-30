# giving: notes for the next slices (BZ5 to BZ9)

- A pledge becomes an offer only in a later slice: `GivingPledge.offer` (one to one, empty now) is where BZ5 links the `benefits.Offer` it creates. `claim_mode` "open" is read from BZ5 on; today every offer is paced.
- Rule 1 (item 561): no hours field, rate or "per hour" anywhere in this app; `tests/test_no_hours_to_money.py` scans its models, forms and templates. A new field named for hours or a rate fails the build.
- Rule 8: the engine, gate, ranking and tiers never read a pledge or a donation. Keep new code in `apps/benefits` and `apps/bizpage/tiers.py` free of `apps.giving`.
- Amounts are stated by the business and never checked or moved by the site; a gift card's units are worked out from total and face value.
- An audience of all members stores level 0; "level_up" and "level_exact" need a level from 1 to the top of the ladder.
- Approval is superuser-only in the admin (like offers); editing an approved pledge sends it back to waiting.
- Open for Omer Hanegbi or Omri Siri: items 560, 561, 574, 575. Owner questions 576, 577, 580 (limits `max_units`, `max_open_pledges` are DRAFT).
- BZ8b scaffold: `donation_pay_enabled` needs `money_donations_open`, `donate_enabled` and a registered provider too; the fake provider lives in test code only. Open for Omer Hanegbi or Omri Siri: items 587, 588, 589. Never ON in the sandbox.

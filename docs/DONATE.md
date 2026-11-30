# Money donations and wallet pay (BZ8b scaffold, shipped OFF)

Status: built, switched OFF, no provider. Nothing here moves money. Legal wording is a placeholder: items 587 to 589 in `docs/PLAN.md`, for Omer Hanegbi or Omri Siri.

## What exists
- `apps/giving/pay.py`: the gate. Open only when all four hold: `donation_pay_enabled` (`data/giving.json`), `money_donations_open` (`data/launch.json`), `donate_enabled` (`data/impact.json`) and a registered provider.
- `apps/giving/payviews.py`, `donations.py`: the donate page, checkout, and the two wallet calls. Signed-in adults only; whole amounts between `donation_min_minor` and `donation_max_minor`.
- `apps/giving/models.py` `Donation` and `giving/0002`: the record. Receipt wording is `placeholder`.
- `apps/giving/receipt.py`: placeholder text that claims nothing about tax.
- `apps/sponsors/payments.py`: the wallet interface (`wallet_methods`, `complete_wallet`) a provider may add to the existing `start` interface.
- `apps/giving/static/giving/wallet.js`: Payment Request button; shown only when the browser reports it can pay.
- Tests force the gate with the fake provider (`apps/giving/tests/test_pay.py`). The sandbox never forces it.

## Remaining owner steps (none done here)
1. Register the entity (`docs/ENTITY.md`).
2. Answer legal items 587 to 589 and 153, 567 to 569.
3. Open a merchant account with a payment provider and read its terms.
4. Write a provider module that registers itself in `apps/sponsors/payments.py`. Credentials come from environment variables on the server, named in the provider module's own docs, never in the repository.
5. Apple Pay: the provider or Apple issues a domain-association file; serve it at `/.well-known/` for the live domain, then verify the domain in the provider's dashboard.
6. Google Pay: register the business with Google Pay and obtain a merchant id; give it to the provider module through the server environment.
7. Record the decision, then set `money_donations_open`, `donate_enabled` and `donation_pay_enabled` true, one commit each.
8. Link the Donate card on the Impact page to `/donate/money/` (not done: it still points at `donate_url`).

## Rules kept
- No card or bank field on our pages; the provider's page or the wallet sheet takes them. Wallet details are passed to the provider and never stored or logged.
- A donation buys nothing and never converts volunteer time into money (rules 1 and 8).
- `Permissions-Policy` allows `payment` for the donate page alone, and only while the gate is open.

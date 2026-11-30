# Wallet pass for the member card (slice D6)

Status on 2026-11-30: built, OFF. Switch: `google_enabled` in `data/wallet.json`. Code: `apps/rewards` (`walletconfig.py`, `passdata.py`, `googlewallet.py`, `wallet.py`, `walletviews.py`). Legal items 583 to 586 in `docs/PLAN.md`.

## What the pass is

- A Google Wallet loyalty pass for the member's own card. It holds the member's display name, the card number and a QR code that carries the printed card link (`/p/<code>`), so it needs the printed card switch (`data/paper.json` `card_print_enabled`) to be on.
- It never shows a level, hours or Active status: they would go stale on the phone. A business scans the code and sees the live status on the check page.
- Replacing the printed card (reissue) ends the code in the pass. The member opens the card page and adds the pass again.
- Costs nothing: the Google Wallet API for passes has no fee. Nothing here stores a pass or calls Google from the server; the member's browser follows a signed link.

## Owner steps (nothing is committed; the key goes only into Secret Manager)

1. Open the Google Pay and Wallet Console (pay.google.com/business/console) with the project's Google account and create an issuer. Note the numeric issuer ID.
2. In the Google Cloud project, enable the Google Wallet API and create a service account. Create no key file in the repository. In the console, add that service account's email address under the issuer's users.
3. Create a JSON key for the service account, put its private key (the PEM) into Secret Manager through a script that reads the clipboard, as `scripts/store-db-secret.sh` does; never paste it at a Terminal prompt, in chat or in a file in this repository. Delete the downloaded file afterwards.
4. Give the Cloud Run service three environment values: `BV_WALLET_ISSUER_ID` (digits), `BV_WALLET_SA_EMAIL` and `BV_WALLET_SA_KEY` (from Secret Manager). Without all three the button never shows.
5. While the issuer is in demo mode only test accounts added in the console can save a pass. Request publishing access in the console (Google reviews the class) before real members use it; the class is created by the signed link on first use, with review status under review.
6. After counsel answers items 583 to 586, a pull request sets `google_enabled` to true (rollback: false). Deploys run daily at 04:23 UTC, or by hand.

## How an Apple Wallet pass would be added later (not built; item 586)

`passdata.PassData` is wallet neutral. Apple needs a paid developer account, a Pass Type ID and a signing certificate. Then: one module that turns `PassData` into a signed `.pkpass`, one view, one entry in `wallet.PROVIDERS` and its own switch (`apple_enabled` is reserved). The card page, the pass data and the tests of the data stay as they are. Donations, Apple Pay and any payment wait for the entity and payment review (BZ8b, items 153 and 569).

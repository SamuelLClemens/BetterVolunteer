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

## Decision pack for items 583 to 586 (BVA-19, 2026-12-10)

For the owner. Nothing is decided here and nothing is recommended. This is information only, not legal, tax, financial or contract advice: legal points go to Omer Hanegbi or Omri Siri, and the owner signs off. Each item in `docs/PLAN.md` is a yes or no with a "default planned" that is a build default, not an answer. Today `google_enabled` and `apple_enabled` are `false` in `data/wallet.json`.

### Item 583: what the pass holds on a phone

Question: may the pass show the member's display name and card number, with a QR code that carries the printed card link `/p/<code>`, and no level, hours or Active status? Is the member told what it holds?

| Option | What it means in practice |
| --- | --- |
| (a) Yes | The pass shows name and card number and carries the card QR. A business scanning it sees live status on the check page. Nothing goes stale on the phone. |
| (a) No | `google_enabled` stays `false`; the printed card works alone. No code change. |
| (b) Yes | The card page already says in one sentence what the pass holds (built). |
| (b) No | Needs a small text change before ON. |

Facts:
- The pass lives in the member's Google account and on the phone, not only on this site. ESTIMATED: only one Google source found on where wallet data is kept ([Google Payments Privacy Notice](https://payments.google.com/payments/apis-secure/get_legal_document?ldi=350645), which covers payment methods, not loyalty passes), plus our own design (`passdata.py`, same author, not independent).
- The QR carries the long-lived printed card link; reissuing the card ends the code in the pass (our code, `docs/WALLET.md` above; one source).

### Item 584: Google's terms and review

Question: do Google's terms allow a volunteer card for a nonprofit programme, who accepts them, and does the programme name and logo need Google's review?

| Option | What it means in practice |
| --- | --- |
| Owner's Google account accepts the terms and requests publishing access | Steps 1 to 5 above. Until Google approves, only test accounts added in the console can save a pass. |
| Wait | The button never shows (three environment values unset). No cost. |
| Counsel reads the terms first (the owner's choice; no session reads them for the owner) | Item 584 (a) answered in writing before step 1. |

Facts:
- A new issuer starts in demo mode: passes carry a TEST ONLY mark and only admins, developers and added test accounts can save them. Publishing access is requested in the Google Pay and Wallet console after a business profile, at least one pass class and screenshots; Google reviews and notifies. Sources: [loyalty onboarding](https://developers.google.com/wallet/retail/loyalty-cards/getting-started/issuer-onboarding), [offers: request publishing access](https://developers.google.com/wallet/retail/offers/test-and-go-live/request-publishing-access), [generic: request publishing access](https://developers.google.com/wallet/generic/getting-started/request-publishing-access). ESTIMATED as to independence: all three are Google pages; no second publisher was found.
- Fee: none of the pages read states a fee for publishing access. Not proved; read the Additional Terms in the console. UNKNOWN beyond that.
- Terms text itself (acceptable use, nonprofit use): not read. UNKNOWN.

### Item 585: a member under 18, and a lost phone

Question: may a member under 18 add the pass? Is a lost phone keeping a working code acceptable until the member replaces the printed card?

| Option | What it means in practice |
| --- | --- |
| (a) Yes, follows the card | A minor who has a card can add the pass. Their own Google account terms still apply. |
| (a) No | A small rule is needed in the card page; no age is stored today, so `is_minor` cannot tell (`apps/quests/minors.py`); the age slice BVA-16 is where that would plug in. |
| (b) Yes, acceptable | The member replaces the printed card (reissue) and the old code stops. The code shows only name and card number to anyone who scans it; the live status is on the check page for the business. |
| (b) No | Needs a shorter-lived code or a remove-pass step; neither is built. |

Facts:
- A member can mark a lost Android phone as lost or erase it from another device, which locks it and signs it out. Sources: [Google: find, secure or erase a lost Android device](https://support.google.com/android/answer/6160491), [Engadget](https://engadget.com/2243701/how-to-disable-digital-wallet-lose-phone/), [Android Central](https://www.androidcentral.com/apps-software/how-to-lock-down-google-wallet-cards). Three independent sources, but they speak of payment cards; that the same applies to a loyalty pass is ESTIMATED.
- Minimum age for Google Wallet: sources disagree by country and date (a Canadian Google Pay page allows 16 and 17 with a parent's permission; another version says 18). UNKNOWN for our two countries; sources: [Google Pay terms (Canada)](https://www.android.com/intl/en_ca/pay/terms/), [Google Pay terms](https://www.android.com/pay/terms), [Google Payments Privacy Notice](https://payments.google.com/payments/apis-secure/get_legal_document?ldi=350645).

### Item 586: Apple Wallet and payments

Question: Apple Wallet is not built. It waits for the entity, a paid Apple developer account and a decision that it is wanted. No donation, payment or Apple Pay is built in this slice. May it wait?

| Option | What it means in practice |
| --- | --- |
| It waits (default planned) | Google pass only; iPhone members use the printed card. No cost. `apple_enabled` stays reserved. |
| Open an Apple developer account | A yearly fee, or a nonprofit waiver if the organisation qualifies; then a Pass Type ID and a signing certificate; then one new module (see above). The entity must exist first. |
| Payments and Apple Pay | Stay in BZ8b (items 153, 569, 587 to 589); not part of the pass. |

Facts:
- Apple lists the Developer Program at 99 USD a year, with a fee waiver for qualifying nonprofits, schools and governments that are legal entities (not individuals) and sell no digital goods or services in their apps. Sources: [Apple fee waiver page](https://developer.apple.com/support/fee-waiver), [Apple membership details](https://developer.apple.com/programs/whats-included/?product=WM), [TechCrunch, 2018](https://techcrunch.com/2018/01/03/apple-developer-program-fee-waivers-are-now-available-for-nonprofits-schools-and-government/). Three sources, two of them Apple; the waiver terms may have changed since 2018, so the Apple page governs.
- A Wallet pass is signed with a certificate tied to a Pass Type ID, which needs Apple Developer Program membership; an expired certificate can break live passes. Source: [PassKit vendor guide](https://help.passkit.com/en/articles/3631930-adding-a-certificate). ESTIMATED: one third-party source; Apple's own PassKit documentation was not read.

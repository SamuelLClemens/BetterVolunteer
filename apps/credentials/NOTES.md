# Notes for the next slice: credentials and the Passport (PS1)

Status on 2026-11-30. Built on `feat/ps1`; every switch is OFF in `data/credentials.json` (legal items 370 to 374, owner questions 375 to 377 in `docs/PLAN.md`) and forced ON in the sandbox (`data/sandbox/overrides.json`).

## Format, and what was and was not checked

- A credential is a W3C Verifiable Credential in the Open Badges 3.0 shape (`OpenBadgeCredential`, an `issuer` Profile, an `AchievementSubject` with an `Achievement`), carried as a compact JWS (VC-JWT, RS256, header `kid` is the RFC 7638 thumbprint). It also carries the JWT claims `iss`, `jti`, `sub`, `nbf` and `exp`. `jws.py` is written on `cryptography` (already locked); no dependency was added. It accepts only RS256, a key in the ring by `kid`, and an RSA key of 2048 bits or more.
- Checked: the unit tests prove that a signature verifies, and that a changed body, another key, `alg` none, a different algorithm, junk and a small key do not.
- NOT checked: no Open Badges 3.0 conformance suite was run and no third-party verifier (for example a wallet or the 1EdTech validator) was tried. The context and type names follow the published specification from memory of its structure, not from a conformance run. Nothing in the site or its texts claims conformance. Run a validator before the owner relies on the format.
- The subject is bound by an `identifier` of type `emailAddress` with `hashed: true` and a `sha256$` value: SHA-256 of the lowercase email plus a random salt kept in the credential. Whoever has the text and the address can check that it is theirs; the address cannot be read back from it (legal item 374).

## Keys

- Each country signs with its own RSA key from the environment (`BV_CREDENTIAL_KEY_US`, `BV_CREDENTIAL_KEY_IL`, a PEM; `\n` is accepted for line breaks). The key is never committed, stored, logged or shown; an unreadable or small key is logged only as a generic line and refused. Without a key nothing is issued (the page says so).
- The other country's PUBLIC key is written in `data/credentials.json` under `issuers` (empty list: that country's credentials are not recognised). Each site publishes its own public key at `/credentials/issuer/<code>/`; the founder copies it into the other country's data file. There is no network call between the sites.
- The sandbox keeps a made-up key per country in `sandbox.credkey-<country>` beside the sandbox database (git-ignored), so a credential issued before a restart still checks.
- Rotation: a new key means a new `kid`; keep the old public key in the list while old credentials should still verify. Not exercised.

## How it behaves

- Issuer country is the member's `country` (this deploy's market when empty), because the US deploy sets no `BV_COUNTRY`. The model field is called `issuer_country`: the CS1 guard treats a field named `country` as a per-country table.
- The public address and issuer page have no language prefix; their URL keyword is `code`, not `country`, for the same guard. A credential is checked again each time its address is opened (signature, expiry, withdrawal, the open account, and that the member still earns it).
- Audience: `apps.audience` decides who opens an address; a visitor who is not signed in also needs `verify_enabled`. A minor's Public reads as Connections.
- Recognition: signature by the trusted key, `iss` and `jti` under that country's address, not expired (5 minutes of clock skew), a known kind and code, the email hash matching the member's primary or a verified address, and not already used by another member. The visiting tier is unlocked when the valid recognised credentials of the other country reach `visiting_needed`.

## Sandbox

- No new person or seed was needed: Sam Seasoned has level 16 and badges (US), Dana Cohen has 12 verified hours (IL, level 1), Maya Park has level 1 (US). The positive cross-country path cannot be run by hand in the sandbox, because one database cannot hold the same email under two accounts; the unit tests prove it with two instances (`tests/test_recognition.py`). The sandbox proves the refusal of a credential issued to someone else.

## Not built

- Claiming benefits by the visiting tier (`apps/rewards` is untouched, so no tier is shown that cannot be claimed).
- Withdrawing a recognised credential when its issuer withdraws it (only the signature and expiry are read).
- A link from G11's professional page (`/professional/`, G11's item 357) and a printable certificate.
- Names: the signed credential and its public address carry the English name (`Offer.name`, `Credential.name`) on purpose: a signed text must not change with the reader's language. The member's own page shows the translated `Offer.label` (from `levels` and `profiles.badges`). The public address and the other country's recognised list show the English signed name; translating them is a follow-up.
- Strings are English plus Hebrew (`i18n.py extract credentials`); the other locales stay untranslated by the project's rule.

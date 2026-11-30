# credentials: signed credentials and the Passport (PS1)

- Pages (paths and URL names: `docs/SITEMAP.md`): `/credentials/` (`credentials:index`, signed in; get, share, present), `/credentials/c/<token>/` (`credentials_check`) and `/credentials/issuer/<code>/` (`credentials_issuer`), both outside the language prefixes. Everything answers 404 while `issue_enabled` in `data/credentials.json` is false.
- `data/credentials.json` (DRAFT): four switches, all OFF (`issue_enabled`, `recognition_enabled`, `verify_enabled`, `minors_enabled`; legal items 370 to 374), `valid_days`, `visiting_needed`, `visiting_level` and each country's issuer address and public keys. Read by `config.py`. After a change to a text: `uv run python scripts/i18n.py extract credentials`.
- What is signed: the level reached and each badge at its highest tier, read from `apps/profiles` (verified hours only). `claims.py` builds the Open Badges 3.0 credential, `jws.py` signs it (RS256, compact JWS), `issue.py` issues it, `verify.py` checks one this site issued.
- Keys: `keys.py`. A country's private key comes from the environment (`BV_CREDENTIAL_KEY_US`, `BV_CREDENTIAL_KEY_IL`, a PEM) and is never stored, logged or shown; the sandbox keeps a made-up key in `sandbox.credkey-<country>` (git-ignored). The other country's public key is in the data file.
- Recognition: `recognition.py` checks the other country's credential against that key (no network), binds it to the member by a salted hash of their email, keeps only the facts (`Recognised`) and counts them toward the visiting tier.
- Minors: nobody under 18 holds a credential while `minors_enabled` is off (`apps/quests/minors.py`).
- Not built: claiming benefits by tier, withdrawal of the other country's credentials, a printable certificate, an Open Badges conformance run. Notes: `NOTES.md`.
- Tests: `tests/` (jws, keys, issue and check, recognition across two instances, pages).

# Integrations: every connection, its flag and the owner step (slice IN1)

Written 2026-12-04 from `data/*.json`, `config/settings/`, `.github/workflows/deploy.yml`, `docs/OPS.md`, `docs/WALLET.md`, `docs/DONATE.md` and `docs/SWITCHES.md`. `scripts/check_integrations.py` (run by `scripts/check.py`) fails when a flag named below is missing, or when a State of ON or OFF disagrees with the data file. No key, token or password is ever written here: a value goes only into Secret Manager (or a repository variable for a non-secret switch), through the helper scripts named in the owner steps.

## How to read the table

- **State**: `ON` or `OFF` means the data-file flags below read true or false today (checked by the guard). `ENV` means the connection is switched by the environment of a deploy (a repository variable or a Secret Manager value), which this repository cannot see; its state on the live site is unknown until the owner checks it. Measured live state of an `ENV` row is not claimed here.
- **Flag**: `data/<file>.json:<key>` is a data-file switch (a pull request changes it; rollback is false). `env:NAME` is an environment value the server reads. `var:NAME` is a GitHub repository variable the deploy workflow turns into an environment value.
- **Needs**: what must exist before the flag does anything. **Owner step**: what only the owner, counsel or an account holder can do. Legal questions go to Omer Hanegbi or Omri Siri.

## Sending, storage and hosting

| Connection | State | Flag | Needs | Owner step |
| --- | --- | --- | --- | --- |
| Email through Resend (sign-in codes, notices) | ENV | `var:EMAIL_ENABLED` `var:IL_EMAIL_ENABLED` `env:DJANGO_EMAIL_HOST` | A Resend account with the sending domain verified, and the key in Secret Manager as `bv-resend-api-key` (`bv-il-resend-api-key` for Israel). HANDOFF records the United States leg as on with a test message received. | Israel: copy the key, run `scripts/store-resend-key.sh` with `SECRET_PREFIX=bv-il`, then set the variable `IL_EMAIL_ENABLED` to 1 (`docs/OPS.md`). Confirm on the live site with a sign-in. |
| Private image bucket (profile photos, banners, journal photos) | ENV | `var:IMAGE_BUCKET` `env:BV_IMAGE_BUCKET` | A private Cloud Storage bucket the Cloud Run service account may write. Without it every image route answers 404 and nothing is stored. | Create the bucket (`docs/STORAGE-PROMPT.md`), set the repository variable `IMAGE_BUCKET`, run the deploy. Check with `gh variable list`. |
| Claim documents bucket (nonprofit claim proofs) | ENV | `var:CLAIM_BUCKET` `env:BV_CLAIM_BUCKET` | A private bucket, same service account. Without it the document step stays off. | Create the bucket, set `CLAIM_BUCKET`, run the deploy. |
| Backup bucket (6-hourly copies and the restore drill) | ENV | `var:BACKUP_BUCKET` `env:BV_BACKUP_BUCKET` | A bucket for the dumps; the deploy warns when no copy was taken before a migration. | Set `BACKUP_BUCKET` (`docs/OPS.md`, Backups). |
| Database (Neon PostgreSQL) | ENV | `env:DATABASE_URL` | The address in Secret Manager, stored by `scripts/store-db-secret.sh` from the clipboard. | Rotation only: run the same script; never paste the address at a prompt. |
| Passkeys (WebAuthn) | ENV | `env:BV_WEBAUTHN_RP_ID` | Defaults to the main address; set per instance. | None for the United States. Israel sets it in its own deploy. |
| Instance country (one country per deploy) | ENV | `env:BV_COUNTRY` `var:IL_ENABLED` | The Israeli instance and its data move (`docs/OPS.md`, Country split). | Owner and counsel only (legal item 85). Not changed by a build session. |
| Old Israeli address redirects | ON | `data/countrysplit.json:redirects_enabled` | The Israeli data move first (ran and verified on 2026-12-08). | Rollback: a pull request sets it false, then a deploy. |

## Analytics, data feeds and keys

| Connection | State | Flag | Needs | Owner step |
| --- | --- | --- | --- | --- |
| GoatCounter visit counter | ON | `data/analytics.json:enabled` | A GoatCounter site named `bettervolunteer` (public name, not a secret); the script is self-hosted nowhere else, the endpoint is https, hosts listed in the file. | Legal item 43 (processor question) is open: ask Omer Hanegbi or Omri Siri. Rollback: false in a pull request. |
| National Park Service events (public-data feed) | ON | `data/external_feeds.json:nps_enabled` `env:NPS_API_KEY` | An optional free API key from the National Park Service in Secret Manager as `bv-nps-api-key`; without it the job uses the public demo key, which is rate limited. | Request a key from the NPS developer site with the staff address, then run `scripts/store-nps-key.sh` (clipboard, never printed). Licence question stays open (`docs/opportunity-sources.md`). |
| NYC Parks volunteer events (public-data feed) | ON | `data/external_feeds.json:nycparks_enabled` | Nothing: NYC Open Data answers without a key. | Licence question open (legal item 60). |
| Organisation calendar feeds (iCalendar addresses) | ON | `data/external_feeds.json:enabled` | A public https calendar address typed by a nonprofit; the daily job `refresh_external_feeds`. | Not yet tried against a nonprofit's own calendar: ask the first nonprofit to add one. |
| Other opportunities: platform links | ON | `data/external-links.json:enabled` | Nothing; links out only. | None (legal item 60 decided). |
| Other opportunities: national days | ON | `data/national-days.json:enabled` | Nothing; dates are kept in the data file. | None. |
| Registry list: US schools (NCES) | OFF | `data/registry_lists.json:lists.nces_schools.enabled` | The licence line in `docs/RESEARCH.md` section 7 and a load by `scripts/load-registry.sh`. | Legal items 51 to 54. |
| Registry list: US libraries (IMLS) | OFF | `data/registry_lists.json:lists.imls_libraries.enabled` | Same. | Same. |
| Registry list: Israeli authorities | OFF | `data/registry_lists.json:lists.il_authorities.enabled` | Same. | Same. |
| Registry list: Israeli schools | OFF | `data/registry_lists.json:lists.il_schools.enabled` | Same. | Same. |
| Credential signing, issue (Open Badges 3.0) | OFF | `data/credentials.json:issue_enabled` `env:BV_CREDENTIAL_KEY_US` `env:BV_CREDENTIAL_KEY_IL` | One RSA private key for each country in Secret Manager; the public keys go into the data file. Without the key nothing is issued. | Generate each key pair in a private place, store only the private half through a clipboard script, add the public half in a pull request. Legal items 370, 374 to 376. |
| Credential recognition of the other country | OFF | `data/credentials.json:recognition_enabled` | The other country's public key in the data file (no network call). | Legal items 371 and 375. |
| Credential addresses open to non-members | OFF | `data/credentials.json:verify_enabled` | Issue switch on. | Legal item 372. |
| Identity check provider (hosted check) | ENV | `env:BV_IDENTITY_PROVIDER` `env:BV_DIDIT_API_KEY` `env:BV_DIDIT_WORKFLOW_ID` `env:BV_DIDIT_WEBHOOK_SECRET` | A provider account, a workflow and a webhook secret, all in Secret Manager. Unset: no request leaves and the pages answer 404. | Open the provider account, store the three values, then set the provider name. Legal items 19 and 510 to 518. |
| In-person identity check | OFF | `data/identity.json:in_person_enabled` | A nonprofit team member records the check. | Legal item 514. |

## Wallet, payments and money

| Connection | State | Flag | Needs | Owner step |
| --- | --- | --- | --- | --- |
| Google Wallet pass for the member card | OFF | `data/wallet.json:google_enabled` `env:BV_WALLET_ISSUER_ID` `env:BV_WALLET_SA_EMAIL` `env:BV_WALLET_SA_KEY` | A Google Wallet issuer, a service account and its key in Secret Manager, and the printed card switch. Six steps in `docs/WALLET.md`. | Make the issuer, store the key by clipboard script, request publishing access. Legal items 583 to 586. |
| Printed card with a team check page (the pass QR depends on it) | OFF | `data/paper.json:card_print_enabled` | Nothing external. | Legal item 490. |
| Apple Wallet pass | OFF | `data/wallet.json:apple_enabled` | Reserved: no code. A paid Apple developer account, a Pass Type ID and a signing certificate. | Open the account when the owner decides; then a slice builds one module (`docs/WALLET.md`). |
| Payments scaffold: whole-amount gifts through a provider | OFF | `data/giving.json:donation_pay_enabled` `data/launch.json:money_donations_open` `data/impact.json:donate_enabled` | All three open and a registered provider. No provider is registered, so it cannot open. | Entity, merchant account, provider terms, Apple Pay and Google Pay registration (`docs/DONATE.md`). Legal items 153, 569, 587 to 589. |
| Sponsor slots (ads) | OFF | `data/revenue.json:ads_enabled` | A sponsor and a price; no payment is taken on the site. | Legal items 67, 71 to 73. |
| Ad-free membership | OFF | `data/revenue.json:adfree_enabled` | A price and a payment provider. | Legal items 68 and 70. |

## Share links, search and structured data

| Connection | State | Flag | Needs | Owner step |
| --- | --- | --- | --- | --- |
| Site-wide structured data (Organization and WebSite JSON-LD) | OFF | `data/seo.json:structured_data` | Nothing external. | The owner decides; ask Omer Hanegbi or Omri Siri if in doubt. |
| Structured data for paid job openings | OFF | `data/jobs.json:structured_data` | Job openings on (they are). | Legal item 137. |
| Free WhatsApp invitations (`wa.me` link, no API) | OFF | `data/whatsapp_invites.json:enabled` | Nothing: the person's own WhatsApp sends it. | Legal item 600. |
| Link-preview card of a public profile | OFF | `data/profile_share.json:card_enabled` | Nothing external. | Legal items 537 and 540. |
| LinkedIn Add to profile link | OFF | `data/profile_share.json:linkedin_enabled` | The owner tests the link signed in; LinkedIn documents no parameter names. | Legal items 539 and 541. |
| Widget, badge and share codes for other sites | OFF | `data/volunteers.json:embed_enabled` | Nothing external. | Legal item 135. |
| Share card and links of the level-up page | OFF | `data/quests.json:share_enabled` | Nothing external. | Legal item 144. |
| Job openings (links out, no applicant data) | ON | `data/jobs.json:enabled` | Nothing external. | None. |

## Messages, notices and sending to people

| Connection | State | Flag | Needs | Owner step |
| --- | --- | --- | --- | --- |
| Messages between members | ON | `data/messaging.json:enabled` | Email for notices (first row). | None. |
| Nonprofit invitations by email | OFF | `data/supply.json:enabled` | Email on; sends to nonprofits. | Legal items 125 to 128. |
| Status reminders | OFF | `data/status.json:reminders_enabled` | Email on, and the job `remind_status` scheduled. | Legal items 550 to 553. |
| Monthly impact email | OFF | `data/impact_panel.json:digest_enabled` | Email on; rides on `notify_openings`. | Legal items 151, 250, 252, 255 to 258. |
| Your next day email | OFF | `data/quests.json:next_day_enabled` | Email on; rides on `notify_openings`. | Legal item 620. |
| Nonprofit sign-up before volunteers | ENV | `var:NONPROFIT_OPEN` `env:BV_NONPROFIT_OPEN` | The variable and a deploy. | Owner decided ON on 2026-11-17 (item 55); set the variable and run the deploy. |
| Sign-up for everyone (invitation-only otherwise) | ENV | `env:BV_INVITE_ONLY` | The owner's decision. | Set to 0 only when the owner decides. |
| Hours report with display names | ENV | `env:BV_HOURS_REPORT` | Defaults to on. | Rollback: set to 0. |

## Missing connections

None was found missing as code. Two are reserved or blocked on the owner and are listed above as OFF: Apple Wallet (no code until the Apple developer account exists) and the payment provider (the scaffold and gate exist; no provider module is registered). Neither can be built further without an account and a key, so this slice builds nothing for them.

## Adding a connection

1. Build it OFF, with its flag in a `data/*.json` file or an environment name read in `config/` or `apps/`.
2. Add one row to the right table above, with the State the data file shows today.
3. Add the flag to `docs/SWITCHES.md` if it is a data-file switch.
4. Run `uv run python scripts/check.py`; the `integrations` check names any flag it cannot find.

# BV2-7: wording and numbers for the owner to decide

Claude gives no legal advice. Each item lists neutral options; the owner decides. Legal questions go to Omer Hanegbi or Omri Siri.

## 1. How long location results are kept (`location_retention_days` in `data/checkin.json`)
- Today: kept until the account is deleted (the live privacy page says so). The purge command exists and is not scheduled; the shipped number is 365 as a placeholder.
- Options: (a) keep as today and never schedule the command; (b) 90 days after the check-out; (c) 365 days; (d) another number. Whichever is chosen, the live privacy sentence under "How long we keep it" must be changed in the same release, and the command added to the daily jobs.

## 2. Cookie wording (`data/drafts.json`, hidden privacy draft)
- The draft now names the four cookies the site really sets (sessionid, csrftoken, messages, bv_market) with their lifetimes. `apps/accounts/tests/test_cookie_wording.py` fails if the cookies or lifetimes change and the wording does not.
- Options: (a) a short sentence as in the draft; (b) a table of cookie, purpose, lifetime; (c) add a statement that no consent banner is shown because only needed cookies are set (a legal point, item 40 in `docs/PLAN.md`).
- The live privacy page does not describe cookies yet; adding the section is the owner's decision.

## 3. About and Contact (`data/about.json`, both switches false)
The pages are built and answer 404 until the owner fills these fields and sets `enabled` to true. Claude does not invent them.

| Field | Where | Who fills it |
|---|---|---|
| mission line, per language (English required) | `about.mission` | owner |
| each named person: name and role | `about.people` | owner |
| the entity that runs the service | `about.entity` | owner |
| contact email address | `contact.address` | owner |
| the switch | `about.enabled`, `contact.enabled` | owner, after the legal item 42 decision |

New strings: none were added, so no translation work is open.

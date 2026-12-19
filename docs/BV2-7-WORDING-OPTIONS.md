# BV2-7: wording and numbers for the owner to decide

Claude gives no legal advice. Each item lists neutral options; the owner decides. Legal questions go to Omer Hanegbi or Omri Siri.

## 1. How long location results are kept (`location_retention_days` in `data/checkin.json`)
- Decision (owner, 2026-12-19): 30 days after the check-out. The number is now 30 in `data/checkin.json`, `apps/checkin/policy.py` and the tests. This is the owner's decision, not legal advice.
- The purge command `purge_checkin_locations` exists and is NOT scheduled. The repository has a daily-jobs list (Cloud Run jobs `bv-remind-days`, `bv-notify-openings`, `bv-refresh-feeds`, started by `.github/workflows/daily-jobs.yml`), but adding a job changes the deploy and the workflow, and a purge would clear stored data while the live page still says it is kept longer. It stays unscheduled until the owner decides the wording below.
- The live sentence that conflicts with a 30-day purge: "You and the nonprofit's team see those results, never a position. They are kept until you delete your account." (`apps/checkin/templates/checkin/consent.html`, translated in every `apps/checkin/locale/*/django.po`). The hidden draft sentence "Your account and records stay until you delete your account." in `data/drafts.json` ("How long we keep it") should also say that location results are cleared after 30 days.
- Owner to decide: the new wording of those sentences (and its translations), then the purge is added to the daily jobs in the same release.

## 2. Cookie wording (`data/drafts.json`, hidden privacy draft)
- The draft now names the four cookies the site really sets (sessionid, csrftoken, messages, bv_market) with their lifetimes. `apps/accounts/tests/test_cookie_wording.py` fails if the cookies or lifetimes change and the wording does not.
- Options: (a) a short sentence as in the draft; (b) a table of cookie, purpose, lifetime; (c) a statement about whether a consent banner is needed (a legal point, item 40 in `docs/PLAN.md`). Decision (owner, 2026-12-19): the draft makes no claim about a consent banner; `test_cookie_wording.py` guards it.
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

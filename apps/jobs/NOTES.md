# apps/jobs notes: what J1 left for the next slice

## Shipped
- J1 (branch `feat/jobs`; additive `jobs/0001`: `JobOpening`, `JobReport`). Default taken by the owner plan of 2026-11-12: applications link out and nothing about an applicant is stored. Legal items 80 to 84 in `docs/PLAN.md` (liability, discrimination wording, who may post, pay information, report retention) wait for Omri Siri or Omer Hanegbi before the switch is flipped.

## Rules
- `services.py`: only an approved nonprofit's owner, admin or coordinator posts, changes or closes (the same people as volunteer days); `max_active_per_org` from `data/jobs.json`; an end date no later than `max_days` ahead; a closed opening cannot be changed; a hidden one is only shown again by staff (admin action).
- The apply link must be plain https with no user name or password (`forms.JobForm.clean_apply_url`); a link or a contact is required; a city is required unless the job is remote. The contact is plain text, escaped everywhere.
- Visibility: `services.visible()` is status open, end date today or later, nonprofit approved. A closed, expired or hidden opening is a 404 except to its own team. A direct link to the other country's opening still opens (M1).
- Reports: `services.report`: a member, a reason from `data/jobs.json`, once per opening (a repeat is silent), never for one's own nonprofit, `reports_per_day` a day. In "Download my data" under `jobs`. Reports do not hide anything by themselves; staff decide.

## Search
- `search.find(market, cause, kind, remote_only, origin, radius_km)`: filters on `country` (the job's and the nonprofit's both equal the market), reads at most `max_scan` (500) newest, shows `max_results` (50). With a typed place (`apps/nearme/places.locate`) the openings whose city point lies within the radius are listed nearest first, then remote ones; "Remote only" drops the rest. A job's point is its city's, set on save from `data/places.json`; a city not in the file is listed but never measured. No visitor position is read or stored.
- Not measured at scale: the Python distance pass is fine for hundreds of openings; add a box on `latitude` (as `apps/nearme/search.py`) if there are tens of thousands.

## Wiring
- `config/settings/base.py`, `config/urls.py`, `apps/orgs/views.py` + `orgs/page.html` (openings on the nonprofit's page), `orgs/edit.html` (`{% jobs_manage_link org %}`, shown only while on), `apps/core/sitemap.py` (list and openings only while on).
- Not added: a menu item (nav is the owner's call, `apps/core/nav.py`), a link from the dashboard, JobPosting structured data (waits for legal items 80 to 83), email alerts for new openings, a notice to the nonprofit when staff hide an opening (item 84), translations (English only; run `i18n.py extract jobs` when the switch is about to be flipped).

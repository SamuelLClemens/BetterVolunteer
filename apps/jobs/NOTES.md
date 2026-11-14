# apps/jobs notes: what J1 left for the next slice

## Shipped
- J1 (branch `feat/jobs`; additive `jobs/0001`: `JobOpening`, `JobReport`). Default taken by the owner plan of 2026-11-12: applications link out and nothing about an applicant is stored. Legal items 80 to 84 in `docs/PLAN.md` (liability, discrimination wording, who may post, pay information, report retention) carry the owner's decision to go live (J2, below), not a legal answer; Omri Siri's written confirmation is still to come.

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
- Not added in J1 (J2 added the menu item and the translations): a link from the dashboard, JobPosting structured data, email alerts for new openings, a notice to the nonprofit when staff hide an opening (item 84).

## J2: live (branch `feat/jobs-live`, 2026-11-14)
- The switch `enabled` in `data/jobs.json` is true, on the owner's decision of 2026-11-14 ("build it all as it is approved"). Legal items 80 to 84 carry that decision in `docs/PLAN.md`; it is not a legal answer: Omri Siri's written confirmation is to follow in the week of 2026-11-16 and the Decisions table of `docs/LEGAL-DECISIONS.md` is still empty. Nothing those items could require is built (terms clause, screening, a stronger check of the nonprofit, a pay field, a retention period, a notice when an opening is hidden).
- To turn it off: set `enabled` false in a pull request and change `test_the_shipped_file_is_on`. Every jobs page is a 404 again; the menu items, the sitemap entries, the Find link and the openings on nonprofit pages go.
- Menu: the launch gate `jobs` (`launch.Gates.jobs`) reads the switch only, no count. Visitors get a header item on wide screens only. There is no phone tab: a fifth tab clips "Nonprofits" and "Businesses" at 375 px (measured: 81 and 86 px needed, 75 available; the four-tab bar gave 94), so phone visitors reach Jobs from Find's Jobs link once Explore opens. Members get an account-menu entry at every width (account menu items now honour `gate`). Nonprofits keep their link on the edit page. The item does not wait for a first opening: an empty list says "No job openings match yet."
- Hebrew: the 97 strings of J1 were translated by the 2026-11-13 sweep (`1190b38`), read in J2 and left as they were (no empty, fuzzy, English-copy or placeholder fault); the label "Jobs" in `core` is new. All are machine drafts (legal item 44); the other languages stay drafts.
- Tests: an `off` fixture beside `on`; `test_nav.py` for the menu; the Find test forces the switch off before it expects no tab; `test_israel_uses_kilometres_hebrew_cities_and_a_friday_saturday_weekend` failed on Saturdays and Sundays with the switch off as well (`at()` picks the next Friday and the next Sunday); main fixed it the same day from two other branches (`34ee718`, `635fcf8`: sorted titles) and J2 took that version in its merge.
- Not built (out of scope in the brief): JobPosting structured data, email alerts for new openings, a notice to a nonprofit when staff hide an opening (item 84(b)).

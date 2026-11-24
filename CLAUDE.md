# Better Volunteer — project rules (read first, every session)

bettervolunteer.org (main address; bettervolunteer.com redirects to it): volunteers log hours (verified by location, QR or the organizer), climb 20 levels and earn rewards funded by businesses, inside a community. Hebrew name: עדיף להתנדב. Launch: Israel and the USA; global app in 10 languages.

## Session start (keeps token use low)
1. Read this file and `docs/HANDOFF.md` (capped at 15,000 characters; older notes are in `docs/HISTORY.md`: grep it, never read it whole). Run `uv run python scripts/map.py`, then grep `docs/MAP.md` (generated, never committed) and `docs/SITEMAP.md` for the folder or page the task names; never read either whole. Do not explore the repository.
2. Open only the feature folder the task names; read its `README.md` and `NOTES.md` (what earlier slices left for the next one) first. Target: at most 4 files read per change.
3. One slice per session (`docs/PLAN.md`), on a `feat/<slice>` branch. Sonnet builds; Haiku runs translation sweeps.
4. Before any work, tell the owner which model the work needs (each slice row in `docs/MASTER-PLAN.md` section 14 names one) and wait for the owner's choice (owner, 2026-11-24).

## Stack
- Django 6 on Python 3.13 (uv). Server-rendered templates; htmx (self-hosted) only when a slice needs it. No Node, no build step.
- SQLite locally; PostgreSQL in CI and production (Neon). Hosting: Cloud Run, europe-west1, project `bettervolunteer-prod-4817` (live since 2026-10-17; a merge to `main` deploys nothing: `deploy.yml` runs once a day at 04:23 UTC and by hand, and deploys only when `main` changed beyond docs; `docs/OPS.md`).

## Commands
- Run: `bash scripts/dev.sh` → http://127.0.0.1:8770/
- Guards: `uv run python scripts/check.py` (runs every check, lists every failure)
- Tests: `uv run pytest` · Lint: `uv run ruff check . && uv run ruff format --check .`
- Map: `uv run python scripts/map.py` writes `docs/MAP.md` (local, gitignored): run it at session start and after adding or removing files; grep it, never read it whole
- Translations: `uv run python scripts/i18n.py extract|todo|fill|compile|stats`
- Screenshots: `uv run python scripts/shot.py --serve /en/ /he/` (375 and 1280 px; prints file paths)
- Go live (beginner step-by-step: accounts, deploy, Cloudflare, domain, email): `docs/GO-LIVE.md`. Deploy reference: `docs/OPS.md` (setup, deploy flow, rollback). Smoke test any URL: `python3 scripts/smoke.py <url>`

## Layout
- `config/` settings (base, dev, test, prod) and URLs.
- `apps/<feature>/` everything for one feature: README.md, NOTES.md, models, views, urls, services.py (rules), templates/<feature>/, static/<feature>/, locale/, tests/.
- `static/css/tokens.css` design tokens · `fonts.css` self-hosted fonts (`static/fonts/`) · `base.css` shared base styles · `components.css` and `parts.css` shared page parts (page head, cards, steps, empty state, chips, thermometer, bento, sheet).
- `data/` editable data files (levels, causes, plans), added by their slices.
- `scripts/` guards and tools · `docs/` PLAN, SITEMAP (page contract), HANDOFF, MAP (generated, not committed).

## Conventions (enforced by scripts/check.py)
- Files: at most 300 lines (migrations, vendor and .po exempt); feature README at most 30; NOTES at most 300; this file at most 100; HANDOFF at most 40 lines and 15,000 characters.
- Line 1 of every .py, .html, .js and .css file states its purpose; `docs/MAP.md` is built from those lines.
- CSS: colours and sizes from tokens; logical properties only (`margin-inline-start`, never `margin-left`) so Hebrew and Arabic lay out correctly; no inline styles or scripts (strict CSP).
- Text: English in templates via `{% translate %}` or `{% blocktranslate trimmed %}`, and `gettext` in Python. Translations live in each feature's `locale/`; `.mo` files are generated and gitignored.
- Rules (who may do what) live in `services.py`, with tests for anonymous, other-organisation and owner access.
- New page = view + template + URL inside its feature, at the path and URL name in `docs/SITEMAP.md`; its navigation item then appears by itself.

## Change recipes
- Home page text → `apps/pages/templates/pages/home.html`, then `i18n.py extract` (changed strings appear in `todo`).
- Colours, spacing, type scale, radius, motion → `static/css/tokens.css` (OKLCH with a hex fallback block at the end; `uv run pytest apps/core/tests/test_tokens.py apps/core/tests/test_legacy_colours.py` measures contrast, also for browsers without `light-dark()`). A region that is dark in both themes (page head, band, hero) is listed in the shared always-dark rule of `tokens.css` and again in each track's rule after it, never given its own `color-scheme: dark`. Fonts → `static/css/fonts.css`. Shared parts → `components.css`, `parts.css`; every part is shown at `/en/styleguide/` (staff only). Icons → `apps/core/static/core/img/icons.svg`. Budgets (LCP, CLS, JS, fonts) → `uv run python scripts/budget.py --serve /en/`.
- Track colours (TR1): the three tracks (volunteer, nonprofit, business) are the `--track-*` tokens in `tokens.css`; a page's track is `data-track` on `<body>`, chosen by `track_of` and `PAGE_TRACK` in `apps/core/nav.py` (visitors and members are volunteers, an organisation's pages wear its kind); parts read `--accent*` and `--tone`, never a track colour by name; tests: `apps/core/tests/test_tracks.py`.
- Header, bottom bar, footer, language menu → `apps/core/templates/core/_*.html` and `apps/core/static/core/shell.css`.
- Navigation per context (visitor, member, nonprofit, business) → `apps/core/nav.py`; pages, paths and URL names → `docs/SITEMAP.md`. A visitor's tab that waits for content (Explore, Calendar, Perks, Donate) → its gate in `apps/core/launch.py` and the numbers in `data/launch.json` (DRAFT).
- Nonprofit or business page text → `apps/pages/templates/pages/nonprofits.html` or `businesses.html`; the business offer card → `_offer.html` (also on `/plans/` until a plan has a price); the counts a business sees and their floors → `data/business_offer.json` (DRAFT) through `apps/pages/offer.py`; the three "Sample" screens → `uv run python scripts/sample_shots.py` (made-up data, never real people).
- Other opportunities (R1a; ON since 2026-11-14 by the owner's decision, legal items 59 and 60): platforms and national days → `data/external-links.json`, `data/national-days.json` (DRAFT; `enabled` switches), `apps/pages/elsewhere.py`; notes in `apps/pages/NOTES.md`.
- Nonprofit door (L8a): the search and the EIN or amuta wording → `apps/orgs/door.py`, `orgs/_finder.html`, `finder.js`; the waiting card and its target day → `data/nonprofit_door.json` (DRAFT); staff review beside the register → `/review/` (`apps/orgs/review.py`); recurring volunteer days → `apps/events/recurrence.py`; nonprofit sign-up ahead of volunteers → `BV_NONPROFIT_OPEN` (OFF; repository variable `NONPROFIT_OPEN` plus a deploy; legal item 55); notes: `apps/orgs/NOTES.md`.
- Search and share → every page writes its own `{% block title %}` and `{% block description %}` (the preview tags reuse them); canonical link, hreflang, robots.txt, sitemap and the run.app redirect → `apps/core/seo.py`, `sitemap.py`, `middleware.py`; live languages → `data/languages.json` through `apps/core/languages.py`; markets, the country switch and the cookie → `data/markets.json`, `apps/core/markets.py`, `views.market`; the 1200 by 630 preview card → `scripts/make_og_card.py`.
- Sign-in, invitations, export and delete → `apps/accounts` (see its README); pilot invite list in the admin, `BV_INVITE_ONLY=0` opens sign-up.
- Visit counter (GoatCounter; fixed public pages, signed-out visitors, one host) → `apps/core/analytics.py` (`COUNTED`) and `data/analytics.json` (DRAFT; `enabled`, `hosts`); notes in `apps/core/NOTES.md`.
- Register browse pages, the totals on the landing and nonprofit pages and the further open lists (US schools and libraries, Israeli authorities and institutions; all OFF) → `apps/orgs/browse.py`, `apps/orgs/registry/browse.py`, `data/registry_lists.json` (DRAFT; the switch for each list); name-search index → `scripts/index-registry-names.sh`; notes: `apps/orgs/NOTES.md`.
- One country at a time (M1): every list a visitor sees (register totals, browse, find, registration's country choice, the Log hours search and its recent nonprofits, the member home's suggested days, Explore, Calendar, Perks) follows `markets.of(request)` and never shows the other country; a direct link to the other country's day, organization, profile or browse address still opens. A new list takes the market as an argument, never a default of both; the tests are `apps/orgs/tests/test_m1_separation.py`.
- Instance mode (CS1): `BV_COUNTRY=US|IL` makes a deploy one country (market fixed, switch hidden, other country's addresses 404); per-country data in `data/countries/<cc>/` through `apps/core/data.py` (CS4: `market.json`, `country.json`, `holidays.json`, read by `country.py`; the Countries page `/countries/` and its menu link, which stands in for the switch once `BV_COUNTRY` is set); guard `apps/core/tests/test_cs1_guard.py` needs a probe for every new model with a country; notes: `apps/core/NOTES.md`.
- Rich nonprofit pages (R3): imported mission, address, phone, contact, programs, logo and cover → `apps/orgs/enrich/`, `apps/orgs/imported.py`, switches in `data/enrichment.json` (DRAFT); batch `manage.py enrich_orgs`; notes: `apps/orgs/NOTES.md`.
- Roles and skills (OP1): skills → `data/skills.json` (DRAFT; `checks_enabled` OFF, legal items 105 and 106), posting starters → `apps/events/data/starters.json`, rules → `apps/events/roles.py`, forms → `apps/events/postform.py`, paste to draft → `apps/events/paste.py`, skill alerts → `apps/events/skillalerts.py`, a member's skills → `apps/profiles/skilllist.py`; private sites show their address only through `roles.site_visible`; notes: `apps/events/NOTES.md`.
- Find (FD1): `/find/` (tabs Opportunities, Nonprofits, Perks), filters, counts, the database query, saved searches and their digest → `apps/nearme/find/` (inside the nearme app on purpose: no settings change), numbers and switches in `data/find.json` (DRAFT; families and teens OFF, item 115; saved searches ON, item 116); Calendar and Near me addresses redirect; the digest rides on `manage.py notify_openings`; notes: `apps/events/NOTES.md`.
- Job openings (J1, ON since J2): postings, the public list and pages, search, reports and the switch `enabled` in `data/jobs.json` (DRAFT; ON on the owner's decision of 2026-11-14 for legal items 80 to 84, rollback: false in a pull request) → `apps/jobs`; the menu items are the launch gate `jobs` in `apps/core/launch.py` with `apps/core/nav.py`; applications link out and no applicant data is stored; notes: `apps/jobs/NOTES.md`.
- Widget, badge and share links (NP2 part 2): `apps/volunteers/embed.py` and `embedviews.py` (framed pages: `frame-ancestors *`, the site's policy otherwise), templates `volunteers/embed/`, the team's page `volunteers/snippet.html`; switch `embed_enabled` in `data/volunteers.json` (OFF, legal item 135). Demand insight → `apps/volunteers/demand.py`, `demandviews.py`; switch `demand_enabled` (OFF, item 136), floor `demand_min_people` (DRAFT, never under 10). Event data for a day → `apps/events/schema.py`; JobPosting for a live opening → `apps/jobs/schema.py`, switch `structured_data` in `data/jobs.json` (OFF, item 137).
- Volunteer list and waiting list (NP2 part 1): `/o/<org>/manage/volunteers/` (nav item Volunteers; the endorsements page moved to `.../volunteers/endorsements/`), tags, the private note (OFF: `notes_enabled` in `data/volunteers.json`, DRAFT, legal item 129), the share of past days came, the CSV, the waiting list of a full day (a freed place fills at once), the confirmation two days before (job `remind_days`) and its one-tap "I cannot come" page → `apps/volunteers`; notes: `apps/volunteers/NOTES.md`.
- Filling a launch metro (SU1): metros → `data/metros.json` (DRAFT) through `apps/orgs/metros.py`; the report, shortlist, demand line and outreach invitation (switch `enabled` in `data/supply.json`, OFF, legal items 125 to 128) → `apps/waitlist/metro_report.py`, `apps/orgs/shortlist.py`, `apps/messaging/outreach.py`, `demand.py`; the metro gate → `launch.metro_status` and `data/launch.json`; notes: `apps/orgs/NOTES.md`.
- Quests, passport, rhythm, level-up (GM1): switches, daily cap, first steps, seasonal windows and skill quests → `data/quests.json` (DRAFT; `enabled` ON, `minors_enabled` and `share_enabled` OFF, legal items 86 and 143 to 146) through `apps/quests/config.py`; only verified hours move any of it and `apps/quests/days.py` is the one reader; staff anomaly share → `manage.py quest_integrity`; the member home card → `apps/quests/templates/quests/_home_card.html`; notes: `apps/quests/NOTES.md`.
- Security headers → `config/settings/base.py` (CSP, Permissions-Policy) and `apps/core/middleware.py`.
- Add a language → `LANGUAGES` in `config/settings/base.py`, `LANGS` in `scripts/i18n.py` and `scripts/check_i18n.py`, the language in `data/languages.json` (draft) and in the markets of `data/markets.json` that offer it; then `i18n.py extract`, translate, `compile`. Make it live (`status` live and `reviewed_on`) only at 100% and after a native review: `check_i18n.py` fails otherwise.
- Translation sweep → `i18n.py todo --lang he`, write translations into a fill file, `i18n.py fill <file>`, then `compile`; `stats` counts done, untranslated and fuzzy. A string with plural forms (blocktranslate with count, `ngettext`) shows `forms` and `examples` in `todo` and takes a list of one text per form in `fill`; `fill` rejects a text that breaks a placeholder, a tag or the form count (`scripts/i18n_forms.py`).

## Languages
en (source), he and ar (right-to-left), ru, es, fr, pt-br, de, zh-hans, hi. Brand name "Better Volunteer"; Hebrew pages use "עדיף להתנדב". Machine translations await native review (slice T2). Only English is live (`data/languages.json`); the others are drafts: reachable by address with `noindex`, in no menu, hreflang or sitemap, until each is 100% translated and reviewed (L5b).

## Brand non-negotiables
- Logo: flying black figure, red cape, Earth head showing the Americas, BV monogram. Improve, never change.
- The crowd hero (`apps/pages/static/pages/img/hero-crowd*.jpg`) and "Amplify Your Altruism" stay (the English source line; each language translates it: owner, 2026-11-17). The owner chose on 2026-10-19 to show the archived crowd publicly while its licence is unconfirmed (`docs/PLAN.md`, legal item 9): if a claim or a refusal arrives, replace the two files. Never use the watermarked 2018 "Join the revolution" band image.

## Git and security
- `main` is the integration branch: work on `feat/<slice>`, open a pull request, delete the branch after merge.
- Stage named files only; run `git branch --show-current` and `git status` before every commit.
- Never commit secrets, personal data or office/data files (.xlsx, .csv, .pptx, .docx, .pdf); check.py blocks them. Fixtures use synthetic people at example.com.
- Legal questions (trademark, privacy, rewards, tax, minors) go to Omer Hanegbi or Omri Siri; record outcomes in `docs/PLAN.md`.

## Gotchas
- The in-app Browser pane cannot measure layout; use `scripts/shot.py` (headless Chrome) for screenshots.
- No Docker on this Mac: the image is built and smoke tested in CI by `image.yml` (only on a pull request that changes the files the image is built from) and built again by each deploy; gcloud lives in `~/google-cloud-sdk/bin` (not on PATH).
- No GNU gettext on this Mac: `scripts/i18n.py` (polib) replaces makemessages and compilemessages.
- allauth's templates are overridden by ours only because `apps.accounts` is listed before `allauth` in `INSTALLED_APPS`; keep that order. Sign-in codes print in the dev server log (console mailer).
- Cloud Run's front end answers `/healthz` with its own 404 before the app: the health check is `/health`. The Python base image comes from `mirror.gcr.io` because public.ecr.aws returns 429 to GitHub's runners.
- The admin has no password form: `/en/admin/login/` sends visitors to our Log in (`config/urls.py`), so staff sign in with the emailed link or a passkey. allauth's rate limits live in the `bv_cache` database table: run `manage.py createcachetable` after `migrate` on any new database (`dev.sh`, the deploy and the tests do). Behind Cloud Run `REMOTE_ADDR` is one proxy address for every visitor (measured), so the visitor is meant to be read from `X-Forwarded-For` by `ALLAUTH_TRUSTED_PROXY_COUNT` in `prod.py` (1 since PR 79, NOT yet shown to count the visitor: the live check of 2026-11-05 was inconclusive, a temporary diagnostic measures the header, `docs/OPS.md` "Client address"); never read `REMOTE_ADDR` for a per-visitor limit (call allauth's `get_ip`, see `apps/waitlist/throttle.py`) and add one to the number for each proxy put in front (`docs/OPS.md`).
- polib's `untranslated_entries()` skips plural entries (it counts them as translated): count open strings with `i18n_forms.pending` (as `i18n.py` does; `check_i18n.py` has its own reader).
- Neon addresses go into Secret Manager only through `scripts/store-db-secret.sh` (clipboard, never printed). A secret pasted at a normal Terminal prompt runs as a command and lands in the shell history.

# Playbook: Better Volunteer

Loaded every session through `@docs/PLAYBOOK.md` in `CLAUDE.md`. It is this project's working
tool: follow it, and add to it. Max 100 lines; move detail into a `docs/` file and link it.

## How to use it
- Start: it is already in context. Follow section 1, then the read map (section 2). Do not explore.
- During: the same turn the owner states an idea, decision or rule, write it down (section 9).
- A trap hit twice, or a command that took trial and error: one dated line in section 7.
- End: `/handoff` lists what changed in this file. The owner has the final say on every decision.

## 1. Start of session
1. Model and effort question first (global rule 2); also name the model the slice row in
   `docs/MASTER-PLAN.md` section 14 asks for and wait for the owner's choice.
2. Read plan limits. Weekly use above 70 percent: say so in one line.
3. Read `docs/HANDOFF.md` only (older notes: grep `docs/HISTORY.md`, never read whole).
4. `uv run python scripts/map.py`, then grep `docs/MAP.md` and `docs/SITEMAP.md` for the folder
   the task names. Never read either whole. At most 4 files read per change.
5. `git fetch`, `git branch --show-current`, `git status`. Branch `feat/<slice>`, never `main`.

## 2. Read map (read only this, skip the rest)
- Any change: run `scripts/map.py`, grep `docs/MAP.md` and `docs/SITEMAP.md`, then that feature's `README.md` and `NOTES.md`.
- Slice and model: the slice row in `docs/PLAN.md` and `docs/MASTER-PLAN.md` section 14.
- Colours or type: `static/css/tokens.css`; shared parts: `static/css/components.css`, `static/css/parts.css`.
- Text and languages: `scripts/i18n.py`, `data/languages.json`. Switches: the `data/*.json` file for the feature.
- Deploy: `docs/OPS.md`. Go live: `docs/GO-LIVE.md`. Skip: `docs/HISTORY.md` and `docs/MAP.md` (grep only).

## 3. Run it locally
```bash
bash scripts/dev.sh
```
Opens http://127.0.0.1:8770/. Sign-in codes print in the dev server log. No Docker, no GNU gettext
on this Mac (`scripts/i18n.py` replaces it).

## 4. Before any push (local, in this order)
1. `uv run python scripts/check.py` (every guard, lists every failure).
2. `uv run pytest`
3. `uv run ruff check . && uv run ruff format --check .`
4. Text changed: `uv run python scripts/i18n.py extract`, then `stats`.
5. Real screen at 375 and 1280 px: `uv run python scripts/shot.py --serve /en/ /he/`.
6. Files added or removed: rerun `scripts/map.py`.

## 5. Release or deploy
- A merge to `main` deploys nothing. `deploy.yml` runs daily at 04:23 UTC and by hand, and
  deploys only when `main` changed beyond docs. Reference: `docs/OPS.md` (flow, rollback).
- Smoke any URL: `python3 scripts/smoke.py <url>`.
- New database: `manage.py createcachetable` after `migrate`.
- Any live write (database, DNS, account, secret) needs the owner's yes in this session.

## 6. Push, PR, merge
1. One push per finished slice (global rule 5b).
2. Stage named files only. Branch and status check before each commit.
3. PR green and mergeable (`git fetch`, `gh pr view`), then `gh pr merge N --squash --delete-branch`.
4. `git checkout main && git pull --ff-only && git fetch -p`; delete merged local branches.

## 7. Traps and lessons (dated, newest last)
- Entries before 2026-12-18 are undated.
- The Browser pane cannot measure layout: use `scripts/shot.py`.
- Secrets reach Secret Manager only through `scripts/store-db-secret.sh`.
- gcloud lives in `~/google-cloud-sdk/bin`, not on PATH.
- Never read `REMOTE_ADDR` for a per-visitor limit (see `CLAUDE.md` Gotchas).
- Limits enforced by `check.py`: files 300 lines, `CLAUDE.md` 100 lines, HANDOFF 40 lines.
- 2026-12-19: Before launch run /security-review and the Anthropic security plugin once, and check that one user cannot see another's data; run it after the weekly reset on 2026-12-21. Slice edge cases: empty, failed and offline states, double actions, refunds or undo, time zones, other users' data. Source: one video (tool radar, global rules section 11), ESTIMATED; vet any plugin before install and ask the owner first.
- 2026-12-21: "A menu tab does nothing" first means: curl the tab's address on the live site (status and time). The bar is plain links with no script; the 2026-12-21 cause was 500 from a refusing database (`apps/core/tests/test_menu_database_down.py`). Headless Chrome and the Django server need the tool sandbox off.
- 2026-12-20: `scripts/ui_measure.py` refuses to run while load is over 20 or another headless Chrome runs; with other sessions open, wrap it to skip the wait and say so. Edit `static/css/tokens.css` or any bundled sheet, then run `uv run python scripts/build_css.py`, or `check_css_bundle` fails. A new context read on Home must fail quietly (a test without `django_db` hit the database). Mascot poses come from `scripts/make_mascot.py`, never hand-edited SVG; run `make_il_globe.py` after.

## 8. Needs the owner
  outcome goes in `docs/PLAN.md`. Switches marked OFF stay OFF until the owner decides.
- Walkthroughs: one tiny step per message, exact link, field and value table.
- The owner decides everything. Legal, HR or contract points: Claude gives no advice, presents neutral options, and the decision is recorded with its date (section 9).

## 9. Keep list (never lose anything)
- Backlog file: `docs/PLAN.md`. Every idea or feature the owner mentions is written there in the same
  turn. An entry leaves only when it ships (note the PR) or the owner drops it in words.
- Decisions (date, decision):
  - 2026-12-22: the dependency audit skips CVE-2026-137940 (pillow ImageMath, unused here) until a pillow release above 13.0.0.
  - 2026-12-18: every project has this playbook; the owner has the final say on every decision (global rules).
  - 2026-11-24: the owner picks the model before any work starts.
  - 2026-11-14: job openings and other opportunities ON (owner decision).
  - 2026-11-30: the site gives no hour a money value of its own (item 554).
  - 2026-12-20: photos (R1): mascot poses only, no new photo licence; real photography stays a later owner and counsel item.
  - 2026-12-22: unclaimed nonprofit pages stay findable in Google, cost little, and heavy visitors are slowed down (BV-CHEAP).
  - 2026-12-22: old score and audit files live in the owner's private folder `reports/old-score-files-2026-12-22/better-volunteer/`, not in this repository. A document that names one means that copy. Never commit a new score or audit report here.
  - 2026-12-25: "build more first": after 2027-01-01 the launch checklist (BV-CHECK1) comes before any new building; first test is one Israeli city, recruit volunteers, then nonprofits, then shops (`docs/PLAN.md`, "Added 2026-12-25").
- Open threads: BV-SPEED (owner asked 2026-12-21 for a site 100 times faster; measure first, no promise of 100).

## 10. End of session
Run `/handoff`. Put new lessons in section 7, new decisions in section 9, and name each change in
the handoff under "Playbook changes".

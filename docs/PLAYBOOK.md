# Playbook: Better Volunteer

Loaded every session through `@docs/PLAYBOOK.md` in `CLAUDE.md`. Procedures only; facts and
rules stay in `CLAUDE.md`, the next slice in `docs/PLAN.md`, the last session in `docs/HANDOFF.md`.
Keep under 80 lines. Change it in the same PR that changes the procedure.

## 1. Start of session
1. Model and effort question first (global rule 2); also name the model the slice row in
   `docs/MASTER-PLAN.md` section 14 asks for and wait for the owner's choice.
2. Read plan limits. Weekly use above 70 percent: say so in one line.
3. Read `docs/HANDOFF.md` only (older notes: grep `docs/HISTORY.md`, never read whole).
4. `uv run python scripts/map.py`, then grep `docs/MAP.md` and `docs/SITEMAP.md` for the folder
   the task names. Never read either whole. At most 4 files read per change.
5. `git fetch`, `git branch --show-current`, `git status`. Branch `feat/<slice>`, never `main`.

## 2. Run it locally
```bash
bash scripts/dev.sh
```
Opens http://127.0.0.1:8770/. Sign-in codes print in the dev server log. No Docker, no GNU gettext
on this Mac (`scripts/i18n.py` replaces it).

## 3. Before any push (local, in this order)
1. `uv run python scripts/check.py` (every guard, lists every failure).
2. `uv run pytest`
3. `uv run ruff check . && uv run ruff format --check .`
4. Text changed: `uv run python scripts/i18n.py extract`, then `stats`.
5. Real screen at 375 and 1280 px: `uv run python scripts/shot.py --serve /en/ /he/`.
6. Files added or removed: rerun `scripts/map.py`.

## 4. Release or deploy
- A merge to `main` deploys nothing. `deploy.yml` runs daily at 04:23 UTC and by hand, and
  deploys only when `main` changed beyond docs. Reference: `docs/OPS.md` (flow, rollback).
- Smoke any URL: `python3 scripts/smoke.py <url>`.
- New database: `manage.py createcachetable` after `migrate`.
- Any live write (database, DNS, account, secret) needs the owner's yes in this session.

## 5. Push, PR, merge
1. One push per finished slice (global rule 5b).
2. Stage named files only. Branch and status check before each commit.
3. PR green and mergeable (`git fetch`, `gh pr view`), then `gh pr merge N --squash --delete-branch`.
4. `git checkout main && git pull --ff-only && git fetch -p`; delete merged local branches.

## 6. Traps seen before
- The Browser pane cannot measure layout: use `scripts/shot.py`.
- Secrets reach Secret Manager only through `scripts/store-db-secret.sh`.
- gcloud lives in `~/google-cloud-sdk/bin`, not on PATH.
- Never read `REMOTE_ADDR` for a per-visitor limit (see `CLAUDE.md` Gotchas).
- Limits enforced by `check.py`: files 300 lines, `CLAUDE.md` 100 lines, HANDOFF 40 lines.

## 7. Needs the owner
- Legal items (trademark, privacy, rewards, tax, minors): Omer Hanegbi or Omri Siri; the
  outcome goes in `docs/PLAN.md`. Switches marked OFF stay OFF until the owner decides.
- Walkthroughs: one tiny step per message, exact link, field and value table.

## 8. End of session
Run `/handoff`. Add any new lesson to section 6, not to a chat message.

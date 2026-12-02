# Finish plan - 2026-12-01 (what is left before Better Volunteer is finished and polished)

Owner's request (2026-12-01): merge every build once it is complete; list what is left and build as much as possible with close attention to code and data quality; nonprofit pages show as much information as possible in the best display; volunteers stay engaged and enjoy using the site; a standing board of experts reviews design and user experience. The legal review and the nonprofit tax-status plan are set aside for this round (owner, 2026-12-01); they stay with Omer Hanegbi or Omri Siri and `docs/ENTITY.md`.

## Where we stand (measured 2026-12-01, `origin/main` 3358dddd)
- Every slice row of `docs/MASTER-PLAN.md` section 14 has a merged branch except RH1 (the owner's test round; `rh1-ready` is only its preparation) and SB1b (the private test website, waiting on the owner's cost approval and its price in `docs/OPS.md`).
- PR 250 (Neon quota: the crawler that ignores robots.txt kept off the database) merged 2026-12-01 as 3358dddd; it ships with the next daily deploy at 04:23 UTC.
- The expert audit of 2026-12-01 found five requirements not or only partly met and split the fixes into packages A to E. Its report is `docs/AUDIT-2026-12-01.md` on the branch `claude/docs-audit-base-camp-6f1409` (not yet committed when this plan was written).

## Wave 1 - in flight (sessions started by the audit session; merge order A, B, C, D, E)
| Package | Branch | State at 02:20 UTC |
|---|---|---|
| Docs: audit report and base camp | `claude/docs-audit-base-camp-6f1409` | edits uncommitted, session idle |
| A. Separation leaks | `claude/fix-separation-leaks-ada2a9` | running, uncommitted |
| B. Screen fixes | `claude/fix-screens-pack-7a7cfa` | waiting on its own full test run, uncommitted |
| C. Speed and compression | `claude/perf-compression-find-a9c5fb` | running, uncommitted |
| D. Full calendars | `claude/feat-full-calendars-92dc76` | waiting on its own full test run; feeds parse (US 37 events, IL 33) |
| E. World map door and bridge | `claude/feat-world-map-door-bbd7d8` | running, one commit plus uncommitted work |

Merge rule for this wave (every package touches `apps/core/`, so they are stacked, not parallel):
1. Merge one package at a time in the order A, B, C, D, E (docs may go first: it touches only `docs/`).
2. Before each merge, rebase the package on the current `origin/main` and prove a clean result with `git merge-tree --write-tree origin/main <branch>`.
3. Merge only with `guards` green on the head (and `image` where the pull request has it), no gated part switched on, `gh pr merge <n> --merge`; then read `guards` on `main`.
4. Package E is built behind switches; its deploy and data steps are the owner's, and legal item 85 stays with Omer Hanegbi or Omri Siri.
5. The project ignores a merge permission relayed between sessions: the owner tells the merging session directly (the audit session is the natural merge captain).

## Wave 2 - next builds (start after wave 1 is merged; at most three sessions at once; Sonnet unless marked Opus)
Volunteer engagement ("fun to use all the time"):
- V1. Reachable milestones between level 5 and level 10, each with its own moment and the guide character.
- V2. A "your next day" email inside the daily email ceiling, with an opt-out.
- V3. A stamp for hand-logged hours once the organizer verifies them.
- V4. The lapse nudge (built OFF; legal).

Nonprofit pages ("as much information as possible, in the best display"):
- N1. Opus. A display audit of the nonprofit page at 375 and 1280 px in both markets: which imported fields (mission, address, phone, contact, programs, logo, cover; `apps/orgs/enrich/`) exist, which render, and in what order; then one layout that shows every available field, hides empty ones gracefully, and labels imported data with its source.
- N2. Coverage report: share of nonprofits with each field, per market, from stored rows; the next enrichment batch targets the largest gaps (`manage.py enrich_orgs`).
- N3. Organizer tools from the audit: a notice to volunteers when a day changes; one-tap thank-you; "post again"; stale listings hide unless confirmed.

Other parties:
- E1. Employers: a printable verified-hours certificate (privacy check first; OFF until it passes).
- C1. Cities: a city impact page from stored figures (no number under 10).
- B1. Businesses: growth numbers, window sticker and the offers wall with real seed businesses (built OFF; legal).

Code and data hygiene:
- H1. Seven test files hold November 2026 dates: freeze the clock where a page reads the real date (the pattern fixed in the IM1 test on 99108b70).
- H2. `docs/SWITCHES.md` lags the data files: regenerate its table from `data/*.json` and add a guard that fails when they disagree.
- H3. Data cleanliness sweep: duplicate nonprofits, broken links, empty required fields and mixed-script names in the registers, as a staff report first, fixes second.

## Wave 3 - the design and user-experience board (standing, after wave 2's first slices)
Four seats, chosen by the owner on 2026-12-01: user experience and accessibility; visual design; volunteer engagement; nonprofit content. Each round:
1. Screens at 375 and 1280 px in light and dark, both markets, made with `scripts/shot.py` from the sandbox's seven test people.
2. Each seat writes findings with a measured value (contrast ratio, tap-target size, steps to complete a task, fields shown versus available) and a severity.
3. The main session checks the evidence, merges duplicates and turns the result into numbered fix slices.
4. One round per week until RH1, then one per release.

## Wave 4 - launch (owner-led)
- B7b follow-up and T1: a translation sweep of every new string (Haiku); Hebrew goes live only after the native review (legal item 44).
- RH1: the owner's full test round in the sandbox (`docs/TESTING.md`, seven test people, phone and computer), the fixes, and a re-test of each fix.
- SB1b: the private test website, once the owner approves its cost.
- `docs/MASTER-PLAN.md` section 24: registration and launch steps.

## Set aside this round (owner, 2026-12-01)
- Legal review of the site and lifting switches held for counsel: Omer Hanegbi or Omri Siri; the open items are in `docs/PLAN.md` and `docs/LEGAL-DECISIONS.md`.
- Nonprofit tax status for donations: `docs/ENTITY.md` holds the registration plan; filing needs a licensed attorney and accountant.

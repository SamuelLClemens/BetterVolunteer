# Session board - Better Volunteer (refreshed 2026-12-04)

Kept by the master session for this project. Source: the sidebar inventory of 2026-12-02 (67 candidate sessions), refreshed on 2026-12-03 against `git` (origin/main 08b72006, no pull request open) and `gh`. Session rows were not re-inventoried; only the priority list and the Active line changed. Status words: finished (merged or answered, nothing left), unresolved (no PR, outcome not verified here), active (open PR or running). Session names are the sidebar titles; ids are in the inventory report, not here. One sub-session, "Better Volunteer: outstanding work", works the non-owner items; no other session starts without the owner.

## Priority-ordered outstanding list
Build track (the sub-session, in this order; each names its model; a gated part ships OFF; merge rule in HANDOFF):
1. DONE 2026-12-02 (merged, all OFF): PR 271 opportunity feed (US only), BZ5 (273), BZ7 (274), RH1 test lines (276), BZ8a (277). PR 271 merged on green checks without the review this board asked for.
2. DONE 2026-12-02 (PR 282, OFF): BZ6 gift card amount (made-up cap in the sandbox; the owner sets the real `cash_yearly_cap` before switching on; legal items 560 to 589). Also merged since: site audit fixes (275), Find lead-with-listed-days (278), the public copy pass (284) and its changed strings in eight languages (286; the languages stay incomplete), the em dash sweep and CI guard (281, 285, 287).
3. DONE 2026-12-03 (PR 289, OFF, merged by the owner): BZ9 prize draws. Owner decisions on items 570 to 572, 581, 621 and 622 remain. Next build slice: the owner names it and the model.
4. SB1b price test and site: cost accepted by the owner on 2026-12-02 (`docs/OPS.md`, "Cost gate"); PR 270 (setup script, price of each cloud step) is merged; creating cloud resources is a step the owner runs or approves one by one.
5. RH1 owner test round (`docs/RH1-OWNER-TEST.md`, `docs/TESTING.md`): the owner's; the sub-session only prepares the sandbox.
6. Later: CS3b and the Israeli data move (legal hold item 85), BZ8b (gate closed), Haiku translation sweeps (wait for native review, item 44).

Owner only (no session does these):
- Hebrew live after native review (item 44); country split deploy (item 85).
- Send the open legal items to Omri Siri (`docs/LEGAL-DECISIONS.md`, `docs/COUNSEL-LIST.md`); legal questions go to Omer Hanegbi or Omri Siri.
- Entity filing (`docs/ENTITY.md`); About and Contact content (`data/about.json`).
- Replace the default Compute Engine service account's editor role; load balancer before public launch with `ALLAUTH_TRUSTED_PROXY_COUNT` +1 in the same PR; real email send proof from `/admin/waitlist/entry/`.
- Plan v2 questions 171-173, 179-181, 187-188, 194-196, 204-207, 218-222; staff password or passkey decision; SR1/SR2 Cloud Scheduler jobs, alerts and restore drill.

## Branches (list only; nothing deleted without the owner's approval)
- Gone: `origin/docs/legal-interview-unmerged` and `docs/legal-interview-s6` no longer exist on origin (deleted 2026-12-02). Checked 2026-12-04: PLAN item 109 and its follow-ups (a) to (c) and follow-up 2 are on `main`; a hand check of the seven records against them found no copy of the branch to compare.
- Decide: local `ci/cut-minutes` (2 commits ahead of main; `origin/ci/cut-minutes` is gone). `origin/wip/b7a-design-v3-uncommitted` was deleted 2026-12-03; its commit 4584e00e is kept as local branch `wip/b7a-design-v3-recovered` (look A was chosen, B6). Deleted 2026-12-04 with the owner's approval: local `claude/docs-master-board-47edb7`, `claude/il-sources-bb5fa8`, `claude/jolly-nobel-5903a5`, `worktree-agent-a012901df73ffa6a9` (all merged).
- Deletion candidates (content on `main` or old handoff lines): `ci/faster-guards`, `feat/b4-domain`, `feat/e4`, `docs/handoff-jobs`, `docs/handoff-wave5`, `feat/l5b-w4`, `evidence/dark-readability-2` (unrelated history); local `claude/epic-bhabha-b98441`, `claude/opportunity-feed-b120be`. Kept by the sub-session: `origin/wip/b7a-design-v3-uncommitted` and `origin/ci/cut-minutes` (mostly superseded by main; decide later).

## Sessions by cluster
Build slices (finished, merged): package A separation leaks (253), C speed (254), D calendars (265), E world map (259), N1 display (258), N1 responses (242), N1b program names (266), V1 milestones (255), EV1 events (247), donations scaffold (248), D6 perks and wallet (241), WhatsApp invitations (240), BZ4 groundwork (243), translate new strings (244), QR verify test (245), E3 (229), S2 (227), ID1 (83), D3 vouchers (223), P1-P3 (225), C14/C16 (224), SO2 (82), value-of-time rework (236), SB1b test site (270), clean-up to build-ready base (269), merge captain (unresolved row, work landed), docs base camp (251), design and UX board (256), completion plan (252), full remaining plan (238).
Build slices (unresolved rows, no PR in the inventory; code is on `main` per HANDOFF/SWITCHES, so treat as finished unless the owner says otherwise): SO1 crews and buddy, RT1 ratings, NP3 get help, BZ2, BZ3, C10, G6 task setup, C1 prompt handoff, volunteer orchestrator wave, design memo user events.
Active: none (2026-12-04: no open pull request, main 08b72006, deploy of 2026-12-03 04:02 UTC and daily-jobs green; `IL_NONPROFIT_OPEN` is not set); BZ6 and BZ9 are merged. Whether the outstanding-work sub-session is still running was not checked.
Audit and planning (finished or answered): BV site audit and feature roadmap, remaining work plan, plan remaining tasks (84), launch plan and model, progress and roadmap, status, status update and chart plan, next steps, GitHub usage limits and cost planning.
Legal: legal interview sittings 2, 3, 4, 6, decisions interview with full facts, logo licensing and ownership. Outcomes recorded in `docs/PLAN.md` and `docs/LEGAL-DECISIONS.md`; follow-up is the owner's (counsel list above).
Strategy and research: competitive landscape, competitor research and its gap closing, volunteer app strategy and features, near-me search by interest, volunteer opportunities platform, funding brief and budget, first outreach messages for anchor partners (`docs/OUTREACH.md`).
Ops and go-live: admin setup (262), claim documents bucket (42), Cloudflare live checks (84), status (41), BV: clean up (269).

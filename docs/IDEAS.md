# Better Volunteer - ideas and undone items (harvested 2026-12-09, BV-AUD-A)

An entry leaves only when it ships (note the PR) or the owner drops it in words. Plan slices are in `docs/AUDIT-2026-12-09.md`.

- Re-measure after PR 320 (BV1): Lighthouse on `/en/` (3 phone, 3 desktop, medians) and Cross-Origin-Resource-Policy on `/static/` files other than `tokens.css`. Goes to Score 2 and BVA-02.
- BR9 leftovers N3, N4, N5 and three raw 999px radii in `calendar.css` (from the master session's last report). Slice BVA-05.
- L12: Hebrew wording for the 8 legal and age-rule strings stays English until counsel gives wording (Omer Hanegbi or Omri Siri). Same 8 strings in ar, ru, es (BV-P7). Not a build slice until counsel answers.
- Native review of he, ar, ru and es before any goes live (owner names reviewers; desk item E17).
- Front-door options (free front door, `docs/front-door-options.md`): the owner has not chosen. Pending owner decision.
- D6 Wallet pass: a neutral information pack for items 583 to 586 (wallet pass data, Google Wallet terms, minors and lost phones, Apple Wallet) must exist before the owner records decisions; D6 does not ship before that. Slice BVA-19.
- AV1 and zh-Hans: the owner chose to build both (2026-12-08); zh-Hans translation is slice BVA-09; AV1 legal items go in the same pack (BVA-19).
- Age slice (birth date plus tick, from 16, stays 18+ until signed) and the nonprofit waiver slice L7: were held for the Israeli move, which ran in PR 329. Slices BVA-16 and BVA-17.
- Owner-chosen security address `security@bettervolunteer.org`: forwarding walkthrough owed (desk J2); file is slice BVA-01.
- Cleanup list: 10 worktrees and 6 remote branches (`feat/br2-find-tabs`, `br4-verify-layout`, `br5-br7-css`, `cg2b-search-above`, `ch3-conversation`) look finished; the owner approves the list before anything is deleted (BVA-15). Local branches `wip/b7a-design-v3-recovered` and `ci/cut-minutes` hold unshipped work: never delete.
- GH007 email setting: commits must carry the no-reply address (already set in this repository's local config).
- Owner decision, 2026-12-10, owner's words: "in the case of better volunteer, use the international redcross website and app or the doctors with out borders or world central kitchen or amnesty a big and reputable site should be the guide and model." Meaning for build sessions: every Better Volunteer design slice first studies a large, reputable humanitarian organisation's site and app (International Red Cross, Doctors Without Borders, World Central Kitchen, Amnesty International) and states what was taken from it. No design change was made by the slice that recorded this.
- Owner report, 2026-12-10, owner's words: "I don't see any hebrew option or hebrew at all on the israel site". Measured by the control panel on 2026-12-10 with plain requests: `https://il.bettervolunteer.org/` lands on `/he/` in Hebrew (right to left, links to `/he/` and `/en/`); `https://bettervolunteer.org/` lands on `/en/`, lists English only and has no link to the Israeli host (as designed: `data/languages.json` keeps `he` as draft until native review, and `docs/SWITCHES.md` holds the link to Israel until item 44 is answered). Open: which address the owner opened, and whether the main site should show a path to the Israeli site or a Hebrew option. Owner question pending; nothing built for it yet.

# Better Volunteer design round two, 2026-12-17 (BV-UI-R2, draft)

Scope: how the pages feel next to the leaders. Round one (`docs/design-whole-site.md`) and the audit of 2026-12-16
(`docs/DESIGN-AUDIT-2026-12-16.md`, 16 of 20) measured numbers. Both are met or tracked (BV-A11Y-T is PR 381).
No app code changed here.

## What was compared
- Better Volunteer: the audit contact sheet of 2026-12-16 (sandbox, 375 and 1440 px): Home, Find.
- World Central Kitchen `wck.org/volunteer`, viewed once in the built-in browser on 2026-12-17 (cookie banner left
  untouched). ESTIMATED under the three-source rule: one look. Red Cross and others still need a rendered look.

## Findings (visual, not numeric)
| Id | Gap | Evidence | Direction |
|---|---|---|---|
| R1 | No human faces on Home. The hero is a dark crowd silhouette; the rest is cards and icons. WCK opens on a close photo of one volunteer. | Home 1440 and 375 first screens | Owner rule 1 keeps the crowd hero. Add real photography only below it, from nonprofits that give permission, or the mascot poses already licensed. Photo licence is an owner and counsel item. |
| R2 | No proof strip. WCK shows a live alert and a named cause. Better Volunteer shows no number. | Home first screen | One trust block with real counts only, floor 10 (privacy rule), each with its source. Never shown with sandbox data. |
| R3 | The filled button is pale blue with dark text and sits beside a pale Join, so the first screen has two similar light-blue shapes. WCK uses one strong brand colour for its action. | Home 1440, header Join and hero button | Test one stronger primary per track; keep 4.5:1. Token change only (`static/css/tokens.css`). |
| R4 | Find at 375: the filter card fills the first screen and the first result starts at y 585 (audit F6). | `en-find-375-fold.jpg` | BV-LAYOUT-F, slice 2 of the audit. |
| R5 | Day cards are text only. No picture of the place or the cause. | Find list | Show an organisation logo or cover when `apps/orgs` already holds one (R3 enrichment); otherwise keep the date block. |
| R6 | No motion or delight beyond the hero parallax in `feat/hero-parallax` (another session). | n/a | Wait for that branch; do not touch `home.html` hero meanwhile. |

## Fixed constraints
- Logo and crowd hero stay (owner rules). Hebrew and Arabic need a check for every slice.
- Languages and machine translation flags follow the owner note of 2026-12-17. New wording goes in as English first.
- Legal, consent and safety wording is not written here (Omer Hanegbi or Omri Siri).

## Proposed slices (Sonnet, medium)
1. BV-LAYOUT-F: R4 and audit F4 to F8. Done when the first Find result is above y 500 at 375 px.
2. BV-UI-R3: R3 token test of a stronger primary, with contrast pairs and before and after pictures.
3. BV-UI-R2: R2 trust strip, only when live counts exist; otherwise an honest "launching in" line.
4. BV-UI-R5: R5 cover or logo on day cards where data exists.
R1 waits for the owner's photo decision.

## Status of the audit findings (2026-12-20)
- F4 done on main (map box in the first paint): layout shift 0.246 to 0.014 at 1440 px, 0.121 to 0.011 at 375 px.
- F5, F7, F8 done in BV-LAYOUT-F (PR 409). F6 done in BV-POLISH-P: the location pin sits inside the place field and the main button reads "Search", so the first Find result starts at y 488 at 375 px (audit: 585; target: under 500; read from the screenshot, sandbox banner removed).
- F9 done: the whole date cell is the link; day links under 44 px at 1440 px went from 51 to 16 (the rest are the event chips, which meet the 24 px floor).
- F10 done: one filled "Log in to join" above the roles, the buttons on the cards are the outline style.
- F11 done: the calendar filter group is an h2 (headings H1, H2, H2, H2, H2).
- F12 done earlier (BV-A11Y-T). F13: no change needed, as the audit says. F14 done on main (BV2-4 bundled stylesheet): 6 to 9 stylesheet links per page, down from 18.
- R3 done (2026-12-20): in the hero and the closing band the volunteer filled button is the saturated brand sky (`#57aee8`) instead of the pale link blue (`#a6d8fe`). Ink on it 7.84:1 (was 12.61:1), fill against the hero's deep blue 6.69:1, and against the pale header "Join" 2.13:1 (was 1.32:1), so the two shapes are now apart. Nonprofit and business tracks unchanged. A token test pins it (`test_tokens.py`).
- R5 done: a matched nonprofit's imported logo (24 px, decorative) shows beside its name on the Opportunities and Find cards, only when its own page would show it (switch on, row not hidden, picture not removed); two queries per list. No cover picture on cards (a wide cover does not fit a card); covers stay on the nonprofit's page. Shown on the sandbox with made-up pictures only.
- R2 done: Home shows up to three of the Impact page's own totals under the hero, each at or over the floor of 10, with the same privacy note and a link to the Impact page; while none passes, the existing "just starting" sentence and no number. No new wording, so no new translation.
- Seen, not fixed: the Hebrew Join page's "Log in" link is 39 px wide (44 px tall); it meets the 24 px floor.
- R1 decided (2026-12-20, owner): mascot poses only, no new photo licence; spec written in `docs/SPEC-BV-UI-R1-photos.md`, build waits for sign-off. Real photography stays a later owner and counsel item.

## Not verified
- One leader viewed once. Signed-in screens, dark mode and Hebrew were not re-viewed in this round.

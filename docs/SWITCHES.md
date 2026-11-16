# Switches: built, on, and held

Status on 2026-11-16. The owner decided the switches on 2026-11-14. Pull requests 150, 151, 152 and 153 are merged; pull request 153 (background checks and the nonprofit contact and banner) was merged on 2026-11-16 as merge commit 03ef06b. No live page shows the switches of pull request 153 yet. The owner decides every switch. A build session changes a switch only on the owner's instruction.

## How to switch an item on

1. Tell a build session the item name in the first column, for example "switch on background checks".
2. The session makes one pull request that changes only the values listed, records the owner's decision under the legal item in `docs/PLAN.md`, and runs the checks.
3. The owner merges the pull request. The session then verifies the live site.

## On

| Item | Switch | Legal items | Status |
| --- | --- | --- | --- |
| Visit counter | `data/analytics.json` `enabled` | 43 | On. The processor question is open. |
| Saved searches and digest | `data/find.json` `saved.enabled` | 116 | On. |
| Nearby search | `data/nearme.json` `enabled` | none | On. Uses a typed place only, never a browser position. |
| Messages | `data/messaging.json` `enabled` | none | On. The safety queue (MS1) is in progress in another session, not merged. |
| National Park Service events feed | `data/external_feeds.json` `nps_enabled` | none | On. Its terms and attribution are not yet checked. |
| Other opportunities: platform links | `data/external-links.json` `enabled` | 60 | On, merged in pull request 151. |
| Other opportunities: national days | `data/national-days.json` `enabled` | 59 | On, merged in pull request 151. |
| Calendar feeds | `data/external_feeds.json` `enabled` | 45 to 50 | On, merged in pull request 152. Not yet tried against a real calendar host. |
| Private volunteer notes | `data/volunteers.json` `notes_enabled` | 129 | On, merged in pull request 152. |
| Background checks and police certificates | `data/skills.json` `checks_enabled` | 105, 106 | On, merged in pull request 153. Both options, as the switch is built. No live page shows it yet: no volunteer day is open. |
| Nonprofit contact and banner | `data/org_profile.json` `enabled` | 66 | On, merged in pull request 153. Publishes contact details and images. No live page shows it yet: no nonprofit page is claimed. |
| Job openings | `data/jobs.json` `enabled` | 80 to 84 | On, merged in pull request 150 and deployed on 2026-11-14. |

## Built and held

| Item | Switch | Legal items | What holds it |
| --- | --- | --- | --- |
| Teen and family filters | `data/find.json` `good_for.families` and `good_for.teens` | 115 | The owner has not chosen. Minors are involved. |
| Sponsor slots | `data/revenue.json` `ads_enabled` | 67, 71 to 73 | Money. No sponsor and no price yet. |
| Ad-free membership | `data/revenue.json` `adfree_enabled` | 68, 70 | Money. No price and no payment provider set. |
| Nonprofit invitations | `data/supply.json` `enabled` | 125 to 128 | Sends email to nonprofits. |
| Registry lists (four) | `data/registry_lists.json`, each `lists.<name>.enabled` | 51 to 54 | Each list needs its licence line in `docs/RESEARCH.md` section 7 first. |
| Old Israeli address redirects | `data/countrysplit.json` `redirects_enabled` | 101 | The Israeli data must move first (`docs/OPS.md`, Country split). |
| Privacy notice, terms, accessibility statement | `data/legal.json` `enabled` | 42 | Counsel's name and approval date must be recorded in the data. The code refuses without them. |
| About and Contact | `data/about.json` `about.enabled` and `contact.enabled` | 42 | The owner's content is missing: a mission, a named person and an address. |
| Hours report | `BV_HOURS_REPORT` (environment) | 13 | The owner has not chosen. |
| Nonprofit sign-up before volunteers | `NONPROFIT_OPEN` (repository variable) | 55 | The legal pack must clear first. |
| Sign-up for everyone | `BV_INVITE_ONLY=0` (environment) | none | Invitation-only stays on until the messaging-safety slice (MS1) merges. MS1 is in progress in another session, not merged. |

## Not built yet

- NP2 part 2 (in progress in another session, branch `feat/np2-part2`): demand insight, the widget and badge, structured data, and share cards.
- MS1 (in progress in another session, branch `feat/ms1-safety`): messaging safety, required before invitations widen.
- ME1, GM1, GM2, SO1, SO2, SO3, BZ1, BZ2, BZ3, NP3, TR2, TR3 and PS1, in the order of `docs/MASTER-PLAN.md` section 14.
- CS3b: `BV_COUNTRY=US` on the United States deploy, after the Israeli data move.

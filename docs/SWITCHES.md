# Switches: built, on, and held

Status on 2026-11-14, after the owner's decisions that day. Pull requests 150, 151 and 152 are merged. Pull request 153 holds the background checks and the nonprofit contact and banner, and is not merged yet. The owner decides every switch. A build session changes a switch only on the owner's instruction.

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
| Messages | `data/messaging.json` `enabled` | none | On. The safety queue (MS1) is not built. |
| National Park Service events feed | `data/external_feeds.json` `nps_enabled` | none | On. Its terms and attribution are not yet checked. |
| Other opportunities: platform links | `data/external-links.json` `enabled` | 60 | On, merged in pull request 151. |
| Other opportunities: national days | `data/national-days.json` `enabled` | 59 | On, merged in pull request 151. |
| Calendar feeds | `data/external_feeds.json` `enabled` | 45 to 50 | On, merged in pull request 152. Not yet tried against a real calendar host. |
| Private volunteer notes | `data/volunteers.json` `notes_enabled` | 129 | On, merged in pull request 152. |
| Background checks and police certificates | `data/skills.json` `checks_enabled` | 105, 106 | Ready in pull request 153, not merged. Both options, as the switch is built. |
| Nonprofit contact and banner | `data/org_profile.json` `enabled` | 66 | Ready in pull request 153, not merged. Publishes contact details and images. |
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
| Sign-up for everyone | `BV_INVITE_ONLY=0` (environment) | none | Invitation-only stays on until the messaging-safety slice (MS1) merges. MS1 is not built. |
| Widget, badge and share links (NP2 part 2) | `data/volunteers.json` `embed_enabled` | 135 | OFF. Lets other sites frame the nonprofit's card and badge, and shows its team the codes and share links. |
| Demand insight (NP2 part 2) | `data/volunteers.json` `demand_enabled` | 136 | OFF. Counts of members near a nonprofit; no count under 10 people (DRAFT floor `demand_min_people`). |
| Structured data for paid job openings (NP2 part 2) | `data/jobs.json` `structured_data` | 137 | OFF. Publishes a live opening as schema.org JobPosting data. Volunteer days carry Event data instead, with no switch. |

## Not built yet

- NP2 part 2 is built and OFF (the widget and badge, the demand insight, the structured data of openings); its share cards are links and a card preview, not generated images (a follow-up: an image needs a dependency the lock file does not have).
- MS1: messaging safety, required before invitations widen.
- ME1, GM1, GM2, SO1, SO2, SO3, BZ1, BZ2, BZ3, NP3, TR2, TR3 and PS1, in the order of `docs/MASTER-PLAN.md` section 14.
- CS3b: `BV_COUNTRY=US` on the United States deploy, after the Israeli data move.

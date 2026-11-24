# Draft: red-flag reasons and consequences, rating categories and the staff dashboard (2026-11-19)

Written by the legal-interview session (sitting 6) at the owner's request: "you are the behavior specialist please make the lists and the punishments appropriately" and "as the survey expert and behavior specialist expert you come up with the categories". This is a design draft. It becomes the owner's decision only when the owner confirms or edits it. It is not a legal answer, and nothing is built or switched. Possible legal risk, no conclusion: a record about a named person that other organisations can see concerns reputation, privacy and access rights, and fair process. Legal conclusions belong to Omer Hanegbi or Omri Siri; the questions are on `docs/COUNSEL-LIST.md`. The owner's decisions behind this draft are in `docs/PLAN.md`, item 109 (follow-up and follow-up 2).

## Part 1. Red flags: reasons, tiers and consequences

Rules for every flag (the owner's decisions, item 109):

- Only owners, admins and coordinators of an approved nonprofit raise a flag, from the fixed list below, with no free text.
- Before it posts a flag, the nonprofit sees who will see it. The volunteer sees every flag and may contest or reply. The nonprofit may edit it.
- A flag ends 12 months after the volunteer's last flag, so each new flag restarts the count.
- Removal needs flags from three different organisations. Two flags from one nonprofit count once.
- Staff see every flag on the dashboard (part 3) and may close, reverse or confirm it. Each action is logged with a reason.
- The site never reports to the police itself. For a Tier 1 reason the form shows the phone number of the police in the nonprofit's area and the line "If this may be a crime, report it to the police now."

| Tier | Reasons on the fixed list | Who sees the flag | Consequence |
| --- | --- | --- | --- |
| 1. Serious | Child abuse or neglect. Abuse of an older or vulnerable person. Sexual abuse or sexual assault. Rape. Physical assault or a credible threat of violence. Any other serious or illegal act. | The volunteer, the raising nonprofit and staff at once. Other nonprofits only after staff confirm the flag. | Staff are alerted at once and investigate (the owner sets the target time). If staff confirm the flag: removal and ban. During the investigation staff may hold new sign-ups (their decision, logged, reversible). |
| 2. Conduct with people | (a) Inappropriate behaviour with a child that is not abuse. (b) Harassment, bullying, discrimination or hateful conduct towards a person. | The volunteer, the raising nonprofit and the nonprofits the volunteer has signed up with. | (a) First flag: never placed in a role with children again. Second flag: removal and ban. (b) First flag: no in-person volunteering, remote roles only. Second flag: removal and ban. |
| 3. Breach of trust | Dishonesty about hours, identity, credentials or skills. Theft or misuse of a nonprofit's money, property or data. Ignoring a safety rule so that others are at risk. Working under the influence of alcohol or drugs. Sharing private information or photos of the people served without permission. Asking the people served for money, favours or contact. | First flag: the volunteer, the raising nonprofit and the nonprofits the volunteer has signed up with. Second flag: all approved nonprofits as well. | Third flag, from three different organisations: removal and ban (the owner: "third time they get removed and banned"). |
| 4. Coaching | Repeated lateness. A no-show without notice. Leaving early without telling anyone. Not following a coordinator's reasonable instructions. Low effort or lack of care for the task. Discourteous or unprofessional communication that is not harassment. | The volunteer, the raising nonprofit and the nonprofits the volunteer has signed up with. Never all nonprofits. | Never removes by count (the owner: "can get more and will not be removed"). A pattern, for example five flags in 12 months, shows on the dashboard so that staff can send a coaching message. No penalty. |

A removal is a ban from the whole site, in both countries' instances.

Open points for the owner (also marked in `docs/PLAN.md`):

1. Tier 1: other nonprofits see a flag only after staff confirm it (this draft), or at once as in the owner's graded rule.
2. Tier 2: whether the two flags must come from different organisations.
3. Whether a ban stays when the 12 months pass (this draft: it stays until staff or counsel decide otherwise) or ends with the record.
4. The police number: the draft reads "the police in their area" as a data file per country and area, with the emergency number of the country as the default, taken from official sources and checked before use.
5. Tier 2 (b) adds bullying, discrimination and hateful conduct to the owner's word "harassment".

## Part 2. Rating categories

The owner's words fit two ratings, so this draft gives ten categories for each; the owner says which is meant, or both. Both use 1 to 5 stars, a legend that explains each star and an overall that the site computes: the mean of the categories rated, shown to one decimal. A category may be marked "Not applicable" (for example Safety in a remote role), and a rating needs at least six of the ten. Categories describe behaviour the rater saw, never a personal trait.

- Legend for a nonprofit's rating of a volunteer: 5 Outstanding, an example for others. 4 Good, above what the role needed. 3 Met what the role needed. 2 Below what the role needed; improvement is needed. 1 Well below what the role needed; a serious concern.
- Legend for a volunteer's review of a nonprofit: 5 Excellent; I would strongly recommend it. 4 Good; I would recommend it. 3 Acceptable; it did what it said. 2 Below expectations; I would think twice. 1 Poor; I would advise others to look elsewhere.

| # | A. A nonprofit rates a volunteer (the volunteer sees it first; the overall goes to the nonprofits the volunteer signs up with) | B. A volunteer reviews a nonprofit (public; helps other volunteers judge fit) |
| --- | --- | --- |
| 1 | Reliability: came when expected and did what was agreed | Welcome and training: newcomers were greeted and shown what to do |
| 2 | Punctuality: arrived on time and came back from breaks on time | Clear role: the day matched its description and what was expected |
| 3 | Following directions: followed the plan, the site rules and the coordinator's instructions | Organisation: the day ran on time with enough to do |
| 4 | Effort and care: worked with care and finished the tasks given | Safety and wellbeing: a safe site, a briefing, equipment and breaks |
| 5 | Quality of work: the result met the standard the task needed | Coordinator support: approachable, helpful and fair |
| 6 | Teamwork: worked well with other volunteers and staff | Respect and inclusion: treated with respect; welcoming to every background, age and ability |
| 7 | Respect: treated staff, volunteers and the people served with respect | Real impact: I could see the difference the work made |
| 8 | Communication: gave early notice of changes and answered messages | Using and growing my skills: a chance to use my skills and to learn |
| 9 | Safety awareness: followed safety rules and reported risks | Teamwork and community: I felt part of a team |
| 10 | Initiative and adaptability: offered help and coped with change | Reliability and communication: the nonprofit kept its commitments, answered messages and recorded hours correctly |

Notes on column B: four of its ten (Organisation, Safety, Coordinator support, Real impact) are the aspects a review carries today (organisation, safety, coordination, impact), so existing stars keep their place and the change is additive. Beside the ten, a review may carry three unscored fit tags chosen by the writer: physical effort (light, moderate, heavy), setting (indoors, outdoors, remote) and group size (alone, small group, large group). They help a reader judge fit and do not enter the overall.

## Part 3. Staff dashboard

Staff only, behind a switch set to OFF, built on the staff measures page (`apps/measures`, `data/measures.json`, on) or beside it. "Anything else that needs to be monitored" is the owner's phrase; each line below is a proposal:

- Red flags: new and open flags by tier, by organisation and by volunteer, Tier 1 first; flags that wait for staff confirmation; holds and removals; patterns of Tier 4 flags.
- Ratings and reviews: new, hidden and reported reviews; volunteer ratings with a low overall; the coordinator approval share.
- The reports that exist today in four separate tables: photos and profiles (`apps/safety`), reviews (`apps/ratings`), job openings (`apps/jobs`) and messages (`apps/messaging`); self-reported hours (`apps/hours`); quest anomalies (`manage.py quest_integrity`).
- Nonprofit registrations that wait at `/review/`.
- An action log: who closed, reversed, confirmed or removed what, and why.

Tests: an anonymous visitor, an ordinary member, a nonprofit owner and a staff member each get the right answer; counts show no personal data beyond what a staff role already reads.

## Not decided here

The target time for Tier 1, the sources of the police numbers, the wording of each reason and category in each language (a translation sweep follows), and every legal question (`docs/COUNSEL-LIST.md`).

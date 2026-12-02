# Filling Find, Jobs and Impact with real listings (owner plan, 2026-12-02)

The owner said on 2026-12-02 about the empty pages: "we need to get this all populated". The owner chose, on the same day: nonprofits invited by hand, and each nonprofit's own team enters its listings. This file is the plan that follows from those two answers. It names no organisation and invents no listing or number.

## Where each page gets its content

| Page | Source | State on 2026-12-02 |
|---|---|---|
| Find, United States | Days posted by approved nonprofits; days listed from the National Park Service and NYC Parks feeds | 0 posted days. 50 National Park Service days were listed live (counted in the page's HTML); they appeared under a "0 opportunities" heading. Pull request 271 (NYC Parks, no source descriptions) reaches the live site with the next daily deploy. |
| Find, Israel | Days posted by approved nonprofits; a nonprofit's own calendar address | 0. No public source is permitted (`docs/opportunity-sources.md`). |
| Jobs | Openings posted by an approved nonprofit's team (`apps/jobs`) | 0. No outside source exists. |
| Impact | Verified hours only (`apps/measures`) | Every total under the floor of 10. It cannot be seeded; it fills as volunteers log verified hours at the invited nonprofits. |

So every listing a visitor will trust starts with one approved nonprofit. Nothing here turns a switch on: `BV_NONPROFIT_OPEN` (item 55) and the outreach email `enabled` in `data/supply.json` (items 125 to 128) stay OFF.

## The route for one nonprofit (no switch needed)

1. The owner contacts the nonprofit personally and gets the address of the person who will run its page.
2. The owner adds that address in the admin: Invitations, Add (`/en/admin/`, `apps/accounts` README). The note field says which organisation it is for.
3. The person joins at `/en/join/?as=nonprofit` and registers the organisation at `/en/o/new/` (with the EIN in the United States or the amuta number in Israel).
4. Staff approve it at `/en/review/`, beside the register entry.
5. The nonprofit's team posts its own volunteer days (`/en/o/<org>/manage/days/new/`, weekly repeats available) and its job openings (`/en/o/<org>/manage/jobs/`). If the nonprofit keeps a public calendar, it can add the calendar address at `/en/o/<org>/manage/calendar/` instead of typing each day.
6. Volunteers join those days; their verified hours are what later lifts Impact above the floor.

## Who to ask first

- Cities: the launch metros the owner confirmed on 2026-11-13 (`data/supply.json` `launch_metros`): New York City and Boston; Tel Aviv-Yafo and Jerusalem.
- Candidates: the volunteer hosts in `docs/SEED-RESEARCH-2026-12.md` sections 2.2 (United States) and 2.3 (Israel). Start with those that publish a dated or recurring schedule (13 of 20 in the United States, 2 of 19 in Israel, as measured there), because they can post a real day in their first session.
- The staff shortlist (`manage.py metro_shortlist`, `apps/orgs/shortlist.py`) ranks registered nonprofits in a metro and sends nothing; it can add names beyond the research list.

## Owner decisions to check before the first message

1. Order of opening. On 2026-11-18 the owner set the order businesses first, then nonprofits, then volunteers (item 125). Inviting nonprofits now changes that order; the owner confirms which holds.
2. Legal (for Omer Hanegbi or Omri Siri, not answered here): items 125 and SR-6 ask whether outreach email to an organisation is allowed in the United States and in Israel and what it must contain. Ask whether a personal, one-to-one message from the owner falls under the same question before the first message to an organisation the owner does not already know.

## Invitation text (draft for the owner to adapt and send personally)

> Subject: A free page for [organisation] on Better Volunteer
>
> Hello [name],
>
> I am building Better Volunteer (bettervolunteer.org), a free site where volunteers find local volunteer days, log hours that the organisation verifies, and earn rewards from local businesses.
>
> I would like [organisation] to be one of the first nonprofits in [city]. Joining is free. Once your organisation is approved, your team posts its own volunteer days and job openings, or connects the public calendar you already keep, and you confirm the hours your volunteers log.
>
> If you would like to join, reply with the email address of the person who will run your page and I will send an invitation.
>
> [owner's name]

The bracketed parts are the owner's to fill. The text promises nothing the site does not do today; it names no number of volunteers or businesses.

## What a session does next

- Nothing on the live database: invitations, approvals and postings are the owner's, staff's and the nonprofits' own actions.
- After the next deploy: confirm on `/en/find/` that the listed days lead and that no source description is shown (the cards stored before pull request 271 may keep one until the weekly refresh replaces them; check a card's text).

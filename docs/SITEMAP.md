# Site map and navigation

The page contract for every slice: build each page at the path and URL name below. Its
navigation item then appears on its own, because `apps/core/nav.py` hides items whose page
does not exist yet.

## Who uses the site
- One account per person. Nonprofits and businesses are organisations that people run
  (owner, admin, coordinator, staff), like LinkedIn pages. One person can volunteer and run
  an organisation from the same account.
- The landing page asks one question with three doors: volunteers, nonprofits, businesses.
  The door a person came through is saved at sign-up as their start (C1).
- Navigation follows the context: visitor (signed out), member (signed in), and nonprofit or
  business (inside `/o/<org>/manage/`, where the organisation views set `request.org`, C2).
  The context comes from the URL, so links, bookmarks and the back button always work.

## Fast paths (taps from the landing page)
- Volunteer: door → opportunities near you (1) → a volunteer day (2) → Join. Looking needs no
  account; Join asks for an email code or a passkey, then completes the join (C1).
- Nonprofit: door → nonprofit page (1) → Register (2) → EIN or amuta number, confirm what the register says (C3)
  → first volunteer day.
- Business: door → business page (1) → Register (2) → choose a plan → first reward.
- Returning: signed-in people never see the landing page; `/` opens their start page (member
  home, or the dashboard of the organisation they run).
- On the day: member home shows a "Now" card that opens check-in in one tap; businesses have
  Scan and coordinators have Verify in their bottom bar.

## Pages (under `/<lang>/`; the URL names are the contract)
| Path | URL name | What | Slice |
|---|---|---|---|
| `/` | `pages:home` | landing: the slogan, one line on the outcome, three doors (the Volunteers door leads to the waiting list until the visitor's market has days), how it works, one closing action; signed in → start page | A1, A3, C1, L3 |
| `/opportunities/` | `events:list` | opportunities near you: list, map, filters (`?q=&cause=&place=&when=today\|week\|month&spots=on`) | A3, C5 |
| `/opportunities/<id>/` | `events:detail` | a volunteer day: join, add to calendar, check in | C4, C7 |
| `/opportunities/<id>/join/`, `…/leave/`, `…/day.ics` | `events:join`, `events:leave`, `events:ics` | join and leave (POST only); the day as a calendar file | C4 |
| `/opportunities/<id>/check-in/`, `…/check-out/` | `checkin:in`, `checkin:out` | check in and out of a day the person joined (POST only; the day's page shows the button while check-in is open); a position is compared with the venue and dropped | C7 |
| `/opportunities/<id>/location/` | `checkin:consent` | the screen before the first location use: what is read (at check-in, at check-out and every 10 minutes while the day's page is open and on screen), what is dropped and kept, two ways on (Allow location and check in, or Check in without location); signed in, joined, check-in open and not yet agreed, otherwise back to the day; `?token=` carries the venue code | H4 |
| `/opportunities/<id>/reading/` | `checkin:reading` | one position reading from the open day's page (POST only; 204 and no body; 401 visitor, 403 no agreement, 409 not checked in); compared with the venue and dropped | H4 |
| `/privacy/` | `pages:privacy` | privacy, so far what is done with your phone's location when you check in; public, linked from the footer | H4 |
| `/calendar/` | `events:calendar` | month grid of volunteer days, always shown (`?month=YYYY-MM&day=YYYY-MM-DD&view=list&mine=1`); the chosen date is listed beneath; "Mine" when signed in | C4, calendar grid |
| `/nonprofits/`, `/businesses/` | `pages:nonprofits`, `pages:businesses` | what each gets; Request an invitation while sign-up is by invitation (a visitor), Register once it is open or for a signed-in person. `/businesses/` (L6a, `apps/pages/views.businesses`) leads with the one 5% offer and, for a visitor while sign-up is by invitation, the founding-partner form (`#partner`; anyone else sees Register); "How it looks" shows three screens labelled Sample; the real counts (nonprofits listed, people on the waiting list) show only above the floors of `data/business_offer.json` (DRAFT); it carries a form token, so it is `never_cache` | A3, B3, L3, L6a |
| `/levels/`, `/plans/`, `/about/` | `pages:levels`, `pages:plans`, `pages:about` | levels (all 20, public; built in `apps/levels`), the founding-partner offer (the four plans of `data/plans.json` replace it once any plan has a price: `catalog.prices_exist()`), story and team | B3, C9, L6a |
| `/plans/choose/` | `sponsors:choose` | choose a plan: POST only, the owner of a business (pending or approved); back to `/plans/` with a note; no payment | D1 |
| `/login/`, `/join/?as=<door>` | `accounts:login`, `accounts:join` | emailed one-click link (code as a fallback) or passkey; sign-up keeps the door | C1, link and passkeys |
| `/waitlist/` | `waitlist:join` | the waiting list: email, door (`?as=member\|nonprofit\|business`), country (Israel, United States, other), language, optional city, optional organisation name and register number, the consent box (wording versioned by `consent_version` in `data/waitlist.json`), a hidden honeypot field, no JavaScript; the same answer for a new and a listed address (the redirect to `/waitlist/thanks/`); a POST from the Join page with `prefill` only carries the typed address into the form; the public count by door shows from 25 confirmed entries (DRAFT); the 429 page says only "too many tries" | L1 |
| `/waitlist/partner/` | `waitlist:partner` | the founding-partner form on its own page (the form on `/businesses/` posts here and a mistake comes back here): the waiting list with door business, plus business name, category (`apps/rewards/data/perks.json`) and city, the same consent, honeypot, limits and one answer; `noindex`, not in the sitemap | L6a |
| `/waitlist/thanks/`, `/waitlist/removed/` | `waitlist:thanks`, `waitlist:removed` | the one answer after every send, and after every removal, whatever was or was not on the list; `noindex` | L1 |
| `/waitlist/confirm/<token>/` | `waitlist:confirm` | the emailed link: a GET shows only a button (mail scanners open links), the POST confirms and the page then says so; an unknown or expired link is one 410 page; only a hash of the token is stored | L1 |
| `/waitlist/remove/` | `waitlist:remove` | type an address: deleted at once if it is on the list, the same answer either way (anyone may type an address, legal item 39c); no email check | L1 |
| `/settings/` | `accounts:settings` | account, passkeys, authenticator app and recovery codes, your data; privacy arrives with its feature; notice email choices are at `/settings/notices/` | C1 |
| `/notices/` | `notify:list` | my notices, newest first (the latest 50): hours verified or declined, a correction decided, noted hours sent when a nonprofit joined; each with its words, a link to the page it is about and a plain Mark as read button; signed in, always the member's own, `noindex`; the header menu shows the unread count without JavaScript | E4 |
| `/notices/read/`, `/notices/<id>/read/` | `notify:read_all`, `notify:read` | mark every notice, or one, read (POST only; another member's notice, or none, is a 404; a visitor goes to log in) | E4 |
| `/settings/notices/` | `notify:preferences` | email choices: one box per notice kind, ticked until the member turns it off; the notice in the app stays whatever is chosen; the link every notice email carries; signed in, `noindex` | E4 |
| `/settings/export/`, `/settings/delete/` | `accounts:export`, `accounts:delete` | download my data (JSON); delete my account | C1 |
| `/home/` | `home:index` | Now, Next, hours, level, Active or "N h to Active", suggestions; feed from E2 | C1, G2 |
| `/hours/` | `hours:mine` | my hours: log, pending, verified | C6 |
| `/hours/new/` | `hours:new` | Log hours (`?day=<id>` after a missed check-out offers the last reading inside the venue as the end, and an entry inside a clean check-in verifies by a named rule, H4): one search (`?q=`) over the nonprofits that joined and both registers, in English or Hebrew or by number; a joined nonprofit opens the form (`?org=<slug>`), a register entry opens its note page; `?day=<id>` fixes a volunteer day joined; the form asks Start and End in 15-minute steps (End may pass midnight; 15 min to 12 h); POST logs the hours | C6, H1, H2, H4 |
| `/hours/<id>/` | `hours:detail` | one of my entries: values, status, every step of its trail (who and when; edits with the old and new value), the corrections made of it, and Edit, Ask to correct or Withdraw (signed in; only the person who logged it, anyone else gets 404) | H3 |
| `/hours/<id>/edit/` | `hours:edit` | change a waiting entry I wrote by hand, in place: the log form filled with its values; each changed field adds a trail line with the old and new value (not for check-in entries; the limits for new hours apply) | H3 |
| `/hours/<id>/correct/` | `hours:correct` | ask to correct a verified entry: the same form, saved as a new waiting entry linked to it; the verified one keeps counting until the team verifies the new one, then it is marked Corrected; a decline leaves it standing | H3 |
| `/nonprofits/<country>/<number>/hours/` | `hours:self_report` | note hours at an unclaimed register entry, with "Send to the team when it joins" ticked by default (signed in; `noindex`; only the person sees them, they count toward nothing) and invite its coordinator by link, WhatsApp or text message (never a contact upload); a claimed entry redirects to the nonprofit's page, a number that is not an active entry is a 404; POSTs `hours:send_noted` (once the nonprofit has joined: becomes ordinary waiting hours; the claim's approval sends every ticked note once, H1) and `hours:withdraw_noted` | G1b, H1 |
| `/card/` | `levels:card` | member card: own name, level, Active or Not active (8 verified hours in the last 365 days, with the hours to go), random card number and a link a business can check for 10 minutes (offline in F1, Wallet pass in D6) | C9, G2 |
| `/rewards/` | `rewards:mine` | Donate my benefits (switch, first), level, Active status, the flat 5% base discount, then 20 levels as a path, each with one benefit: greyed with the level lock until reached, then Claim and Donate (saved choices only); `?show=all\|unlocked\|locked` | D2, G2 |
| `/rewards/donate/`, `/rewards/choose/<level>/` | `rewards:switch`, `rewards:choose` | POST only, signed in: turn Donate my benefits on or off; save Claim or Donate for one unlocked level | D2 |
| `/donate/` | `rewards:donate` | Donate, open to everyone and in the menu: donating benefits works for members, donating money is not open yet (no payment field) | D2, G6 |
| `/people/` | `social:people` | your community: the one opt-in switch (off by default); people you may have met after a verified volunteer day you both worked, only when both of you opted in (name and fruit level, never an email, nonprofit, date or place); the people you follow; invite a friend by link, WhatsApp or text message (never a contact upload); a count of friends who joined | C12 |
| `/people/optin/` | `social:optin` | turn "let people I volunteered beside find me" on or off (POST only, the member); turning it off hides the person at once and deletes nothing | C12 |
| `/people/<code>/follow/`, `…/unfollow/`, `…/hide/`, `…/unhide/` | `social:follow`, `social:unfollow`, `social:hide`, `social:unhide` | follow a person met, stop following, hide a suggestion (Not now, for both people) or show it again (POST only; the same 404 for an unknown code, a person who did not opt in and a person never met) | C12 |
| `/invite/<code>/` | `social:invite` | where an invite link lands: a plain welcome with Join and Log in, the same page for every code (it names no one); a friend who joins in the same browser counts for the inviter, who sees only a number; `noindex` | C12 |
| `/profile/` | `profiles:me` | my contributions profile: name, fruit badge, level, thermometer to the next fruit, stat tiles from verified hours, badges, and the visibility choice with the share link; always the signed-in person's own. Where image storage is on: a Photo and banner section (the pictures as they are, Add or Replace, Remove) | C10, E1b |
| `/profile/visibility/` | `profiles:visibility` | choose who sees the profile: only me (the default) or anyone with the link; POST only, the owner | C10 |
| `/profile/photo/`, `/profile/banner/` | `profiles:photo`, `profiles:banner` | the crop page: choose a JPEG, PNG or WebP (10 MB), pick the area with JavaScript (the server checks the numbers and cuts the picture itself) or let the server cut the middle without it, and read what we keep and drop; signed in, `noindex`, the only pages whose policy allows `blob:` images; 404 where image storage is off | E1b |
| `/profile/photo/remove/`, `/profile/banner/remove/` | `profiles:photo_remove`, `profiles:banner_remove` | take the photo or the banner away (POST only, the owner; initials come back; 404 where image storage is off) | E1b |
| `/u/<handle>/` | `profiles:detail` | the profile as others see it; 404 for everyone but the owner while it is private or hidden by our team (E3a; staff too); a public one shows the photo and banner (anonymous included; not a hidden one), carries Open Graph tags (link preview; the photo is `og:image` only here, the logo otherwise), `noindex` and, for a signed-in member who is not the owner, a Report this profile form (a visitor gets a link that asks them to sign in) and Report this photo and Report this banner links | C10, E3a, E1b |
| `/u/<handle>/report/` | `safety:report_profile` | report a profile: reason from a fixed list and an optional note; GET shows the form (the same page for every handle, so it says nothing about the profile; signed in, a visitor is sent to log in and back), POST files the report and always redirects to the neutral thanks, whether or not anything was recorded; the daily limit shows its own message | E3a |
| `/report/image/<key>/` | `safety:report_image` | the same for an image by its key; reached from Report this photo and Report this banner on a public profile | E3a, E1b |
| `/report/thanks/` | `safety:thanks` | the one neutral thanks after any report; signed in, `noindex` | E3a |
| `/o/new/?kind=<door>&country=<US\|IL\|other>` | `orgs:new` | register a nonprofit or a business; a nonprofit in the US or Israel may add its EIN or amuta number and confirms the register's name and city before it is registered (the match goes to the admin reviewer, it never approves) | C2, C3 |
| `/nonprofits/find/?country=&q=` | `orgs:find` | search the loaded registers by name (either language; Hebrew final letters, quotes and the register's tilde ignored) or register number, one country at a time; `noindex` | G1, H1 |
| `/nonprofits/<country>/<number>/` | `orgs:listed` | the unclaimed page of one active register entry: name, city, "Unclaimed", the register's words and one action, "I work here", which opens `orgs:new` filled in; an approved claim redirects to `orgs:page`, a waiting claim hides the button; `noindex`; 404 for any number that is not an active entry | G1 |
| `/o/<org>/` | `orgs:page` | the organisation's public page | C2 |
| `/o/<org>/manage/` | `orgs:dashboard` | three columns like the owner mock-ups: nonprofit hours, pending and overdue, days and calendar; business plan, facts and calendar | C2 |
| `/o/<org>/manage/days/` | `events:manage` | volunteer days; live check-in board | C4, C7 |
| `/o/<org>/manage/days/new/`, `…/<id>/`, `…/<id>/cancel/` | `events:new`, `events:edit`, `events:cancel` | post a day; edit it and see who signed up; cancel (POST only) | C4 |
| `/o/<org>/manage/days/<id>/code/` | `checkin:code` | the venue's rotating check-in QR code, for a screen at the entrance (the live board itself is on `events:manage`) | C7 |
| `/o/<org>/manage/verify/` | `hours:queue` | verification queue | C6 |
| `/o/<org>/reviews/` | `ratings:reviews` | the public reviews of an approved nonprofit: average, aspect marks, the approval share once 5 coordinator ratings exist, each review with the nonprofit's one reply and a report form | C8 |
| `/o/<org>/review/` | `ratings:write` | write, change or withdraw your review (needs verified hours there; not for its own team) and privately rate the coordinators who verified your hours | C8 |
| `/o/<org>/review/delete/`, `…/rate/`, `/o/<org>/reviews/<id>/report/` | `ratings:delete`, `ratings:rate`, `ratings:report` | withdraw your review, save a private coordinator rating, report a review for staff (POST only) | C8 |
| `/feedback/` | `ratings:mine` | endorsements written about you (accept or hide each; nothing shows until accepted) and the nonprofits you may review | C8 |
| `/feedback/endorsements/<id>/` | `ratings:answer` | accept or hide an endorsement (POST only, the volunteer) | C8 |
| `/o/<org>/manage/volunteers/` | `ratings:volunteers` | people with verified hours here, and the endorsement the signed-in team member gave each | C8 |
| `/o/<org>/manage/volunteers/<user>/endorse/` | `ratings:endorse` | endorse a volunteer: skills and a recommendation (owners, admins, coordinators); the volunteer decides whether it shows | C8 |
| `/o/<org>/manage/volunteers/reviews/` | `ratings:feedback` | reviews of the nonprofit with one public reply each (owners, admins), and the private coordinator ratings (owners and admins read all, a coordinator only their own, staff none) | C8 |
| `/o/<org>/manage/volunteers/reviews/<id>/reply/` | `ratings:reply` | answer a review once, in public (POST only) | C8 |
| `/perks/` | `rewards:perks` | Perks near me: the approved businesses that took the pledge, as a list and a map, open to everyone (`?category=&place=`; Closest to me runs in the browser and the position is never sent) | G3 |
| `/o/<org>/manage/offers/` | `rewards:offers` | the business's pledge: the 5% terms, take, change or end it (owners and admins; the rest of the team reads); a nonprofit gets a 404; offers beyond the base pledge arrive with G4 | G3 |
| `/o/<org>/manage/scan/` | `rewards:scan` | scan a member card: paste or open its code (`?code=`), see Active or not, record the discount with an optional purchase total (any team member of an approved, pledged business; an inactive, expired, own or already-recorded card is refused); lists what was recorded, never who | G3 |
| `/o/<org>/manage/team/`, `…/page/` | `orgs:team`, `orgs:edit` | people and roles; edit the public page | C2 |
| `/o/<org>/manage/proof/` | `orgs:proof` | show who you are: a church or public agency (school, library, park) that is in no register adds up to 3 documents (PDF, JPG or PNG, 5 MB each) for the reviewer while its registration waits; owners and admins add, the rest read; 404 where private file storage is not set up | G1c |
| `/o/<org>/manage/proof/<id>/delete/` | `orgs:proof_delete` | take a document back (POST only, owners and admins, while the registration waits) | G1c |
| `/proof/<id>/` | `orgs:proof_file` | staff only (404 for everyone else): the document as a download, never shown inside a page | G1c |
| `/invitations/<id>/` | `orgs:invitation` | accept or decline a team invitation (buttons on member home, POST only) | C2 |
| `/o/<org>/manage/plan/` | `sponsors:plan` | plan, post quota, "Amplified by" | D1 |
| `/admin/safety/report/`, `/admin/safety/hideline/` | `admin:safety_report_changelist`, `admin:safety_hideline_changelist` | staff only: open reports with item, reason, count and reporter, one-click Hide and Reviewed, no action; the add-only hide history and the form that hides or shows a profile or image; a reported image is shown only on the report's page (`admin:safety_report_image`) | E3a |
| `/admin/waitlist/entry/` | `admin:waitlist_entry_changelist` | staff only: the waiting list with filters (door, country, language, city, status) and the count of each step; actions Invite selected (confirmed addresses join the invitation list) and Send the waiting confirmations (within the day's ceiling) | L1 |
| `/styleguide/` | `core:styleguide` | staff only (404 for everyone else, `noindex`): colours with measured contrast, type for every script, icons, and every shared part in light, dark, left-to-right and right-to-left | B2 |

Plumbing, not linked from navigation: `/accounts/…` holds django-allauth's code entry, logout, passkey and authenticator-app pages (`account_logout`, `mfa_list_webauthn`, `mfa_activate_totp`, …) and the emailed sign-in link `/accounts/link/<token>/` (`account_sign_in_link`: GET asks, POST signs in, `noindex`); its login and sign-up addresses redirect to `/login/` and `/join/`; the code pages' Cancel posts to `/accounts/code/cancel/` (`account_cancel_code`) and opens `/login/`.

Short links without a language prefix, for posters and cards: `/c/<token>` (`checkin:qr`,
the rotating check-in code, C7; Django redirects it to the visitor's language prefix), `/v/<token>` (`card_verify`, the business check of a member card:
level, Active or Not active, valid or expired, never a name; `/v/` is `card_check`, where a code or link is pasted; C9; C11 adds `credentials:verify` for service records), `/health` (A1).
`/images/<key>/` (`media:image`, E1): a stored image streamed through our own domain, so no address points at the bucket; `<key>` is 32 random hex characters; the owner only, unless a feature registers a rule for the image's kind (E1b registers one for "photo" and "banner": the picture a public profile uses now, for anyone, and for nobody else while the profile is private), and never for an image our team hid (E3a: the owner's alone, whatever a rule says); unknown, removed, not allowed, staff, anonymous and storage-not-configured are all the same 404; `Cache-Control: private`, `noindex`; uploads come only through the crop pages of E1b (`/profile/photo/`, `/profile/banner/`).

`/market/` (`market`, L5a, POST only, outside the language prefixes): the country switch beside the language menu and in the footer. `market=US|IL` writes the functional cookie `bv_market` (180 days, DRAFT; the only place it is written, so nothing is stored before an explicit choice) and returns to `next` (a path on this site, else the landing page) in the same language when the new market offers it live, else in the market's default language; `market=auto` removes the cookie; anything else changes nothing. It carries no CSRF token on purpose (a token would set a second cookie on every page). The market also follows the browser's language when nothing was chosen (`he` or a region of IL means Israel, otherwise the United States) and sets the default country of Explore, Calendar, Perks, `/nonprofits/find/`, `/o/new/` and the order of `/hours/new/` (L5a; `data/markets.json`).

`/robots.txt` (`robots`) and `/sitemap.xml` (`sitemap`), L4, outside the language prefixes and open to everyone. Robots keeps `/<language>/admin/`, `accounts/`, `settings/`, `login/`, `join/`, `o/<org>/manage/`, `nonprofits/find/` and the unclaimed register pages `nonprofits/<country>/<number>/` out of search (a `*` in a rule is any text, so one line covers every language) and names the sitemap. The sitemap lists public pages in live languages only (`apps/core/languages.py`, backed by `data/languages.json` since L5a: only English is live until L5b has translated Hebrew and a native speaker has reviewed it), each with its other-language versions and x-default: the landing, audience, levels, plans and privacy pages, the waiting list while sign-up is by invitation, Explore and Calendar, Perks and Donate once their launch gate is open in the default market, every approved organisation's page and every open day that has not ended. Never listed: unclaimed register pages (D6), profiles, sign-in pages and the members' own pages. Every page carries a canonical link (no query string), hreflang for the live languages plus x-default, and Open Graph and Twitter tags with the 1200 by 630 logo card (`apps/core/seo.py`; a profile keeps its own tags). The temporary run.app address answers 301 to the same path on bettervolunteer.org, except `/health` (`RunAppRedirect`, `apps/core/middleware.py`).

Visit counter (analytics slice, `apps/core/analytics.py`, `data/analytics.json` DRAFT): GoatCounter's script runs only on the fixed list `COUNTED`: `pages:home`, `pages:nonprofits`, `pages:businesses`, `pages:levels`, `pages:plans`, `pages:about` (once built), `pages:privacy` and `waitlist:join`, for a visitor who is not signed in, on the host the file names (bettervolunteer.org), for a page view (GET or HEAD). It sends the page's own path (never a query string), the title, the screen width and an outside referrer without its query string. A counted page's policy adds the counter's address to `connect-src`; every other page keeps the site's policy byte for byte. A new page is never counted unless its URL name is added to the list; `tests/test_analytics_urls.py` refuses a name whose address has a variable part or that needs a sign-in.

Error pages (L3, `apps/core/templates/404.html` and `500.html`, translated like every page): an unknown address is a branded 404 inside the site shell (`handler404` in `config/urls.py`; its language links go to each language's home page, and `/images/<key>/` keeps a plain empty 404); a crash is the standalone 500, which renders with an empty context and so needs no database. There is no 403 or 400 page yet.

## Navigation (`apps/core/nav.py`)
- Visitor (L3, `apps/core/launch.py`, numbers in `data/launch.json`): a tab shows only once its page has something behind it, in the visitor's market (the chosen country, else the United States). Explore and Calendar need 5 upcoming days (DRAFT), Perks one pledged business, Donate money donations that work (none yet). Today: Home · For nonprofits · For businesses · Log in (the two audience pages take the phone bar's places while Explore and Calendar are hidden). With everything open: Home · Explore · Calendar · Donate · Log in on phones; wide screens add Perks, For nonprofits, For businesses. The header's button is Request an invitation while sign-up is by invitation (`BV_INVITE_ONLY`), Join once it is open.
- Member: Home · Explore · Calendar · Rewards · Profile (Donate joins them in the wide header only once money donations work). The account menu (header, C1) holds Notices (with the unread count, E4), Perks near me, Donate benefits, Settings
  and Log out now; Hours, Reviews, People and the organisations the person runs appear as their pages exist.
- Nonprofit: Dashboard · Events · Verify · Volunteers · Profile.
- Business: Dashboard · Offers · Scan · Team · Profile.
- Phones show these in the bottom bar once at least two exist; wide screens show them in the
  header, where the logo is Home. The current section carries `aria-current="page"`.

## Rules that keep it fast
- Server-rendered pages, no client framework; each page's first screen works at 375 px.
- One primary action per page. Forms ask only for what is needed now: sign-up is an email.
- Location is asked for only when someone taps "Use my location" or "Check in".
- A link that needs an account goes to log in with `next`, then straight back to the action. Log in
  and Join in the header and bar carry `?next=<this page>` (`apps/core/nav.py:next_query`).
- URL slugs are English in every language; the prefix carries the language.

# Handoff

## Status (2026-10-12)
- Merged: kickoff and A1. Open: A2 (US$0 deploy, pull request #2, waits for the cloud accounts) and A3 (site architecture, `feat/a3-architecture`).
- A3: `docs/SITEMAP.md` is the page contract (path, URL name and slice for every page). `apps/core/nav.py` holds the navigation for visitors, members, nonprofits and businesses and shows an item only once its URL name exists, so later slices never edit navigation.
- A3 pages: the landing page has three doors. Volunteers go to `/opportunities/` (no account needed; empty state until C4), nonprofits to `/nonprofits/` and businesses to `/businesses/`.
- Decisions (founder, 2026-10-12): one account per person, with organisations that people run; browse first (an account is needed only to join).
- Verified: 64 tests pass; check.py all green; ruff clean; screenshots at 375 px and 1280 px in en, he and ar, plus dark mode, with no sideways scrolling.
- Translations: A3's 62 new strings are machine translations by Haiku, awaiting native review (T2).

## Open
- A2 needs a Google Cloud project with billing and a Neon account.
- A2 and A3 both regenerate `docs/MAP.md`: whichever merges second updates from `main`, then re-runs `uv run python scripts/map.py`.
- The pilot has no way to request an invitation yet (the founder decides: a forwarding e-mail address now, or "Stay in touch" in B3 after the privacy review).

## Next: slice C1 (accounts), which switches on Log in, Join and the member home
Paste into a new Sonnet session:

```text
/slice C1. Goal: accounts per docs/SITEMAP.md: passkeys and email codes (django-allauth),
/login/ (accounts:login), /join/?as=member|nonprofit|business (accounts:join; save the door as
the person's start), /settings/ (accounts:settings) with export and delete, 18+ gate,
invite-only during the pilot, and a minimal member home at /home/ (new app apps/home,
home:index); a signed-in / redirects to the start page. Done when: sign-up to sign-out works
at 375 px and 1280 px, the visitor bar shows Log in, the header shows Join, and next= returns
to the page that asked. Out of scope: organisations (C2).
```

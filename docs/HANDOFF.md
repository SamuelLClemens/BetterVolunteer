# Handoff — 2026-10-19

Two tracks run in separate sessions. Each edits only its own section below.

## Go-live track (domain session; owns GO-LIVE.md, OPS.md, workflows, prod settings)
- Live: Cloud Run `bv-web` at https://bv-web-rxerhqbh6a-ew.a.run.app (project `bettervolunteer-prod-4817`, number 536378759014, europe-west1), Neon in Frankfurt; every merge to `main` deploys. `smoke.py` 8/8 on 2026-10-19.
- bettervolunteer.org: nameservers still `ns1/ns2.de9.fcomet.com` (whois, 2026-10-19); they refuse every query. Cloudflare zone added (Free, no records); the owner was at **Continue to activation**.
- bettervolunteer.com: nameservers `dns1/dns2.registrar-servers.com`, A 162.255.119.76. A pending Cloudflare zone exists with 2 A, 7 MX and the SPF TXT. Email use unknown, so 6.2 now moves forwarding to Cloudflare Email Routing first.
- gcloud is signed in (`~/google-cloud-sdk/bin`), beta installed; bettervolunteer.org not yet verified.
- Next: 4.2 (Custom DNS on the **.org** row) → 4.3 → phase 5 → 6.1 → 6.2 → phase 7 (Resend; sign-in emails need it) → phase 8.
- Passkeys belong to the host: create none on the run.app address. Domain mapping is a Google Preview: a load balancer goes in front before the public launch.

## Build track (build session; prompt in docs/SPRINT.md)
- Shipped: A1, A2, A3, C1 (accounts), C2 (organizations: register, public page, dashboard, team and roles, admin approval). Owner allowed merging each slice once `guards` passes (2026-10-19).
- C4 volunteer days is a DRAFT on `feat/c4-volunteer-days`, stopped mid-slice at the owner's request (2026-10-19) to save tokens. Not green: `test_nav.py::test_members_today_get_home_and_explore_and_an_account_menu` fails, ruff reports 6 errors and 8 files need `ruff format`, `docs/MAP.md` is stale, and no screenshots were checked. Do not merge until `check.py`, `pytest` and `ruff` pass.
- Next: finish C4 from that branch, then the SPRINT.md queue. Approving organizations needs a staff login at `/en/admin/` → Organizations (see Open decisions 3).
- Carried from C1: ru, fr, pt-br and de lose the brand name beside "Join" on phones; admin-made users need a second code; German du/Sie (T2); rate limits per instance.
- Carried from C2: edits to an approved page go live without a new review (E3 adds reports); a deleted sole owner passes the organization to the next team member, or it closes; `orgs` strings are untranslated outside English until T1.
- Tests for signed-in pages: `scripts/shot.py --cookie sessionid=<dev session>` against a local server on a seeded dev database (synthetic people at example.com).

## Open decisions (need the user)
1. Legal (Omer Hanegbi or Omri Siri): is a self-confirmed 18+ box enough; export and deletion retention.
2. Shared rate-limit cache for production — recommended: a database cache table.
3. Who approves organizations: a superuser must exist on the live database (`manage.py createsuperuser`, then the admin sign-in uses a password).

## Next session prompts
> Go-live: Read CLAUDE.md, docs/HANDOFF.md and docs/GO-LIVE.md. Continue at the first unfinished go-live step above. The owner is new to this: one small step per message with reply buttons, plain words, the macOS Terminal app, never ask them to paste a secret; check each step yourself with `dig`, `curl` and `gcloud`. Done when `python3 scripts/smoke.py https://bettervolunteer.org` passes 8/8 and .com redirects with a 301.
> Build: start a Sonnet session with the prompt in docs/SPRINT.md.

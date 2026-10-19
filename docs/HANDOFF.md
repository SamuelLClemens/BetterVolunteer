# Handoff — 2026-10-19

Two tracks run in separate sessions. Each edits only its own section below.

## Go-live track (domain session; owns GO-LIVE.md, OPS.md, workflows, prod settings)
- Live: https://bettervolunteer.org (2026-10-19): Google certificate, `smoke.py` 8/8, http redirects to https. Cloud Run `bv-web` (project `bettervolunteer-prod-4817`, number 536378759014, europe-west1), Neon in Frankfurt; every merge to `main` deploys. The temporary address https://bv-web-rxerhqbh6a-ew.a.run.app still works.
- DNS: Cloudflare (`adam`, `jillian`), registrar stays Namecheap. Root: 8 A and AAAA records, DNS only. Google lists the name as verified; the domain mapping to `bv-web` exists; `CUSTOM_HOSTS=bettervolunteer.org`.
- Email: Resend (shared with Mekong; free plan, 3 domains), domain verified in Europe (Ireland); Cloudflare holds `send` (CNAME) and `resend._domainkey` (TXT). Key in Secret Manager `bv-resend-api-key`; `EMAIL_ENABLED=1`; a test message reached the owner's inbox. A real sign-in code is still to be tested.
- Landing page: the archived crowd hero is public from `apps/pages/static/pages/img/` (owner's decision; licence unconfirmed, legal item 9).
- www: done. `www` AAAA `100::` Proxied, redirect rule `https://www.*` to `https://${1}` (301, query kept), Always Use HTTPS on (2026-10-19).
- .com: nameservers moved to Cloudflare (`adam`, `jillian`) on 2026-10-19; mail records identical (7 eforward MX, SPF) and still answering. Waiting on the owner: test email to a forwarding alias, then the redirect rule and Always Use HTTPS (GO-LIVE 6.2 steps 2 to 4). Until the rule exists `https://www.bettervolunteer.com/` returns 522.
- Next: finish 6.2 and test with `curl` → create a staff login on the live database (Open decisions 3) → request a real sign-in code → phase 8. Before C9 and D1: add `COPY data/ data/` to the Dockerfile.
- Passkeys belong to the host: create none on the run.app address. Domain mapping is a Google Preview: a load balancer goes in front before the public launch.

## Build track (build session; prompt in docs/SPRINT.md)
- Shipped: A1, A2, A3, C1 (accounts), C2 (organizations, PR 9), C4 (volunteer days, PR 10), C5 (nearby list, filters and map at `/opportunities/`, PR 11), C6 (hours: manual log, verification queue and audit at `/hours/` and `/o/<org>/manage/verify/`; this pull request). Owner allowed merging each slice once `guards` passes (2026-10-19).
- Next: C7 location check-in and QR (`apps/checkin`), then the SPRINT.md queue (C9, C8, ...). Approving organizations needs a staff login at `/en/admin/` → Organizations (see Open decisions 3).
- Carried from C1: ru, fr, pt-br and de lose the brand name beside "Join" on phones; admin-made users need a second code; German du/Sie (T2); rate limits per instance.
- Carried from C2: edits to an approved page go live without a new review (E3 adds reports); a deleted sole owner passes the organization to the next team member, or it closes; `orgs` strings are untranslated outside English until T1.
- Carried from C4: `apps/events/data/causes.json` is DRAFT (founder to confirm) and sits in `apps/` because the Dockerfile ships only `apps/`, `config/` and `static/`: the go-live track must add `COPY data/ data/` (both stages) before C9 (`levels.json`) and D1 (`plans.json`) use a root `data/`. Volunteers get no reminder or change notice until E4; joining after login takes one tap (a GET never joins); the pin is typed or taken with Use my location (no click-on-map picker yet); `events` strings are untranslated outside English until T1.
- Carried from C5: the page's policy alone allows `https://tiles.openfreemap.org` (a third party sees the visitor's address and viewed area: legal item 5); MapLibre 5.24.0 is vendored in `apps/events/static/events/vendor/maplibre` (its README has the upgrade steps); search runs in Python over at most 500 open days (move it into the database if a pilot posts more); pins close together are not clustered; "Closest to me" keeps the position in the page and sends nothing; `events` strings stay English outside T1; `scripts/shot.py --ready '<js>'` waits for pages that draw late.
- Carried from C6: the limits are policy defaults for the founder to confirm (`services.py`: 60 days back, 15 min to 12 h per entry, 16 h per person per date, 10 waiting per nonprofit and 30 in all, overdue after 7 days); nobody decides their own hours, so a one-person team leaves its owner's hours waiting; the admin is read-only (no way yet to void a fraudulent entry); no edit (withdraw and log again); deleting an account deletes its hours and trail, deleting a verifier leaves their decisions as "A team member"; C7 writes `source` location or qr and, if it verifies on its own, must show the source where a verifier's name would be; legal item 5 gained the hours record; `hours` strings stay English outside T1.
- Tests for signed-in pages: `scripts/shot.py --cookie sessionid=<dev session>` against a local server on a seeded dev database (synthetic people at example.com).

## Open decisions (need the user)
1. Legal (Omer Hanegbi or Omri Siri): is a self-confirmed 18+ box enough; export and deletion retention.
2. Shared rate-limit cache for production — recommended: a database cache table.
3. Who approves organizations: a superuser must exist on the live database (`manage.py createsuperuser`, then the admin sign-in uses a password).

## Next session prompts
> Go-live: Read CLAUDE.md, docs/HANDOFF.md and docs/GO-LIVE.md. Continue at the first unfinished go-live step above. The owner is new to this: one small step per message with reply buttons, plain words, the macOS Terminal app, never ask them to paste a secret; check each step yourself with `dig`, `curl` and `gcloud`. Done when `python3 scripts/smoke.py https://bettervolunteer.org` passes 8/8 and .com redirects with a 301.
> Build: start a Sonnet session with the prompt in docs/SPRINT.md.

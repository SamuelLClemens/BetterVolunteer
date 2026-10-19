# Handoff — 2026-10-19

Two tracks run in separate sessions. Each edits only its own section below.

## Go-live track (domain session; owns GO-LIVE.md, OPS.md, workflows, prod settings)
- Live: Cloud Run `bv-web` at https://bv-web-rxerhqbh6a-ew.a.run.app (project `bettervolunteer-prod-4817`, number 536378759014, europe-west1), Neon in Frankfurt; every merge to `main` deploys.
- bettervolunteer.org (2026-10-19): nameservers are Cloudflare's `adam` and `jillian` (registry and public resolvers). Google lists the name as verified; the domain mapping to `bv-web` exists; the 8 A and AAAA records are in Cloudflare, DNS only; `CUSTOM_HOSTS=bettervolunteer.org` is set and deployed. Google's certificate was still pending ("Certificate issuance pending", retries every 5 minutes); https returned no answer yet.
- Resend: the account is shared with Mekong (free plan: 3 domains). bettervolunteer.org was added in Europe (Ireland) with auto-configure; Cloudflare holds `send` (CNAME) and `resend._domainkey` (TXT) and nothing at the root.
- Email is not on yet: after the owner runs `scripts/store-resend-key.sh`, set `EMAIL_ENABLED=1` and run the deploy (GO-LIVE phase 7).
- bettervolunteer.com is untouched: Namecheap DNS, A 162.255.119.76, email forwarding of unknown use. Its Cloudflare zone is pending with 2 A, 7 MX and the SPF TXT. 6.2 moves forwarding to Cloudflare Email Routing first.
- Next: smoke test https://bettervolunteer.org when the certificate is ready → 6.1 www redirect → phase 7 steps 3 to 5 → 6.2 → phase 8.
- Passkeys belong to the host: create none on the run.app address. Domain mapping is a Google Preview: a load balancer goes in front before the public launch.

## Build track (build session; prompt in docs/SPRINT.md)
- Shipped: A1, A2, A3, C1 (accounts), C2 (organizations, PR 9), C4 (volunteer days, PR 10), C5 (nearby list, filters and map at `/opportunities/`; this pull request). Owner allowed merging each slice once `guards` passes (2026-10-19).
- Next: C6 hours (`apps/hours`: manual log, verification queue), then the SPRINT.md queue. Approving organizations needs a staff login at `/en/admin/` → Organizations (see Open decisions 3).
- Carried from C1: ru, fr, pt-br and de lose the brand name beside "Join" on phones; admin-made users need a second code; German du/Sie (T2); rate limits per instance.
- Carried from C2: edits to an approved page go live without a new review (E3 adds reports); a deleted sole owner passes the organization to the next team member, or it closes; `orgs` strings are untranslated outside English until T1.
- Carried from C4: `apps/events/data/causes.json` is DRAFT (founder to confirm) and sits in `apps/` because the Dockerfile ships only `apps/`, `config/` and `static/`: the go-live track must add `COPY data/ data/` (both stages) before C9 (`levels.json`) and D1 (`plans.json`) use a root `data/`. Volunteers get no reminder or change notice until E4; joining after login takes one tap (a GET never joins); the pin is typed or taken with Use my location (no click-on-map picker yet); `events` strings are untranslated outside English until T1.
- Carried from C5: the page's policy alone allows `https://tiles.openfreemap.org` (a third party sees the visitor's address and viewed area: legal item 5); MapLibre 5.24.0 is vendored in `apps/events/static/events/vendor/maplibre` (its README has the upgrade steps); search runs in Python over at most 500 open days (move it into the database if a pilot posts more); pins close together are not clustered; "Closest to me" keeps the position in the page and sends nothing; `events` strings stay English outside T1; `scripts/shot.py --ready '<js>'` waits for pages that draw late.
- Tests for signed-in pages: `scripts/shot.py --cookie sessionid=<dev session>` against a local server on a seeded dev database (synthetic people at example.com).

## Open decisions (need the user)
1. Legal (Omer Hanegbi or Omri Siri): is a self-confirmed 18+ box enough; export and deletion retention.
2. Shared rate-limit cache for production — recommended: a database cache table.
3. Who approves organizations: a superuser must exist on the live database (`manage.py createsuperuser`, then the admin sign-in uses a password).

## Next session prompts
> Go-live: Read CLAUDE.md, docs/HANDOFF.md and docs/GO-LIVE.md. Continue at the first unfinished go-live step above. The owner is new to this: one small step per message with reply buttons, plain words, the macOS Terminal app, never ask them to paste a secret; check each step yourself with `dig`, `curl` and `gcloud`. Done when `python3 scripts/smoke.py https://bettervolunteer.org` passes 8/8 and .com redirects with a 301.
> Build: start a Sonnet session with the prompt in docs/SPRINT.md.

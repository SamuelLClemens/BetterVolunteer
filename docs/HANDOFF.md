# Handoff — 2026-10-19

## Shipped
- No code this session. Go-live phase 4 started on the owner's side in Cloudflare — `feat/b4-handoff` — [PR #8](https://github.com/SamuelLClemens/BetterVolunteer/pull/8) (docs only, open).
- Still live from A2 (#6, #7, main b24be7d): Cloud Run `bv-web` at https://bv-web-rxerhqbh6a-ew.a.run.app (project `bettervolunteer-prod-4817`, number 536378759014, europe-west1, revision bv-web-00004-hvm), Neon in Frankfurt, every merge to `main` deploys.

## Verified (2026-10-17 to 19, measured)
- bettervolunteer.org nameservers are still `ns1/ns2.de9.fcomet.com` (whois). They refuse every query (MX: SERVFAIL through 1.1.1.1), so any @bettervolunteer.org mail is already down; the old decision "does anyone use .org email" is closed as "no" on that evidence.
- bettervolunteer.com nameservers unchanged (`dns1/dns2.registrar-servers.com`); A for @ and www is 162.255.119.76.
- gcloud is signed in and the `beta` component is installed. `gcloud domains list-user-verified` does not list bettervolunteer.org yet (expected before 5.1).
- From 2026-10-17: deploy run 39049189126 success; `smoke.py` on the run.app address 8/8.

## Not done / known issues
- Phase 4 in progress: the owner added bettervolunteer.org to Cloudflare (Free plan; the scan found no records) and was last at **Continue to activation**. The two Cloudflare nameserver names have not been seen yet; Namecheap is unchanged.
- The owner first added bettervolunteer.com by mistake: a pending Cloudflare zone holding 2 A, 7 MX and the SPF TXT, matching the live records. Harmless until its nameservers change; left in place for phase 6.2. At Namecheap, make sure the owner edits the **.org** row.
- No production email (phase 7). Domain mapping is a Google Preview: a load balancer goes in front before the public launch.
- Passkeys belong to the host: create none on the run.app address.
- Carried from C1: ru, fr, pt-br and de lose the brand name beside "Join" on phones; admin-made users need a second code; German du/Sie (T2); rate limits per instance.

## Open decisions (need the user)
1. Legal (Omer Hanegbi or Omri Siri): is a self-confirmed 18+ box enough; export and deletion retention.
2. Shared rate-limit cache for production — recommended: a database cache table.

## Next session prompt
> Read CLAUDE.md, docs/HANDOFF.md and docs/GO-LIVE.md. Continue go-live phase 4 at the end of 4.1: the owner has added bettervolunteer.org to Cloudflare (Free, no records) and is at **Continue to activation**. Get the two nameserver names on screen, switch them at Namecheap on the .org row (4.2), confirm Active with `dig` (4.3), then phase 5 (TXT verification, domain mapping, `CUSTOM_HOSTS`, redeploy). The owner is new to this: one small step per message with reply buttons, plain chat, the macOS Terminal app (the in-app panel and links do not work for them), never ask them to paste a secret; check each step yourself.
> Done when: `python3 scripts/smoke.py https://bettervolunteer.org` passes 8/8 and the browser shows the padlock. Out of scope: the .com redirect (6.2), Resend email (phase 7), slice C2.

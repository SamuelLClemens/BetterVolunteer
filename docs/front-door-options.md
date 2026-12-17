# Front door options (slice BV-FRONTDOOR, research only; read 2026-12-08)

Question from the owner, 2026-12-08: "can we build something like this to save the monthly fee or is there another solution that is free".
Nothing was created or changed in any account, in DNS or in a service. Every figure below was read on 2026-12-08. Most provider pages show no date; a fact marked ESTIMATED has fewer than three agreeing sources, with the reason given. This is research for a decision, not legal advice: points about contracts or personal data go to Omer Hanegbi or Omri Siri.

## 1. What the front door is today (read from the repository)
Visitors reach Cloud Run directly. `bettervolunteer.org` (United States leg, service `bv-web`) and `il.bettervolunteer.org` (Israeli leg, service `bv-web-il`) are Cloud Run domain mappings; both services run in `europe-west1`, `--min-instances 0 --max-instances 2 --concurrency 8` (`.github/workflows/deploy.yml`). DNS is at Cloudflare, grey cloud (DNS only) for both hosts; only `www` and the `.com` redirects are orange cloud, as redirect rules (`docs/GO-LIVE.md`, `docs/HANDOFF.md`).

| Need | Today | Where |
|---|---|---|
| Own domain with TLS | Google-managed certificate through the domain mapping. Google marks the mapping Preview and "not recommended for production" (see section 3) | `docs/GO-LIVE.md` |
| Redirect from http | Django `SECURE_SSL_REDIRECT = True`, `/health` exempt; `.com` and `www` redirect in Cloudflare | `config/settings/prod.py` |
| Security headers | In the app: HSTS one year with subdomains, CSP with `script-src 'self'`, Permissions-Policy, Cross-Origin-Resource-Policy, frame deny; also on static files | `prod.py`, `apps/core/middleware.py`, `staticheaders.py` |
| Floods and abuse | Google's front end for volumetric attacks (Google whitepaper, section 3); `max-instances 2` caps cost but not availability; per-address limits in allauth and the waiting list, stored in the `bv_cache` table | `deploy.yml`, `docs/OPS.md` "Client address" |
| Firewall for known attacks (WAF) | None | audit F3 |
| Sending visitors to the US or Israeli leg | Done by host name, not by a device in front: two hosts, canonical links per host, and the app forwards old Israeli addresses with a 301 (CS3, switch OFF) | `docs/OPS.md`, `docs/PLAN.md` item 101 |
| Health checks | `/health` watched every minute from 3 regions (SR1 design; operations item, detail kept private (see private reports)); no startup probe | `docs/OPS.md` |
| Visitor address for limits | `ALLAUTH_TRUSTED_PROXY_COUNT = 1`, measured 2026-11-11: one hop. Every proxy added needs the number raised in the same pull request | `prod.py`, `docs/OPS.md` |

What the paid load balancer was meant to add: a production-supported way to serve the domain (instead of the Preview mapping), Cloud Armor (WAF rules and rate limits), closing the direct `run.app` and mapping path, and one place for TLS. Sending visitors to a leg is not a need the front door must meet: the two legs are separate host names already.

## 2. The options, need by need
Price is per month in US dollars. "Y" means the option meets the need.

| Need | A. Google load balancer + Cloud Armor | B. Cloud Run domain mapping (today) | C. Cloudflare Free proxy | D. Firebase Hosting | E. In the app only | F. Others |
|---|---|---|---|---|---|---|
| Own domain, TLS | Y, own managed certificate, supported for production | Y, Preview, regions incl. europe-west1, latency caveat | Y (visitors get Cloudflare's certificate); Google certificate renewal at the origin can fail behind the proxy | Y, but 60 s request limit | no change | CloudFront Free, Bunny: Y |
| http to https | Y (rule on the LB) | Y (Django) | Y (setting or rule, Django also) | Y | Y (Django already) | Y |
| Security headers | the app keeps sending them | same | the app keeps sending them; Free also has response-header rules (ESTIMATED) | `firebase.json` headers; not confirmed on proxied responses | Y (done) | Y |
| Floods | Cloud Armor Standard: network layer always on; Layer 7 adaptive protection alerting only (Enterprise US$200 for more) | Google front end only | Y: unmetered DDoS at layers 3, 4, 7, all plans | none found | none; cannot absorb a flood | CloudFront Free: DDoS included; Bunny Shield Basic: no managed DDoS rules |
| Abuse and rate limits | Y: throttle and rate-based ban, per rule fee | none | 1 rate rule on Free: path and verified-bot fields only, 10 s window, by IP | none found | Y: allauth and own throttle (present); django-axes for logins | CloudFront Free: IP rate limit; Bunny Basic: 2 rules |
| WAF (known attacks) | Y: preconfigured OWASP rules in Standard (ESTIMATED, one page) | none | Free Managed Ruleset (high-impact vulnerabilities only) and 5 custom rules; the full managed ruleset is not on Free | none found | none | CloudFront Free: WAF with 5 rules; Bunny Basic: 71 rules |
| Legs (US or IL) | Y: host rules to two backend services, one load balancer | Y: one mapping per host | Y by host (two proxied names); country steering needs Workers or paid Load Balancing, not needed | Y by host, extra setup | Y (already) | same as C |
| Health checks | Y: LB health and the uptime checks | uptime checks | Cloudflare may challenge Google's uptime checkers (`docs/OPS.md` already warns) | n/a | Y | n/a |
| Close the direct path to Cloud Run | Y: ingress "internal and Cloud Load Balancers" turns off the `run.app` and mapping paths | no | no: the origin stays reachable; needs a secret header check in the app (step list, section 7) | no: ingress must be "All" | n/a | no |
| Price | about US$27 to 32 (below) | US$0 | US$0 | Blaze needed for the rewrite: free quota then US$0.15 per GB; US$0 at our size (ESTIMATED) | US$0 | CloudFront Free US$0; Bunny Shield Advanced US$9.50 plus US$0.01 per GB |

### A. Google global external Application Load Balancer + Cloud Armor Standard
- Price: forwarding rule US$0.025 per hour, first 5 rules (about US$18.25 a month for 1 rule); data processing US$0.008 per GiB in each direction in Iowa; the europe-west1 rate was not seen (ESTIMATED US$0.008 to 0.012). Static IP in use about US$3.65 (ESTIMATED, one source). Managed certificate: no charge found (ESTIMATED US$0). Total with 50 GB: about US$19 to 23. Cloud Armor Standard: US$5 per policy, US$1 per rule, US$0.75 per million requests (the request price is ESTIMATED; third party only); one policy with 3 rules at 1 million requests is about US$8.75. All together about US$27 to 32 a month, one load balancer serving both legs. Cloud Run charges are extra (US$0 at this size, per `docs/PLAN.md`).
- Protects against: volumetric network attacks (always on), OWASP-type requests, per-address floods, bad countries (`origin.region_code` rules); lets the `run.app` and mapping paths be switched off.
- Does not: Layer 7 adaptive protection beyond alerts (Enterprise, US$200 a month plus US$200 per extra resource, ESTIMATED from two sources).
- Limits: the load balancer needs its own setup in the console or Terraform; two backend services, one per host.
- Risk of the change: a new TLS certificate must be issued before DNS moves (Google supports this in advance); the proxy count changes (section 6); DNS move is reversible in minutes by pointing the records back.

### B. Cloud Run domain mapping (no change)
- US$0 (price not stated on Google's page; ESTIMATED none). Limited availability and Preview; "not recommended for production services" because of latency; no wildcard or own certificates; no mention of Cloud Armor. Google recommends the load balancer for production and names Firebase Hosting as the lower-cost choice.
- Risk of staying: a Preview feature can change; it was accepted for the invitation-only pilot (`docs/PLAN.md` B4), with the load balancer planned before launch.

### C. Cloudflare Free in front of the mapping (orange cloud)
- Price US$0. Included: unmetered DDoS, Universal SSL, HSTS option, Free Managed Ruleset, 5 WAF custom rules, 1 rate-limiting rule, Bot Fight Mode, 10 Single Redirects, Turnstile (20 widgets).
- Does not: the full Managed Ruleset (not on Free); finer rate limits; Super Bot Fight Mode; data localisation (Enterprise only).
- Limits: 100 MB upload (we accept images of a few hundred KB, ESTIMATED enough); Workers 100,000 requests a day if used; the account is already in use for DNS (no new vendor).
- Risk of the change: Google's own page says a third-party CDN can break the mapping's validation and certificate renewal, and says "Always use https" must be off at Cloudflare; two 2024 write-ups (dev.to, classmethod.jp) report redirect loops and a certificate that expired at renewal behind the proxy (error 526 under Full strict). The workaround is SSL mode Full (not strict), which does not verify the origin certificate: a weaker setting. Rollback is quick: set the record to grey cloud. The origin stays reachable around Cloudflare (see section 6).

### D. Firebase Hosting in front of Cloud Run
- Reject for this site. europe-west1 is supported and the Hosting free quota is 10 GB and 360 MB a day, but: a 60 s request limit; cookies are stripped except one named `__session` (our session and CSRF cookies would need renaming, a change inside the app); no WAF or rate limit found in its docs; the client address in `X-Forwarded-For` is not reliable (Arcjet, 2025-12-04, and a community report); the CDN is run by Fastly (Google subprocessor list dated 2021) and Hosting is "not covered by Google Cloud Terms"; billing account required; Cloud Run ingress must stay "All". It adds a CDN and little protection.

### E. Build the pieces inside the app
- US$0. Already present: redirect, HSTS, CSP, headers, per-address limits. Possible additions: `django-axes` (9.1.0, released 2026-11-22) for failed logins; `django-ratelimit` is 4.1.0 from 2023-07-24 (unmaintained for over three years; not recommended). WhiteNoise already serves static files.
- Cannot: absorb a flood (the two instances would still be busy), or filter attacks before the request reaches the app. The cost stays capped by `max-instances 2`, but the site would be slow or down during a flood. Google's own network defence for the Google front end still applies.

### F. Others read
- AWS CloudFront Free flat plan (since November 2025): US$0, 1 million requests and 100 GB a month, no overage, WAF with 5 rules, IP rate limiting, DDoS, no logs or uptime guarantee (AWS docs and pricing pages; one AWS page conflicts on account eligibility). Not verified that a non-AWS origin is allowed on Free. Amazon would see the traffic.
- Bunny.net: CDN US$0.01 per GB in Europe and North America, US$1 minimum; Shield Basic free (71 WAF rules, 2 rate rules, no managed DDoS rules), Advanced US$9.50 (255 WAF rules, 10 rate rules, managed DDoS rules). One provider source: ESTIMATED.
- Fastly free tier: no WAF or rate limiting in the free tier (one source, ESTIMATED).

## 3. Sources (links)
Google load balancer and Cloud Armor
- https://cloud.google.com/load-balancing/pricing ; https://www.usage.ai/blogs/gcp/load-balancer-pricing/ (2026-11-13) ; https://c3x.dev/blog/gcp-load-balancer-cost/ (2026-06-29): forwarding rule US$0.025 per hour (3 sources agree).
- https://cloud.google.com/load-balancing/pricing-announce ; the first two above: data processing US$0.008 per GiB (Iowa), europe-west1 not seen.
- https://cloud.google.com/armor/pricing ; https://wafpricing.com/cloud-armor-pricing ; https://www.pump.co/blog/google-cloud-armor/ : Standard US$5 per policy, US$1 per rule (3 sources). Request price: third party only.
- https://docs.cloud.google.com/armor/docs/armor-enterprise-overview ; https://docs.cloud.google.com/armor/docs/security-policy-overview ; https://docs.cloud.google.com/armor/docs/rate-limiting-overview : tiers, OWASP rules, geo rules, rate limiting (no tier limit stated).
- https://docs.cloud.google.com/run/docs/securing/ingress ; https://docs.cloud.google.com/run/docs/integrate/custom-domain-load-balancer ; https://docs.cloud.google.com/load-balancing/docs/negs/serverless-neg-concepts : ingress "internal and Cloud Load Balancers", Armor needs the load balancer (3 pages agree).
- https://docs.cloud.google.com/load-balancing/docs/https : appends client address and load balancer address to `X-Forwarded-For` (one page).
Domain mapping
- https://docs.cloud.google.com/run/docs/mapping-custom-domains : Preview, regions, "not recommended for production", Cloudflare note (one Google page; Preview status ESTIMATED to hold today); repository `docs/GO-LIVE.md` cites the same page on 2026-10-14, a second reading.
Cloudflare
- https://www.cloudflare.com/plans/network-cdn.md ; https://developers.cloudflare.com/waf/managed-rules/ ; https://developers.cloudflare.com/waf/custom-rules/ ; https://developers.cloudflare.com/waf/rate-limiting-rules/ ; https://developers.cloudflare.com/ddos-protection/about/ ; https://developers.cloudflare.com/bots/get-started/bot-fight-mode/ ; https://developers.cloudflare.com/rules/transform/ ; https://developers.cloudflare.com/rules/url-forwarding/ ; https://developers.cloudflare.com/ssl/edge-certificates/additional-options/http-strict-transport-security/ ; https://developers.cloudflare.com/cache/concepts/default-cache-behavior/ : Free plan features and limits (all Cloudflare's own pages; each fact has one to two, so ESTIMATED as a set).
- https://developers.cloudflare.com/fundamentals/reference/http-request-headers/ : `CF-Connecting-IP` and `X-Forwarded-For`.
- https://dev.to/timdowd19/how-to-point-your-domain-to-google-cloud-run-with-cloudflare-in-2024-1c3g ; https://dev.classmethod.jp/articles/cloudflare-proxy-with-google-managed-cert/ : proxy trouble with Google certificates (two third-party sources plus Google's own note: three agree that renewal behind the proxy is a risk).
- https://developers.cloudflare.com/data-localization/ ; https://www.cloudflare.com/trust-hub/gdpr/ ; https://www.cloudflare.com/privacypolicy/ : data processing, DPA, Data Privacy Framework statements.
Others
- https://firebase.google.com/docs/hosting/cloud-run ; https://firebase.google.com/docs/hosting/manage-cache ; https://firebase.google.com/pricing ; https://firebase.google.com/terms/subprocessors/ ; https://arcjet.com/learn/detect-client-ip-firebase ; https://docs.cloud.google.com/run/docs/integrate/firebase-hosting
- https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/flat-rate-pricing-plan.html ; https://aws.amazon.com/cloudfront/pricing/ ; https://bunny.net/pricing/ ; https://bunny.net/shield/ ; https://www.fastly.com/pricing
- https://pypi.org/project/django-axes/ ; https://pypi.org/project/django-ratelimit/ ; https://docs.djangoproject.com/en/5.2/ref/settings/
- https://docs.cloud.google.com/docs/security/overview/whitepaper (Google front end defences, updated October 2026).

## 4. What each option does to personal data (stated as facts, no legal advice)
| Option | Who sees visitor traffic | Where |
|---|---|---|
| Today (B) | Google (Cloud Run, Google front end); Cloudflare sees only DNS questions and the `www` and `.com` redirects | Cloud Run in `europe-west1` (Belgium); Google front ends are global |
| A | Google only (load balancer and Cloud Armor; the load balancer's data processing fee is billed per GiB; Cloud Armor logs go to Google Cloud Logging) | Cloud Run stays in `europe-west1`; the global load balancer terminates in Google edge locations worldwide |
| C | Cloudflare, Inc. (United States company) decrypts and processes all HTTPS traffic, including addresses, cookies and form content, then Google as today. Free plan: any Cloudflare data centre (data localisation is Enterprise only; inferred). Cloudflare states a Data Privacy Framework certification and EU standard clauses; the official list entry was not checked. Retention of Customer Logs: no period stated (UNKNOWN) | Nearest Cloudflare data centre to the visitor, worldwide |
| D | Fastly (United States) and Google | Fastly's global network |
| E | Google only, as today | as today |
| F | Amazon (CloudFront, US) or Bunny (company seat not verified here) | their networks |

The privacy notice (`docs/PLAN.md` item 42) lists Cloudflare as a processor for DNS only; option C widens that to all traffic. Whether that needs a change of the notice, or affects Israeli visitors, goes to Omer Hanegbi or Omri Siri (`docs/COUNSEL-LIST.md`).

## 5. Fact check on the Cloudflare route and the visitor address
- Cloudflare gives the origin `CF-Connecting-IP` with one address and sets `X-Forwarded-For` to the client address, appending the connecting address if the visitor sent one (Cloudflare header page; one source). Cloud Run's front end then appends the address that connected to it (Cloudflare's edge). Expected shape: `visitor, edge`, so `ALLAUTH_TRUSTED_PROXY_COUNT` would be 2 (ESTIMATED; must be measured on a canary, never assumed, as on 2026-11-11).
- Through option A the load balancer appends `client, load balancer` (Google docs, one page), so the same count of 2 is expected (ESTIMATED; Cloud Run may add its own entry; measure).
- The direct origin problem, option C only: anyone who calls the Google addresses of the mapping with the right `Host` skips Cloudflare. If the count is 2, such a caller could forge the entry the app trusts and so dodge per-address limits. Option A closes this with the ingress setting; option C needs a shared secret header (Cloudflare adds it with a request-header Transform Rule, ESTIMATED to be allowed on Free; the app rejects requests without it).

## 6. Recommendation (security first)
Recommended: **C, Cloudflare Free in front, staged, with the secret header and the measured proxy count; keep A as the paid path if the stage fails or counsel objects.**
Reasons: it is the only option that costs US$0 and adds DDoS handling, a managed ruleset, custom rules and a rate limit before the request reaches Cloud Run; the account and DNS exist already; rollback is one setting (grey cloud). Honest limits: its WAF is the smaller Free ruleset and 1 rate rule; it widens who sees traffic (section 4, counsel); the Preview mapping stays; certificate renewal behind the proxy is a documented risk, so the stage must prove a renewal path (Full non-strict as the fallback, a weaker setting); the origin path stays open without the secret header. If the owner wants the strongest and Google-supported setup, A at about US$27 to 32 a month is the answer, and B plus E stays acceptable only while the site is invitation-only.

Not recommended: D (breaks our cookies, no WAF), E alone (no flood protection), F (a new vendor, unverified for our origin).

## 7. Steps after a yes (option C). Each change is the owner's yes in session; nothing here has been run
| Step | Field | Value |
|---|---|---|
| 0 | Counsel | Omer Hanegbi or Omri Siri answer: Cloudflare as processor of all traffic; notice wording (`docs/PLAN.md` item 42). Blocking |
| 1 | Cloudflare, canary hostname | Test with `il.bettervolunteer.org` first (fewest visitors, ESTIMATED; check traffic first). Record `il` CNAME `ghs.googlehosted.com`, proxy status Proxied |
| 2 | SSL/TLS mode | Full for the canary. Edge Certificates, Always Use HTTPS: off (Google's instruction), the app redirects |
| 3 | Pull request (code) | `ALLAUTH_TRUSTED_PROXY_COUNT = 2` on the canary service only, through an environment variable read in `prod.py`; middleware rejects with 403 a request lacking header `X-BV-Edge` equal to a secret from Secret Manager (`/health` handled as below); tests: forged entry ignored, missing header refused |
| 4 | Cloudflare Transform Rule | Modify Request Header: set `X-BV-Edge` to the secret, for the host. The secret value is never printed or committed |
| 5 | Measure | With a read-only script (numbers only, `scripts/client_counts.py` method): count distinct entries at place 2 from the end against Cloud Run's own visitor count, 7 days or a controlled test from two networks. Pass: equal |
| 6 | Cloudflare WAF | Enable Free Managed Ruleset; 1 rate rule on `/en/accounts/` sign-in and code paths (path field only), 10 s window; Bot Fight Mode on; test that sign-in and the uptime checks still work (`docs/OPS.md` warns the checkers may be challenged: a custom rule that skips them by path `/health`) |
| 7 | Certificate renewal proof | Check the Google certificate expiry on the mapping; if a renewal falls inside the stage, watch it. Fallback for any failure: set the record to DNS only (grey cloud), minutes |
| 8 | Same for the root | After 7 days clean: `bettervolunteer.org` records proxied, the main service gets the same code, count 2; HSTS stays in the app |
| 9 | Docs | `docs/OPS.md` "Client address", `docs/GO-LIVE.md` (orange cloud on the main name), `docs/PLAN.md` front door row |
| Rollback | Cloudflare record | Proxy status DNS only; revert the count and the middleware switch in one pull request |

## 8. Gaps to settle before step 1
- Always Use HTTPS on Free, Host header handling, Free-plan Cloudflare log retention, the official Data Privacy Framework list entry, and the europe-west1 load balancer data rate were not confirmed from a primary page.
- Whether Cloud Run's front end appends the proxy address in front of Cloudflare was not measured: the canary measures it.
- The Preview status of the domain mapping rests on one Google page.

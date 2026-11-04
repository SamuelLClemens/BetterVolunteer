# Go live on bettervolunteer.org: a step-by-step guide for a first-timer

Written 2026-10-14. Decisions made with the owner: **bettervolunteer.org is the main address**; **DNS moves to Cloudflare** (the name stays registered at Namecheap); the site runs on **Google Cloud Run**, reached through the free **domain mapping** feature (Google marks it Preview, so a load balancer replaces it before the public launch); **bettervolunteer.com redirects to the .org**.

Labels: **[You]** means you click or type it. **[Claude]** means Claude does it in this repository and shows you the result. Screen names in Google, Neon, Cloudflare and Namecheap change from time to time. If a label differs, find the closest wording and ask Claude with a screenshot (hide any secret first).

## What was found on 2026-10-14 (measured, not assumed)
- Nothing is deployed yet: the Google command-line tool is not signed in, and the GitHub deploy variables are not set.
- bettervolunteer.org: registered at Namecheap (expires 2032-04-30). Its nameservers point at an old FastComet hosting account and currently return an error, so the name does not load. DNSSEC is off.
- bettervolunteer.com: registered at Namecheap, DNS at Namecheap. It has live email forwarding (MX and SPF records) and a Canva page on www. DNSSEC is off.

## 1. The big picture (read once)
| Part | Plain meaning | Where |
|---|---|---|
| Namecheap | The registrar: where the name is owned and renewed. Stays. | namecheap.com |
| Cloudflare | The signpost (DNS): tells browsers which computer serves the name. | cloudflare.com |
| Google Cloud Run | The computer that runs the website. | console.cloud.google.com |
| Neon | The database: members, organisations, hours. | neon.com |
| Resend | Sends the sign-in emails (later, phase 7). | resend.com |
| GitHub | Holds the code and deploys it automatically. | github.com/SamuelLClemens/BetterVolunteer |

Words you will meet:
- **DNS record**: one line in the signpost. **A** and **AAAA** point a name to a numeric address (IPv4 and IPv6). **CNAME** points a name to another name. **TXT** holds a proof or a rule. **MX** says where email goes.
- **Nameserver**: the computer that holds the signpost. Changing nameservers moves the whole signpost to a new provider.
- **Proxied (orange cloud) and DNS only (grey cloud)**: in Cloudflare, proxied traffic passes through Cloudflare; DNS only is a plain signpost. The main site record must be **DNS only**, or Google cannot issue its security certificate.
- **Certificate**: the proof behind the browser padlock (HTTPS). Google issues and renews it free.

## 2. Ground rules
- Never paste a password, API key, database connection string or recovery code into a chat, a file, an issue or a screenshot. The setup script asks for them with hidden input.
- Do one phase at a time. When something looks different from this guide, stop and ask before clicking further.
- Wherever this guide shows `bettervolunteer-prod-1234`, use the project name you chose in phase 2.
- Use a Google account you will keep for years, and switch on 2-Step Verification on every account in phase 1.
- Cost: every service here is expected to cost US$0 inside its free allowance. Google needs a card on file. The US$1 budget alert only sends an email; it does not stop spending.
- Do not touch bettervolunteer.com until phase 6: it carries live email.
- Do not create a real passkey on any `run.app` address. Passkeys belong to the exact host name; create them only on bettervolunteer.org.

## 3. Phases at a glance
| Phase | What | Who | Time |
|---|---|---|---|
| 1 | Create the accounts | You | 30 min |
| 2 | Sign in to Google and run the setup script | You | 20 min |
| 3 | First deploy to a temporary Google address | You click, Claude checks | 15 min |
| 4 | Move bettervolunteer.org to Cloudflare | You | 30 min plus waiting |
| 5 | Connect bettervolunteer.org to the site | You and Claude | 30 min plus up to 24 h |
| 6 | www and .com redirects | You and Claude | 30 min |
| 7 | Sign-in emails with Resend | You and Claude | 30 min |
| 8 | Final checks | Claude | 10 min |

Phase 4 does not depend on phases 1 to 3. Start it early, because the nameserver change needs time to spread.

## Phase 1: accounts [You]
1. **Google Cloud.** Go to console.cloud.google.com and sign in. Accept the terms. Open **Billing** and create a billing account with a card. Check that the billing account shows as open. Turn on 2-Step Verification for the Google account.
2. **Neon.** Go to neon.com and sign up. Create one project named `bettervolunteer`, region **AWS Europe (Frankfurt)**. Click **Connect**. The page shows a connection string with a **Connection pooling** switch. With pooling on, the host contains `-pooler` (the pooled string); with it off, there is no `-pooler` (the direct string). Keep this page open. Copy nothing yet.
3. **Cloudflare.** Go to dash.cloudflare.com/sign-up, create the account, confirm the email and switch on two-factor authentication.
4. **GitHub** is already signed in on this Mac as `SamuelLClemens`. Switch on two-factor authentication if it is not on.

Done when: you can open the Google billing page, the Neon project page and the Cloudflare dashboard.

## Phase 2: Google sign-in and setup script [You]
Open the Terminal panel in this app and run these commands one block at a time.

1. Sign the Google tool in. A browser window opens; choose the Google account and click **Allow**.
```bash
cd "/Users/zim/Claude Code/BetterVolunteer"
export PATH="$HOME/google-cloud-sdk/bin:$PATH"
gcloud auth login
```
2. Run the one-time setup. Replace `1234` with four random digits: the project name must be unique across all of Google.
```bash
PROJECT_ID=bettervolunteer-prod-1234 bash scripts/gcp-bootstrap.sh
```
3. The script pauses and asks for the Neon address. **Do not paste it into the script**: a paste at an ordinary Terminal prompt runs as a command and is saved in the history. Press `Ctrl+C` to stop the script (safe), then store each address with the clipboard helper. It asks you to copy the address in Neon (**Connect**; pooling ON for `pooled`, OFF for `direct`; the host must contain `eu-central-1`), checks it, stores it in Google, prints only the host and empties the clipboard.
```bash
PROJECT_ID=bettervolunteer-prod-1234 bash scripts/store-db-secret.sh pooled
PROJECT_ID=bettervolunteer-prod-1234 bash scripts/store-db-secret.sh direct
```
Then run the setup script from step 2 again. It keeps what already exists and continues.
4. If it says "Found no or several open billing accounts", run it again with `BILLING_ACCOUNT_ID=<your id>` in front. If a step fails with "permission denied" seconds after an API was enabled, run it again: Google needs up to a couple of minutes. The script is safe to run again.
5. At the end it prints three lines that start with `gh variable set`. Run them in the Terminal, in the order printed. The last one (`DEPLOY_ENABLED`) switches automatic deploys on.

Done when: the script ends with "Done" and a placeholder `run.app` address, and `gh variable list --repo SamuelLClemens/BetterVolunteer` shows `GCP_PROJECT_ID`, `GCP_PROJECT_NUMBER` and `DEPLOY_ENABLED`.

## Phase 3: first deploy [You click, Claude checks]
1. [Claude] opens the pull request for this branch. Read it, then click **Merge pull request** on GitHub. Merging to `main` starts the deploy by itself. (Manual start: GitHub, **Actions**, **deploy**, **Run workflow**, branch `main`.)
2. Open GitHub, **Actions**, **deploy**. The first run builds the image and takes about 5 to 10 minutes. A green tick means success. A red cross: copy the failing step's last lines (they hold no secrets) and give them to Claude.
3. [Claude] reads the live address and tests it:
```bash
export PATH="$HOME/google-cloud-sdk/bin:$PATH"
gcloud run services describe bv-web --region europe-west1 --project bettervolunteer-prod-1234 --format='value(status.url)'
python3 scripts/smoke.py https://<the address printed above>
```
Done when: the address opens the Better Volunteer home page and the smoke test passes. The first visit after a quiet period can take several seconds while the database wakes up. This is expected on the free plan.

## Phase 4: move bettervolunteer.org to Cloudflare [You]
**4.0 Email check first (5 minutes).** Ask your team whether anyone uses an address ending in `@bettervolunteer.org`. In Namecheap, open **Domain List**, **Manage** for bettervolunteer.org, and look for an email product or forwarding. The old FastComet nameservers fail today, so any mailbox that lived there is probably already down. If anyone says yes, stop and tell Claude: forwarding addresses are rebuilt in Cloudflare Email Routing (free) before the move.

**4.1 Add the domain to Cloudflare.**
1. Cloudflare dashboard, **Domains**, **Onboard a domain**. Enter `bettervolunteer.org`.
2. Choose the **Free** plan. Let Cloudflare scan for existing records.
3. Delete any scanned record that points to FastComet; it no longer works. The list may be empty. That is fine. If the list shows `eforward` MX records or names ending in `.com`, you added bettervolunteer.com instead: leave that entry alone and add the .org.
4. Note the two Cloudflare nameserver names shown (they look like `name.ns.cloudflare.com`). Keep the page open.

**4.2 Switch the nameservers at Namecheap.**
1. Namecheap, **Domain List**, **Manage** next to bettervolunteer.org.
2. In **Nameservers**, open the dropdown and choose **Custom DNS**.
3. Replace the existing entries with the two Cloudflare names, exactly as shown. Click the **green check** to save.

**4.3 Wait until Cloudflare says Active.** This takes minutes to a few hours, at most 24 hours. Cloudflare also sends an email. To check from the Terminal:
```bash
dig +short NS bettervolunteer.org
```
Done when: the command prints the two Cloudflare names and the Cloudflare dashboard shows **Active**.

Undo: Namecheap, **Nameservers**, choose **Namecheap BasicDNS**, click the green check.

Later and optional: moving the registration itself to Cloudflare Registrar. It needs the name unlocked and an authorisation code, and it changes who bills you. Do it only after launch, as its own task.

## Phase 5: connect bettervolunteer.org to the site
**5.1 Prove to Google that you own the name [You].** Use the same Google account as in phase 2.
1. Run:
```bash
gcloud domains verify bettervolunteer.org
```
2. A Search Console page opens. Choose the **DNS record (TXT)** method. Google shows a long text value; copy it.
3. Cloudflare, bettervolunteer.org, **DNS**, **Records**, **Add record**: Type `TXT`, Name `@`, Content the value from Google, TTL Auto. Save.
4. Back in Search Console click **Verify**. Then check:
```bash
gcloud domains list-user-verified
```
Keep the TXT record permanently. Google checks it again later.

**5.2 Create the mapping [Claude or You].**
```bash
gcloud beta run domain-mappings create --service bv-web --domain bettervolunteer.org --region europe-west1 --project bettervolunteer-prod-1234
```
If gcloud offers to install beta components, answer `Y`. If it rejects `--region`, run `gcloud config set run/region europe-west1` and repeat without that flag.

**5.3 Add the records Google lists [You].**
```bash
gcloud beta run domain-mappings describe --domain bettervolunteer.org --region europe-west1 --project bettervolunteer-prod-1234
```
1. Under `resourceRecords` Google prints several lines of type `A` (IPv4) and `AAAA` (IPv6). Add **every one** in Cloudflare: Type as printed, Name `@`, Content the printed value, TTL Auto.
2. Set **Proxy status** to **DNS only** (grey cloud) on each. This is required.
3. Cloudflare, **SSL/TLS**, **Edge Certificates**: turn **Always Use HTTPS** off until the certificate exists (Google's instruction for Cloudflare).
4. If a CAA record exists in Cloudflare (usually none), it must allow both `pki.goog` and `letsencrypt.org`.

**5.4 Tell the site its new name [Claude].** The site refuses unknown host names (error 400) until this is done.
```bash
gh variable set CUSTOM_HOSTS --repo SamuelLClemens/BetterVolunteer --body "bettervolunteer.org"
```
Then GitHub, **Actions**, **deploy**, **Run workflow**, branch `main`. The change adds the name to the allowed hosts and to the trusted origins.

**5.5 Wait for the certificate.** About 15 minutes, at most 24 hours. Repeat the `describe` command from 5.3 until the status shows the certificate as provisioned.

**5.6 Test [Claude].**
```bash
python3 scripts/smoke.py https://bettervolunteer.org
curl -sI https://bettervolunteer.org/ | head -20
```
Expected: `HTTP/2 200`, a `strict-transport-security` header and the other security headers. Open https://bettervolunteer.org in a browser and confirm the padlock. Then switch **Always Use HTTPS** back on in Cloudflare.

Done when: the smoke test passes on the .org address and the padlock shows.

## Phase 6: redirects
**6.1 www.bettervolunteer.org to the main address [You].**
1. Cloudflare, **DNS**, **Add record**: Type `AAAA`, Name `www`, Content `100::`, Proxy status **Proxied** (orange cloud). This is a signpost that never reaches a server; Cloudflare answers with the redirect. Cloudflare must proxy the record for the rule to run.
2. **Rules**, **Redirect Rules**, **Create rule** (the template named like "Redirect from WWW to root" gives the same values). When the request URL matches the wildcard `https://www.*`, redirect to the URL `https://${1}`, status **301**, **Preserve query string** on. Deploy the rule.
3. Cloudflare may warn that `www` is not proxied while you deploy; the record is proxied, so choose **Ignore and deploy rule anyway**.
4. **SSL/TLS**, **Edge Certificates**, switch **Always Use HTTPS** on. It affects only proxied names such as `www`; without it `http://www...` returns error 522 because the rule matches `https` only.
5. Test: `curl -sI https://www.bettervolunteer.org/ | head -5` should show `301` and a `location` header with the .org address. Done 2026-10-19: http and https both reach the .org with path and query kept.

**6.2 bettervolunteer.com to the .org [You and Claude, last].** The .com forwards email through Namecheap's `eforward` servers (at least one alias existed on 2026-10-19), so email must keep flowing. Cloudflare already held an exact copy of the 7 MX records and the SPF TXT (checked with `dig` against `adam.ns.cloudflare.com` and `dns1.registrar-servers.com`: all MATCH; no other common names exist; DNSSEC off).
1. [You] Namecheap, **Domain List**, **Manage** for bettervolunteer.com, **Nameservers**, **Custom DNS**: `adam.ns.cloudflare.com` and `jillian.ns.cloudflare.com` (the same pair as the .org). Green check. Done 2026-10-19; the registry and public resolvers showed the change within minutes and the mail records answered unchanged.
2. [You] Send a test message from another account to one forwarding alias (Namecheap, **Domain** tab, **Redirect Email** lists them) and confirm it arrives at its destination. If it fails, senders retry for days: re-add the records or set up Cloudflare Email Routing (zone **Email**) and repeat the test. Undo: Namecheap, **Nameservers**, **Namecheap BasicDNS**.
3. [You] Cloudflare, bettervolunteer.com, **Rules**, **Redirect Rules**, **Create rule** (same form as 6.1): name `com to org`, wildcard pattern, request URL `https://*bettervolunteer.com/*`, target URL `https://bettervolunteer.org/${2}`, status 301, preserve query string on; deploy (ignore the proxy warning). Both web records (`@` and `www`, A to the old address) stay **Proxied**; the rule answers before any request reaches the old address. The target must be exactly `https://bettervolunteer.org/${2}`: a leftover `${1}` produced `.org//` and `.org/www./`, and a pattern with a dot after the first asterisk missed the plain .com (error 522). Done and verified 2026-10-24.
4. [You] **SSL/TLS**, **Edge Certificates**, **Always Use HTTPS** on (without it `http://` requests reach the old Namecheap address). Done 2026-10-24.
5. [Claude] Tests: `curl -sI https://bettervolunteer.com/` and `https://www.bettervolunteer.com/` show `301` to the .org; `dig +short MX bettervolunteer.com` still lists the 7 eforward servers.

Records found on bettervolunteer.com on 2026-10-14 (public information):
| Type | Name | Value |
|---|---|---|
| NS | @ | dns1.registrar-servers.com, dns2.registrar-servers.com |
| A | @ | 162.255.119.76 |
| CNAME | www | domains.canvas.me |
| MX | @ | eforward1, eforward2, eforward3 (priority 10); eforward4 (15); eforward5 (20); eforward6 (1); eforward7 (5), all under registrar-servers.com |
| TXT | @ | `v=spf1 include:spf.efwd.registrar-servers.com ~all` |

## Phase 7: sign-in emails with Resend [You and Claude]
Members sign in with a passkey or an emailed code, so production cannot work for new members until email sends. The deploy carries the email settings once the repository variable `EMAIL_ENABLED` is `1` (done in step 4, after the key is stored).
1. [You] Use a Resend account with two-factor authentication on. The free plan allows three domains and shares 100 emails a day and 3,000 a month across them.
2. [You] **Domains**, **Add domain**, `bettervolunteer.org`, region Europe (Ireland). Resend lists the records (a `send` CNAME and a `resend._domainkey` TXT as of 2026-10-19). Add them in Cloudflare exactly as listed, DNS only; do not accept an automatic connection to Cloudflare unless you accept that Resend writes records there. Confirm that none asks you to replace the main `@` records. Click **Verify**.
3. [You] **API Keys**, **Create API key**, permission **Sending access**, domain `bettervolunteer.org`. The key is shown once. Click its **Copy** button and tell nobody the value. In the Terminal app, from the project folder, run `PROJECT_ID=bettervolunteer-prod-4817 bash scripts/store-resend-key.sh`. It reads the clipboard, stores the key in Secret Manager as `bv-resend-api-key`, lets only the site read it and empties the clipboard.
4. [Claude] `gh variable set EMAIL_ENABLED --repo SamuelLClemens/BetterVolunteer --body 1`, then runs the deploy workflow. The service then gets `DJANGO_EMAIL_HOST=smtp.resend.com`, port 587, user `resend` and the key as `DJANGO_EMAIL_PASSWORD`; the sender is `noreply@bettervolunteer.org`.
5. [You and Claude] Join the pilot list in the admin, request a sign-in code on https://bettervolunteer.org and confirm that the email arrives. Switch `EMAIL_ENABLED` off (`gh variable delete EMAIL_ENABLED`) to return to no email.

## Phase 7b: a staff login for the admin [You]
Organisations wait for approval in the admin (`/en/admin/`, Organizations). In the Terminal app, from the project folder, run `PROJECT_ID=bettervolunteer-prod-4817 STAFF_EMAIL=<your address> bash scripts/make-staff-login.sh`. It makes a random password, puts it on the clipboard (never printed), waits while you save it in your password manager, creates the staff user with a one-off Cloud Run job, then deletes the job and the temporary secret. Run it again to reset the password. Since `feat/security-hardening` the admin does not ask for this password: sign in at `/en/login/` with the emailed link (or a passkey), then open `/en/admin/`.

## Phase 8: final checks [Claude]
| Check | Command | Expected |
|---|---|---|
| Site over HTTPS | `python3 scripts/smoke.py https://bettervolunteer.org` | all checks pass |
| Main record is not proxied | `dig +short A bettervolunteer.org` | Google addresses, not Cloudflare ones |
| .com email unchanged | `dig +short MX bettervolunteer.com` | the same seven lines as the table above |
| Deploys can be stopped | `gh variable list --repo SamuelLClemens/BetterVolunteer` | `DEPLOY_ENABLED` present |

## Problems and fixes
| Symptom | Likely cause and fix |
|---|---|
| Cloudflare stays on "Pending nameserver update" for over 24 hours | The Namecheap entry has a typo or was not saved. Re-enter both names, click the green check. |
| Browser shows "400 Bad Request" on the .org | `CUSTOM_HOSTS` is missing or the deploy has not run since it was set (step 5.4). |
| Certificate not issued after 24 hours | A record is still proxied (orange), a record is missing, or ownership (5.1) is not verified. `dig +short A bettervolunteer.org` must print Google addresses. |
| Sign-in code never arrives | Expected until phase 7 is complete. |
| First page load is slow | Cold start plus the database waking up. Expected on the free plan; measure before judging. |
| A deploy stops at "Find the release that is serving now" or "Back up the database before migrating" | Nothing was migrated and the site still serves the previous release: that stop is the safeguard working. Open the step's log (it holds no secrets) and give its last lines to Claude; `docs/OPS.md`, Backups, explains the order. Do not unset `BACKUP_BUCKET` to get past it. |

## Rollback
- Name: delete the A and AAAA records in Cloudflare, or set the Namecheap nameservers back to **Namecheap BasicDNS**.
- Mapping: `gcloud beta run domain-mappings delete --domain bettervolunteer.org --region europe-west1 --project bettervolunteer-prod-1234`.
- Site release and deploys: `docs/OPS.md`.

## Sources (read 2026-10-14)
- [Google: Mapping custom domains](https://docs.cloud.google.com/run/docs/mapping-custom-domains): Preview status, region support, commands, certificate time, Cloudflare note.
- [Cloudflare: full setup](https://developers.cloudflare.com/dns/zone-setups/full-setup/setup/) and [redirect www to root](https://developers.cloudflare.com/rules/url-forwarding/examples/redirect-www-to-root/).
- [Namecheap: change nameservers to Custom DNS (support article 767)](https://www.namecheap.com/support/knowledgebase/article/767/10/how-can-i-set-up-an-a-address-record-for-my-domain/).
- Not confirmed against a source: the `100::` placeholder convention for redirect-only records, and the exact record names Resend requests. Both are checked on screen at the step.

# Map door and country bridge (package E, 2026-12-01)

Owner decisions this design serves (audit of 2026-12-01): the USA and Israel sites stay 100 percent separate; the only bridge is one world map page, the door to every other country; the country switch leaves the menus; a link to the other country's nonprofit, day or profile forwards to the same page on that country's site and no content of the other country renders; each site has its own accounts, so the shared passkey identity ends.

Everything below ships OFF. The owner turns each part on after review, and the forwarding parts only after legal hold item 85 clears.

## 1. Switches (all in `data/bridge.json`, DRAFT, read by `apps/core/bridge.py`)

| Switch | Default | ON means | Rollback |
|---|---|---|---|
| `map_enabled` | false | The Countries page (`/<lang>/countries/`) draws the world map door above the country cards | false in a pull request |
| `door_only` | false | No country switch in any menu; `/market/` answers 404 (also to a GET, so a read-only `curl` can check it); the market cookie `bv_market` is neither read nor written, and a visitor who still carries one gets it deleted; the browser's language no longer picks the country; the Countries cards are plain links | false in a pull request |
| `mirror_enabled` | false | On a one-country site (`BV_COUNTRY` set), a GET or HEAD for the other country's nonprofit, day or profile answers 302 to the same path and query on that country's own host instead of 404 | false in a pull request |

A file that cannot be read means every switch is OFF. The sandbox forces `map_enabled` ON; it leaves `door_only` OFF (it would hide the Israeli half of the made-up world, which the sandbox serves in two-market mode) and `mirror_enabled` OFF (it would send sandbox visitors to the production hosts).

## 2. The world map door
- Page: the existing Countries page (`apps/core/views.py` `countries`, `core/countries.html`, URL name `core:countries`). With `map_enabled` OFF the page is exactly as before.
- Drawing: an inline SVG, a dot grid of the land at 3 degrees (equirectangular, 81 N to 60 S). Each dot is one short stroke in a single path, so the drawing adds about 13 KB of HTML before compression. The land comes from the repository's own Natural Earth 1:50m cut (`scripts/il_globe_coast.json`, public domain) within 95 degrees of Israel, and from coarse outlines written into the generator for the far side (the western Americas, Australia, New Guinea, New Zealand, the Caribbean), where that cut stops. Nothing is downloaded. `scripts/make_world_map.py` writes the generated part, `core/_world_land.html`; run it again only if the live countries change.
- Live countries: the dots of each live country are drawn in the accent colour, and a ring marks it. The ring is a plain link to that country's own host (`https://bettervolunteer.org/`, `https://il.bettervolunteer.org/`). Every other dot is "Not yet"; the legend says so in words, not only in colour.
- One static table decides it all: the live countries are `data/markets.json` `markets`; each country's host is `host` in `data/countries/<cc>/market.json` (checked against a strict host-name pattern; a bad value draws no link and forwards nothing); each ring's position is `sites` in `data/bridge.json`. The page reads no row of any database, so it loads no data of another country.
- No third-party tiles, scripts or fonts; the content security policy is unchanged; no `style` attribute (colours are classes in the new stylesheet `apps/core/static/core/worldmap.css`, read from tokens).
- Accessibility: the map is a picture (`aria-hidden="true"`, its links out of the tab order). The keyboard and screen-reader path is the text list under it: the country cards, each with its link, then a "Not yet" line for every other country. The figure is `dir="ltr"`, because geography does not mirror in Hebrew; the text around it follows the page's direction. Without JavaScript nothing changes: the page has no script.
- Not in this slice: no sign-up and no data collection for countries without a site. The page's existing "Tell us your country" card (the waiting list with "Another country", which does collect an email address) is unchanged; whether it stays once the map is ON is an owner decision.

## 3. Switch removal (`door_only`)
The switch is drawn by `core/_market_switch.html`, included in the language menu and the footer, and only while `market_choices` (`apps/core/context.py`) is not empty. With `door_only` ON:
- `market_choices` is empty and `market_chosen` false, so the menu and the footer show only the "All countries" link (to the map door). No template of the menus changes.
- `markets.of` is the instance's country, else the default market (the United States): `chosen` (the cookie) and `guessed` (the browser's language) no longer apply.
- `views.market` answers 404 to any method. The URL entry in `config/urls.py` stays, because the URL map is built once at start-up and a data switch cannot remove it; a 404 is the honest equivalent.
- `InstanceCountryMiddleware` deletes a `bv_market` cookie a visitor still carries.
- Countries cards: this site's card says "You are on this site."; every other card is a plain link to that country's host.

Once `BV_COUNTRY=US` is set on the USA service, most of this already holds (an instance has no switch and reads no cookie); `door_only` matters in the interim, while the USA host still serves both markets, and it states the decision for good. `door_only` alone does not close direct links: in two-market mode an Israeli object still answers 200 on the USA host until `redirects_enabled` (CS3) or `BV_COUNTRY=US`.

## 4. Mirror forwarding (`mirror_enabled`)
- Where: `apps/core/mirror.py`, called from `InstanceCountryMiddleware.process_view` after the CS3 redirect and before the instance's 404.
- When: the deploy is a one-country instance; the request is GET or HEAD; the URL name is one of `orgs:page`, `orgs:listed`, `orgs:browse`, `events:detail`, `events:ics`, `profiles:detail`; the object's country (`instance._country_of`) is one this instance blocks (`markets.others()`); and the object would be shown to this visitor today (`redirects._visible`: a private profile, or a nonprofit or day waiting for approval, keeps answering 404, so forwarding never reveals that a private page exists).
- Answer: 302 to `https://<host of that country><the same path and query>`. A temporary redirect, so turning the switch off takes effect at once (browsers keep a 301 indefinitely). Management pages, posts and everything else keep answering 404.
- Never an open redirect: the host comes only from the static table, never from the request; it is refused when it equals the request's own host (no loop); the path must be the request's own resolved path, start with exactly one `/`, and hold no backslash, space or control character; the result is checked once more with Django's `url_has_allowed_host_and_scheme` for that one host over https.
- The USA host after `BV_COUNTRY=US`: the same rule forwards Israeli objects to `il.bettervolunteer.org`. The tests prove it by setting the instance country in the test settings only.
- Relation to CS3 (`redirects_enabled`, `apps/countrysplit/redirects.py`): that switch is the USA site's permanent 301 for the old Israeli addresses (search engines). It runs first and is unchanged. The mirror is the general rule for both instances.

Limit that matters (measured in code, not on the live sites): the country of an organization slug, a day number or a profile handle is found in this site's own database. So:
- On the Israeli host, a USA nonprofit, day or profile is forwarded only if its row exists in the Israeli database. Whether it does is unknown (the audit did not read the Israeli database); if the Israeli database was copied from the shared one and later cleaned, it may not.
- On the USA host, Israeli objects are forwarded during the 30 days of `hold_days`; after the purge their rows are gone and those addresses answer 404.
- Addresses that carry the country in the path (the register's browse and nonprofit pages, `/nonprofits/<cc>/...`) are forwarded in every case.
- A day number may name two different days after the split (each database keeps counting on its own), so a USA day number opened on the Israeli host can show an Israeli day with the same number. No content of the other country renders, but the link lands on the wrong day.
- Unknown slugs are never forwarded to the other host on a guess: that would turn the site into a probe of which addresses exist there. A complete answer needs either a country in every public address or a kept list of moved addresses (which would hold profile handles: a privacy question, below).

## 5. Passkey split (design only; no setting changes in this slice)
Today (measured in the repository):
- Both services use the relying-party ID `bettervolunteer.org`: `config/settings/prod.py` line 39 (`BV_WEBAUTHN_RP_ID`, default `bettervolunteer.org`), and the Israeli leg of `scripts/country_matrix.py` sets `BV_WEBAUTHN_RP_ID=bettervolunteer.org` (`RP_ID`). `apps/accounts/adapter.py` puts that ID into every passkey request.
- A WebAuthn relying-party ID may be the page's host or a registrable parent of it, so `bettervolunteer.org` is valid on both hosts and a passkey made on one is offered on the other.
- Sessions and the CSRF cookie are host-only (`SESSION_COOKIE_DOMAIN = None`, `CSRF_COOKIE_DOMAIN = None`); each service trusts forms only from its own hosts. Accounts are already separate rows in separate databases; the Israeli database was to be a copy, so a member who moved has the same passkey credential stored in both.

What separate identities require technically:
1. The Israeli service sets `BV_WEBAUTHN_RP_ID=il.bettervolunteer.org` (a one-word change in `scripts/country_matrix.py`, `RP_ID` for the Israeli leg); the USA service keeps `bettervolunteer.org`.
2. Nothing else in the code: allauth reads the ID per service.
3. Note: a passkey for `bettervolunteer.org` would still be offered on `il.bettervolunteer.org` by some browsers only if that host also used the parent ID; with the Israeli ID set to its own host, the two sets of passkeys no longer meet.

What happens to existing passkeys and sessions:
- USA host: nothing changes; its passkeys keep working.
- Israeli host: every passkey made before the change (ID `bettervolunteer.org`) stops working there; the browser no longer offers it and allauth would reject its signature. The member signs in with the emailed code or link (always available) and may add a new passkey. Authenticator apps and recovery codes are not tied to the ID and keep working.
- Sessions: not affected (host-only cookies); nobody is signed out by the change itself.
- Old passkey rows in the Israeli database stay until removed; they are dead weight, not a risk, but they appear in the member's security settings.

Migration choices and their effect on members:
- A. Cut over and keep the old rows: no step for the owner; Israeli members with a passkey see it fail once and use the emailed code. Their settings page lists a passkey that no longer works.
- B. Cut over and delete the Israeli database's old passkey rows in the same release (a data step): the settings page is clean; members are told by email beforehand that they will sign in by code once and may add a new passkey.
- C. Keep the shared ID: no change for members; the two sites keep one passkey identity, which the owner's decision ends.
Recommendation (engineering only, not a legal view): B, with the notice in the existing move email of `docs/OPS.md` step 22 ("a passkey or authenticator app you set up keeps working" would then need rewording).

Questions for Omer Hanegbi or Omri Siri (privacy and consent; not answered here):
1. May a member's passkey record (credential identifier and public key) copied into the Israeli database be kept, or must it be deleted when it can no longer be used there?
2. Does deleting it, or telling members that their passkey stops working on the Israeli site, need notice or consent beyond the move email?
3. Is a kept list of moved addresses (organization slugs, day numbers, member profile handles mapped to their country), used only to forward old links, allowed, and for how long?
4. Does forwarding a visitor from one country's site to the other's (a 302 carrying the path and query) need any notice on either site?
5. Does the existing "Tell us your country" card (an email address for a country without a site) need a change of its privacy notice once the map door is ON?

## 6. Owner runbook
The ordered steps, with who approves each, are in the pull request body of this slice (package E) and repeated here.

| # | Step | Approves | Read-only check (expected) |
|---|---|---|---|
| 1 | Merge this pull request; it changes nothing live (all OFF) | Owner | `curl -s -o /dev/null -w '%{http_code}' https://bettervolunteer.org/en/countries/` 200; `curl -s https://bettervolunteer.org/en/ \| grep -c '/market/'` 2 (unchanged) |
| 2 | `map_enabled: true` in `data/bridge.json` by pull request, next deploy | Owner | `curl -s https://bettervolunteer.org/en/countries/ \| grep -c 'class="world-map"'` 1, on both hosts |
| 3 | Legal hold item 85 answered | Omer Hanegbi or Omri Siri | none |
| 4 | The Israeli data copy and verify of `docs/OPS.md` (Country split) | Owner | as in `docs/OPS.md` |
| 5 | `redirects_enabled: true` in `data/countrysplit.json` by pull request, deploy | Owner, after 3 and 4 | `curl -sI https://bettervolunteer.org/en/nonprofits/IL/browse/` 301, `location: https://il.bettervolunteer.org/en/nonprofits/IL/browse/` |
| 6 | `door_only: true` in `data/bridge.json` by pull request, deploy | Owner | `curl -s https://bettervolunteer.org/en/ \| grep -c '/market/'` 0; `curl -s -o /dev/null -w '%{http_code}' https://bettervolunteer.org/market/` 404 |
| 7 | `BV_COUNTRY=US` on the USA service: the USA leg's `instance_env` in `scripts/country_matrix.py` by pull request (a value set by hand is replaced by the next deploy), deploy | Owner | `curl -s -o /dev/null -w '%{http_code}' 'https://bettervolunteer.org/en/nonprofits/find/?country=IL'` 404 |
| 8 | `mirror_enabled: true` in `data/bridge.json` by pull request, deploy (both hosts read the same file) | Owner, after 3 | `curl -sI https://il.bettervolunteer.org/en/nonprofits/US/browse/` 302, `location: https://bettervolunteer.org/en/nonprofits/US/browse/` |
| 9 | Passkey split: Israeli `RP_ID` in `scripts/country_matrix.py`, chosen migration (section 5) | Owner, after the questions of section 5 | sign in on `https://il.bettervolunteer.org/en/login/` with a new passkey (owner, by hand) |

Rollback for steps 2, 5, 6 and 8: set the switch false in a pull request; nothing is deleted. Step 7: empty `instance_env` again.

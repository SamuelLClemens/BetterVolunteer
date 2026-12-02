# apps/sandbox notes: what earlier slices left for the next one

## Shipped
- SB1a (build, local): app, settings, guards, seed, Sign in as, Outbox, Clock, Reset, switch overrides, `docs/TESTING.md`, `scripts/sandbox.sh`. SB1b part 1 (code, 2026-12-02): the online test website runs the production image with `config/settings/sandbox_web.py` (debug off, key, password, hosts and database only from the environment, it refuses to start otherwise; the Outbox, never SMTP; `SITE_HOST` is the test host, or `RunAppRedirect` would send every page to production). `gate.py` asks for one shared password (HTTP Basic, any name, constant-time compare, https first) on every path but `/health`. The image collects static files under prod.py, without this app, so `staticstore.py` names `sandbox/*` files plainly and WhiteNoise serves them from the finders. Pictures stay off until `BV_IMAGE_BUCKET` is set; the seed then skips the made-up business logos (`s66`). Proven locally with debug off: gate, banner stylesheet, a Switch person link signing in. Part 2 (cloud resources, deploy, phone proof) follows in `docs/OPS.md`.
- Master key (2026-12-01, owner's request "an admin like Chambe House"): no master key goes into production; the sandbox is the master key. The banner (`switcher.py`, injected only by `middleware.py`, so production never ships it) says who you are and opens Switch person: every test person and the supporting people of `named.py`, grouped by track (`Person.start`; staff apart), each through the signed private link (a GET, so no form and no CSRF token in injected HTML); Be a signed-out visitor (`sandbox:sign_out`, GET logout, sandbox only); the tools; Admin only when the signed-in person is staff. Sol is the all-access person (`helpers.user` makes staff superusers). On a host outside `SANDBOX_HOSTS` the banner stays plain. Fixed on the way: the middleware drops `Accept-Encoding`, because `GuardedGZipMiddleware` compressed a visitor's public pages and the banner never reached a signed-out browser (curl and the tests send no gzip, so nothing caught it). Tests: `tests/test_switcher.py`. A new person added to `PEOPLE` or `NAMED` appears in the panel by itself.

## How a later slice adds to the sandbox
1. Made-up data: one short file in `apps/sandbox/seeds/` (any name, found by itself) with `@seed("what it makes", order=N)` from `apps.sandbox.registry`. Orders in use: 10 world, 20 people, 40 activity, 60 to 70 the business slices; use 80 or more. It must be safe to run twice (`get_or_create` or `update_or_create`); the idempotent test fails when a second run adds rows. Use `apps.sandbox.helpers` (`user`, `org`, `at`). Run it with `seed_sandbox` (or Reset).
2. A new test person: add a `Person` to `PEOPLE` in `people.py` and create them in your seed file with `helpers.user("<key>")`. The teen volunteer (16) is the open hook: `registry.PENDING_PEOPLE["teen"]`; no slice stores an age yet, so delete that entry only when a slice adds an age band and creates the person. A supporting person that a line of `docs/TESTING.md` signs in as goes into `named.py` (with the line that needs them): `test_pages.py` fails for a name in the test list that is not on the Sign in as page.
3. Test lines: append steps and expected results to `docs/TESTING.md` under the person concerned, then check them at 375 px with `scripts/shot.py`.
4. A daily job for the Clock page: one file in `apps/sandbox/jobs/` with `@job("key", "label")` returning the lines it printed (`jobs/daily.py` has two).
5. A new switch: add every new true/false value of a `data/*.json` file to `force_on` (ON in the sandbox) or `intentionally_excluded` (with a reason) in `data/sandbox/overrides.json`; `tests/test_overrides.py` fails until you do. A new environment switch goes under `environment` there and is read in `config/settings/sandbox.py`. Payment, sponsor ads and ad-free membership stay excluded.

## Carried
- The About switch is forced ON and `set` in `overrides.json` gives it a made-up mission and one made-up person (RH1), so the About page and the TR3 explainer open. Contact stays hidden: it needs an address. The Legal pages stay excluded for the same reason (counsel's name and date).
- The company lead runs a nonprofit employer because job openings belong to nonprofits; team days, volunteer grants and talent search arrive with their slices.
- The sandbox pages are English only and not translated on purpose (a test tool, never public).
- The teen volunteer is not seeded: no slice stores an age (`minors.is_minor` is False for everyone), so a stand-in would test nothing real. Owner question open: build a sandbox-only stand-in anyway?
- TR2 adds a test person, Finn Fresh (`fresh`): no hours and nothing joined, so the welcome card and the empty lists can be tested in one tap; `test_seed.py` checks he has no record. Sam's level-up banner comes from the existing seed (his hours are decided on the seed day, so it shows for 14 days after Reset).
- BZ1 adds 30 neighbours (`NEIGHBOURS` in `people.py`, `neighbour01@example.com` and on): supporting cast who used a business's discount, so the badge tiers have members to count (seed `s66_bizpage.py`). They never sign in and are not on the Sign in as page. `test_seed.py` requires every user to be in `PEOPLE` or `EXTRAS`, so a seed that needs more made-up people adds them there.
- BZ2 makes Gus Gardener a test person (`gus`, moved from the supporting cast: he runs Riverside Garden Collective, where the colleagues' hours are, so he answers team days and reads the grants on the hours report) and adds 14 colleagues (`COLLEAGUES`, `colleague01@example.com` and on, seed `s70_company.py`; they never sign in). Their hours are at Riverside, never at Harvest Table (the volunteer list of Cora's steps is built from verified hours) and stay under the 8 hours of an Active member, so the benefit engine and the Clock's lines are untouched. The Outbox writes links for the development port (`http://127.0.0.1:8770`): the test list tells the owner to change that start to `http://localhost:8771`.
- SO1 adds Cleo Crew (`cleo`, a test person in Brooklyn) and three supporting people with no hours (`priya`, `marco`, `tess`), the seed `s76_crews.py` (the crew Brooklyn Pantry Pals, three days at Brooklyn Neighbors Pantry with no roles, a held place that already ran out) and the Clock job `lapse_holds`. They have no hours on purpose: `test_seed_so1.py` checks the Clock lines of `docs/TESTING.md` still print as before.
- `sandbox.sqlite3` is gitignored. Reset flushes every table, so sessions and the Outbox go too.
- NP3 adds Rosa Pantry (`rosa`, supporting cast: she owns Brooklyn Neighbors Pantry, a made-up nonprofit in the New York area, because the American test nonprofits are in Austin, which is in no listed metro) and `apps/sandbox/seeds/s72_gethelp.py` (ten made-up services, one copied from public sources, one not changed for 400 days); no volunteer gets an hour. The sandbox forces `services_enabled` and `search_enabled` ON.

## RH1 audit: does every slice since SB1 have seed data, test lines, a test person and its switches ON? (2026-11-30)
Method: each slice's seed file and its section of `docs/TESTING.md` read, every switch matched against `data/sandbox/overrides.json`, and each page opened as the named person in a local sandbox (every page answered 200 for that person). A gap is marked GAP; all gaps are closed in the RH1 pull request.

| Slice | Seed data | TESTING.md lines | Test person | Switches ON |
|---|---|---|---|---|
| PV1a, PV1b (profile) | yes, `s50` | yes | Sam, Maya, Nora | yes |
| PV1c (profile look) | yes, `s51` | yes | Sam | yes |
| G4, G4a, G5 (benefits, pool, wall) | yes, `s60`, `s62` | yes | Sam, Bea, Dana; Clock | yes |
| G6 (goals) | yes, `s64` | yes | Cora, Sam | yes |
| BZ1 (business page) | yes, `s66` | yes | Bea, Sam | yes |
| BZ2 (company) | yes, `s70` | yes | Bea, Leo, Gus, Sol | yes |
| BZ3 (sponsored days) | yes, `s68` | yes | Bea, Sol, Sam | yes (sponsor ads stay excluded) |
| NP3 (Get help) | yes, `s72` | yes | Cora, Sol, Sam | yes |
| RT1 (ratings, flags) | yes, `s74` | yes | Sam, Cora, Gus, Sol, Finn | yes |
| SO1 (crews, buddy) | yes, `s76` | yes | Cleo, Sam, Nora, Finn | yes |
| SO2 (recaps, kudos, chat) | yes, `s78_belonging` | yes | Remy, Sol, Cora; Omar was GAP | yes |
| IM1 (impact) | yes, `s78_impact` | yes | Sam, Maya, Finn, Sol | yes |
| GM2 (monthly goal) | yes, `s79` | yes | Sam, Dana | yes |
| JR1 (journal) | yes, `s80_memories` | yes | Remy, Cleo, Nora; Ada was GAP | yes |
| G11 (professional side) | yes, `s80_professional` | yes | Sam, Maya | yes |
| SO3 (after-good social) | yes, `s80_socials` | yes | Rita, Ada, Remy, Omar, Ines, Maya (all were GAP) | yes |
| TL1 (talent search) | yes, `s82_talent` | yes | Bea, Sam, Gus, Maya | yes |
| DN1 (impact page) | yes, `s89_impact` | yes | a signed-out visitor | yes |
| PS1 (credentials) | none by design: Sam and Dana press the button | yes | Sam, Dana | yes (all four) |
| TR2 (the guide) | none needed | yes | Finn | yes |
| TR3 (About explainer) | sample mission and person, `set` in `overrides.json` (was GAP) | yes, hand edit removed | a signed-out visitor | yes |
| F1 (updates reach every copy) | none needed | yes (Mac and real phones) | Sam | n/a |
| B7b (look) | none needed | yes | Sam, Cora, Bea | n/a |
| B6, B7a (CSS) | none needed | covered by the B7b lines | Sam | n/a |
| Teen volunteer (age band) | GAP, deliberately open: no slice stores an age | none | none | the three `minors_enabled` switches stay excluded |
| SR1 to SR3, CI1, #204, #209 | infrastructure | n/a | n/a | n/a |
| #182 (benefits admin fix) | `s60`, `s62` | the G4a and G5 lines and the Clock | Sam, Bea | yes |

Gaps closed by RH1:
- Sign in as lists the supporting people that lines name (`named.py`: Maya, Ada, Rita, Omar, Ines), each with one tap and a private link; `test_pages.py` fails for a name in `docs/TESTING.md` that the page does not offer. Dana's card now states her name in Latin letters.
- TR3: About opens in the sandbox with made-up sample content (`set` in `overrides.json`); the production data file is unchanged.
- The teen wording no longer says it arrives with PV1: no slice stores an age (`minors.is_minor` is False). Whether to build a sandbox-only stand-in is the owner's decision.

Steps that edit a file (rollback checks): G11 step 9, PS1 step 11, TL1 step 8, F1 step 7 and TR3 step 6. They need a person who can edit data files and then undo the edit; the owner may skip them.

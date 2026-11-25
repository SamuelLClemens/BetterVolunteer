# apps/sandbox notes: what earlier slices left for the next one

## Shipped
- SB1a (build, local): app, settings, guards, seed, Sign in as, Outbox, Clock, Reset, switch overrides, `docs/TESTING.md`, `scripts/sandbox.sh`. SB1b (the private test website on Cloud Run) is not built: it waits for CI1 and creates cloud resources, so the price goes into `docs/OPS.md` first. It sets `BV_SANDBOX_HOSTS` to the test site's host and `DATABASE_URL` to its own Neon project; nothing in the code names a host.

## How a later slice adds to the sandbox
1. Made-up data: one short file in `apps/sandbox/seeds/` (any name, found by itself) with `@seed("what it makes", order=N)` from `apps.sandbox.registry`. Orders in use: 10 world, 20 people, 40 activity, 60 to 70 the business slices; use 80 or more. It must be safe to run twice (`get_or_create` or `update_or_create`); the idempotent test fails when a second run adds rows. Use `apps.sandbox.helpers` (`user`, `org`, `at`). Run it with `seed_sandbox` (or Reset).
2. A new test person: add a `Person` to `PEOPLE` in `people.py` and create them in your seed file with `helpers.user("<key>")`. The teen volunteer (16, an age band from slice PV1) is the open hook: `registry.PENDING_PEOPLE["teen"]`; delete that entry when PV1 creates the person.
3. Test lines: append steps and expected results to `docs/TESTING.md` under the person concerned, then check them at 375 px with `scripts/shot.py`.
4. A daily job for the Clock page: one file in `apps/sandbox/jobs/` with `@job("key", "label")` returning the lines it printed (`jobs/daily.py` has two).
5. A new switch: add every new true/false value of a `data/*.json` file to `force_on` (ON in the sandbox) or `intentionally_excluded` (with a reason) in `data/sandbox/overrides.json`; `tests/test_overrides.py` fails until you do. A new environment switch goes under `environment` there and is read in `config/settings/sandbox.py`. Payment, sponsor ads and ad-free membership stay excluded.

## Carried
- The About and Contact switches are forced ON but the pages stay hidden: they need the owner's content (a mission, a named person, an address) in `data/about.json`. The Legal pages stay excluded for the same reason (counsel's name and date).
- The company lead runs a nonprofit employer because job openings belong to nonprofits; team days, volunteer grants and talent search arrive with their slices.
- The sandbox pages are English only and not translated on purpose (a test tool, never public).
- The teen volunteer is not seeded (needs PV1's age band).
- TR2 adds a test person, Finn Fresh (`fresh`): no hours and nothing joined, so the welcome card and the empty lists can be tested in one tap; `test_seed.py` checks he has no record. Sam's level-up banner comes from the existing seed (his hours are decided on the seed day, so it shows for 14 days after Reset).
- BZ1 adds 30 neighbours (`NEIGHBOURS` in `people.py`, `neighbour01@example.com` and on): supporting cast who used a business's discount, so the badge tiers have members to count (seed `s66_bizpage.py`). They never sign in and are not on the Sign in as page. `test_seed.py` requires every user to be in `PEOPLE` or `EXTRAS`, so a seed that needs more made-up people adds them there.
- BZ2 makes Gus Gardener a test person (`gus`, moved from the supporting cast: he runs Riverside Garden Collective, where the colleagues' hours are, so he answers team days and reads the grants on the hours report) and adds 14 colleagues (`COLLEAGUES`, `colleague01@example.com` and on, seed `s70_company.py`; they never sign in). Their hours are at Riverside, never at Harvest Table (the volunteer list of Cora's steps is built from verified hours) and stay under the 8 hours of an Active member, so the benefit engine and the Clock's lines are untouched. The Outbox writes links for the development port (`http://127.0.0.1:8770`): the test list tells the owner to change that start to `http://localhost:8771`.
- `sandbox.sqlite3` is gitignored. Reset flushes every table, so sessions and the Outbox go too.

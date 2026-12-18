# sandbox: the made-up world for the owner's tests (SB1a)

A second settings module (`config/settings/sandbox.py`, the only place that sets `BV_SANDBOX` true) runs the same code with its own database (`sandbox.sqlite3`), made-up people only (every address at example.com), both countries in one place (`BV_COUNTRY` unset), every held switch ON and no email leaving. Run it: `bash scripts/sandbox.sh` (port 8771), tools at `/sandbox/`. Owner's test list: `docs/TESTING.md`.

- Two guards: the setting, and a host named in `SANDBOX_HOSTS` (`guard.py`). A tool answers 404 unless both hold; `seed_sandbox` also refuses unless every allowed host is a sandbox host. Under the production settings the addresses are never built.
- Tools: Sign in as (`/sandbox/`, one tap or a private signed link per person), Outbox (`mail.OutboxBackend` stores each message in `SandboxEmail`), Clock (`registry.job`), Reset (flush then seed, after typing the word).
- Master key: the banner on every page says who you are and opens Switch person (every test person by track, a signed-out visitor, the tools, Admin for staff): `switcher.py`.
- Banner, `X-Robots-Tag: noindex` and a disallow-all `robots.txt` on every page: `middleware.SandboxMiddleware`.
- Held switches: `data/sandbox/overrides.json` through `overrides.py` (forces the listed values to true whichever module reads them).
- Seed: `uv run python manage.py seed_sandbox` (idempotent). People: `people.py`.
- Tests: `tests/` (guards, pages, seed, overrides).

How a later slice uses it is in `NOTES.md`.

Made-up data for measuring the day, rewards and organizer screens: run `bash scripts/sandbox.sh`, then sign in as a person at `/sandbox/` (members at different levels, a nonprofit coordinator, a business owner; all addresses at example.com). Running `seed_sandbox` again adds nothing twice.

# Handoff

## Status (2026-10-12)
Kickoff done: rules (`CLAUDE.md`), plan (`docs/PLAN.md`), guards (`scripts/check.py`, `scripts/map.py`) and CI (`.github/workflows/guards.yml`). No application code yet.

## Next: slice A1 (running skeleton)
Paste into a new Sonnet session:

```text
/slice A1. Goal: running Django skeleton with the app shell (phone bottom bar, desktop top bar),
10 languages with right-to-left, design tokens, home v0 (crowd hero, "Amplify Your Altruism",
audience cards), health check and security headers. Done when: home renders in en, he, ar, ru
and es at 375 px and 1280 px; check.py, pytest and ruff pass. Out of scope: accounts, deploy.
```

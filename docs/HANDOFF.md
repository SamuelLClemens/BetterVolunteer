# Handoff

## Status (2026-10-12)
- Shipped: kickoff on `main`; slice A1 on `feat/a1-skeleton` (pull request open).
- A1: Django 6.1.2 skeleton; app shell (top bar, phone bottom bar, footer, language menu); 10 languages, right-to-left for Hebrew and Arabic; home v0 (crowd hero shown locally only, "Amplify Your Altruism", audience cards, how it works); health check; CSP, Permissions-Policy and frame headers; custom email user.
- Verified: check.py all green; 26 tests pass; ruff clean; `check --deploy` clean with prod settings; screenshots at 375 px and 1280 px in en, he, ar, ru, es (no sideways scrolling).
- Translations: 33 strings in 9 languages are machine translations awaiting native review (T2). The Hebrew tagline is interim (decide in B3).

## Open
- A2 needs a Google Cloud project with billing and a Neon account. If they are not ready, run C1 first.

## Next: slice A2 (US$0 deploy), or C1 (accounts) if the cloud accounts are not ready
Paste into a new Sonnet session:

```text
/slice A2. Goal: deploy the A1 skeleton at US$0: multi-stage non-root Dockerfile, Cloud Run
europe-west1 (min 0, max 2), Neon Postgres, Secret Manager, GitHub Actions deploy through OIDC
(no stored keys), US$1 budget alert. Load devops-kit:docker and devops-kit:cicd first.
Done when: the home page loads on its run.app URL at 375 px and 1280 px, /healthz returns ok,
and check --deploy is clean. Out of scope: custom domain (B4).
```

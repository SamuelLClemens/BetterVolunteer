# jobs: job openings at nonprofits (J1)

- A nonprofit's team (owner, admin, coordinator; approved nonprofits only) posts `JobOpening` rows: title, short description, cause, city, remote flag, type (full-time, part-time, internship, contract), an https apply link or a contact, an end date. They are closed by the team or disappear on their end date. At most `max_active_per_org` are open at once.
- Applications link out: Apply opens the nonprofit's own link in a new tab (`rel="noopener noreferrer"`). No applicant data is stored; the only personal row is a member's report (`JobReport`).
- Public pages: `/jobs/` (the visitor's market only, M1; filters cause, type, place, remote) and `/jobs/<id>/`; openings are also listed on the nonprofit's page. Team pages: `/o/<org>/manage/jobs/`. Paths and names: `docs/SITEMAP.md`.
- Moderation: members report (`/jobs/<id>/report/`); staff hide or show in the admin.
- Switch: `enabled` in `data/jobs.json` (DRAFT; ON since J2 on the owner's decision, legal items 80 to 84; false makes every page a 404). Notes: `NOTES.md`. Tests: `tests/`.

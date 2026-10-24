# orgs: nonprofits and businesses, their teams and admin approval (C2)

- An organization is a nonprofit or a business that people run (`models.Organization`, `Membership` with a role, `TeamInvite`). One account can volunteer and run organizations. Registration is open to any signed-in person (`MAX_OWNED` = 5 each); the page is public only once an administrator sets Status to Approved in the admin (Organizations → "Approve the selected organizations", or edit the status and a note).
- Pages (paths and URL names: `docs/SITEMAP.md`): `/o/new/` register, `/o/<org>/` public page (404 until approved, except for its own team), `/o/<org>/manage/` dashboard, `…/manage/team/` team, `…/manage/page/` edit. `/invitations/<id>/` answers an invitation (the buttons are on member home).
- Manage views use `access.manage`: login, then membership (anyone else gets 404), then `request.org` so the navigation switches to the nonprofit or business context. Views receive `(request, org, mine)`.
- Rules live in `services.py`: roles owner, admin, coordinator, staff. Owners and admins edit the page and run the team; admins manage only coordinators and staff; an organization always keeps one owner; anyone may leave (except the last owner). Invitations go to an email address and show on that person's home after login, so the answer never reveals whether an account exists.
- Deleting an account: another team member inherits any organization the person solely owned (admin, then coordinator, then staff); with nobody left it is closed. Invitations to their address are deleted. `services.export` adds the teams to "Download my data".
- `context.py` puts `my_organizations` into every page for the account menu. `accounts.services.start_url` opens the dashboard for people who joined as a nonprofit or business.
- Edits to an approved page go live at once; moderation and reports arrive with E3. Volunteer days are C4.
- Translations: `locale/<lang>/LC_MESSAGES/django.po` (`uv run python scripts/i18n.py extract orgs`). Tests: `tests/`.

## Change recipes
- A new page field → `models.py`, `makemigrations orgs`, then `forms.OrganizationForm` and `templates/orgs/page.html`.
- A new role or permission → `models.ROLES`, then `services.assignable_roles` and `may_edit`.
- Approve or reject → admin: Organizations.

## Registry check (C3, `registry/`)
- A nonprofit may give its register number at `/o/new/`: the US EIN (IRS Publication 78) or the Israeli amuta number (Registrar of Amutot, data.gov.il). The page shows the official name and city, the registrant confirms, and the match is kept (`RegistryClaim`) for the admin reviewer: match, name difference, status, conflict when two organizations give one number. A match never approves; the public page shows "Registered nonprofit (US EIN ending 1234)" only for a matched, approved nonprofit with no other claimant. Businesses, other countries and countries whose list is not loaded keep the manual flow.
- One adapter per country: `registry/base.py` is the interface (identifier name, label, normaliser, validator, `lookup`, `fetch`), `us.py` and `il.py` the two adapters. Add a country: one subclass and one line in `registry/__init__.py`. Rules are in `registry/services.py`; `BV_REGISTRY_COUNTRIES` (default `US,IL`) turns a country off.
- The lists live in `RegistryEntry` (key: country and identifier). Real organization data is downloaded by the command and never committed: `uv run python manage.py load_registry US|IL [--file copy] [--dry-run]`. On the live site: `PROJECT_ID=<id> bash scripts/load-registry.sh US` in the Terminal (a temporary Cloud Run job from the live image, no new secret).
- Refresh monthly, US and IL, by hand (the IRS posts mid-month; the Israeli list changes weekly). Only rows that changed are written, so there is no table bloat; a list that would remove over half the rows is refused (`--force`). A scheduler is not set up.

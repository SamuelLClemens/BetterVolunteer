# orgs: nonprofits and businesses, their teams and admin approval (C2)

- An organization is a nonprofit or a business that people run (`models.Organization`, `Membership` with a role, `TeamInvite`). One account can volunteer and run organizations. Registration is open to any signed-in person (`MAX_OWNED` = 5 each); the page is public only once an administrator sets Status to Approved in the admin (Organizations → "Approve the selected organizations", or edit the status and a note).
- Pages (paths and URL names: `docs/SITEMAP.md`): `/o/new/` register, `/o/<org>/` public page (404 until approved, except for its own team), `/o/<org>/manage/` dashboard, `…/manage/team/` team, `…/manage/page/` edit. `/invitations/<id>/` answers an invitation (the buttons are on member home).
- Manage views use `access.manage`: login, then membership (anyone else gets 404), then `request.org` so the navigation switches to the nonprofit or business context. Views receive `(request, org, mine)`.
- Rules live in `services.py`: roles owner, admin, coordinator, staff. Owners and admins edit the page and run the team; admins manage only coordinators and staff; an organization always keeps one owner; anyone may leave (except the last owner). Invitations go to an email address and show on that person's home after login, so the answer never reveals whether an account exists.
- Deleting an account: another team member inherits any organization the person solely owned (admin, then coordinator, then staff); with nobody left it is closed. Invitations to their address are deleted. `services.export` adds the teams to "Download my data".
- `context.py` puts `my_organizations` into every page for the account menu. `accounts.services.start_url` opens the dashboard for people who joined as a nonprofit or business.
- Edits to an approved page go live at once; moderation and reports arrive with E3. Registry numbers are C3; volunteer days C4.
- Translations: `locale/<lang>/LC_MESSAGES/django.po` (`uv run python scripts/i18n.py extract orgs`). Tests: `tests/`.

## Change recipes
- A new page field → `models.py`, `makemigrations orgs`, then `forms.OrganizationForm` and `templates/orgs/page.html`.
- A new role or permission → `models.ROLES`, then `services.assignable_roles` and `may_edit`.
- Approve or reject → admin: Organizations.

# accounts: the custom user (email is the identifier)

- Model: `models.py` (`User`, `UserManager`). No usernames; a password is optional, because passkeys and email codes arrive in slice C1.
- Admin: `admin.py` (create and edit users by email).
- Tests: `tests/test_user.py`.

## Change recipes
- Add a profile field → `models.py`, then `uv run python manage.py makemigrations accounts`.

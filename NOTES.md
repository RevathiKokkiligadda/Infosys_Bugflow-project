# NOTES.md – Design Decisions & Assumptions

## Authentication
- **PyJWT only** (no flask_jwt_extended). Token stored in HttpOnly cookie `jwt_token` and also accepted via `Authorization: Bearer <token>` header.
- JWT payload contains `user_id`, `role`, `exp`. Token never shown in the UI.
- "Remember me" extends cookie/token to 7 days (default: 24 hours).
- No demo-user fallback: wrong email/password returns 401 (API) or flash message (HTML).

## Roles
- Stored as uppercase strings everywhere: `ADMIN`, `PROJECT_MANAGER`, `DEVELOPER`, `TESTER`.
- Self-registration always creates `TESTER`. Only ADMIN can change roles (Users page).

## Secrets
- All in `.env` file loaded via `python-dotenv`. Never hardcoded in code or shown in UI.
- Database page shows DB name, host, port, user – but **never** the password.
- Users table in Database page excludes the `password` column.

## Framework Choice
- PRD says Django; mentor instructed Python. We use **Flask** (simpler, student can explain every line).
- Database page shows "Flask application is running on port 5000" per the PRD adaptation note.

## Dataset
- If `./data/` CSVs are present, `import_data.py` loads them (UTF-8 BOM, TEXT PKs, ON CONFLICT upserts).
- This workspace ships **no `./data/` CSVs**, so the built-in fallback
  generates a **deterministic 750-issue dataset** (seed 42, ids
  BUG-00001..BUG-00750) matching the demo ADMIN counts: Total 750,
  Open 114, In Progress 135, Testing 66, Resolved 134, Closed 301.
  Re-running the import leaves counts unchanged (upsert).
- The Eclipse Bugzilla CSVs (`bug dataset.csv`, `cleaned_bug_dataset.csv`) and old scripts (`seed_dataset.py`, `clean_dataset.py`) are moved to `_old/` and not used.
- Demo password for all imported users: `Bug@12345` (stored hashed with werkzeug pbkdf2).

## Workflow Transitions
- Enforced server-side in `permissions.py`. The only allowed transitions are:
  - Open → In Progress
  - In Progress → Testing
  - Testing → Resolved (tester accepts) or Testing → In Progress (tester rejects)
  - Resolved → Closed
- DEVELOPER: only own assigned issues, only Open→In Progress and In Progress→Testing.
- TESTER: only Testing→Resolved and Testing→In Progress.
- ADMIN/PM: any allowed transition.
- Invalid transitions return 400 with a clear message.

## Permissions
- All enforced server-side (not just hidden in UI).
- Developers see only their assigned issues in the issues list.
- Testers can only edit issues they reported.
- Only ADMIN/PM can delete issues, assign issues, manage projects.
- Only ADMIN can manage users, view the Database page.

## Out of Scope (Milestone 1)
- Sprints, Comments, Settings: placeholder pages with "Coming in a later milestone".
- AI/ML features, resolution suggestions, analytics beyond basic dashboard.
- CSRF protection (not required per PRD but could be added).
- Docker, CI/CD, Git integration.

## SQL Safety
- All queries use parameterized SQL (`%s` placeholders) – no f-string SQL with user input.
- Database page uses a hardcoded table name whitelist (no dynamic table names from user input).

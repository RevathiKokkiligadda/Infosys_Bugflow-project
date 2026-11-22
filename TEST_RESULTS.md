# TEST_RESULTS.md — BugFlow verification (real runs)

Date: 2026-10-19. DB: local PostgreSQL `BugFlow`.
Dataset: built-in fallback (no `./data/` CSVs in workspace),
750 issues matching demo counts.

## Import (run twice, idempotent)

| Test case | Expected | Actual | Result |
|---|---|---|---|
| First import row counts | users 20, projects 8, workflow_states 5, issues 750 | 20 / 8 / 5 / 750 | PASS |
| Status breakdown | Open 114, In Progress 135, Testing 66, Resolved 134, Closed 301 | 114 / 135 / 66 / 134 / 301 | PASS |
| Second import counts | unchanged (ON CONFLICT upsert) | 20 / 8 / 5 / 750, same breakdown | PASS |

## Pytest (`venv/Scripts/python -m pytest tests/test_demo_flow.py -v`)

| Test case | Expected | Actual | Result |
|---|---|---|---|
| 26 tests incl. auth, dashboards, permissions, issues, workflow, reports, CSV, projects | all pass | 26 passed in ~10s | PASS |

Note: one initial failure (`cookie_jar` removed in Werkzeug 3)
was fixed in the test assertion (checks `Set-Cookie: jwt_token=`);
no app code was weakened.

## Smoke test (Flask test client, per role)

| Test case | Expected | Actual | Result |
|---|---|---|---|
| ADMIN sidebar + extra pages GET | 200, no 500/Jinja error | all 200 | PASS |
| PM pages (incl. /sprints, /reports, /reports/csv) | 200 allowed; /users + /database 302+flash | as expected | PASS |
| DEVELOPER pages | 200 allowed; /users, /database, /reports, /projects/create 302+flash | as expected | PASS |
| TESTER pages (incl. /issues/create) | 200 allowed; /users, /database, /reports 302+flash | as expected | PASS |
| Issue detail + edit GET per role | 200 allowed / 302 blocked, never 500 | as expected | PASS |
| No 500 errors overall | 0 | 0 | PASS |

## Demo requirements (proof)

| Test case | Expected | Actual | Result |
|---|---|---|---|
| Wrong password rejected | 302 back to login, no jwt cookie | 302, no cookie | PASS |
| Self-registration (role=ADMIN posted) | created as TESTER | role=TESTER | PASS |
| DEVELOPER GET /api/users | 401/403/404 | 404 (no such API route; HTML /users is 302-blocked) | PASS |
| DEVELOPER GET /users | 302+flash or 403 | 302 | PASS |
| DEVELOPER GET /database | 302+flash or 403 | 302 | PASS |
| ADMIN dashboard counts | Total 750, Open 114, In Progress 135, Testing 66, Resolved 134, Closed 301 | exact match via /api/dashboard | PASS |
| Lifecycle: TESTER creates -> PM assigns -> DEV Open->In Progress->Testing -> TESTER Testing->Resolved -> PM Resolved->Closed | each step 200/201, counts total+1 closed+1 | BUG-00751 walked full chain; counts 750->751, closed 301->302 | PASS |
| Invalid transition Open->Resolved | 400 + clear message | 400 `Cannot move from 'Open' to 'Resolved'. Allowed: ['In Progress']` | PASS |
| Search by title (`?search=Login`) | 200 | 200 | PASS |
| Search by ID (`?search=BUG-xxxxx`) | 200 + ID in page | 200 + ID found | PASS |
| Filters project/type/status/priority | 200 each | 200 each | PASS |
| Pagination 20/page | page 2 shows 21-40 | `Showing 21-40 of ...` | PASS |
| Database page secrets | no DB password, no hashes | neither present | PASS |

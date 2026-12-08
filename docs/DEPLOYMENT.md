# BugFlow Deployment Guide

This guide describes how to run BugFlow on a server for real use. The steps below use Windows, the same system as the development computer, and PostgreSQL.

## 1. Requirements
- Windows Server or Windows 10/11, with Python 3.10 or newer and PostgreSQL 16 or newer.
- Git (only if you deploy from GitHub).
- A web proxy with HTTPS (IIS with Application Request Routing, or Caddy/nginx). Without HTTPS, the login cookie can be read by someone on the network.

## 2. Production database
1. Create a database named `BugFlow` and a separate database user for the application. Do not use the `postgres` superuser.
2. Give that user access to the BugFlow database only.
3. Set a strong password for the database user.
4. Turn on regular backups (for example a daily `pg_dump` to a separate disk).

## 3. Install the application
```
cd C:\BugFlow
py -m venv venv
venv\Scripts\python -m pip install -r requirements.txt
```

## 4. Configure `.env`
Copy `.env.example` to `.env` and set:
```
DB_NAME=BugFlow
DB_USER=bugflow_app
DB_PASSWORD=<the application database password>
DB_HOST=127.0.0.1
DB_PORT=5432
JWT_SECRET=<at least 32 random characters>
JWT_EXP_HOURS=8
GITHUB_WEBHOOK_SECRET=<the secret used in the GitHub webhook>
BUGFLOW_DB_POOL_SIZE=20
```
Keep `.env` out of version control and restrict its file permissions to the service account.

## 5. Create the database objects
In pgAdmin, run these files once, in order, on the BugFlow database:
1. `migrations\002_day1_priority_and_module.sql`
2. `migrations\003_day1_type_fields.sql`
3. `migrations\004_day2_collaboration.sql`
4. `migrations\005_day3_sprints.sql`
5. `migrations\006_history_created_entries.sql`
6. `migrations\007_day5_github.sql`
7. `migrations\008_day2_performance.sql`
8. `migrations\009_day3_security_events.sql`

For a brand-new database, `venv\Scripts\python import_data.py` creates the tables and loads the sample data. Do not run it on a production database with real data unless you intend to load the sample records.

## 6. Start the server
```
venv\Scripts\python serve.py
```
`serve.py` uses the waitress production server. Do not use `app.py` in production (it is for development and shows debug information).

To run it as a Windows service, use NSSM (nssm.cc): install `serve.py` as a service with the project folder as its working directory, set it to start automatically, and set it to restart on failure.

## 7. HTTPS and the public address
1. Put a reverse proxy in front of the server (for example Caddy). The proxy listens on port 443 with a certificate and forwards to 127.0.0.1:5000.
2. Make sure the login cookie is sent only over HTTPS (set `secure` on the cookie for production).
3. Point the GitHub webhook to `https://<your-domain>/github/webhook`.

## 8. Checks after deployment
- Log in as each role and open its main pages.
- Run `venv\Scripts\python -m pytest -v` against the production database copy; all tests must pass.
- Run `venv\Scripts\python tools\performance_check.py`; each endpoint must be under 300 ms at the 95th percentile.
- Check the Security page (Admin): the score should be 100%.

## 9. Updating
1. Take a database backup.
2. Stop the service.
3. Copy the new files (keep `.env` and `venv`).
4. Run any new migration files once.
5. Start the service and run the checks in section 8.

## 10. Backups and recovery
- Daily database backup, kept for at least 30 days.
- Test a restore once a month on a separate machine.

## 11. Logs and monitoring
- The Security page records failed logins and denied access.
- Watch the server window or the service log for errors.

# BugFlow – Software Issue Tracking & Resolution Platform

A Python/Flask web application for tracking software issues through their lifecycle:
**Report → Prioritize → Assign → Fix → Test → Close**

## Quick Start

### Prerequisites
- Python 3.9+
- PostgreSQL 14+

### Setup

```bash
# 1. Create virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create PostgreSQL database
# In psql: CREATE DATABASE "BugFlow";

# 4. Configure environment
# Copy .env.example to .env and set your DB password:
copy .env.example .env
# Edit .env with your PostgreSQL password (DB_PASSWORD must match
# your local postgres password; default dev value: kusuma)

# 5. Import data (creates tables + seeds data)
python import_data.py
# Run it twice to prove idempotency — counts must be unchanged
# (users 20, projects 8, workflow_states 5, issues 750).

# 5b. Run tests
python -m pytest tests/test_demo_flow.py -v
# Expect: 26 passed.

# 6. Run the app
python app.py
```

Open http://localhost:5000 in your browser.

## Demo Credentials

All users have password: **Bug@12345**

| Role | Email | Name |
|------|-------|------|
| ADMIN | rajesh.kumar@bugflow.com | Rajesh Kumar |
| PROJECT_MANAGER | priya.sharma@bugflow.com | Priya Sharma |
| DEVELOPER | vikram.singh@bugflow.com | Vikram Singh |
| TESTER | swathi.krishnan@bugflow.com | Swathi Krishnan |

## Project Structure

```
BugFlow/
├── app.py              # Flask app factory, blueprint registration
├── config.py           # Loads .env secrets
├── db.py               # psycopg2 connection helpers
├── auth.py             # JWT (PyJWT HS256), password hashing, decorators
├── permissions.py      # Permission matrix, workflow transitions
├── schema.sql          # CREATE TABLE statements
├── import_data.py      # Idempotent CSV/fallback data importer
├── routes/             # Flask Blueprints
│   ├── auth_routes.py  # Login, register, logout
│   ├── dashboard.py    # Role-specific dashboards
│   ├── issues.py       # Issue CRUD, status, assign
│   ├── projects.py     # Project CRUD
│   ├── users.py        # User management (ADMIN)
│   ├── reports.py      # Charts + CSV export
│   ├── database.py     # DB inspector (ADMIN)
│   └── placeholder.py  # Coming-soon pages
├── templates/          # Jinja2 templates
├── static/style.css    # Custom CSS
├── tests/              # pytest test suite
├── .env.example        # Environment template
└── requirements.txt
```

## Technology Stack
- **Backend:** Python 3 / Flask
- **Database:** PostgreSQL with psycopg2
- **Auth:** PyJWT (HS256), werkzeug password hashing
- **Frontend:** Jinja2 templates, Bootstrap Icons, Chart.js
- **Dataset:** Synthetic BugFlow dataset (20 users, 8 projects, 750 issues)

## Notes
- This is a student internship project (Milestone 1)
- The dataset is **synthetic** – not real incident data
- See NOTES.md for design decisions and assumptions

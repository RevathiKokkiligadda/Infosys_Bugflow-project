"""Milestone 4, Day 5: project reports, monthly productivity, bug fix rate and CSV exports."""
import csv
import io

import app as a
import analytics
import db

ADMIN = "rajesh.kumar@bugflow.com"
PM = "priya.sharma@bugflow.com"
DEV = "vikram.singh@bugflow.com"
PASSWORD = "Bug@12345"


def client_for(email):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": PASSWORD})
    return client


def sql(query, params=()):
    return db.query(query, params, one=True)["n"]


def test_bug_fix_rate_matches_the_database():
    bugs = sql("SELECT COUNT(*) AS n FROM issues WHERE issue_type = 'Bug'")
    fixed = sql("SELECT COUNT(*) AS n FROM issues WHERE issue_type = 'Bug' AND status IN ('Resolved','Closed')")
    result = analytics.bug_fix_rate(None)
    assert result["bugs"] == bugs and result["fixed"] == fixed
    assert result["fix_rate_pct"] == (round(100.0 * fixed / bugs, 1) if bugs else 0.0)


def test_project_report_totals_match_the_database():
    for row in analytics.project_report():
        total = sql("SELECT COUNT(*) AS n FROM issues WHERE project_id = %s", (row["project_id"],))
        assert row["total"] == total
        assert row["open"] + row["in_progress"] + row["completed"] == row["total"]


def test_monthly_productivity_matches_the_database():
    rows = analytics.monthly_productivity(12)
    total = sum(r["resolved"] for r in rows)
    expected = sql("""SELECT COUNT(*) AS n FROM issues WHERE assigned_to IS NOT NULL
                      AND resolution_date IS NOT NULL
                      AND resolution_date >= (CURRENT_DATE - INTERVAL '12 months')""")
    assert total == expected


def test_project_reports_page_for_admin_and_manager_only():
    assert client_for(ADMIN).get("/reports/project").status_code == 200
    assert client_for(PM).get("/reports/project").status_code == 200
    assert client_for(DEV).get("/reports/project").status_code == 302


def test_project_report_page_shows_the_figures():
    html = client_for(ADMIN).get("/reports/project").get_data(as_text=True)
    total = sql("SELECT COUNT(*) AS n FROM issues")
    assert f'id="rep-total"' in html and f">{total}<" in html
    assert "Bug fix rate" in html and "Monthly productivity" in html


def test_csv_exports_have_headers_and_the_right_type():
    client = client_for(PM)
    res = client.get("/reports/project.csv")
    assert res.status_code == 200 and res.mimetype == "text/csv"
    rows = list(csv.DictReader(io.StringIO(res.get_data(as_text=True))))
    assert len(rows) == len(analytics.project_report())
    assert "fix_rate_pct" in res.get_data(as_text=True).splitlines()[0]
    res2 = client.get("/reports/productivity.csv")
    assert res2.mimetype == "text/csv" and "resolved" in res2.get_data(as_text=True).splitlines()[0]


def test_empty_export_still_has_its_header_row():
    from routes.project_reports import PRODUCTIVITY_FIELDS, _csv
    with a.app.test_request_context():
        res = _csv([], "empty.csv", PRODUCTIVITY_FIELDS)
    assert res.get_data(as_text=True).strip() == ",".join(PRODUCTIVITY_FIELDS)


def test_developer_cannot_download_reports():
    res = client_for(DEV).get("/reports/project.csv")
    assert res.status_code == 302

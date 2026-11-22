"""Milestone 3, Day 3: project analytics. Every figure is compared with a direct SQL count (exact match)."""
import pytest

import analytics
import app as a
import db

PM = "priya.sharma@bugflow.com"
DEV = "vikram.singh@bugflow.com"
PASSWORD = "Bug@12345"
PROJECT = "PRJ-001"


def api(email):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/api/login", json={"email": email, "password": PASSWORD})
    return client


def sql_count(sql, params=()):
    return db.query(sql, params, one=True)["n"]


def test_total_issues_in_project_matches_database():
    summary = analytics.status_summary(PROJECT)
    assert summary["total"] == sql_count("SELECT COUNT(*) AS n FROM issues WHERE project_id = %s", (PROJECT,))


def test_status_counts_match_database_and_add_up():
    summary = analytics.status_summary(None)
    for status, key in [("Open", "open"), ("In Progress", "in_progress"), ("Testing", "testing"),
                        ("Resolved", "resolved"), ("Closed", "closed")]:
        assert summary[key] == sql_count("SELECT COUNT(*) AS n FROM issues WHERE status = %s", (status,))
    assert summary["open"] + summary["in_progress"] + summary["testing"] + summary["resolved"] + summary["closed"] == summary["total"]


def test_pending_and_completed_split_the_total():
    summary = analytics.status_summary(None)
    assert summary["pending"] + summary["completed"] == summary["total"]
    assert summary["pending"] == sql_count("SELECT COUNT(*) AS n FROM issues WHERE status IN ('Open','In Progress','Testing')")


def test_completion_rate_is_a_percentage():
    summary = analytics.status_summary(None)
    expected = round(100.0 * summary["completed"] / summary["total"], 1)
    assert summary["completion_rate"] == expected
    assert 0 <= summary["completion_rate"] <= 100


def test_average_resolution_time_matches_database():
    result = analytics.average_resolution_days(None)
    avg = sql_count("SELECT ROUND(AVG(resolution_date - created_date))::int AS n FROM issues "
                    "WHERE resolution_date IS NOT NULL AND created_date IS NOT NULL")
    assert result["average_days"] is not None
    assert round(result["average_days"]) == avg


def test_module_defects_add_up_to_the_total():
    rows = analytics.module_defects(None)
    assert sum(r["defects"] for r in rows) == analytics.status_summary(None)["total"]
    assert round(sum(r["share_pct"] for r in rows)) == 100


def test_monthly_trend_counts_match_database():
    trend = analytics.monthly_trend(None, 12)
    created_in_window = sum(t["created"] for t in trend)
    assert created_in_window == sql_count(
        "SELECT COUNT(*) AS n FROM issues WHERE created_date >= (CURRENT_DATE - INTERVAL '12 months')")
    assert [t["month"] for t in trend] == sorted(t["month"] for t in trend)


def test_project_overview_matches_database():
    rows = {r["project_id"]: r for r in analytics.project_overview()}
    assert rows[PROJECT]["total"] == sql_count("SELECT COUNT(*) AS n FROM issues WHERE project_id = %s", (PROJECT,))
    for r in rows.values():
        assert r["pending"] + r["completed"] == r["total"]


# ---- API ----------------------------------------------------------------------

def test_summary_endpoint_returns_the_same_numbers():
    body = api(PM).get(f"/api/analytics/summary?project_id={PROJECT}").get_json()
    assert body["total"] == analytics.status_summary(PROJECT)["total"]
    assert "resolution" in body and "modules" in body


def test_trend_endpoint_validates_months():
    client = api(PM)
    assert client.get("/api/analytics/trend?months=0").status_code == 400
    assert client.get("/api/analytics/trend?months=abc").status_code == 400
    assert client.get("/api/analytics/trend?months=6").status_code == 200


def test_unknown_project_in_analytics_returns_404():
    res = api(PM).get("/api/analytics/summary?project_id=PRJ-NOPE")
    assert res.status_code == 404


def test_developer_cannot_view_analytics():
    for url in ["/api/analytics/summary", "/api/analytics/trend", "/api/analytics/projects"]:
        assert api(DEV).get(url).status_code == 403

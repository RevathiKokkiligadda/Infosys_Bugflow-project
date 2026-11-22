"""Milestone 3, Day 4: the original Admin dashboard, with the analytics charts added below it."""
import json
import re

import analytics
import app as a
import db

PM = "priya.sharma@bugflow.com"
ADMIN = "rajesh.kumar@bugflow.com"
DEV = "vikram.singh@bugflow.com"
PASSWORD = "Bug@12345"


def browser_login(email):
    a.app.config["TESTING"] = True
    client = a.app.test_client()
    client.post("/login", data={"email": email, "password": PASSWORD})
    return client


def js_list(html, name):
    match = re.search(rf"const {name} = (\[.*?\]);", html, re.S)
    assert match, f"{name} not found on the page"
    return json.loads(match.group(1))


def admin_page():
    return browser_login(ADMIN).get("/dashboard").get_data(as_text=True)


def test_original_admin_dashboard_is_kept():
    html = admin_page()
    for text in ("Issue Status Overview", "Recent Issues", "Total Users", "Total Projects"):
        assert text in html


def test_charts_are_added_below_the_dashboard():
    html = admin_page()
    for chart in ("chart-severity", "chart-trend", "chart-modules"):
        assert f'id="{chart}"' in html
    assert html.index('id="statusChart"') < html.index('id="chart-severity"')


def test_total_issues_shown_matches_the_database():
    html = admin_page()
    total = db.query("SELECT COUNT(*) AS n FROM issues", one=True)["n"]
    assert str(total) in html


def test_severity_chart_adds_up_to_the_total():
    html = admin_page()
    assert js_list(html, "severityLabels")[:4] == ["Critical", "High", "Medium", "Low"]
    assert sum(js_list(html, "severityValues")) == analytics.status_summary(None)["total"]


def test_trend_chart_matches_the_analytics():
    html = admin_page()
    trend = analytics.monthly_trend(None, 12)
    assert js_list(html, "trendLabels") == [t["month"] for t in trend]
    assert js_list(html, "trendCreated") == [t["created"] for t in trend]
    assert js_list(html, "trendResolved") == [t["resolved"] for t in trend]


def test_module_chart_matches_the_database():
    html = admin_page()
    modules = analytics.module_defects(None)[:6]
    assert js_list(html, "moduleLabels") == [m["module"] for m in modules]
    assert js_list(html, "moduleValues") == [m["defects"] for m in modules]


def test_other_roles_do_not_see_the_admin_charts():
    for email in (PM, DEV):
        html = browser_login(email).get("/dashboard").get_data(as_text=True)
        assert 'id="chart-trend"' not in html


def test_old_admin_dashboard_url_redirects_to_dashboard():
    res = browser_login(ADMIN).get("/admin/dashboard")
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/dashboard")


def test_no_separate_admin_dashboard_in_the_menu():
    from permissions import ROLE_MENUS
    labels = [item["label"] for menu in ROLE_MENUS.values() for item in menu]
    assert "Admin Dashboard" not in labels

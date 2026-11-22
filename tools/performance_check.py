"""Response-time check for the main BugFlow API endpoints (Milestone 3, Day 6).

Sends 50 requests to each endpoint and reports the 95th-percentile time.
Target: 300 ms or less. Run from the project folder:

    venv\\Scripts\\python tools\\performance_check.py
"""
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import app as bugflow  # noqa: E402

ENDPOINTS = [
    "/api/issues",
    "/api/projects/PRJ-001/issues",
    "/api/analytics/summary",
    "/api/reports/summary",
]
REQUESTS = 50
TARGET_MS = 300

client = bugflow.app.test_client()
client.post("/api/login", json={"email": "priya.sharma@bugflow.com", "password": "Bug@12345"})

print(f"{'Endpoint':34} {'Median':>8} {'95th pct':>10}  Result")
all_pass = True
for url in ENDPOINTS:
    timings = []
    for _ in range(REQUESTS):
        start = time.perf_counter()
        response = client.get(url)
        timings.append((time.perf_counter() - start) * 1000)
        assert response.status_code == 200, f"{url} returned {response.status_code}"
    p95 = sorted(timings)[int(round(0.95 * len(timings))) - 1]
    median = statistics.median(timings)
    ok = p95 <= TARGET_MS
    all_pass = all_pass and ok
    print(f"{url:34} {median:7.1f}ms {p95:9.1f}ms  {'PASS' if ok else 'FAIL'}")

print("\nAll endpoints within the 300 ms target." if all_pass else "\nSome endpoints are over the 300 ms target.")
sys.exit(0 if all_pass else 1)

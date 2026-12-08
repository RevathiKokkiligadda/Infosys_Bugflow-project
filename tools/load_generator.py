"""Load test: many users at the same time (Milestone 4, Day 2).

Start the server first (venv\\Scripts\\python serve.py), then run:

    venv\\Scripts\\python tools\\load_generator.py 30 10

The first number is the number of users, the second is how many rounds each user makes.
Each user logs in with a demo account and calls only the endpoints that role may use.
"""
import http.cookiejar
import json
import statistics
import sys
import threading
import time
import urllib.request

BASE = "http://127.0.0.1:5000"
PASSWORD = "Bug@12345"
ACCOUNTS = [
    ("priya.sharma@bugflow.com", "manager"), ("rajesh.kumar@bugflow.com", "manager"),
    ("vikram.singh@bugflow.com", "developer"), ("amit.joshi@bugflow.com", "developer"),
    ("swathi.krishnan@bugflow.com", "tester"), ("lakshmi.venkatesh@bugflow.com", "tester"),
]
ENDPOINTS = {
    "manager": ["/api/issues", "/api/issues?search=login", "/api/projects/PRJ-001/issues",
                "/api/analytics/summary", "/api/reports/summary"],
    "developer": ["/api/issues", "/api/issues?search=login", "/api/projects/PRJ-001/issues"],
    "tester": ["/api/issues", "/api/issues?search=login", "/api/projects/PRJ-001/issues"],
}

users = int(sys.argv[1]) if len(sys.argv) > 1 else 10
rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 5
timings, errors, lock = [], [], threading.Lock()


def run_user(index):
    email, role = ACCOUNTS[index % len(ACCOUNTS)]
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    body = json.dumps({"email": email, "password": PASSWORD}).encode()
    try:
        opener.open(urllib.request.Request(BASE + "/api/login", data=body,
                    headers={"Content-Type": "application/json"}), timeout=30)
    except Exception as exc:
        with lock:
            errors.append(f"login {email}: {exc}")
        return
    for _ in range(rounds):
        for url in ENDPOINTS[role]:
            start = time.perf_counter()
            try:
                opener.open(BASE + url, timeout=30).read()
                with lock:
                    timings.append((time.perf_counter() - start) * 1000)
            except Exception as exc:
                with lock:
                    errors.append(f"{url}: {exc}")


threads = [threading.Thread(target=run_user, args=(i,)) for i in range(users)]
began = time.perf_counter()
for t in threads:
    t.start()
for t in threads:
    t.join()
elapsed = time.perf_counter() - began
timings.sort()
p95 = timings[int(round(0.95 * len(timings))) - 1] if timings else float("nan")
print(f"users: {users}   requests: {len(timings)}   errors: {len(errors)}")
print(f"median: {statistics.median(timings):.1f} ms   95th percentile: {p95:.1f} ms   "
      f"throughput: {len(timings) / elapsed:.1f} requests/s")
for message in errors[:5]:
    print("  error:", message)

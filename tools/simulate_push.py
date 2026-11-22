"""Send a signed GitHub "push" event to the local BugFlow server.

Use this to test the GitHub integration without a live GitHub connection.
Run from the project folder with the app running:

    venv\\Scripts\\python tools\\simulate_push.py BUG-00002 "Fix login button"
"""
import hashlib
import hmac
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()

if len(sys.argv) < 3:
    sys.exit('Usage: simulate_push.py <ISSUE-ID> "<commit message>"')

issue_id, message = sys.argv[1], sys.argv[2]
secret = os.getenv("GITHUB_WEBHOOK_SECRET", "")
if not secret:
    sys.exit("GITHUB_WEBHOOK_SECRET is not set in .env")

sha = hashlib.sha1(f"{issue_id}{message}{datetime.now().isoformat()}".encode()).hexdigest()
payload = {
    "ref": "refs/heads/main",
    "repository": {"full_name": "your-user/bugflow"},
    "commits": [{
        "id": sha,
        "message": f"{message} ({issue_id})",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "url": f"https://github.com/your-user/bugflow/commit/{sha}",
        "author": {"name": "Test Developer"},
    }],
}
body = json.dumps(payload).encode()
signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

req = urllib.request.Request("http://127.0.0.1:5000/github/webhook", data=body, headers={
    "Content-Type": "application/json",
    "X-GitHub-Event": "push",
    "X-Hub-Signature-256": signature,
})
with urllib.request.urlopen(req) as resp:
    print(resp.status, resp.read().decode())

"""Production-style server for BugFlow (Milestone 4, Day 2). Use this instead of 'flask run' on your PC.

    venv\\Scripts\\python serve.py
"""
from waitress import serve

from app import app

if __name__ == "__main__":
    print("BugFlow is running at http://localhost:5000  (press Ctrl+C to stop)")
    serve(app, host="127.0.0.1", port=5000, threads=16)

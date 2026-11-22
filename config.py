"""
config.py – Loads environment variables from .env using python-dotenv.
All secrets (DB credentials, keys) are read here and imported by other modules.
"""
import os
from dotenv import load_dotenv

load_dotenv()  # reads .env file in the project root

DB_NAME = os.getenv("DB_NAME", "BugFlow")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "5432")
SECRET_KEY = os.getenv("SECRET_KEY", "change-me")
JWT_SECRET = os.getenv("JWT_SECRET", "change-me")

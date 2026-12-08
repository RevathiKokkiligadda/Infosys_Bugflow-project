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
import secrets as _secrets


def _secret(name, value):
    """Use the value from .env. If it is missing, create a random one so tokens cannot be forged."""
    if value and value != "change-me":
        return value
    print(f"[config] {name} is not set in .env. Using a temporary random value; "
          f"users must log in again after each restart.")
    return _secrets.token_urlsafe(48)


SECRET_KEY = _secret("SECRET_KEY", os.getenv("SECRET_KEY"))
JWT_SECRET = _secret("JWT_SECRET", os.getenv("JWT_SECRET"))

"""Runs before any test module imports the app, so settings see these values.

Keeps the suite deterministic and offline even when backend/.env holds real
keys: real environment variables take precedence over the .env file.
"""
import os
import tempfile

os.environ.setdefault("DATABASE_URL", f"sqlite:///{tempfile.gettempdir()}/agritech_test.db")
os.environ["GROQ_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["NEWS_API_KEY"] = ""
os.environ["NEWS_RSS_ENABLED"] = "false"
os.environ["WEATHER_ENABLED"] = "false"

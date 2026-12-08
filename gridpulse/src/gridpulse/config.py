"""Environment-backed configuration."""

from __future__ import annotations

import os


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./gridpulse.db")
API_KEY = os.getenv("API_KEY", "")
DEFAULT_SITE = os.getenv("GRIDPULSE_SITE", "local-lab")

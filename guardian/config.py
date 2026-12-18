import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def env(name, default=""): return os.getenv(name, default)
def number(name, default): return int(env(name, str(default)))
def enabled(name): return env(name, "0") == "1"

HOSTS = frozenset(x.strip().lower() for x in env("ALLOWED_HOSTS","uncodemy.com,www.uncodemy.com").split(",") if x.strip())
SITE_ROOT = env("SITE_ROOT","https://uncodemy.com/")
PROPERTY = env("GSC_PROPERTY","sc-domain:uncodemy.com")
REPORT_DIR = Path(env("REPORT_DIR",str(ROOT/"reports")))

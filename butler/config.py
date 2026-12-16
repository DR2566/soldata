"""Paths and defaults shared by all butler commands."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "app_data" / "solset.jsonl"
BENCH_DIR = Path(__file__).resolve().parent / "data" / "bench"

BASE_URL = os.environ.get("BASE", "https://127.0.0.1:5000")  # Invenio web server

DEFAULT_RECORDS = 365
DEFAULT_SIZES = [1000, 2000, 3000, 4000, 5000, 6000, 7000, 8000, 9000, 9999]
DEFAULT_TRIES = 5

SERVER_TIMEOUT = 300   # seconds to wait for the dev server
INDEX_TIMEOUT = 3600   # seconds to wait for OpenSearch to index the fixture

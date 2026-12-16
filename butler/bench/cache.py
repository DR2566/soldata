"""CSV-backed benchmark cache: one folder per records count, rows keyed by snapshots.

data/bench/<records>/results.csv       one row per fetch
data/bench/<records>/results_load.csv  one row per snapshots length
Summary and charts of that records count are written next to them.
"""
import csv
from pathlib import Path

from butler.config import BENCH_DIR

FETCH_FIELDS = ["snapshots", "pid_idx", "pid", "try", "ttfb_s", "total_s", "bytes", "http"]
LOAD_FIELDS = ["snapshots", "file_bytes", "generate_s", "load_s", "index_wait_s", "indexed"]


def _read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open() as fh:
        return list(csv.DictReader(fh))


def _write(path: Path, fields: list[str], rows: list[dict]) -> None:
    """Write via a temp file, so a failing write never truncates the existing cache."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fields)
        writer.writeheader()
        writer.writerows(rows)
    tmp.replace(path)


def cached_records() -> list[int]:
    """Records counts that have a cache folder, ascending."""
    return sorted(int(p.name) for p in BENCH_DIR.glob("[0-9]*") if p.is_dir())


class Cache:
    def __init__(self, records: int, root: Path = BENCH_DIR):
        self.records = records
        self.dir = root / str(records)
        self.fetch_path = self.dir / "results.csv"
        self.load_path = self.dir / "results_load.csv"

    def fetches(self) -> list[dict]:
        return sorted(_read(self.fetch_path), key=lambda r: (int(r["snapshots"]), int(r["try"])))

    def loads(self) -> list[dict]:
        return sorted(_read(self.load_path), key=lambda r: int(r["snapshots"]))

    def has(self, snapshots: int, tries: int) -> bool:
        return sum(int(r["snapshots"]) == snapshots for r in self.fetches()) >= tries

    def put(self, load_row: dict, fetch_rows: list[dict]) -> None:
        """Store a finished snapshots length, replacing any earlier rows for it."""
        key = str(load_row["snapshots"])
        keep = lambda rows: [r for r in rows if str(r["snapshots"]) != key]  # noqa: E731
        _write(self.load_path, LOAD_FIELDS, keep(self.loads()) + [load_row])
        _write(self.fetch_path, FETCH_FIELDS, keep(self.fetches()) + fetch_rows)

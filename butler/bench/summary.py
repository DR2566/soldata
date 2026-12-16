"""Summarize the cached results into summary.md."""
import statistics as st
from collections import defaultdict

from butler.bench.cache import Cache


def _ms(values, fn=st.median):
    return f"{1000 * fn(values):.0f}" if values else "-"


def _mb(values):
    return f"{st.mean(values) / 1e6:.2f}" if values else "-"


def _fetch_table(rows: list[dict]) -> list[str]:
    groups = defaultdict(lambda: {"cold": [], "warm": [], "all": [], "bytes": [], "err": 0})
    for r in rows:
        g = groups[int(r["snapshots"])]
        total = float(r["total_s"])
        g["all"].append(total)
        g["bytes"].append(int(r["bytes"]))
        g["err"] += r["http"] != "200"
        g["cold" if int(r["try"]) == 1 else "warm"].append(total)

    out = ["### GET /api/solset/<pid> (one record per snapshots length, consecutive fetches)", "",
           "| snapshots | MB/response | cold ms | warm median ms | warm min ms | warm max ms | all median ms | errors |",
           "|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for size, g in sorted(groups.items()):
        out.append(f"| {size} | {_mb(g['bytes'])} | {_ms(g['cold'])} | {_ms(g['warm'])} | "
                   f"{_ms(g['warm'], min)} | {_ms(g['warm'], max)} | {_ms(g['all'])} | {g['err']} |")
    return out


def _load_table(rows: list[dict]) -> list[str]:
    out = ["### Fixture generation / load / indexing", "",
           "| snapshots | file MB | generate s | load s | index wait s | indexed |",
           "|---:|---:|---:|---:|---:|---:|"]
    for r in sorted(rows, key=lambda r: int(r["snapshots"])):
        out.append(f"| {r['snapshots']} | {int(r['file_bytes']) / 1e6:.0f} | {r['generate_s']} | "
                   f"{r['load_s']} | {r['index_wait_s']} | {r['indexed']} |")
    return out


def write_summary(cache: Cache) -> str:
    md = [f"# solset read performance: {cache.records} records", "",
          "cold = try #1; warm = the remaining tries. Times are request durations in ms.", ""]
    md += _fetch_table(cache.fetches()) + [""]
    loads = cache.loads()
    if loads:
        md += _load_table(loads)
    text = "\n".join(md) + "\n"
    (cache.dir / "summary.md").write_text(text)
    return text

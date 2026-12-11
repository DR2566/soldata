#!/usr/bin/env python3
"""Summarize results.csv, results_list.csv, results_load.csv -> summary.md (+ stdout)."""
import csv
import statistics as st
import sys
from collections import defaultdict
from pathlib import Path

d = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def rows(name):
    p = d / name
    return list(csv.DictReader(p.open())) if p.exists() else []


def ms(xs):
    return f"{1000 * st.median(xs):.0f}" if xs else "-"


def mn(xs):
    return f"{1000 * min(xs):.0f}" if xs else "-"


def mx(xs):
    return f"{1000 * max(xs):.0f}" if xs else "-"


def mb(xs):
    return f"{st.mean(xs) / 1e6:.2f}" if xs else "-"


def table(title, data):
    by = defaultdict(lambda: {"cold": [], "warm": [], "all": [], "bytes": [], "err": 0})
    for r in data:
        s, t, total = int(r["size"]), int(r["try"]), float(r["total_s"])
        e = by[s]
        e["all"].append(total)
        e["bytes"].append(int(r["bytes"]))
        if r["http"] != "200":
            e["err"] += 1
        e["cold" if t == 1 else "warm"].append(total)
    out = [f"### {title}", "",
           "| snapshots | MB/response | cold median ms | warm median ms | warm min ms | warm max ms | all median ms | errors |",
           "|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s in sorted(by):
        e = by[s]
        out.append(f"| {s} | {mb(e['bytes'])} | {ms(e['cold'])} | {ms(e['warm'])} | "
                   f"{mn(e['warm'])} | {mx(e['warm'])} | {ms(e['all'])} | {e['err']} |")
    return out


md = ["# solset read performance", "",
      "cold = try #1; warm = tries #2..5. Times are curl `time_total` in ms.", ""]
md += table("GET /api/solset/<pid> (one record, 5 fetches in a row per size)", rows("results.csv")) + [""]
load = rows("results_load.csv")
if load:
    md += ["### Fixture generation / load / indexing", "",
           "| snapshots | file MB | generate s | load s | index wait s | indexed |",
           "|---:|---:|---:|---:|---:|---:|"]
    for r in load:
        md.append(f"| {r['size']} | {int(r['file_bytes']) / 1e6:.0f} | {r['generate_s']} | "
                  f"{r['load_s']} | {r['index_wait_s']} | {r['indexed']} |")
(d / "summary.md").write_text("\n".join(md) + "\n")
print("\n".join(md))

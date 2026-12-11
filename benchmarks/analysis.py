"""Plot the solset read benchmark without Jupyter.

Reads solset_read/results.csv and solset_read/results_load.csv and writes two
interactive HTML charts next to the CSVs (solset_read/fetch_times.html and
solset_read/load_times.html). Pass --show to also open them in the browser.

Needs pandas and plotly:  python benchmarks/analysis.py [--show]
"""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px

DATA = Path(__file__).resolve().parent / "solset_read"
SHOW = "--show" in sys.argv

fetch = pd.read_csv(DATA / "results.csv")
load = pd.read_csv(DATA / "results_load.csv")

fetch["total_ms"] = fetch["total_s"] * 1000
fetch["size_label"] = fetch["size"].astype(str)
load["size_label"] = load["size"].astype(str)
size_order = [str(s) for s in sorted(fetch["size"].unique())]

print(f"{len(fetch)} fetches, {(fetch['http'] != 200).sum()} non-200")
print(fetch.groupby("size").agg(
    pid=("pid", "first"),
    MB=("bytes", lambda b: round(b.mean() / 1e6, 2)),
    cold_ms=("total_ms", lambda t: round(t.iloc[0])),
    warm_median_ms=("total_ms", lambda t: round(t.iloc[1:].median())),
).to_string())

# 1. fetch time per try, one line per snapshots length
fig1 = px.line(
    fetch, x="try", y="total_ms", color="size_label", markers=True,
    category_orders={"size_label": size_order},
    color_discrete_sequence=px.colors.qualitative.G10,
    labels={"try": "Try index (consecutive fetches of the same record)",
            "total_ms": "Time to fetch the record [ms]", "size_label": "Snapshots length"},
    hover_data=["pid", "bytes", "ttfb_s"],
    title="GET /api/solset/<pid>: time per consecutive fetch",
)
fig1.update_xaxes(dtick=1)
fig1.update_layout(template="plotly_white", legend_title_text="Snapshots length")

# 2. fixture load time per snapshots length
fig2 = px.bar(
    load, x="size_label", y="load_s", text="load_s",
    category_orders={"size_label": size_order},
    labels={"size_label": "Snapshots array length", "load_s": "Time to load the fixture [s]"},
    hover_data=["file_bytes", "generate_s", "index_wait_s", "indexed"],
    title="Loading 365 records via rdm-records add-to-fixture",
)
fig2.update_traces(textposition="outside")
fig2.update_layout(template="plotly_white")

for fig, name in ((fig1, "fetch_times.html"), (fig2, "load_times.html")):
    out = DATA / name
    fig.write_html(out, auto_open=SHOW)
    print("wrote", out)

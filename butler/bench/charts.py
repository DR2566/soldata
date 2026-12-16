"""Interactive HTML charts of the cached benchmark (needs pandas and plotly)."""
from butler import log
from butler.bench.cache import Cache


def write_charts(cache: Cache, show: bool = False) -> bool:
    """Write fetch_times.html and load_times.html next to the CSVs. False if skipped."""
    try:
        import pandas as pd
        import plotly.express as px
    except ImportError:
        log.warn("charts skipped: install the dev extras (pandas, plotly)")
        return False

    fetch = pd.DataFrame(cache.fetches())
    load = pd.DataFrame(cache.loads())
    if fetch.empty or load.empty:
        log.warn("charts skipped: no cached results")
        return False

    for df, cols in ((fetch, ["snapshots", "http", "bytes", "try"]),
                     (load, ["snapshots", "load_s", "generate_s", "index_wait_s", "file_bytes", "indexed"])):
        df[cols] = df[cols].astype(int)
    fetch["total_ms"] = fetch["total_s"].astype(float) * 1000
    fetch = fetch.sort_values(["snapshots", "try"])
    load = load.sort_values("snapshots")
    fetch["series"] = fetch["snapshots"].astype(str)
    load["size_label"] = load["snapshots"].astype(str)
    order = [str(s) for s in sorted(load["snapshots"].unique())]  # ascending snapshots length

    fig1 = px.line(
        fetch, x="try", y="total_ms", color="series",
        markers=True, category_orders={"series": order},
        color_discrete_sequence=px.colors.qualitative.G10,
        labels={"try": "Try index (consecutive fetches of the same record)",
                "total_ms": "Time to fetch the record [ms]", "series": "Snapshots length"},
        hover_data=["pid", "bytes", "ttfb_s"],
        title=f"GET /api/solset/<pid>, {cache.records} records: time per consecutive fetch",
    )
    fig1.update_xaxes(dtick=1)
    fig1.update_layout(template="plotly_white")

    fig2 = px.bar(
        load, x="size_label", y="load_s", text="load_s",
        category_orders={"size_label": order},
        labels={"size_label": "Snapshots array length", "load_s": "Time to load the fixture [s]"},
        hover_data=["file_bytes", "generate_s", "index_wait_s", "indexed"],
        title=f"Loading {cache.records} records via rdm-records add-to-fixture",
    )
    fig2.update_traces(textposition="outside")
    fig2.update_layout(template="plotly_white")

    for fig, name in ((fig1, "fetch_times.html"), (fig2, "load_times.html")):
        out = cache.dir / name
        fig.write_html(out, auto_open=show)
        log.info(f"wrote {out}")
    return True

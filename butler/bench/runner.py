"""Benchmark orchestration: dev server lifecycle and one measured combination."""
import subprocess
import time
from contextlib import contextmanager

import requests
import urllib3

from butler import fixture, generator, log
from butler.bench.cache import Cache
from butler.bench.charts import write_charts
from butler.bench.summary import write_summary
from butler.config import (BASE_URL, BENCH_DIR, FIXTURE, INDEX_TIMEOUT, ROOT, SERVER_TIMEOUT)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# ---------------------------------------------------------------------------
# Server (./run.sh run = flask + celery worker + celery beat)
# ---------------------------------------------------------------------------

def server_is_up() -> bool:
    try:
        requests.get(f"{BASE_URL}/ping", verify=False, timeout=5)
        return True
    except requests.RequestException:
        return False


@contextmanager
def dev_server(start: bool):
    """Make sure the dev server answers; start (and later stop) it only if we have to."""
    if server_is_up():
        log.step("dev server already running, reusing it")
        yield
        return
    if not start:
        log.die(f"no server at {BASE_URL} and --no-server was given")

    logfile = BENCH_DIR / "logs" / "server.log"
    logfile.parent.mkdir(parents=True, exist_ok=True)
    log.step(f"starting ./run.sh run (log: {logfile})")
    with logfile.open("wb") as out:
        # stdin MUST be closed: a background job inheriting the terminal's stdin gets
        # stopped (SIGTTIN) and the server never comes up.
        proc = subprocess.Popen(["./run.sh", "run"], cwd=ROOT, stdin=subprocess.DEVNULL,
                                stdout=out, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + SERVER_TIMEOUT
            while not server_is_up():
                if proc.poll() is not None:
                    log.die(f"server exited early, see {logfile}")
                if time.monotonic() > deadline:
                    log.die(f"server did not come up within {SERVER_TIMEOUT}s, see {logfile}")
                time.sleep(3)
            yield
        finally:
            # run.sh execs into invenio-cli, which stops its own children (web server,
            # celery worker, beat) on SIGTERM. They live in their own sessions, so a
            # process-group kill would NOT reach them.
            log.step(f"stopping dev server (pid {proc.pid})")
            proc.terminate()
            try:
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()


# ---------------------------------------------------------------------------
# One combination
# ---------------------------------------------------------------------------

def timed_get(url: str) -> tuple[float, float, int, int]:
    """(time to first byte s, total s, bytes, http status); zeros when the request fails."""
    start = time.perf_counter()
    try:
        with requests.get(url, verify=False, stream=True, timeout=600) as resp:
            ttfb = resp.elapsed.total_seconds()
            size = sum(len(chunk) for chunk in resp.iter_content(1 << 16))
            return ttfb, time.perf_counter() - start, size, resp.status_code
    except requests.RequestException:
        return 0.0, 0.0, 0, 0


def prepare(records: int, snapshots: int, cache: Cache, force: bool) -> dict | None:
    """Make the repository hold records x snapshots. Returns the load-stats row,
    or None if indexing failed. Skips generating and loading if it is already there."""
    if not force and fixture.is_loaded(records, snapshots):
        log.step(f"{records} records x {snapshots} snapshots already loaded, skipping generate + load")
        old = next((r for r in cache.loads() if int(r["snapshots"]) == snapshots), None)
        if old:  # keep the load timings measured when it really was loaded
            return old
        log.warn("no cached load timings for it; recording zeros")
        return {"snapshots": snapshots, "file_bytes": 0, "generate_s": 0, "load_s": 0,
                "index_wait_s": 0, "indexed": records}

    t0 = time.monotonic()
    generator.generate(records, snapshots, FIXTURE)
    t1 = time.monotonic()
    file_bytes = FIXTURE.stat().st_size

    fixture.rebuild(verify=False)
    t2 = time.monotonic()

    indexed = fixture.wait_for_index(records, INDEX_TIMEOUT)
    t3 = time.monotonic()
    if indexed != records:
        log.warn(f"only {indexed}/{records} records indexed, skipping measurements")
        return None
    return {"snapshots": snapshots, "file_bytes": file_bytes, "generate_s": round(t1 - t0),
            "load_s": round(t2 - t1), "index_wait_s": round(t3 - t2), "indexed": indexed}


def measure(records: int, snapshots: int, tries: int, cache: Cache, force: bool = False) -> None:
    log.step(f"=== {records} records x {snapshots} snapshots ===")
    load_row = prepare(records, snapshots, cache, force)
    if load_row is None:
        return

    pid = fixture.middle_pid()
    fetches = []
    for n in range(1, tries + 1):
        ttfb, total, size, http = timed_get(f"{BASE_URL}/api/solset/{pid}")
        fetches.append({"snapshots": snapshots, "pid_idx": 0, "pid": pid, "try": n,
                        "ttfb_s": f"{ttfb:.6f}", "total_s": f"{total:.6f}",
                        "bytes": size, "http": http})
    cache.put(load_row, fetches)
    log.info(f"done (record {pid})")


def run(records: int, sizes: list[int], tries: int, refresh: bool, start_server: bool,
        charts: bool = True, force: bool = False) -> None:
    cache = Cache(records)
    todo = [s for s in sizes if refresh or not cache.has(s, tries)]
    for s in sizes:
        if s not in todo:
            log.info(f"{records} x {s} cached, skipping")

    if todo:
        with dev_server(start_server):
            for snapshots in todo:
                measure(records, snapshots, tries, cache, force)

    print(write_summary(cache))
    if charts:
        write_charts(cache)

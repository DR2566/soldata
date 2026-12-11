#!/usr/bin/env bash
#
# Benchmark: latency of GET /api/solset/<pid> versus the length of metadata.snapshots.
#
# For every snapshots length in SIZES:
#   1. generate app_data/solset.jsonl (COUNT records, <size> snapshots each)
#   2. reload the solset records with ./refresh_solset.sh
#   3. wait until OpenSearch has indexed all COUNT records
#   4. pick one record and fetch it N_TRIES times in a row
#
# Results:
#   results.csv       one row per fetch  (size,pid_idx,pid,try,ttfb_s,total_s,bytes,http)
#   results_load.csv  one row per size   (size,file_bytes,generate_s,load_s,index_wait_s,indexed)
#   summary.md        written by summarize.py at the end
#   logs/             server.log, refresh_<size>.log
#
# Usage:
#   benchmarks/solset_read/run_benchmark.sh                     # all sizes
#   SIZES="1000" benchmarks/solset_read/run_benchmark.sh        # smoke test, one size
#   NO_SERVER=1 benchmarks/solset_read/run_benchmark.sh         # ./run.sh run is already running
#
# Resumable: a size that already has all its rows in results.csv is skipped.

set -euo pipefail

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
OUT="$ROOT/benchmarks/solset_read"
LOGS="$OUT/logs"

INVENIO="$ROOT/.venv/bin/invenio"
PYTHON="$ROOT/.venv/bin/python"
FIXTURE="$ROOT/app_data/solset.jsonl"

BASE="${BASE:-https://127.0.0.1:5000}"         # Invenio web server
OS_URL="${OS_URL:-http://127.0.0.1:9400}"      # OpenSearch (host port)

COUNT=365                                      # records per size
N_PIDS=1                                       # records measured per size
N_TRIES=5                                      # consecutive fetches per record
read -r -a SIZES <<< "${SIZES:-1000 2000 3000 4000 5000 6000 7000 8000 9000 9999}"

SERVER_TIMEOUT="${SERVER_TIMEOUT:-300}"        # seconds to wait for /ping
INDEX_TIMEOUT="${INDEX_TIMEOUT:-3600}"         # seconds to wait for indexing

RESULTS="$OUT/results.csv"
RESULTS_LOAD="$OUT/results_load.csv"

SERVER_PID=""

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

log()  { echo "→ $*"; }
warn() { echo "  !! $*"; }
die()  { echo "ERROR: $*" >&2; exit 1; }
now()  { date +%s; }

# Run a Python snippet inside the Invenio app context and print the value
# of the lines it prints as "<TAG>=<value>" (everything else is app noise).
invenio_value() {  # <tag> <python code>
  "$INVENIO" shell -c "$2" 2>/dev/null | sed -n "s/^$1=//p"
}

http_code() {  # <url> -> HTTP status, "000" if no answer
  curl -sk -o /dev/null -w '%{http_code}' --max-time 5 "$1" 2>/dev/null || echo "000"
}

# Fetch a URL and print "ttfb,total,bytes,http" (curl timings in seconds).
fetch() {  # <url>
  local out
  out="$(curl -sk -o /dev/null --max-time 600 \
         -w '%{time_starttransfer},%{time_total},%{size_download},%{http_code}' \
         "$1" 2>/dev/null)" || true
  echo "${out:-0,0,0,000}"
}

rows_for_size() {  # <csv> <size> -> number of data rows for that size
  awk -F, -v s="$2" 'NR > 1 && $1 == s' "$1" | wc -l | tr -d ' '
}

is_size_done() {  # <size>
  (( $(rows_for_size "$RESULTS" "$1") >= N_PIDS * N_TRIES ))
}

file_size() {  # <path> -> bytes (macOS and Linux stat)
  stat -f %z "$1" 2>/dev/null || stat -c %s "$1"
}

init_csv() {  # <path> <header>
  [[ -f "$1" ]] || echo "$2" > "$1"
}

# ---------------------------------------------------------------------------
# Server (./run.sh run = flask + celery worker + celery beat)
# ---------------------------------------------------------------------------

start_server() {
  log "starting ./run.sh run (log: $LOGS/server.log)"
  # stdin MUST be closed: a background job that inherits the terminal's stdin
  # gets stopped (SIGTTIN) and the server never comes up.
  ( cd "$ROOT" && exec ./run.sh run ) </dev/null >"$LOGS/server.log" 2>&1 &
  SERVER_PID=$!
}

stop_server() {
  [[ -n "$SERVER_PID" ]] && kill -0 "$SERVER_PID" 2>/dev/null || return 0
  log "stopping ./run.sh run (pid $SERVER_PID)"
  # run.sh execs into invenio-cli, which stops its own children (web server,
  # celery worker, beat) on SIGTERM. They run in their own sessions, so a
  # process-group kill would NOT reach them.
  kill -TERM "$SERVER_PID" 2>/dev/null || true
  for _ in $(seq 1 30); do
    kill -0 "$SERVER_PID" 2>/dev/null || break
    sleep 1
  done
}

wait_for_server() {
  log "waiting for $BASE/ping (max ${SERVER_TIMEOUT}s)"
  local waited
  for (( waited = 0; waited < SERVER_TIMEOUT; waited += 3 )); do
    if [[ -n "$SERVER_PID" ]] && ! kill -0 "$SERVER_PID" 2>/dev/null; then
      tail -20 "$LOGS/server.log"
      die "server process exited early, see $LOGS/server.log"
    fi
    [[ "$(http_code "$BASE/ping")" != "000" ]] && return 0
    sleep 3
  done
  die "server did not come up within ${SERVER_TIMEOUT}s, see $LOGS/server.log"
}

# ---------------------------------------------------------------------------
# OpenSearch and database lookups
# ---------------------------------------------------------------------------

# Prefixed alias of the solset record index, e.g. soldata-solset-metadata-v1.0.0
resolve_index_alias() {
  invenio_value ALIAS '
from oarepo_runtime.proxies import current_runtime
from invenio_search.utils import build_alias_name
print("ALIAS=" + build_alias_name(current_runtime.models["solset"].service.record_cls.index._name))
'
}

index_count() {  # -> number of indexed solset records, -1 on error
  curl -s "$OS_URL/$INDEX_ALIAS/_count" \
    | "$PYTHON" -c 'import json, sys; print(json.load(sys.stdin).get("count", -1))' 2>/dev/null \
    || echo -1
}

# Wait until all COUNT records are indexed; prints the final count.
wait_for_index() {
  local start n
  start=$(now)
  n=$(index_count)
  while (( n != COUNT )) && (( $(now) - start < INDEX_TIMEOUT )); do
    sleep 5
    n=$(index_count)
  done
  echo "$n"
}

# PID of the middle record when ordered by internal id (deterministic choice).
# $$id$$ is a Postgres dollar-quoted string, i.e. 'id', without fighting bash quoting.
pick_pid() {
  invenio_value PID '
from invenio_db import db
rows = [r[0] for r in db.session.execute(db.text("select json->>$$id$$ from solset_metadata order by id"))]
print("PID=" + rows[len(rows) // 2])
'
}

# ---------------------------------------------------------------------------
# One benchmark round
# ---------------------------------------------------------------------------

benchmark_size() {  # <size>
  local size=$1 t0 t1 t2 bytes indexed pid try

  echo "=== snapshots per record: $size ==="

  # 1. generate the fixture
  t0=$(now)
  ( cd "$ROOT/app_data" && "$PYTHON" solset_fixture_generator.py -n "$COUNT" -s "$size" -o solset.jsonl )
  t1=$(now)
  bytes=$(file_size "$FIXTURE")

  # 2. reload the records into the DB (indexing continues in celery)
  ( cd "$ROOT" && SKIP_VERIFY=1 ./refresh_solset.sh ) >"$LOGS/refresh_$size.log" 2>&1 \
    || warn "refresh exited non-zero, see logs/refresh_$size.log"
  t2=$(now)

  # 3. wait for OpenSearch
  indexed=$(wait_for_index)
  echo "$size,$bytes,$((t1 - t0)),$((t2 - t1)),$(($(now) - t2)),$indexed" >> "$RESULTS_LOAD"
  if (( indexed != COUNT )); then
    warn "only $indexed/$COUNT records indexed, skipping measurements"
    return
  fi

  # 4. fetch one record N_TRIES times in a row
  pid=$(pick_pid)
  [[ -n "$pid" ]] || { warn "could not pick a PID"; return; }

  # drop partial rows of this size left by an interrupted run
  awk -F, -v s="$size" 'NR == 1 || $1 != s' "$RESULTS" > "$RESULTS.tmp" && mv "$RESULTS.tmp" "$RESULTS"

  for (( try = 1; try <= N_TRIES; try++ )); do
    echo "$size,0,$pid,$try,$(fetch "$BASE/api/solset/$pid")" >> "$RESULTS"
  done
  echo "  done size $size (record $pid)"
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

main() {
  mkdir -p "$LOGS"
  init_csv "$RESULTS"      "size,pid_idx,pid,try,ttfb_s,total_s,bytes,http"
  init_csv "$RESULTS_LOAD" "size,file_bytes,generate_s,load_s,index_wait_s,indexed"

  local size todo=()
  for size in "${SIZES[@]}"; do
    if is_size_done "$size"; then
      echo "= size $size already done, skipping"
    else
      todo+=("$size")
    fi
  done

  if (( ${#todo[@]} > 0 )); then
    trap stop_server EXIT
    [[ "${NO_SERVER:-0}" == "1" ]] || start_server
    wait_for_server

    INDEX_ALIAS="$(resolve_index_alias)"
    [[ -n "$INDEX_ALIAS" ]] || die "could not resolve the solset index alias"
    log "index alias: $INDEX_ALIAS"

    for size in "${todo[@]}"; do
      benchmark_size "$size"
    done
  fi

  "$PYTHON" "$OUT/summarize.py" "$OUT"
}

main "$@"

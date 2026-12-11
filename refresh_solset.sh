#!/usr/bin/env bash
# Refresh the solset records from app_data/solset.jsonl without a full ./run.sh reset.
# Prerequisites: docker services (postgres, opensearch, redis) are running, and a
# celery worker is running if INVENIO_LAZY_FIXTURES=on.
# Usage: ./refresh_solset.sh [--dry-run]
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
INVENIO=".venv/bin/invenio"
DRY="${1:-}"

echo "→ Deleting existing solset records (DB + OpenSearch)..."
DRY_RUN="$([[ "$DRY" == "--dry-run" ]] && echo 1 || echo 0)" "$INVENIO" shell -c '
import os
from invenio_db import db
from invenio_search import current_search_client
from invenio_search.utils import build_alias_name
from oarepo_runtime.proxies import current_runtime

svc = current_runtime.models["solset"].service
dry = os.environ["DRY_RUN"] == "1"
sql = lambda s: db.session.execute(db.text(s))
n = sql("select count(*) from solset_metadata").scalar()
print(f"found {n} records in DB")
if not dry:
    # all PIDs (solset, recid, oai, ...) pointing at solset records/drafts/parents
    sql("""create temp table _ids on commit drop as
           select id from solset_metadata union all
           select id from solset_draft_metadata union all
           select id from solset_parent_metadata""")
    sql("delete from pidstore_redirect where pid_id in (select id from pidstore_pid where object_uuid in (select id from _ids))")
    sql("delete from pidstore_pid where object_uuid in (select id from _ids)")
    for t in ["solset_parent_record_state", "solset_parents_community",
              "solset_files", "solset_media_files", "solset_draft_files", "solset_draft_media_files",
              "solset_metadata_version", "solset_metadata", "solset_draft_metadata", "solset_parent_metadata"]:
        sql(f"delete from {t}")
    db.session.commit()
    for idx in (svc.record_cls.index._name, svc.draft_cls.index._name):
        current_search_client.delete_by_query(index=build_alias_name(idx), body={"query": {"match_all": {}}},
                                              refresh=True, conflicts="proceed")
    print("deleted")
'

echo "→ Loading fixture app_data/solset.jsonl..."
[[ "$DRY" == "--dry-run" ]] && { echo "(dry run, skipping)"; exit 0; }
"$INVENIO" rdm-records add-to-fixture solset
[[ "${SKIP_VERIFY:-0}" == "1" ]] && exit 0

echo "→ Waiting for indexing and counting..."
sleep 5
curl -sk https://127.0.0.1:5000/api/solset | python3 -c 'import json,sys; print("indexed:", json.load(sys.stdin)["hits"]["total"])'
echo "expected: $(grep -c . app_data/solset.jsonl)"

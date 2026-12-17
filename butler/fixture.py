"""Rebuild the solset records: purge DB + OpenSearch, load the fixture, wait for indexing."""
import time

from butler import log
from butler.app import app_context
from butler.config import FIXTURE, INDEX_TIMEOUT

# Deleted in this order (children first); all rows of these tables belong to solset.
TABLES = [
    "solset_parent_record_state", "solset_parents_community",
    "solset_files", "solset_media_files", "solset_draft_files", "solset_draft_media_files",
    "solset_metadata_version", "solset_metadata", "solset_draft_metadata", "solset_parent_metadata",
]


def fixture_records(path=FIXTURE) -> int:
    """Number of records (lines) in the fixture file."""
    count, last = 0, b"\n"
    with open(path, "rb") as fh:
        while chunk := fh.read(1 << 24):
            count += chunk.count(b"\n")
            last = chunk[-1:]
    return count + (last != b"\n")


def _sql(statement: str):
    from invenio_db import db

    return db.session.execute(db.text(statement))


def _record_index_alias() -> str:
    from invenio_search.utils import build_alias_name
    from oarepo_runtime.proxies import current_runtime

    return build_alias_name(current_runtime.models["solset"].service.record_cls.index._name)


def _index_aliases() -> list[str]:
    from invenio_search.utils import build_alias_name
    from oarepo_runtime.proxies import current_runtime

    svc = current_runtime.models["solset"].service
    return [build_alias_name(i._name) for i in (svc.record_cls.index, svc.draft_cls.index)]


def purge(dry_run: bool = False) -> int:
    """Delete every solset record, draft, PID and index document. Returns the DB record count."""
    from invenio_db import db
    from invenio_search import current_search_client

    with app_context():
        found = _sql("select count(*) from solset_metadata").scalar()
        log.info(f"found {found} records in DB")
        if dry_run:
            return found

        # all PIDs (solset, recid, oai, ...) pointing at solset records/drafts/parents
        _sql("""create temp table _ids on commit drop as
                select id from solset_metadata union all
                select id from solset_draft_metadata union all
                select id from solset_parent_metadata""")
        _sql("delete from pidstore_redirect where pid_id in "
             "(select id from pidstore_pid where object_uuid in (select id from _ids))")
        _sql("delete from pidstore_pid where object_uuid in (select id from _ids)")
        # TRUNCATE, not DELETE: millions of dead rows would be vacuumed during the next load
        _sql("truncate table snapshot restart identity")
        for table in TABLES:
            _sql(f"delete from {table}")
        db.session.commit()

        for alias in _index_aliases():
            current_search_client.delete_by_query(
                index=alias, body={"query": {"match_all": {}}}, refresh=True, conflicts="proceed")
        log.info("deleted")
        return found


def load() -> None:
    """Send the fixture to celery (`invenio rdm-records add-to-fixture solset`)."""
    from invenio_access.permissions import system_identity
    from invenio_rdm_records.fixtures import FixturesEngine

    with app_context():
        FixturesEngine(system_identity).add_to("solset")


def index_count() -> int:
    """Number of solset records currently indexed (-1 if OpenSearch fails)."""
    from invenio_search import current_search_client

    with app_context():
        try:
            return current_search_client.count(index=_record_index_alias())["count"]
        except Exception:
            return -1


def wait_for_index(expected: int, timeout: int = INDEX_TIMEOUT) -> int:
    """Wait until `expected` records are indexed; returns the last seen count."""
    deadline = time.monotonic() + timeout
    count = index_count()
    while count != expected and time.monotonic() < deadline:
        time.sleep(5)
        count = index_count()
    return count


def current_state() -> tuple[int, int | None]:
    """(records in DB, snapshots in a sample record). The sample is the middle record;
    generated records all share one snapshots length. (0, None) when the DB has none."""
    with app_context():
        count = _sql("select count(*) from solset_metadata").scalar()
        if not count:
            return 0, None
        snapshots = _sql(
            "select count(*) from snapshot where record_pid = "
            f"(select json->>'id' from solset_metadata order by id offset {count // 2} limit 1)"
        ).scalar()
        return count, snapshots


def is_loaded(records: int, snapshots: int) -> bool:
    """True if the DB and the search index already hold exactly this fixture shape."""
    try:
        db_records, db_snapshots = current_state()
        return (db_records, db_snapshots) == (records, snapshots) and index_count() == records
    except Exception as exc:  # services down etc.: let the real step report it
        log.warn(f"could not read the current state ({type(exc).__name__}), assuming it differs")
        return False


def middle_pid() -> str:
    """PID of the middle record by internal id (a deterministic choice)."""
    with app_context():
        rows = [r[0] for r in _sql("select json->>'id' from solset_metadata order by id")]
    return rows[len(rows) // 2]


def rebuild(dry_run: bool = False, verify: bool = True, timeout: int = INDEX_TIMEOUT) -> bool:
    """Purge, load the fixture and (optionally) verify the indexed count. True if all is well."""
    log.step("deleting existing solset records (DB + OpenSearch)")
    purge(dry_run)
    if dry_run:
        return True

    expected = fixture_records()
    log.step(f"loading fixture {FIXTURE.name} ({expected} records)")
    load()
    if not verify:
        return True

    log.step("waiting for indexing")
    indexed = wait_for_index(expected, timeout)
    log.info(f"indexed: {indexed}, expected: {expected}")
    if indexed != expected:
        log.warn("indexed count differs (is a celery worker running?)")
    return indexed == expected

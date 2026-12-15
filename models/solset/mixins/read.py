"""``RecordService.read``: keep ``snapshots`` out of published-record reads.

Problem
    ``GET /api/solset/<pid>`` returns the whole record; with thousands of
    snapshots the response is megabytes and its latency grows with their count.

Fix
    Call the original ``read`` and remove ``metadata.snapshots`` from the result.

Attached in ``model.py``: ``PrependMixin("RecordService", NoSnapshotsReadMixin)``
"""

from __future__ import annotations

from ._common import strip_snapshots


class NoSnapshotsReadMixin:
    """Leave snapshots out of single published-record reads."""

    def read(self, identity, id_, expand=False, **kwargs):
        return strip_snapshots(super().read(identity, id_, expand=expand, **kwargs))

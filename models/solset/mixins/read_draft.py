"""``RecordService.read_draft``: keep ``snapshots`` out of draft reads.

Problem
    The deposit edit page (``/solset/uploads/<pid>``) loads the draft with
    ``read_draft`` and embeds the whole record in the page.

Fix
    Call the original ``read_draft`` and remove ``metadata.snapshots``.
    Saving such a draft would wipe the stored snapshots, which is why
    ``update_draft`` (see ``update_draft.py``) merges them back.

Attached in ``model.py``: ``PrependMixin("RecordService", NoSnapshotsReadDraftMixin)``
"""

from __future__ import annotations

from ._common import strip_snapshots


class NoSnapshotsReadDraftMixin:
    """Leave snapshots out of single draft reads."""

    def read_draft(self, identity, id_, expand=False, **kwargs):
        return strip_snapshots(
            super().read_draft(identity, id_, expand=expand, **kwargs)
        )

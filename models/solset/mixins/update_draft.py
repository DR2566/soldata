"""``RecordService.update_draft``: do not lose snapshots on save.

Problem
    ``update_draft`` replaces the draft with the payload. Since ``read_draft``
    no longer returns ``metadata.snapshots``, the form's payload omits them and
    a save would delete the stored snapshots.

Fix
    If the payload has no ``metadata.snapshots``, copy the ones stored in the
    draft into it before the original ``update_draft`` runs. A payload that does
    contain ``snapshots`` (e.g. API clients) is used as is. The returned item
    leaves snapshots out, like ``read_draft``.

Attached in ``model.py``: ``PrependMixin("RecordService", NoSnapshotsUpdateDraftMixin)``
"""

from __future__ import annotations

import copy

from ._common import strip_snapshots


class NoSnapshotsUpdateDraftMixin:
    """Merge stored snapshots into updates that omit them."""

    def update_draft(self, identity, id_, data, *args, **kwargs):
        metadata = data.get("metadata")
        if isinstance(metadata, dict) and "snapshots" not in metadata:
            draft = self.draft_cls.pid.resolve(id_, registered_only=False)
            stored_snapshots = (draft.get("metadata") or {}).get("snapshots")
            if stored_snapshots is not None:
                data = {
                    **data,
                    "metadata": {**metadata, "snapshots": copy.deepcopy(stored_snapshots)},
                }
        return strip_snapshots(
            super().update_draft(identity, id_, data, *args, **kwargs)
        )

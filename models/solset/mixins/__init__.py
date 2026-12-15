"""Customizations that change how the solset model behaves.

One module per patched thing. Each mixin is attached to a generated class in
``model.py`` with ``PrependMixin(<generated class name>, <mixin>)``, so it runs
*before* that class and reaches the original behaviour through ``super()``.

====================  ===================================  ================================
Module                Mixin (attached to)                  What it fixes
====================  ===================================  ================================
``read``              ``NoSnapshotsReadMixin``             published read: no snapshots
                      (RecordService)
``read_draft``        ``NoSnapshotsReadDraftMixin``        draft read (edit page): no
                      (RecordService)                      snapshots
``update_draft``      ``NoSnapshotsUpdateDraftMixin``      stored snapshots are kept when
                      (RecordService)                      the payload omits them
====================  ===================================  ================================

Search is not handled here: the global RDM search ignores per-model ``_source``
settings, so ``model.py`` excludes ``metadata.snapshots`` from the index
``_source`` with ``PatchIndexMapping`` instead (needs the index to be recreated).

Why snapshots are left out: a record can have thousands of snapshots, so the
JSON grows linearly with them. At 9999 snapshots one record is about 2.7 MB and
takes about 320 ms to read warm (see ``benchmarks/solset_read/summary.md``).
"""

from __future__ import annotations

from .read import NoSnapshotsReadMixin
from .read_draft import NoSnapshotsReadDraftMixin
from .update_draft import NoSnapshotsUpdateDraftMixin

__all__ = (
    "NoSnapshotsReadDraftMixin",
    "NoSnapshotsReadMixin",
    "NoSnapshotsUpdateDraftMixin",
)

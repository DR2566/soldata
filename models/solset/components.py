"""Service components of the solset model, attached in ``model.py``."""

from __future__ import annotations

from typing import ClassVar

from invenio_rdm_records.services.components import MetadataComponent
from invenio_records_resources.services.records.components import ServiceComponent
from marshmallow import ValidationError

from common.snapshot.proxies import current_snapshot_service

# The snapshot table does not allow these to be empty.
REQUIRED_FIELDS = ("datetime", "data_url")


class SnapshotsComponent(ServiceComponent):
    """Store snapshots of a new record in the ``snapshot`` table, not on the record.

    ``create`` runs after validation and before the record is saved and indexed,
    in the same unit of work, so the record has no ``metadata.snapshots``.
    Only creation fills the table; updating a record does not touch it.
    """

    # MetadataComponent assigns ``record.metadata``, so it has to run first
    depends_on: ClassVar = [MetadataComponent]

    def create(self, identity, data=None, record=None, errors=None, **kwargs):
        """Move the snapshots from the new record to the snapshot table."""
        snapshots = (data.get("metadata") or {}).get("snapshots")
        self._reject_invalid(snapshots or [], errors or [])
        if snapshots is None:
            return
        current_snapshot_service.create_all(
            identity, record.pid.pid_value, snapshots, uow=self.uow
        )
        # Change the dict in place; assigning ``record.metadata`` is not needed
        record.metadata.pop("snapshots", None)

    def _reject_invalid(self, snapshots, errors):
        """Fail the whole request if any snapshot can not be stored as sent.

        Creating a draft normally drops invalid values and only reports them,
        which would silently lose (parts of) snapshots.
        """
        messages = {
            error["field"]: error["messages"]
            for error in errors
            if error.get("field", "").startswith("metadata.snapshots")
        }
        for index, snapshot in enumerate(snapshots):
            for field in REQUIRED_FIELDS:
                if not snapshot.get(field):
                    messages.setdefault(
                        f"metadata.snapshots.{index}.{field}",
                        ["Missing data for required field."],
                    )
        if messages:
            raise ValidationError(messages)

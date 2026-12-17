"""CRUD operations on snapshots."""

from datetime import UTC, datetime

from invenio_db import db
from invenio_db.uow import unit_of_work
from invenio_pidstore.errors import PIDUnregistered
from invenio_records_resources.services.base import Service
from oarepo_runtime.proxies import current_runtime


class SnapshotService(Service):
    """Snapshot service. Access is delegated to the parent solset record."""

    def _record_pid(self, identity, pid_value, write=False):
        """Resolve the record, check access on it, return its PID string."""
        records = current_runtime.models["solset"].service
        try:
            record = records.record_cls.pid.resolve(pid_value)
            # TODO: check that "edit" matches the workflow rules for published records
            action = "edit" if write else "read"
        except PIDUnregistered:  # only a draft so far
            record = records.draft_cls.pid.resolve(pid_value, registered_only=False)
            action = "update_draft" if write else "read_draft"
        records.require_permission(identity, action, record=record)
        return record.pid.pid_value

    def _get(self, record_pid, id_):
        """Get a snapshot of the given record; raises NoResultFound otherwise."""
        return (
            db.session.query(self.config.model_cls)
            .filter_by(id=id_, record_pid=record_pid)
            .one()
        )

    def _item(self, obj):
        return self.config.result_item_cls(obj, self.config.schema())

    def search(self, identity, pid_value, params):
        """List snapshots of a record, ordered by time."""
        record_pid = self._record_pid(identity, pid_value)
        model = self.config.model_cls
        page = (
            db.session.query(model)
            .filter_by(record_pid=record_pid)
            .order_by(model.datetime, model.id)
            .paginate(
                page=params.get("page", 1),
                per_page=params.get("size", 25),
                error_out=False,
            )
        )
        return self.config.result_list_cls(page, self.config.schema())

    def read(self, identity, pid_value, id_):
        """Read one snapshot."""
        return self._item(self._get(self._record_pid(identity, pid_value), id_))

    @unit_of_work()
    def create(self, identity, pid_value, data, uow=None):
        """Create a snapshot."""
        record_pid = self._record_pid(identity, pid_value, write=True)
        values = self.config.schema().load(data)
        obj = self.config.model_cls(record_pid=record_pid, **values)
        db.session.add(obj)
        db.session.flush()  # assigns obj.id
        return self._item(obj)

    @unit_of_work()
    def create_all(self, identity, record_pid, snapshots, uow=None):
        """Add the snapshots of a record that is being created.

        Internal, without a permission check: the caller has checked that the
        record may be created. ``snapshots`` are already validated by the model.
        """
        db.session.add_all(
            self.config.model_cls(record_pid=record_pid, **self._columns(snapshot))
            for snapshot in snapshots
        )

    def _columns(self, snapshot):
        """Turn a snapshot of the record metadata into column values."""
        time = datetime.fromisoformat(snapshot["datetime"])
        return {
            "datetime": time if time.tzinfo else time.replace(tzinfo=UTC),
            "data_url": snapshot["data_url"],
            "preview_url": snapshot.get("preview_url"),
            "field_of_view": snapshot.get("field_of_view") or {},
        }

    @unit_of_work()
    def update(self, identity, pid_value, id_, data, uow=None):
        """Replace a snapshot."""
        obj = self._get(self._record_pid(identity, pid_value, write=True), id_)
        for key, value in self.config.schema().load(data).items():
            setattr(obj, key, value)
        return self._item(obj)

    @unit_of_work()
    def delete(self, identity, pid_value, id_, uow=None):
        """Delete a snapshot."""
        obj = self._get(self._record_pid(identity, pid_value, write=True), id_)
        db.session.delete(obj)
        return True

"""Snapshot service configuration."""

from invenio_records_resources.services.base import ServiceConfig

from ..models import SnapshotModel
from .results import SnapshotItem, SnapshotList
from .schema import SnapshotSchema


class SnapshotServiceConfig(ServiceConfig):
    """Snapshot service configuration."""

    service_id = "snapshots"
    model_cls = SnapshotModel
    schema = SnapshotSchema
    result_item_cls = SnapshotItem
    result_list_cls = SnapshotList

"""Snapshot resource configuration."""

import marshmallow as ma
from invenio_records_resources.resources import RecordResourceConfig


class SnapshotResourceConfig(RecordResourceConfig):
    """Snapshot resource configuration."""

    blueprint_name = "snapshots"
    url_prefix = "/solset/<pid_value>/snapshots"
    routes = {"list": "", "item": "/<id>"}
    request_view_args = {"pid_value": ma.fields.Str(), "id": ma.fields.Integer()}

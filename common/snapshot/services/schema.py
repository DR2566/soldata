"""Input validation and output shape of a snapshot."""

import marshmallow as ma


class SnapshotSchema(ma.Schema):
    """Snapshot schema."""

    id = ma.fields.Integer(dump_only=True)
    datetime = ma.fields.AwareDateTime(required=True)
    data_url = ma.fields.URL(required=True)
    preview_url = ma.fields.URL(load_default=None, allow_none=True)
    field_of_view = ma.fields.Dict(load_default=dict)

"""Database table of snapshots."""

from invenio_db import db


class SnapshotModel(db.Model, db.Timestamp):
    """One snapshot belonging to a record."""

    __tablename__ = "snapshot"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    record_pid = db.Column(db.String(255), nullable=False, index=True)
    datetime = db.Column(db.UTCDateTime, nullable=False)
    data_url = db.Column(db.Text, nullable=False)
    preview_url = db.Column(db.Text, nullable=True)
    field_of_view = db.Column(db.JSON, nullable=False, default=dict)

"""Proxies to the snapshot objects of the current application."""

from flask import current_app
from werkzeug.local import LocalProxy

current_snapshot_service = LocalProxy(
    lambda: current_app.extensions["soldata-snapshot"].service
)
"""The SnapshotService of the current application; needs an application context."""

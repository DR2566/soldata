"""Helpers shared by the snapshots mixins."""

from __future__ import annotations


def strip_snapshots(result):
    """Remove ``metadata.snapshots`` from the data of a service result item."""
    result.data.get("metadata", {}).pop("snapshots", None)
    return result

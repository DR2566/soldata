"""Objects returned by the snapshot service."""


class SnapshotItem:
    """A single snapshot result."""

    def __init__(self, obj, schema):
        """Wrap a model instance."""
        self._obj = obj
        self._schema = schema

    def to_dict(self):
        """Serialize the snapshot."""
        return self._schema.dump(self._obj)


class SnapshotList:
    """A page of snapshot results."""

    def __init__(self, pagination, schema):
        """Wrap a pagination object."""
        self._page = pagination
        self._schema = schema

    def to_dict(self):
        """Serialize the page."""
        return {
            "hits": {
                "hits": self._schema.dump(self._page.items, many=True),
                "total": self._page.total,
            }
        }

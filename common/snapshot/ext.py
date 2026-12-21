"""Flask extension building the snapshot service and resource."""

from .resources.config import SnapshotResourceConfig
from .resources.resource import SnapshotResource
from .services.config import SnapshotServiceConfig
from .services.service import SnapshotService


class SnapshotExtension:
    """Snapshot extension."""

    def __init__(self, app=None):
        """Initialize the extension."""
        if app:
            self.init_app(app)

    def init_app(self, app):
        """Register the service and resource on the application."""
        self.service = SnapshotService(SnapshotServiceConfig)
        self.resource = SnapshotResource(SnapshotResourceConfig, self.service)
        app.extensions["soldata-snapshot"] = self

"""Snapshot REST resource."""

from flask import g
from flask_resources import Resource, resource_requestctx, response_handler, route
from invenio_records_resources.resources.errors import ErrorHandlersMixin
from invenio_records_resources.resources.records.resource import (
    request_data,
    request_search_args,
    request_view_args,
)


class SnapshotResource(ErrorHandlersMixin, Resource):
    """Snapshot resource."""

    def __init__(self, config, service):
        """Initialize the resource."""
        super().__init__(config)
        self.service = service

    def create_url_rules(self):
        """Create the URL rules."""
        routes = self.config.routes
        return [
            route("GET", routes["list"], self.search),
            route("POST", routes["list"], self.create),
            route("GET", routes["item"], self.read),
            route("PUT", routes["item"], self.update),
            route("DELETE", routes["item"], self.delete),
        ]

    @request_view_args
    @request_search_args
    @response_handler(many=True)
    def search(self):
        """List snapshots."""
        result = self.service.search(
            g.identity,
            resource_requestctx.view_args["pid_value"],
            resource_requestctx.args,
        )
        return result.to_dict(), 200

    @request_view_args
    @request_data
    @response_handler()
    def create(self):
        """Create a snapshot."""
        item = self.service.create(
            g.identity,
            resource_requestctx.view_args["pid_value"],
            resource_requestctx.data or {},
        )
        return item.to_dict(), 201

    @request_view_args
    @response_handler()
    def read(self):
        """Read a snapshot."""
        args = resource_requestctx.view_args
        item = self.service.read(g.identity, args["pid_value"], args["id"])
        return item.to_dict(), 200

    @request_view_args
    @request_data
    @response_handler()
    def update(self):
        """Replace a snapshot."""
        args = resource_requestctx.view_args
        item = self.service.update(
            g.identity,
            args["pid_value"],
            args["id"],
            resource_requestctx.data or {},
        )
        return item.to_dict(), 200

    @request_view_args
    def delete(self):
        """Delete a snapshot."""
        args = resource_requestctx.view_args
        self.service.delete(g.identity, args["pid_value"], args["id"])
        return "", 204

"""Blueprint factory for the REST application."""


def create_api_blueprint(app):
    """Create the snapshot API blueprint."""
    return app.extensions["soldata-snapshot"].resource.as_blueprint()

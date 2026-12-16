"""Lazily created Invenio application, so commands that need no services stay fast."""
from contextlib import contextmanager
from functools import cache


@cache
def get_app():
    from invenio_app.factory import create_app

    return create_app()


@contextmanager
def app_context():
    with get_app().app_context():
        yield

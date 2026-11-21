from __future__ import annotations

from typing import TYPE_CHECKING

from ccmm_invenio.ui.config import CCMMRecordsUIResourceConfig
from ccmm_invenio.ui.resource import CCMMRecordsUIResource
from oarepo_ui.utils import can_view_deposit_page
from flask_menu import current_menu
from invenio_i18n import lazy_gettext as _
from oarepo_ui.overrides import UIComponent
from oarepo_ui.overrides.components import UIComponentImportMode
from oarepo_ui.proxies import current_oarepo_ui

if TYPE_CHECKING:
    from flask import Blueprint, Flask


class SolsetUIResourceConfig(CCMMRecordsUIResourceConfig):
    template_folder = "templates"
    url_prefix = "/solset"
    blueprint_name = "solset_ui"
    model_name = "solset"
    search_component = UIComponent(
        "SolsetResultsListItem",
        "@js/solset/search/ResultsListItem",
        UIComponentImportMode.DEFAULT
    )

    components = [
        *CCMMRecordsUIResourceConfig.components,
    ]

    application_id = "solset"


class SolsetUIResource(CCMMRecordsUIResource):
    pass

def ui_overrides(_app: Flask) -> None:
    """Register UI overrides."""
    ui_resource_config = SolsetUIResourceConfig()

    if (
        current_oarepo_ui is not None
        and ui_resource_config.model
        and ui_resource_config.model.record_json_schema
        and ui_resource_config.search_component
    ):
        current_oarepo_ui.register_result_list_item(
            ui_resource_config.model.record_json_schema, ui_resource_config.search_component
        )


def init_menu(app: Flask) -> None:
    """Initialize menu before first request."""
    ui_resource_config = SolsetUIResourceConfig()

    with app.app_context():
        current_menu.submenu("plus.create_solset").register(
            f"{ui_resource_config.blueprint_name}.deposit_create",
            _("Upload Solset"),
            icon="upload",
            order=1,
            visible_when=can_view_deposit_page,
        )

def finalize_app(app: Flask) -> None:
    """Finalize app."""
    init_menu(app)
    ui_overrides(app)

def create_blueprint(_app: Flask) -> Blueprint:
    """Register blueprint for this resource."""
    blueprint = SolsetUIResource(SolsetUIResourceConfig()).as_blueprint()
    return blueprint

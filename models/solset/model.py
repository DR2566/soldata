"""
A data model for storing solar images at daily granularity
"""
from __future__ import annotations

from oarepo_model.api import model
from oarepo_model.customizations import AddServiceComponent
from oarepo_model.datatypes.registry import from_yaml
from ccmm_invenio.models import ccmm_preset_1_1_0
from oarepo_communities.model.presets import communities_preset
from oarepo_requests.model.presets.requests import requests_preset
from oarepo_workflows.model.presets import workflows_preset

from .components import SnapshotsComponent

# TODO: Consider letting users add an image/icon for the model,
# so that the deposit model selection page is more visually appealing.
solset_model = model(
    "solset",
    version="1.0.0",
    description="A data model for storing solar images at daily granularity",
    presets=[

        ccmm_preset_1_1_0,


        # NRP workflows (configure_workflows in invenio.cfg), oarepo-requests
        # (publish/edit/delete requests) and community membership of records
        workflows_preset,
        requests_preset,
        communities_preset,

    ],
    types=[
        from_yaml("metadata.yaml", __file__)
    ],
    metadata_type="Metadata",
    customizations=[
        # Add your customizations here, such as custom exports and class mixins. 
        # The list of available extensions is at https://github.com/oarepo/oarepo-model.
        # If you do not find a customization that suits your needs or need a
        # help with using customizations, please contact us at support@cesnet.cz and
        # specify the keyword "Invenio repository development" inside the subject or
        # mail body of the request.
        AddServiceComponent(SnapshotsComponent),
    ],
    configuration={
        "ui_blueprint_name": "solset_ui"
    }
)

"""Hydraulik: SFINCS flood models, an EPA SWMM sewer network and their coupling.

The package builds SFINCS models from terrain, land cover and design rainfall,
runs the external SFINCS and SWMM engines and reads their results. The engines
are never bundled: they are found on the user's machine (see ``engines list``).

The public API is exactly ``__all__``: the five functions that drive any command
generically, one function per command, the documents they return and the base
exception (AGI-7.1, AGI-7.2), beside ``check_engines``, the old name of
``list_engines``. Importing the package does no network access, writes
no file and imports no heavy dependency (AGI-7.3).
"""

__version__ = "0.2.0.dev0"

from hydraulik.catalog.dispatch import (
    check_command,
    command_schema,
    list_commands,
    run_command,
    validate_command,
)
from hydraulik.documents import (
    BoundaryDocument,
    CommandListDocument,
    CommandsDocument,
    ConfigDocument,
    CoupleDocument,
    Document,
    EnginesDocument,
    ExportDocument,
    GuideDocument,
    ModelDocument,
    PlanDocument,
    RainDocument,
    ResultsDocument,
    RunDocument,
    SwmmDocument,
    TerrainDocument,
)
from hydraulik.exceptions import HydraulikError
from hydraulik.operations.boundary import build_boundary, read_boundary
from hydraulik.operations.build import build_model
from hydraulik.operations.config import show_config
from hydraulik.operations.couple import couple_model
from hydraulik.operations.engines import check_engines, list_engines
from hydraulik.operations.meta import render_guide
from hydraulik.operations.model import run_model
from hydraulik.operations.rainfall import build_rainfall
from hydraulik.operations.results import export_results, read_results
from hydraulik.operations.swmm import run_network
from hydraulik.operations.terrain import download_terrain

__all__ = [
    "BoundaryDocument",
    "CommandListDocument",
    "CommandsDocument",
    "ConfigDocument",
    "CoupleDocument",
    "Document",
    "EnginesDocument",
    "ExportDocument",
    "GuideDocument",
    "HydraulikError",
    "ModelDocument",
    "PlanDocument",
    "RainDocument",
    "ResultsDocument",
    "RunDocument",
    "SwmmDocument",
    "TerrainDocument",
    "__version__",
    "build_boundary",
    "build_model",
    "build_rainfall",
    "check_command",
    "check_engines",
    "command_schema",
    "couple_model",
    "download_terrain",
    "export_results",
    "list_commands",
    "list_engines",
    "read_boundary",
    "read_results",
    "render_guide",
    "run_command",
    "run_model",
    "run_network",
    "show_config",
    "validate_command",
]

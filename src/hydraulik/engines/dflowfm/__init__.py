"""D-Flow FM: 2D model files, run and results (Koga H0, ADR-0013).

Hydraulik writes D-Flow FM models of DIMRset_2027.01 with MIT libraries (MeshKernel,
HYDROLIB-core, netCDF4; the extra ``dflowfm``), runs the engine it finds (an executable
or a Docker image; never bundled, installed or pulled) and reads the map and the
history of the run. Importing this package loads numpy only; the libraries of the extra
are imported by the functions that need them, so a missing one is
``missing_dependency`` naming the extra.

=============================  ===================================================
Function                       What it does
=============================  ===================================================
:func:`read_domain`            reads the polygon of a domain and its holes from a
                               vector file (extra ``model``)
:func:`read_refinement_zones`  reads polygons with the largest face size in each
                               (:class:`RefinementZone`; extra ``model``)
:func:`write_model`            writes the MDU, the mesh, the boundaries, the meteo
                               and the stations of a :class:`DflowfmInputs`
:func:`run_model`              runs ``dflowfm --autostartstop`` and checks that the
                               run reached TStop
:func:`read_results`           reads the maxima per face and the series of the
                               stations
=============================  ===================================================
"""

from hydraulik.engines.dflowfm.domain import (
    RefinementZone,
    read_domain,
    read_refinement_zones,
)
from hydraulik.engines.dflowfm.forcing import MeteoField
from hydraulik.engines.dflowfm.mesh import MeshSummary
from hydraulik.engines.dflowfm.model import DflowfmInputs, WrittenModel, write_model
from hydraulik.engines.dflowfm.results import (
    DflowfmResults,
    StationSeries,
    read_results,
)
from hydraulik.engines.dflowfm.run import DflowfmRunInfo, run_model

__all__ = [
    "DflowfmInputs",
    "DflowfmResults",
    "DflowfmRunInfo",
    "MeshSummary",
    "MeteoField",
    "RefinementZone",
    "StationSeries",
    "WrittenModel",
    "read_domain",
    "read_refinement_zones",
    "read_results",
    "run_model",
    "write_model",
]

"""The boundaries of a model: the contract ``hydraulik-boundary/1`` (ADR-0013).

:mod:`hydraulik.boundary.model` holds a boundary in memory, :mod:`.netcdf` reads and
writes the NetCDF file of the contract and :mod:`.adapters` makes one from the files
of Hydrolog, Obserwator and Oceanolog. The engines' writers take a
:class:`~hydraulik.boundary.model.BoundarySet`, never a producer's file. The contract
is described in ``docs/BOUNDARY.md``.
"""

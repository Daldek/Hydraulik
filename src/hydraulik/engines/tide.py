"""Delft3D's table of tidal constituents, shared by SFINCS and D-Flow FM.

Both engines compute an astronomic tide from Delft3D's internal component base: SFINCS
from the ``bca`` file, D-Flow FM from the ``astronomic`` blocks of a ``.bc`` file. A
constituent is known only by a name of that table, so the engine writers map the names
of a harmonic analysis to it and refuse a name it does not have, never drop one
silently (ADR-0013). The table is the list of names of ``kompbs`` in Delft3D's
``astro.f90``, read in the copy that SFINCS v2.4.1 builds
(``source/third_party_open/Delft3D/astro.f90``); the names are facts, the code here is
Hydraulik's own.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import Final

from hydraulik.exceptions import UnsupportedError

__all__ = ["ALIASES", "DELFT3D_CONSTITUENTS", "delft3d_name", "delft3d_names"]

DELFT3D_CONSTITUENTS: Final[frozenset[str]] = frozenset(
    (
        "SA", "SSA", "MSM", "MM", "MSF", "MS0", "MF", "KO0", "MK0", "SNU", "SN", "MSTM",
        "MFM", "2SM", "MSQM", "MQM", "2SMN", "2OK1", "2Q1", "NJ1", "SIGMA1", "MUK1",
        "NUJ1", "Q1", "NK1", "RO1", "NUK1", "O1", "TAU1", "MP1", "M1B", "M1C", "M1A",
        "M1", "NO1", "CHI1", "LP1", "PI1", "TK1", "P1", "SK1", "S1", "K1", "MO1", "SP1",
        "PSI1", "RP1", "FI1", "KP1", "THETA1", "LABDAO1", "J1", "MQ1", "2PO1", "SO1",
        "OO1", "2KO1", "UPSILON1", "KQ1", "2MN2S2", "3MKS2", "2NS2", "3MS2", "OQ2",
        "MNK2", "EPSILON2", "MNS2", "2ML2S2", "MNUS2", "MNK2S2", "2MS2K2", "O2", "NLK2",
        "2MK2", "2N2", "MU2", "2MS2", "SNK2", "NA2", "N2", "KQ2", "NB2", "NU2", "3MSN2",
        "2KN2S2", "OP2", "MSK2", "GAMMA2", "ALFA2", "MPS2", "MA2", "M2", "KO2", "MSP2",
        "MB2", "DELTA2", "MKS2", "M2(KS)2", "2SN(MK)2", "LABDA2", "SNM2", "2MN2", "L2",
        "L2A", "L2B", "2SK2", "T2", "S2", "KP2", "R2", "K2", "MSNU2", "MSN2", "ZETA2",
        "ETA2", "KJ2", "MKN2", "2KM(SN)2", "2SM2", "SKM2", "2MS2N2", "2SNU2", "2SN2",
        "SKN2", "MQ3", "NO3", "MO3", "2MK3", "2MP3", "M3", "NK3", "SO3", "MP3", "MK3",
        "SP3", "2MQ3", "SK3", "2SO3", "K3", "4MS4", "2MNS4", "3MK4", "MNLK4", "3MS4",
        "MSNK4", "MN4", "MNU4", "2MLS4", "2MSK4", "M4", "2MKS4", "SN4", "3MN4", "2SMK4",
        "MS4", "MK4", "2SNM4", "2MSN4", "SL4", "S4", "SK4", "2SMN4", "3SM4", "2SKM4",
        "MNO5", "3MK5", "3MP5", "M5", "MNK5", "2MP5", "MSO5", "3MO5", "MSK5", "3KM5",
        "2(MN)S6", "3MNS6", "4MK6", "2NM6", "4MS6", "2MSNK6", "2MN6", "2MNU6", "3MSK6",
        "M6", "MSN6", "MNK6", "4MN6", "MKNU6", "2(MS)K6", "2MS6", "2MK6", "2SN6",
        "3MSN6", "MKL6", "2SM6", "MSK6", "S6", "2MNO7", "2NMK7", "M7", "2MSO7", "MSKO7",
        "2(MN)8", "3MN8", "3MNKS8", "M8", "2MSN8", "2MNK8", "3MS8", "3MK8", "2SNM8",
        "MSNK8", "2(MS)8", "2MSK8", "3SM8", "2SMK8", "S8", "2(MN)K9", "3MNK9", "4MK9",
        "3MSK9", "4MN10", "M10", "3MSN10", "4MS10", "2(MS)N10", "2MNSK10", "3M2S10",
        "4MSK11", "M12", "4MSN12", "5MS12", "3MNKS12", "4M2S12", "N4",
    )
)  # fmt: skip
"""The 235 constituents of Delft3D's component base, by their names in the table."""

ALIASES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "SIG1": "SIGMA1",
        "RHO1": "RO1",
        "PHI1": "FI1",
        "THE1": "THETA1",
        "UPS1": "UPSILON1",
        "EPS2": "EPSILON2",
        "LDA2": "LABDA2",
        "GAM2": "GAMMA2",
        "ALP2": "ALFA2",
        "DEL2": "DELTA2",
    }
)
"""UTide's names (which Oceanolog's analyses use) whose Delft3D name differs."""


def delft3d_name(name: str) -> str | None:
    """Return Delft3D's name of a constituent, or ``None`` when the table lacks it.

    Parameters
    ----------
    name : str
        The name as an analysis gives it (UTide's ``SIG1`` or Delft3D's ``SIGMA1``);
        case and surrounding blanks do not matter.

    Returns
    -------
    str or None
        The name of :data:`DELFT3D_CONSTITUENTS`.

    Examples
    --------
    >>> delft3d_name("m2"), delft3d_name("SIG1"), delft3d_name("2MK5")
    ('M2', 'SIGMA1', None)
    """
    key = name.strip().upper()
    key = ALIASES.get(key, key)
    return key if key in DELFT3D_CONSTITUENTS else None


def delft3d_names(names: Sequence[str], *, engine: str) -> tuple[str, ...]:
    """Map the constituents of an analysis to Delft3D's names, refusing unknown ones.

    Parameters
    ----------
    names : sequence of str
        The constituents, in their order.
    engine : str
        The engine whose file is written, for the message (``SFINCS``, ``D-Flow FM``).

    Returns
    -------
    tuple of str
        Delft3D's names, in the same order.

    Raises
    ------
    UnsupportedError
        If a name is not in Delft3D's table (reason ``constituent_unsupported``) or
        two names are the same constituent (``duplicate_constituent``); every unknown
        name is listed at once.
    """
    mapped = [delft3d_name(name) for name in names]
    unknown = [name for name, known in zip(names, mapped, strict=True) if known is None]
    if unknown:
        raise UnsupportedError(
            f"{engine} has no tidal constituent {', '.join(unknown)} in Delft3D's "
            "table of 235 constituents",
            details={"constituents": unknown},
            hint="Leave them out of the boundary (`boundary build --constituents` "
            "names the ones to keep).",
            reason="constituent_unsupported",
        )
    known = [name for name in mapped if name is not None]
    twice = sorted({name for name in known if known.count(name) > 1})
    if twice:
        raise UnsupportedError(
            f"two constituents of the analysis are Delft3D's {', '.join(twice)}",
            details={"constituents": twice},
            reason="duplicate_constituent",
        )
    return tuple(known)

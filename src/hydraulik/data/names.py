"""The systems of heights by their key (Nogat DAT-5.2)."""

from __future__ import annotations

from typing import Final

__all__ = ["height_system"]

_OLD_NAMES: Final = {
    "PL-EVRF2007-NH": "EPSG:9651",
    "EVRF2007": "EPSG:9651",
    "PL-KRON86-NH": "EPSG:9650",
    "KRON86": "EPSG:9650",
    "Kronsztad86": "EPSG:9650",
    "Bpv": "EPSG:8357",
    "DHHN2016": "EPSG:7837",
    "RH2000": "EPSG:5613",
    "N2000": "EPSG:3900",
    "N60": "EPSG:5717",
    "EH2000": "EPSG:9663",
    "LAS07": "EPSG:9666",
    "DVR90": "EPSG:5799",
    "BSCD2000(DHHN2016)": "BSCD2000",
    "BSCD2000(DVR90)": "BSCD2000",
    "BSCD2000(EH2000)": "BSCD2000",
    "BSCD2000(N2000)": "BSCD2000",
    "BSCD2000(PL-EVRF2007-NH)": "BSCD2000",
    "BSCD2000(RH2000)": "BSCD2000",
}
"""The names that a key of DAT-5.2 replaces."""


def height_system(name: str) -> str:
    """Return the key of a system of heights from its key or an old name (DAT-5.2).

    Parameters
    ----------
    name : str
        ``EPSG:9651``, or a name it replaces.

    Returns
    -------
    str
        The key; a name the table of DAT-5.2 does not hold, as it was given.

    Examples
    --------
    >>> height_system("PL-EVRF2007-NH"), height_system("EPSG:9651")
    ('EPSG:9651', 'EPSG:9651')
    """
    return _OLD_NAMES.get(name.strip(), name.strip())

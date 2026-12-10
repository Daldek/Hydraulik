import pytest

from hydraulik.engines.tide import (
    ALIASES,
    DELFT3D_CONSTITUENTS,
    delft3d_names,
)
from hydraulik.exceptions import UnsupportedError


def test_utide_names_map_to_the_names_of_delft3d_table() -> None:
    names = delft3d_names(["m2", " S2 ", "SIG1", "EPS2", "LDA2"], engine="SFINCS")

    assert names == ("M2", "S2", "SIGMA1", "EPSILON2", "LABDA2")
    assert set(ALIASES.values()) <= DELFT3D_CONSTITUENTS
    assert not set(ALIASES) & DELFT3D_CONSTITUENTS


def test_every_unknown_constituent_is_refused_at_once() -> None:
    with pytest.raises(UnsupportedError) as caught:
        delft3d_names(["M2", "2MK5", "ALP1", "K1"], engine="D-Flow FM")

    assert caught.value.code == "unsupported"
    assert caught.value.details["reason"] == "constituent_unsupported"
    assert caught.value.details["constituents"] == ["2MK5", "ALP1"]


def test_two_names_of_one_constituent_are_refused() -> None:
    with pytest.raises(UnsupportedError) as caught:
        delft3d_names(["SIG1", "SIGMA1"], engine="SFINCS")

    assert caught.value.details["reason"] == "duplicate_constituent"

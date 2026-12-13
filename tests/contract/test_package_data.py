"""Package data is read from the installed package, not from the checkout (DEV-5.4)."""

from importlib import resources


def test_agent_templates_ship_inside_the_package() -> None:
    folder = resources.files("hydraulik").joinpath("_data", "agents")

    for name in ("agents.md", "llms.md", "block.md"):
        assert folder.joinpath(name).read_text(encoding="utf-8").strip()


def test_domain_schemas_ship_inside_the_package() -> None:
    folder = resources.files("hydraulik").joinpath("schemas")

    assert any(item.name.endswith(".schema.json") for item in folder.iterdir())


def test_the_dflowfm_recipe_ships_inside_the_package_where_the_hint_points() -> None:
    from hydraulik.engines.detect import dflowfm_recipe_dir

    folder = resources.files("hydraulik").joinpath("_data", "dflowfm")

    assert str(folder) == str(dflowfm_recipe_dir())
    for name in ("Dockerfile", "build-dflowfm.sh", "NOTES.txt"):
        assert folder.joinpath(name).read_text(encoding="utf-8").strip()


def test_the_sfincs_recipe_ships_inside_the_package_where_the_hint_points() -> None:
    from hydraulik.engines.detect import sfincs_recipe_dir

    folder = resources.files("hydraulik").joinpath("_data", "sfincs")

    assert str(folder) == str(sfincs_recipe_dir())
    for name in ("build-sfincs.sh", "NOTES.txt"):
        assert folder.joinpath(name).read_text(encoding="utf-8").strip()

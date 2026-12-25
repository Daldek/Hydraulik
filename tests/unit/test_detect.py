"""Finding the engines: settings, PATH, the SFINCS build, Docker and pyswmm."""

import importlib.metadata
import importlib.util
import shlex
import sys
from pathlib import Path

import pytest

from hydraulik._install import install_command
from hydraulik.engines import detect
from hydraulik.settings import Settings, load_settings

posix_only = pytest.mark.skipif(
    sys.platform == "win32", reason="the fake programs are scripts with a shebang"
)


def _settings(tmp_path: Path, **overrides: object) -> Settings:
    return load_settings(overrides, environ={}, config_file=tmp_path / "none.toml")


def _script(path: Path, body: str) -> str:
    path.write_text(f"#!{sys.executable}\n{body}\n", encoding="utf-8")
    path.chmod(0o755)
    return str(path)


_LIBRARY = "libsfincs.dylib" if sys.platform == "darwin" else "libsfincs.so"
"""The SFINCS library that ``make install`` puts in ``<prefix>/lib``."""
_ROOTLESS = ["name=seccomp,profile=builtin", "name=rootless", "name=cgroupns"]
"""The security options that ``docker info`` lists for a rootless daemon."""
_ROOTFUL = ["name=apparmor", "name=seccomp,profile=builtin", "name=cgroupns"]


def _build(prefix: Path, *, library: bool = True) -> str:
    """Lay out a SFINCS build as ``make install`` does; return its executable."""
    (prefix / "bin").mkdir(parents=True)
    exe = _script(prefix / "bin" / "sfincs", 'print("Build-Revision: $Rev: v2.4.1")')
    if library:
        (prefix / "lib").mkdir()
        (prefix / "lib" / _LIBRARY).write_bytes(b"")
    return exe


@posix_only
def test_sfincs_executable_from_the_setting_reports_the_banner_version(
    tmp_path: Path,
) -> None:
    exe = _script(tmp_path / "sfincs", 'print("Build-Revision: $Rev: v9.9.9 Fake")')

    status, install = detect.detect_sfincs(_settings(tmp_path, **{"sfincs.exe": exe}))

    assert (status.found, status.via, status.version) == (
        True,
        "setting",
        "v9.9.9 Fake",
    )
    assert install is not None and install.command == (exe,)
    assert install.version == "v9.9.9 Fake"


@posix_only
def test_sfincs_on_path_is_found_when_no_setting_names_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _script(tmp_path / "sfincs", 'print("Build-Revision: $Rev: v1.2.3")')
    monkeypatch.setenv("PATH", str(tmp_path))

    status, install = detect.detect_sfincs(_settings(tmp_path))

    assert (status.found, status.via, status.version) == (True, "path", "v1.2.3")
    assert install is not None


def test_a_setting_that_names_a_missing_file_is_not_replaced_by_another(
    tmp_path: Path,
) -> None:
    status, install = detect.detect_sfincs(
        _settings(tmp_path, **{"sfincs.exe": str(tmp_path / "gone")})
    )

    assert not status.found and install is None
    assert "does not exist" in status.detail
    assert status.hint is not None and "HYDRAULIK_SFINCS_EXE" in status.hint


def test_without_an_executable_the_hint_is_the_recipe_and_nothing_else(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))

    status, install = detect.detect_sfincs(_settings(tmp_path))

    assert not status.found and install is None
    assert status.hint is not None
    script = str(detect.sfincs_recipe_dir() / "build-sfincs.sh")
    assert f"bash {shlex.quote(script)} --prefix DIR" in status.hint
    assert "HYDRAULIK_SFINCS_EXE to DIR/bin/sfincs" in status.hint
    rest = status.hint.replace(script, "").lower()
    for elsewhere in ("docker", "image", "pull", "download", "http"):
        assert elsewhere not in rest


@posix_only
def test_an_image_in_the_local_docker_never_stands_in_for_sfincs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls = tmp_path / "calls.txt"
    docker = _script(
        tmp_path / "docker",
        "import sys\n"
        f"open({str(calls)!r}, 'a').write(' '.join(sys.argv[1:]) + '\\n')\n"
        "sys.exit(0)",
    )
    monkeypatch.setenv("PATH", str(tmp_path))

    status, install = detect.detect_sfincs(
        _settings(tmp_path, **{"docker.exe": docker})
    )

    assert not status.found and install is None
    assert not calls.exists()


@posix_only
def test_the_library_is_found_beside_the_executable_of_the_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exe = _build(tmp_path / "sfincs-v2.4.1")
    library = str((tmp_path / "sfincs-v2.4.1" / "lib" / _LIBRARY).resolve())
    links = tmp_path / "links"
    links.mkdir()
    (links / "sfincs").symlink_to(exe)
    monkeypatch.setenv("PATH", str(links))

    from_setting = detect.detect_sfincs_library(
        _settings(tmp_path, **{"sfincs.exe": exe})
    )
    through_link = detect.detect_sfincs_library(_settings(tmp_path))

    for status in (from_setting, through_link):
        assert (status.found, status.via, status.location) == (
            True,
            "executable",
            library,
        )
        assert "qext unit m3s" in status.detail


@posix_only
def test_the_library_setting_wins_and_a_missing_file_is_not_replaced(
    tmp_path: Path,
) -> None:
    exe = _build(tmp_path / "sfincs")
    own = tmp_path / "elsewhere" / _LIBRARY
    own.parent.mkdir()
    own.write_bytes(b"")

    named = detect.detect_sfincs_library(
        _settings(tmp_path, **{"sfincs.exe": exe, "sfincs.library": str(own)})
    )
    missing = detect.detect_sfincs_library(
        _settings(tmp_path, **{"sfincs.exe": exe, "sfincs.library": str(own) + ".gone"})
    )

    assert (named.found, named.via) == (True, "setting")
    assert named.location == str(own.resolve())
    assert not missing.found and "does not exist" in missing.detail


@posix_only
def test_a_build_without_the_library_names_the_recipe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exe = _build(tmp_path / "sfincs", library=False)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))

    without = detect.detect_sfincs_library(_settings(tmp_path, **{"sfincs.exe": exe}))
    nothing = detect.detect_sfincs_library(_settings(tmp_path))

    assert not without.found and exe in without.detail
    assert not nothing.found
    for status in (without, nothing):
        assert status.hint is not None
        assert str(detect.sfincs_recipe_dir() / "build-sfincs.sh") in status.hint
        assert "HYDRAULIK_SFINCS_QEXT_UNIT=ms" in status.hint


def test_swmm_is_found_when_pyswmm_is_installed() -> None:
    pytest.importorskip("pyswmm")

    status = detect.detect_swmm()

    assert status.found and status.via == "python"
    assert status.version == importlib.metadata.version("pyswmm")


def test_swmm_missing_names_the_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(importlib.util, "find_spec", lambda name: None)

    status = detect.detect_swmm()

    assert not status.found
    assert status.hint == f"Install it: {install_command('swmm')}"


def _fake_kartograf(folder: Path) -> str:
    """A ``kartograf`` script that runs the fake program of the tests."""
    from ..fake_kartograf import PROGRAM

    body = f"import runpy; runpy.run_path({str(PROGRAM)!r}, run_name='__main__')"
    return _script(folder / "kartograf", body)


@posix_only
def test_a_kartograf_that_writes_plain_files_is_found_with_its_command(
    tmp_path: Path,
) -> None:
    exe = _fake_kartograf(tmp_path)

    status, command = detect.find_kartograf(
        _settings(tmp_path, **{"kartograf.exe": exe})
    )

    assert (status.found, status.via, status.version) == (
        True,
        "setting",
        "kartograf 9.9.9-fake",
    )
    assert command == (exe,)
    assert "plain files" in status.detail
    assert detect.detect_kartograf(_settings(tmp_path, **{"kartograf.exe": exe})).found


@posix_only
def test_a_kartograf_whose_output_dir_is_a_store_root_is_found_but_not_usable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exe = _fake_kartograf(tmp_path)
    monkeypatch.setenv("FAKE_KARTOGRAF", '{"plain": false}')

    status, command = detect.find_kartograf(
        _settings(tmp_path, **{"kartograf.exe": exe})
    )

    assert command is None and not status.found
    assert (status.via, status.location) == ("setting", exe)
    assert status.version == "kartograf 9.9.9-fake"
    assert "versioned store" in status.detail
    assert status.hint is not None and "data-output convention" in status.hint


@posix_only
def test_a_kartograf_that_does_not_describe_its_commands_is_not_usable(
    tmp_path: Path,
) -> None:
    exe = _script(tmp_path / "kartograf", 'print("kartograf 0.1.0")')

    status, command = detect.find_kartograf(
        _settings(tmp_path, **{"kartograf.exe": exe})
    )

    assert command is None and not status.found and status.version == "kartograf 0.1.0"
    assert "kartograf-result/1" in status.detail or "commands schema" in status.detail


def test_kartograf_missing_is_reported(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("PATH", str(tmp_path))

    status = detect.detect_kartograf(_settings(tmp_path))

    assert not status.found and status.hint is not None


_PINNED_BANNER = (
    "Deltares, D-Flow FM Version 1.2.184.c77c3eb1dde3970919f759cb6e48fbcf60843239, "
    "Dec 10 2026, 14:03:12\nSource: DIMRset_2027.01\nCompiled with Intel ifort\n"
)


def _fake_dflowfm(folder: Path, banner: str) -> str:
    """A ``dflowfm`` that prints ``banner`` for ``--version`` and fails otherwise."""
    folder.mkdir(parents=True, exist_ok=True)
    body = (
        "import sys\n"
        "if sys.argv[1:] != ['--version']:\n"
        "    sys.exit(9)\n"
        f"sys.stdout.write({banner!r})\n"
    )
    return _script(folder / "dflowfm", body)


def _fake_docker(
    folder: Path, labels: dict[str, str] | None, info: list[str] | None = None
) -> tuple[str, Path]:
    """A ``docker`` that records its calls and has one image when ``labels`` is set.

    ``docker info`` prints the security options ``info``, or fails when it is None.
    """
    calls = folder / "docker-calls.txt"
    body = (
        "import json, sys\n"
        f"with open({str(calls)!r}, 'a', encoding='utf-8') as log:\n"
        "    log.write(' '.join(sys.argv[1:]) + '\\n')\n"
        f"labels = {labels!r}\n"
        f"info = {info!r}\n"
        "if sys.argv[1:2] == ['info'] and info is not None:\n"
        "    print(json.dumps(info))\n"
        "    sys.exit(0)\n"
        "if sys.argv[1:3] != ['image', 'inspect'] or labels is None:\n"
        "    sys.stderr.write('Error: No such image: ' + sys.argv[-1])\n"
        "    sys.exit(1)\n"
        "print(json.dumps(labels))\n"
    )
    return _script(folder / "docker", body), calls


@posix_only
def test_dflowfm_from_the_setting_of_the_pinned_release_needs_no_hint(
    tmp_path: Path,
) -> None:
    exe = _fake_dflowfm(tmp_path / "bin", _PINNED_BANNER)

    status, install = detect.detect_dflowfm(_settings(tmp_path, **{"dflowfm.exe": exe}))

    assert (status.name, status.found, status.via, status.version, status.hint) == (
        "d-flow-fm",
        True,
        "setting",
        detect.DFLOWFM_RELEASE,
        None,
    )
    assert install == detect.DflowfmInstall(
        "exe",
        (exe,),
        None,
        f"1.2.184.{detect.DFLOWFM_COMMIT}",
        detect.DFLOWFM_RELEASE,
    )


@posix_only
def test_dflowfm_on_path_is_found_when_no_setting_names_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    exe = _fake_dflowfm(tmp_path / "bin", _PINNED_BANNER)
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))

    status, install = detect.detect_dflowfm(_settings(tmp_path))

    assert (status.found, status.via, status.location) == (True, "path", exe)
    assert install is not None and install.source == detect.DFLOWFM_RELEASE


@posix_only
def test_dflowfm_of_another_release_is_found_with_a_hint(tmp_path: Path) -> None:
    banner = _PINNED_BANNER.replace("DIMRset_2027.01", "DIMRset_2026.02")
    exe = _fake_dflowfm(tmp_path / "bin", banner)

    status, install = detect.detect_dflowfm(_settings(tmp_path, **{"dflowfm.exe": exe}))

    assert status.found and status.version == "DIMRset_2026.02"
    assert "not the pinned release DIMRset_2027.01" in status.detail
    assert status.hint is not None and "build-dflowfm.sh" in status.hint
    assert install is not None and install.source == "DIMRset_2026.02"


@posix_only
def test_dflowfm_that_names_no_release_is_found_with_a_hint(tmp_path: Path) -> None:
    banner = _PINNED_BANNER.replace("Source: DIMRset_2027.01", "Source: Unknown")
    exe = _fake_dflowfm(tmp_path / "bin", banner)

    status, install = detect.detect_dflowfm(_settings(tmp_path, **{"dflowfm.exe": exe}))

    assert status.found and status.version == f"1.2.184.{detect.DFLOWFM_COMMIT}"
    assert "release unknown" in status.detail and status.hint is not None
    assert install is not None and install.source is None


@posix_only
def test_a_dflowfm_image_is_read_from_its_labels_without_being_pulled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker, calls = _fake_docker(
        tmp_path, {"nl.deltares.delft3d.tag": "DIMRset_2027.01"}, _ROOTFUL
    )
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))

    status, install = detect.detect_dflowfm(
        _settings(tmp_path, **{"docker.exe": docker})
    )

    assert (status.found, status.via, status.version, status.hint) == (
        True,
        "docker",
        "DIMRset_2027.01",
        None,
    )
    assert install == detect.DflowfmInstall(
        "docker",
        (docker,),
        "hydraulik/dflowfm:dimrset_2027.01",
        None,
        "DIMRset_2027.01",
        rootless=False,
    )
    assert [line.split()[:2] for line in calls.read_text().splitlines()] == [
        ["image", "inspect"],
        ["info", "--format"],
    ]


@posix_only
def test_a_dflowfm_image_of_a_rootless_docker_is_recorded_as_rootless(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker, _ = _fake_docker(
        tmp_path, {"nl.deltares.delft3d.tag": "DIMRset_2027.01"}, _ROOTLESS
    )
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))

    status, install = detect.detect_dflowfm(
        _settings(tmp_path, **{"docker.exe": docker})
    )

    assert install is not None and install.rootless
    assert status.detail.startswith("image present in the local rootless Docker")
    assert status.hint is None


@posix_only
def test_a_dflowfm_image_of_another_release_is_found_with_a_hint(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker, _ = _fake_docker(tmp_path, {"org.opencontainers.image.version": "v9"})
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))

    status, _install = detect.detect_dflowfm(
        _settings(tmp_path, **{"docker.exe": docker, "dflowfm.image": "mine:v9"})
    )

    assert status.found and status.version == "v9" and status.location == "mine:v9"
    assert status.hint is not None and "--image mine:v9" in status.hint


@posix_only
def test_an_absent_dflowfm_image_is_not_found_and_the_hint_names_the_recipe(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    docker, calls = _fake_docker(tmp_path, None)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))

    status, install = detect.detect_dflowfm(
        _settings(tmp_path, **{"docker.exe": docker})
    )

    assert not status.found and install is None
    assert "No such image" in status.detail
    script = detect.dflowfm_recipe_dir() / "build-dflowfm.sh"
    assert status.hint is not None and f"bash {script} (" in status.hint
    for words in ("--check", "HYDRAULIK_DFLOWFM_EXE", "never installs or pulls"):
        assert words in status.hint
    assert "pull" not in calls.read_text()


def test_a_dflowfm_setting_that_names_a_missing_file_is_not_replaced_by_another(
    tmp_path: Path,
) -> None:
    status, install = detect.detect_dflowfm(
        _settings(tmp_path, **{"dflowfm.exe": str(tmp_path / "gone")})
    )

    assert not status.found and install is None
    assert "does not exist" in status.detail
    assert status.hint is not None and "HYDRAULIK_DFLOWFM_EXE" in status.hint

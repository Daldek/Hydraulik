# ADR-0019: SFINCS is only the user's own build from the GPL source, made with a recipe Hydraulik ships; no image, no downloaded binary

- Status: accepted (decided 2026-12-13: Hydraulik works only with SFINCS compiled from the
  source, never with a ready-made image); amended 2026-12-22 (Erratum 1): a
  container image built by a recipe from the GPL sources is allowed, built at the
  first rented computation and never before, with the GPL sources offered with
  any image given to others; amends
  [ADR-0003](0003-engines-are-found-not-bundled.md) (the SFINCS image, its default and the download in the hint) and the
  comparison with SFINCS in [ADR-0015](0015-dflowfm-engine-and-recipe.md)
- Date: 2026-12-13
- Requirements: [ADR-0003](0003-engines-are-found-not-bundled.md), [ADR-0005](0005-coupler.md), [ADR-0015](0015-dflowfm-engine-and-recipe.md), ECO-041, DEV-13.5, ECO-020

## Context

[ADR-0003](0003-engines-are-found-not-bundled.md) looked for SFINCS in three places: `sfincs.exe`, `sfincs` on `PATH`, then the
Docker image `sfincs.image` (default `deltares/sfincs-cpu:sfincs-v2.4.1`), and its hint sent
the user to download Deltares' executable (`download.deltares.nl/sfincs`) or to `docker
pull` the image. Those executables and images are Deltares Freeware (no distribution, no
modification), while the source is GPL-3.0, and the image has no shared library, so the
coupling ([ADR-0005](0005-coupler.md)) always needed a build of the user's own. On 2026-12-13 it was
decided that Hydraulik works only with SFINCS compiled from the source, never with a
ready-made image or binary of Deltares or anyone else.

A native build of v2.4.1 (commit `850d3535123ef46a10bd48c8021b58b91e0b3daa`) with
netCDF-Fortran 4.6.1, OpenMP, `--disable-openacc` and `--enable-shared` was made on this
machine on 2026-12-10 and runs the live tests; `make install` puts the executable in
`<prefix>/bin` and `libsfincs.so` in `<prefix>/lib`. D-Flow FM is not concerned: its image
is the one the user compiles from the Delft3D source with Hydraulik's recipe ([ADR-0015](0015-dflowfm-engine-and-recipe.md)),
not a ready-made one.

## Options considered

| Option | Verdict |
|---|---|
| A. Find only an executable (the setting, then `PATH`) and the library beside it; ship a native build recipe (Hydraulik's MIT script, no binaries) that the user runs; no image and no download in any hint | Chosen |
| B. Keep an image, but only one the user built (`sfincs.image` without a default) | Rejected: images are dropped; an image does not say who built it, and it still has no library |
| C. Recognise and refuse Deltares' binaries by their banner or checksum | Rejected: a binary does not say who built it; the documentation and the hint lead to the recipe instead |
| D. Build SFINCS from Hydraulik, on install or on first use | Rejected: [ADR-0003](0003-engines-are-found-not-bundled.md); a compiler toolchain and minutes of a build the user did not start |

## Decision

Option A (`hydraulik.engines.detect`: `detect_sfincs`, `detect_sfincs_library`,
`sfincs_recipe_dir`):

- **Order.** `sfincs.exe` (`HYDRAULIK_SFINCS_EXE`; a setting that names a missing file is
  reported and never replaced by another), then `sfincs` on `PATH`. Nothing else: the
  setting `sfincs.image` (`HYDRAULIK_SFINCS_IMAGE`) and its default are gone, Docker is
  never asked about SFINCS, and `model run` starts the executable itself; the `kind` of
  `hydraulik-run/1` is always `exe`.
- **Library.** `sfincs.library` (`HYDRAULIK_SFINCS_LIBRARY`) when it is set; otherwise the
  library of the build of that executable, `<prefix>/lib/libsfincs.so` beside
  `<prefix>/bin/sfincs` or the library next to the program (`libsfincs.dylib` on macOS,
  `sfincs.dll` on Windows), a link to the program followed to the program. `engines check`
  reports it with `via` `executable`. `sfincs.qext_unit` stays the user's to set (`ms` for
  v2.4.1).
- **Hint.** A missing SFINCS has one hint: run the recipe, `bash <recipe dir>/build-sfincs.sh
  --prefix DIR` (`--check` shows the plan), then set `HYDRAULIK_SFINCS_EXE` to
  `DIR/bin/sfincs`. No download address and no `docker pull` anywhere.
- **Recipe** (`hydraulik/_data/sfincs`: `build-sfincs.sh`, `NOTES.txt`), made from the
  native build of 2026-12-10 after the pattern of the D-Flow FM recipe: `--prefix DIR`
  (required), `--tag` (default v2.4.1, its commit in a table; another tag is resolved with
  `git ls-remote` when the build starts), `--jobs`, `--check`. It checks gfortran, gcc,
  make, the autotools, pkg-config, git, curl, tar and netCDF-C (`nc-config`, `netcdf >= 4`
  in pkg-config), the free disk and the memory; builds netCDF-Fortran 4.6.1 into the prefix
  (the sha256 of the archive checked); clones the tag and checks its commit; runs
  `autoreconf -ivf`, `configure --disable-openacc --enable-shared` with OpenMP and `-O3`,
  and `make` with one job (the Makefile does not order the Fortran modules); checks the
  banner, the library and `ldd`; and writes `share/hydraulik/BUILD-INFO.txt` and a copy of
  itself into the prefix, for the source a GPL distribution must offer. The sources and the
  log go to the current directory, never into the package; the script refuses to run in
  the recipe directory.
- **The removed setting.** No shim (ECO-020): `sfincs.image` in `nogat.toml` is refused as
  an unknown setting (`validation_error`, reason `unknown_setting`), and
  `HYDRAULIK_SFINCS_IMAGE` is no longer read.

## Consequences

- Breaking: whoever ran SFINCS from the image or from Deltares' executable builds it with
  the recipe (3.5 minutes on the test machine) and sets `HYDRAULIK_SFINCS_EXE`; the
  [CHANGELOG](../CHANGELOG.md) has the steps. `SfincsInstall` is `(command, version)`, and `SfincsRunInfo` has
  no `kind`.
- The coupling needs no setting of its own when the library lies beside the executable, as
  the recipe installs it.
- The recipe built v2.4.1 once, on Debian 13 with gfortran 14.2 and netCDF-C 4.9.3
  (`Build-Revision: v2.4.1 Galibier+`). Other tags, macOS and Windows are untested; on
  Windows SFINCS builds with its Visual Studio solution, outside the recipe.
- CI runners have no SFINCS; a live workflow that wants one runs the recipe first. Nothing
  pulls an image.
- [ADR-0015](0015-dflowfm-engine-and-recipe.md) stays as it is: the D-Flow FM image is compiled by the user with Hydraulik's
  recipe. Its „found as SFINCS is” holds now for the setting and `PATH` only.

## Errata

**Erratum 1 (2026-12-22):** A SFINCS container image may be built by a recipe from the
GPL sources. Build the image at the first rented computation, not in advance.
When an image is given to others, offer the corresponding GPL sources with it.
This replaces the no-image decision above; it does not permit a downloaded
ready-made binary or image. The executable and library detection described above
remain the current implementation until container execution is implemented.

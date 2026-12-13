# ADR-0015: D-Flow FM is found as SFINCS is, built by a recipe Hydraulik ships and the user runs, pinned to DIMRset_2027.01

- Status: accepted (Nogat plan `2026-12-09-koga`, step H0 and Decision 2, approved by the
  author on 2026-12-10); the comparison with SFINCS amended by [ADR-0019](0019-sfincs-only-own-build.md) on 2026-12-13:
  SFINCS has no image any more, the D-Flow FM image that the user compiles with the
  recipe stays
- Date: 2026-12-10
- Requirements: [ADR-0003](0003-engines-are-found-not-bundled.md), ECO-041, DEV-13.5; Nogat plan `2026-12-09-koga` Decisions 2,
  3 and 12

## Context

Koga runs on D-Flow FM, Deltares' unstructured hydrodynamic engine (part of Delft3D FM;
AGPL-3.0-only, `net_main.F90` says version 3 without „or later”; DIMR and most other
engines are GPL-3.0-only, the utilities LGPL-2.1). Hydraulik holds the engines (plan
Decision 12), so it must find D-Flow FM, say what is missing, and run it. Unlike SFINCS
there is no free image to use: Deltares' run image (`containers.deltares.nl`), its build
images and its Conan binaries all answer 401 to an anonymous user (checked 2026-12-10).
The latest public release is the tag `DIMRset_2027.01` of `github.com/Deltares/Delft3D`
(commit `c77c3eb1dde3970919f759cb6e48fbcf60843239`, GitHub release of 2026-11-17 without
assets). The kernel version that `dflowfm --version` prints, 1.2.184, is the same in
`DIMRset_2026.01`, `2026.02` and `2027.01`, so it does not name a release; the line
`Source: <tag>` of the same output does.

## Options considered

| Option | Verdict |
|---|---|
| A. Find D-Flow FM as SFINCS is (a setting, `PATH`, an image the user already has), and ship a build recipe (a Dockerfile and a script, Hydraulik's own MIT code, no binaries) that the user runs; compare what is found with the pinned release | Chosen |
| B. Ask Deltares for an image or binaries | Rejected by the author (plan Decision 2) |
| C. Build the engine from Hydraulik (on install or on first use) | Rejected: [ADR-0003](0003-engines-are-found-not-bundled.md); 25-35 GB and hours of a build the user did not start |
| D. Ship a built image or binaries | Rejected: AGPL and GPL engines with Intel runtimes and Triangle's terms; Hydraulik never bundles an engine (ECO-041) |

## Decision

Option A (`hydraulik.engines.detect.detect_dflowfm`, `DFLOWFM_RELEASE`, `DFLOWFM_COMMIT`):

- **Order.** `dflowfm.exe` (`HYDRAULIK_DFLOWFM_EXE`; a setting that names a missing file is
  reported and never replaced by another), `dflowfm` on `PATH`, then the image
  `dflowfm.image` (`HYDRAULIK_DFLOWFM_IMAGE`, default `hydraulik/dflowfm:dimrset_2027.01`,
  the image the recipe builds) when the local Docker has it. An image is only inspected
  (`docker image inspect`), never pulled.
- **Release.** An executable is asked `dflowfm --version` in an empty temporary directory
  (D-Flow FM may write a `.dia` file where it starts); the release is its `Source:` line.
  An image says its release in the labels `nl.deltares.delft3d.tag` or
  `org.opencontainers.image.version`. A release other than `DIMRset_2027.01`, or an
  unknown one, is still found, with a detail and a hint that it is not the pinned release.
- **Report.** `engines check` lists `d-flow-fm` (schema `hydraulik-engines/1`) and the
  packages of the extra `dflowfm`. When nothing is found the hint names the recipe in the
  installed package and HYDRAULIK_DFLOWFM_EXE. No command needs D-Flow FM yet; the
  library `hydraulik.engines.dflowfm` does ([ADR-0016](0016-dflowfm-model-files.md)). Settings `dflowfm.timeout_s` and
  `dflowfm.threads` bound a run.
- **Recipe** (`hydraulik/_data/dflowfm`: `Dockerfile`, `build-dflowfm.sh`, `NOTES.txt`). A
  multi-stage BuildKit build on AlmaLinux 8 with Intel oneAPI 2024.2 (the tag's default
  Conan profile; PETSc fails with oneAPI 2025): the third-party libraries with the pins of
  the tag's own build images, the tag cloned and its commit checked, `checkout_info.h`
  stamped so that the engine prints `Source: DIMRset_2027.01`, every Conan dependency
  built locally (`run_conan.py`, `build.py --config fm-suite`), then a runtime stage with
  `/opt/delft3d`, `WORKDIR /data`, an entrypoint that raises the stack limit, and the
  labels above. The script checks Docker, BuildKit, disk and memory, writes its log to the
  current directory (never into the package) and never pushes; `--check` prints every
  step and runs nothing. A test keeps its pinned tag and commit equal to
  `DFLOWFM_RELEASE` and `DFLOWFM_COMMIT`.

## Consequences

- Until a user builds the image, D-Flow FM runs nowhere: the recipe has never been built
  (about 25-35 GB of disk, 8-16 GiB of memory, 3-10 hours), so its first build is its
  first test. The likely failure points are ESMF, the HDF5 and netCDF builds under
  oneAPI 2024 and the runtime libraries of the last stage.
- The image holds AGPL and GPL engines linked with Intel runtimes (Intel EULA and ISSL)
  and Triangle (free only without compensation): fine for local use; whoever shares it
  must check the terms (`NOTES.txt`). Hydraulik shares nothing.
- A new release of Delft3D moves `DFLOWFM_RELEASE`, `DFLOWFM_COMMIT`, the recipe's pins
  and the default image together, with a check of the writer's files ([ADR-0016](0016-dflowfm-model-files.md)).
- `config show` reads the settings; detection spawns `dflowfm --version` or `docker image
  inspect` and takes seconds at most.

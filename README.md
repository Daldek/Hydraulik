# Hydraulik: SFINCS and D-Flow FM models, their boundaries and a SWMM sewer coupling

`Hydraulik` is a command-line tool and Python library for hydrologists building
2D flood models from terrain, rainfall and water-level or discharge boundaries.
It writes, runs and reads SFINCS models, supports D-Flow FM 2D from Python, and
can couple a local SWMM network to SFINCS. SWMM works for the user's own work
but is not offered to others.

## Install

1. Install Python 3.12 or newer and [uv](https://docs.astral.sh/uv/getting-started/installation/).
   On macOS, the D-Flow FM `meshkernel` extra needs `brew install libomp`.
2. Install the released CLI with the modelling and rainfall extras (tag `v0.1.0`):

   ```sh
   uv tool install --python 3.12 'hydraulik[model,sfincs,rainfall] @ git+https://github.com/Daldek/Hydraulik@v0.1.0'
   ```

3. Check the installed version and inspect what is available:

   ```bash
   hydraulik --version
   hydraulik engines check
   ```

For Python projects, add the same tag with
`uv add 'hydraulik[model,sfincs,rainfall] @ git+https://github.com/Daldek/Hydraulik@v0.1.0'`.
Hydraulik does not install engines. Supply only a SFINCS executable you built
yourself from its GPL source (`HYDRAULIK_SFINCS_EXE`); the SWMM coupling also
needs your own SFINCS shared-library build. See
[USAGE](docs/USAGE.md#installation-and-engines) for other extras and engine setup.

## First use

Have your own elevation GeoTIFF (`terrain.tif`) in a projected metric CRS and
your own GPL-built SFINCS executable configured before running this example:

```sh
hydraulik rainfall build --hyetograph-type beta --total-mm 40 --duration-min 120 --output ./rain.csv
hydraulik model build --dem ./terrain.tif --dx-m 5 --rain ./rain.csv --output-dir ./model
hydraulik model run --model ./model --output-dir ./run
hydraulik results read --run ./run
```

The [flood-study walkthrough](docs/USAGE.md) explains the inputs and results.
Use `--check` before commands that write files.

To explore other tasks:

```bash
hydraulik commands list --json
```

## More

- [USAGE](docs/USAGE.md): walkthrough, settings, engines, optional data sources,
  commands and licensing
- [BOUNDARY](docs/BOUNDARY.md): the `hydraulik-boundary/1` format
- [CHANGELOG](docs/CHANGELOG.md): released changes
- [LICENSE](LICENSE): MIT

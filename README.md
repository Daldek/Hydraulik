# Hydraulik: 2D flood models on SFINCS and D-Flow FM, with a SWMM sewer coupling

## What it is

Hydraulik builds, runs and reads SFINCS flood models from terrain, land cover,
design rainfall and water-level or discharge boundaries. It writes D-Flow FM 2D
models from Python and couples a SWMM sewer network to a SFINCS surface model.
It is a command-line tool and Python library for hydrologists and engineers who
screen pluvial and coastal flooding.

## Installation

Prerequisites: Git and [uv](https://docs.astral.sh/uv/getting-started/installation/).
Engine: SFINCS, your own build from its source ([USAGE](https://github.com/Daldek/Hydraulik/blob/main/docs/USAGE.md#installation-and-engines)).

```sh
uv tool install --python 3.12 'hydraulik[model,sfincs,rainfall] @ git+https://github.com/Daldek/Hydraulik@v0.1.0'
```

```bash
hydraulik --version
```

## First use

1. See which engines Hydraulik finds: `hydraulik engines list`.
2. Make a design rain:
   `hydraulik rainfall build --hyetograph-type beta --total-mm 40 --duration-min 120 --output ./rain.csv`.
3. Build a model from your own elevation GeoTIFF in a projected metric CRS:
   `hydraulik model build --dem-file ./terrain.tif --dx-m 5 --rain-file ./rain.csv --output-dir ./model`.
4. Run it: `hydraulik model run --model-dir ./model --output-dir ./run`.
5. Read the maxima, flooded areas and water balance: `hydraulik results read --run-dir ./run`.

## More

- [Usage guide](https://github.com/Daldek/Hydraulik/blob/main/docs/USAGE.md)
- [Changelog](https://github.com/Daldek/Hydraulik/blob/main/docs/CHANGELOG.md)
- [Licence](https://github.com/Daldek/Hydraulik/blob/main/LICENSE)

MIT licence · Author: Piotr de Bever ([Daldek](https://github.com/Daldek))

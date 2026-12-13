"""The commands of Hydraulik, declared once (AGI-1.1).

Each entry is a :class:`~hydraulik.catalog.spec.CommandSpec`. The CLI, the public
functions, ``AGENTS.md`` and ``llms.txt`` follow this list; a contract test checks
that they do.
"""

from __future__ import annotations

from hydraulik.catalog.spec import CommandSpec, Effects, Example, OptionSpec

__all__ = ["COMMANDS", "COMMAND_PATTERN"]

COMMAND_PATTERN = r"[a-z][a-z0-9-]* [a-z][a-z0-9-]*"
"""Pattern of a command name: ``<group> <verb>`` (AGI-2.2)."""

_COMMANDS_LIST = CommandSpec(
    name="commands list",
    operation_id="hydraulik_commands_list",
    function="hydraulik.list_commands",
    summary=(
        "List every command of Hydraulik with its summary, effects and plan command."
    ),
    description=(
        "Returns the summary of the catalog, hydraulik-command-list/1: for each "
        "command its name, operation id, summary, whether it only reads, its effects, "
        "the command that plans it and its computation version. Use it first, without "
        "network or credentials, to learn what Hydraulik can do. Do not use it to fill "
        "the options of a call (use `commands schema --command '<group> <verb>'`) or "
        "to run a command (use the command itself)."
    ),
    options=(),
    result_schema="hydraulik-command-list/1",
    effects=Effects(),
    check=None,
    rules=("Read the list before the first call; it needs no engine.",),
    examples=(
        Example(
            call="hydraulik commands list --json",
            result={"schema": "hydraulik-command-list/1", "tool": "hydraulik"},
        ),
    ),
    errors=("internal_error",),
    i18n_pl={
        "summary": (
            "Wypisuje wszystkie polecenia Hydraulika ze streszczeniem, skutkami i "
            "poleceniem planu."
        ),
        "description": (
            "Zwraca streszczenie katalogu, hydraulik-command-list/1: dla każdego "
            "polecenia nazwę, identyfikator operacji, streszczenie, czy tylko czyta, "
            "skutki, polecenie, które je planuje, i wersję obliczeń. Użyj go najpierw, "
            "bez sieci i bez danych uwierzytelniających, aby poznać możliwości "
            "Hydraulika. Nie służy do wypełniania opcji wywołania (`commands schema "
            "--command '<grupa> <czasownik>'`) ani do uruchamiania poleceń (użyj "
            "samego polecenia)."
        ),
        "rules": ["Przeczytaj listę przed pierwszym wywołaniem; nie wymaga silnika."],
    },
)

_COMMANDS_SCHEMA = CommandSpec(
    name="commands schema",
    operation_id="hydraulik_commands_schema",
    function="hydraulik.command_schema",
    summary="Describe one command of Hydraulik: options, result, effects and errors.",
    description=(
        "Returns the catalog entry of one command as hydraulik-commands/1 with a "
        "single command. Use it to fill the options of a call correctly: types, "
        "units, bounds, allowed values, exclusion groups, paths and examples. Do "
        "not use it to list all commands (use `commands list`). An unknown name is "
        "a validation_error that lists the known commands."
    ),
    options=(
        OptionSpec(
            name="command",
            type="string",
            required=True,
            pattern=COMMAND_PATTERN,
            examples=("model build",),
            description="Name of the command, `<group> <verb>`, as in `commands list`.",
        ),
    ),
    result_schema="hydraulik-commands/1",
    effects=Effects(),
    check=None,
    rules=("Quote the name with a space: --command 'model build'.",),
    examples=(
        Example(
            call="hydraulik commands schema --command 'config show' --json",
            result={"schema": "hydraulik-commands/1", "tool": "hydraulik"},
        ),
    ),
    errors=("validation_error", "internal_error"),
    i18n_pl={
        "summary": "Opisuje jedno polecenie Hydraulika: opcje, wynik, skutki i błędy.",
        "description": (
            "Zwraca wpis katalogu jednego polecenia jako hydraulik-commands/1 z jednym "
            "poleceniem. Użyj go, aby poprawnie wypełnić opcje wywołania: typy, "
            "jednostki, zakresy, dozwolone wartości, grupy wykluczania, ścieżki i "
            "przykłady. Nie służy do wypisania wszystkich poleceń (`commands list`). "
            "Nieznana nazwa to validation_error z listą znanych poleceń."
        ),
        "rules": ["Nazwę podaj w cudzysłowie ze spacją: --command 'model build'."],
    },
)

_COMMANDS_GUIDE = CommandSpec(
    name="commands guide",
    operation_id="hydraulik_commands_guide",
    function="hydraulik.render_guide",
    summary=(
        "Render AGENTS.md, llms.txt or the block for another repository's AGENTS.md."
    ),
    description=(
        "Renders the agent guides from the command catalog: `agents` is AGENTS.md, "
        "`llms` is llms.txt, `agents-md-block` is the compact block that another "
        "repository keeps in its AGENTS.md between <!-- BEGIN hydraulik --> and "
        "<!-- END hydraulik -->. With --inject PATH the block replaces the one in "
        "that file, or is appended, and the file is rewritten. Use it to refresh the "
        "committed guides after the catalog changed. Do not edit AGENTS.md or "
        "llms.txt by hand."
    ),
    options=(
        OptionSpec(
            name="format",
            type="string",
            default="agents",
            enum=(
                ("agents", "AGENTS.md for this repository"),
                ("llms", "llms.txt with links to the raw documents"),
                ("agents-md-block", "compact block for the AGENTS.md of a consumer"),
            ),
            description="Which guide to render.",
        ),
        OptionSpec(
            name="inject",
            type="string",
            path_role="output",
            description=(
                "AGENTS.md of a consumer repository whose hydraulik block is replaced "
                "(format agents-md-block only)."
            ),
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan the injection without changing the file.",
        ),
    ),
    result_schema="hydraulik-guide/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="commands guide",
    rules=("--inject changes the named file in place; keep it under version control.",),
    examples=(
        Example(
            call="hydraulik commands guide --format agents-md-block --json",
            result={"schema": "hydraulik-guide/1", "format": "agents-md-block"},
        ),
    ),
    errors=("validation_error", "not_found", "io_error", "internal_error"),
    i18n_pl={
        "summary": (
            "Generuje AGENTS.md, llms.txt lub blok do AGENTS.md innego repozytorium."
        ),
        "description": (
            "Generuje przewodniki dla agentów z katalogu poleceń: `agents` to "
            "AGENTS.md, `llms` to llms.txt, `agents-md-block` to zwarty blok, który "
            "inne repozytorium trzyma w swoim AGENTS.md między <!-- BEGIN hydraulik "
            "--> a <!-- END hydraulik -->. Z --inject PATH blok zastępuje blok w tym "
            "pliku albo jest dopisywany, a plik jest zapisywany. Użyj po zmianie "
            "katalogu, aby odświeżyć zatwierdzone przewodniki. Nie edytuj AGENTS.md "
            "ani llms.txt ręcznie."
        ),
        "rules": [
            "--inject zmienia wskazany plik w miejscu; trzymaj go pod kontrolą wersji."
        ],
    },
)

_CONFIG_SHOW = CommandSpec(
    name="config show",
    operation_id="hydraulik_config_show",
    function="hydraulik.show_config",
    summary=(
        "Show every setting of Hydraulik with its value and where the value came from."
    ),
    description=(
        "Lists each setting (language, log level, engine locations, timeouts, "
        "data_dir, root) with its value, its source (option, environment variable, "
        "nogat.toml or default) and the environment variables that set it, plus the "
        "settings file that was looked for. Credentials are empty: Hydraulik has "
        "none. store is the models root (root, source, name, exists, size_bytes); "
        "no command writes there on its own. Use it to see why an engine is not "
        "found. Do not use it to check that an engine works: use `engines check`."
    ),
    options=(),
    result_schema="hydraulik-config/1",
    effects=Effects(),
    check=None,
    rules=("Set a value in nogat.toml or in HYDRAULIK_<KEY>; never in a command.",),
    examples=(
        Example(
            call="hydraulik config show --json",
            result={
                "schema": "hydraulik-config/1",
                "credentials": [],
                "store": {"source": "default", "name": None, "exists": False},
            },
        ),
    ),
    errors=("validation_error", "not_found", "data_error", "internal_error"),
    i18n_pl={
        "summary": (
            "Pokazuje wszystkie ustawienia Hydraulika z wartością i jej źródłem."
        ),
        "description": (
            "Wypisuje każde ustawienie (język, poziom logów, lokalizacje silników, "
            "limity czasu, data_dir, root) z wartością, źródłem (opcja, zmienna "
            "środowiskowa, nogat.toml lub wartość domyślna) i zmiennymi, które je "
            "ustawiają, oraz szukany plik ustawień. Lista danych uwierzytelniających "
            "jest pusta: Hydraulik ich nie ma. store to katalog modeli (root, source, "
            "name, exists, size_bytes); żadne polecenie nie pisze tam samo. Użyj, aby "
            "zobaczyć, czemu silnik nie jest znaleziony. Nie służy do sprawdzenia, że "
            "silnik działa: użyj `engines check`."
        ),
        "rules": [
            "Wartość ustaw w nogat.toml lub w HYDRAULIK_<KLUCZ>, nie w poleceniu."
        ],
    },
)

_FEATURE_COMMANDS = (
    ("terrain download", "Kartograf is found"),
    ("rainfall build", "Hydrolog is installed"),
    ("model build", "the rasters and vectors stack is installed"),
    ("model run", "SFINCS and NetCDF reading are available"),
    ("results read", "NetCDF reading is available"),
    ("results export", "NetCDF and raster writing are available"),
    ("swmm run", "SWMM (pyswmm) is installed"),
    ("boundary build", "NetCDF writing and pyproj are available"),
    ("boundary read", "NetCDF reading and pyproj are available"),
    ("model couple", "the SFINCS library, pyswmm and NetCDF reading are available"),
)

_ENGINES_CHECK = CommandSpec(
    name="engines check",
    operation_id="hydraulik_engines_check",
    function="hydraulik.check_engines",
    summary="Report the engines and packages Hydraulik can use on this machine.",
    description=(
        "Looks for SFINCS (the setting, then `sfincs` on PATH: only an executable "
        "you built from its GPL source, never an image or a downloaded binary), the "
        "SFINCS library of the coupling (the setting, then beside that executable), "
        "D-Flow FM (the setting, then `dflowfm` on PATH, then a Docker image that is "
        "already present; a release other than DIMRset_2027.01 is found with a "
        "hint), SWMM (pyswmm) and Kartograf, and lists the Python packages of the "
        "extras. For each command that needs more than the core package it says "
        "whether it can run here and what is missing. Nothing is installed, pulled, "
        "built or written; SFINCS is started only in an empty directory to read its "
        "banner, and D-Flow FM only to print its version. When no SFINCS or no "
        "D-Flow FM is found, the hint names the build recipe that ships with "
        "Hydraulik, which you run yourself. With --require the call fails with "
        "missing_dependency (6) when a command cannot run, which suits a script. Use "
        "`config show` to see why an engine is not found."
    ),
    options=(
        OptionSpec(
            name="require",
            type="array",
            items="string",
            enum=_FEATURE_COMMANDS,
            examples=(["model run"],),
            description=(
                "Commands that must be able to run here; the call fails with "
                "missing_dependency when one cannot."
            ),
        ),
    ),
    result_schema="hydraulik-engines/1",
    effects=Effects(),
    check=None,
    rules=(
        "Run it on a new machine before a long command; do not install an engine "
        "from a script, install it and set its location in the settings.",
    ),
    examples=(
        Example(
            call="hydraulik engines check --json",
            result={"schema": "hydraulik-engines/1"},
        ),
        Example(
            call="hydraulik engines check --require 'model run' --json",
            result={"schema": "hydraulik-engines/1"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "data_error",
        "missing_dependency",
        "internal_error",
    ),
    i18n_pl={
        "summary": "Podaje silniki i pakiety, z których Hydraulik może tu korzystać.",
        "description": (
            "Szuka SFINCS (ustawienie, potem `sfincs` w PATH: tylko plik wykonywalny "
            "zbudowany przez ciebie ze źródeł na licencji GPL, nigdy obraz ani "
            "pobrany program), biblioteki SFINCS do sprzężenia (ustawienie, potem "
            "obok tego pliku wykonywalnego), D-Flow FM (ustawienie, potem `dflowfm` "
            "w PATH, potem obraz Dockera, który już jest; wydanie inne niż "
            "DIMRset_2027.01 jest znajdowane ze wskazówką), SWMM (pyswmm) i "
            "Kartografa oraz wypisuje pakiety Pythona z dodatków. Dla każdego "
            "polecenia, które wymaga czegoś więcej niż pakietu podstawowego, mówi, "
            "czy można je tu uruchomić i czego brakuje. Niczego nie instaluje, nie "
            "pobiera, nie buduje ani nie zapisuje; SFINCS jest uruchamiany tylko "
            "w pustym katalogu, aby odczytać jego nagłówek, a D-Flow FM tylko po to, "
            "by podał swoją wersję. Gdy SFINCS albo D-Flow FM nie ma, wskazówka "
            "podaje przepis budowy dołączony do Hydraulika, który uruchamiasz sam. "
            "Z --require wywołanie kończy się błędem missing_dependency (6), gdy "
            "polecenie nie może działać, co ułatwia skrypty. Aby zobaczyć, czemu "
            "silnik nie jest znaleziony, użyj `config show`."
        ),
        "rules": [
            "Uruchom na nowym komputerze przed długim poleceniem; nie instaluj "
            "silnika ze skryptu, zainstaluj go i wskaż jego położenie w ustawieniach."
        ],
    },
)

_TERRAIN_DOWNLOAD = CommandSpec(
    name="terrain download",
    operation_id="hydraulik_terrain_download",
    function="hydraulik.download_terrain",
    summary="Download the terrain, land cover and soil groups of an area (Kartograf).",
    description=(
        "Starts Kartograf (the `kartograf` program, found like an engine) once for "
        "each "
        "product and lets it write plain files with its --output-dir into one "
        "sub-directory of --output-dir: elevation (the 1 m terrain model NMT of GUGiK "
        "as one GeoTIFF in EPSG:2180), landcover (the BDOT10k GeoPackage of the county "
        "or counties of the area) and soil (the hydrologic soil groups of SoilGrids as "
        "a GeoTIFF: 1 A, 2 B, 3 C, 4 D, 0 no data). The area is --bbox with --crs, or "
        "--geometry (a vector file). Before the first byte is fetched Kartograf is "
        "asked for its plan of every product, and a conflict in any of them (a file "
        "that exists, a directory inside a store) fails the whole call; --force "
        "replaces files. It needs a Kartograf that implements the data-output "
        "convention (Nogat DEV section 19: its output_dir is a plain target, "
        "path_role output): an older one is refused with missing_dependency and "
        "`engines check` says so. Poland only. Use it to fetch the inputs of `model "
        "build`; it does not read or change the data."
    ),
    options=(
        OptionSpec(
            name="bbox",
            type="array",
            items="number",
            one_of="area",
            examples=([361500.0, 504000.0, 363000.0, 505500.0],),
            description=(
                "Rectangle of the area: min_x,min_y,max_x,max_y (x is east or "
                "longitude) in --crs. Needs --crs. Exactly one of --bbox and "
                "--geometry."
            ),
        ),
        OptionSpec(
            name="crs",
            type="string",
            examples=("EPSG:2180",),
            description=(
                "CRS of --bbox, one that Kartograf takes (EPSG:2180, EPSG:4326, "
                "EPSG:2176 to 2179, EPSG:5514, EPSG:3045)."
            ),
        ),
        OptionSpec(
            name="geometry",
            type="string",
            path_role="input",
            one_of="area",
            examples=("./catchment.gpkg",),
            description=(
                "Vector file (GeoPackage or Shapefile) of the area; its extent is the "
                "area."
            ),
        ),
        OptionSpec(
            name="layer",
            type="string",
            examples=("catchment",),
            description="Layer of --geometry (the first layer when not given).",
        ),
        OptionSpec(
            name="products",
            type="array",
            items="string",
            enum=(
                (
                    "elevation",
                    "the 1 m terrain model (NMT) as one GeoTIFF in EPSG:2180",
                ),
                ("landcover", "the BDOT10k GeoPackage of the counties of the area"),
                ("soil", "the hydrologic soil groups (HSG) as a GeoTIFF"),
            ),
            examples=(["elevation"],),
            description="What to fetch; all three when not given.",
        ),
        OptionSpec(
            name="output_dir",
            type="string",
            required=True,
            path_role="output",
            short="-o",
            examples=("./data",),
            description=(
                "Directory for the files (plain files, one sub-directory per product, "
                "created if missing)."
            ),
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace files that already exist.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description=(
                "Plan without effects: Kartograf is asked for its plan of every "
                "product; nothing is fetched or written."
            ),
        ),
    ),
    result_schema="hydraulik-terrain/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True, network=True),
    check="terrain download",
    rules=(
        "Give --bbox with --crs, or --geometry; the elevation is cut to that area and "
        "the BDOT10k counties that it touches are fetched whole (about 100 MB each).",
        "Run `engines check --require 'terrain download'` first: Kartograf must write "
        "plain files with --output-dir, which versions before the data-output "
        "convention do not.",
        "Name the sources when you publish a result: plain files carry no licence "
        "sidecar, so the result lists provider, licence and attribution in sources.",
        "A `partial` status means a product failed after another succeeded: read "
        "items, then fetch the failed one again with --products.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik terrain download --bbox 361500,504000,363000,505500 "
                "--crs EPSG:2180 --output-dir ./data --json"
            ),
            result={"schema": "hydraulik-terrain/1"},
        ),
        Example(
            call=(
                "hydraulik terrain download --geometry ./catchment.gpkg --products "
                "elevation --output-dir ./data --check --json"
            ),
            result={"schema": "hydraulik-plan/1"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "conflict",
        "source_unavailable",
        "no_data",
        "unsupported",
        "calculation_error",
        "store_unavailable",
        "forbidden",
        "missing_dependency",
        "io_error",
        "terminated",
        "cancelled",
        "internal_error",
    ),
    i18n_pl={
        "summary": (
            "Pobiera teren, pokrycie terenu i grupy hydrologiczne gleby obszaru "
            "przez Kartografa."
        ),
        "description": (
            "Uruchamia Kartografa (program `kartograf`, znajdowany jak silnik) raz dla "
            "każdego produktu i każe mu zapisać zwykłe pliki przez --output-dir do "
            "osobnego podkatalogu --output-dir: elevation (numeryczny model terenu NMT "
            "GUGiK 1 m jako jeden GeoTIFF w EPSG:2180), landcover (GeoPackage BDOT10k "
            "powiatu lub powiatów obszaru) i soil (grupy hydrologiczne gleby z "
            "SoilGrids jako GeoTIFF: 1 A, 2 B, 3 C, 4 D, 0 brak danych). Obszarem jest "
            "--bbox z --crs albo --geometry (plik wektorowy). Przed pobraniem "
            "pierwszego bajtu Kartograf podaje swój plan dla każdego produktu, a "
            "konflikt w którymkolwiek (plik istnieje, katalog w magazynie) przerywa "
            "całe wywołanie; --force zastępuje pliki. Wymaga Kartografa z konwencją "
            "zapisu danych (Nogat DEV, rozdział 19: jego output_dir to zwykły cel, "
            "path_role output): starszy jest odrzucany błędem missing_dependency, a "
            "`engines check` o tym mówi. Tylko Polska. Użyj do pobrania danych dla "
            "`model build`; nie czyta ani nie zmienia danych."
        ),
        "rules": [
            "Podaj --bbox z --crs albo --geometry; teren jest przycinany do obszaru, a "
            "powiaty BDOT10k, których dotyka, są pobierane w całości (ok. 100 MB "
            "każdy).",
            "Najpierw uruchom `engines check --require 'terrain download'`: Kartograf "
            "musi zapisywać zwykłe pliki przez --output-dir, czego wersje sprzed "
            "konwencji zapisu danych nie robią.",
            "Podaj źródła, gdy publikujesz wynik: zwykłe pliki nie mają pliku "
            "licencji, więc wynik wymienia dostawcę, licencję i atrybucję w sources.",
            "Status `partial` oznacza, że produkt zawiódł po tym, jak inny się "
            "powiódł: przeczytaj items i pobierz zawiedziony ponownie z --products.",
        ],
    },
)

_MODEL_BUILD = CommandSpec(
    name="model build",
    operation_id="hydraulik_model_build",
    function="hydraulik.build_model",
    summary=(
        "Write a SFINCS model directory from terrain, rain or boundaries, land cover "
        "and rasters."
    ),
    description=(
        "Puts your elevation rasters (GeoTIFF, a metric CRS with an EPSG code) on a "
        "regular grid of --dx-m cells aligned to --dx-m (the mean of the source "
        "cells when they are finer than the grid, bilinear otherwise), and writes "
        "the model files of SFINCS into --output-dir: sfincs.inp, the index, mask and "
        "elevation files, the rain of --rain (the table of `rainfall build`), the "
        "boundaries of --boundary (hydraulik-boundary/1 files of `boundary build`: a "
        "water level becomes sfincs.bnd and sfincs.bzs, a tide also sfincs.bca, a "
        "discharge sfincs.src and sfincs.dis), and when given Manning n (--manning, "
        "--manning-raster, or the BDOT10k land cover of --landcover), the SCS curve "
        "number (--curve-number-raster, the retention S in mm with "
        "--retention-mm-raster, CN = 25400 / (S + 254), or the land cover with a "
        "hydrologic soil group: --hsg and --default-hsg), the outflow cells where the "
        "water leaves (--outlet), the cells that take the water level of the "
        "boundaries (--water-level-edge) and the stations (--observation-points). The "
        "land cover is painted on a grid of about 1 m and averaged into every cell "
        "(class values: docs/LAND_COVER.md; --classes replaces them, "
        "--building-raise-m raises the cells under roofs); manning.tif and "
        "curve_number.tif are written beside the model to check it. The domain is "
        "--geometry (a polygon), --bbox with --crs, or every cell that has elevation. "
        "The run covers the common span of the time-series boundaries (--start and "
        "--stop choose a part of it), or without them the rain plus --recession-min "
        "from 2000-01-01T00:00:00Z or --start; the rain starts with the model. Use it "
        "to make a model for `model run` or `model couple`; it does not download data "
        "(`terrain download`) or write subgrid or quadtree models. Nothing is "
        "guessed: a domain cell without elevation or Manning n is an error, a gap in "
        "the curve numbers is a warning, a water level on another datum than the "
        "terrain is refused, and a gap inside a boundary series is bridged in time "
        "and counted."
    ),
    options=(
        OptionSpec(
            name="dem",
            type="array",
            items="string",
            required=True,
            path_role="input",
            examples=(["./nmt_1m.tif"],),
            description=(
                "Elevation rasters (GeoTIFF). The first sets the CRS of the model "
                "(projected, metres, EPSG code, for Poland EPSG:2180) and wins where "
                "they overlap; the next ones fill what it leaves without data."
            ),
        ),
        OptionSpec(
            name="dx_m",
            type="number",
            required=True,
            unit="m",
            min=0.1,
            examples=(5.0,),
            description=(
                "Cell size of the grid. A finer terrain is averaged to it; the "
                "grid has at most 25 million cells."
            ),
        ),
        OptionSpec(
            name="bbox",
            type="array",
            items="number",
            one_of="domain",
            examples=([361500.0, 504000.0, 363000.0, 505500.0],),
            description=(
                "Rectangle of the domain: min_x,min_y,max_x,max_y (x is east or "
                "longitude) in --crs. Needs --crs. At most one of --bbox and "
                "--geometry; with neither the domain is every cell with elevation."
            ),
        ),
        OptionSpec(
            name="crs",
            type="string",
            examples=("EPSG:2180",),
            description="CRS of --bbox, for example EPSG:2180 or EPSG:4326.",
        ),
        OptionSpec(
            name="geometry",
            type="string",
            path_role="input",
            one_of="domain",
            examples=("./catchment.gpkg",),
            description=(
                "Polygon file of the domain (GeoPackage, GeoJSON, Shapefile); the "
                "cells whose centre lies inside it form the domain. It must lie "
                "within the terrain."
            ),
        ),
        OptionSpec(
            name="layer",
            type="string",
            examples=("catchment",),
            description="Layer of --geometry (the first layer when not given).",
        ),
        OptionSpec(
            name="manning",
            type="number",
            unit="s/m^(1/3)",
            min=0.001,
            max=1.0,
            one_of="roughness",
            examples=(0.05,),
            description=(
                "Uniform Manning n. At most one of --manning and --manning-raster; "
                "with neither n is 0.04."
            ),
        ),
        OptionSpec(
            name="manning_raster",
            type="string",
            path_role="input",
            one_of="roughness",
            examples=("./manning.tif",),
            description="Manning n per cell (raster); it must cover the domain.",
        ),
        OptionSpec(
            name="curve_number_raster",
            type="string",
            path_role="input",
            one_of="infiltration",
            examples=("./cn.tif",),
            description=(
                "SCS curve number (30 to 100) per cell. At most one of this and "
                "--retention-mm-raster; with neither infiltration is off. Needs "
                "--rain: SFINCS infiltrates only rain."
            ),
        ),
        OptionSpec(
            name="retention_mm_raster",
            type="string",
            path_role="input",
            one_of="infiltration",
            examples=("./retention.tif",),
            description=(
                "SCS retention S [mm] per cell, not negative; the curve number is "
                "25400 / (S + 254). Needs --rain."
            ),
        ),
        OptionSpec(
            name="rain",
            type="string",
            path_role="input",
            examples=("./rain.csv",),
            description=(
                "Rain table (time_min, depth_mm), written by `rainfall build`; it "
                "starts with the model. A model needs --rain, --boundary or both."
            ),
        ),
        OptionSpec(
            name="boundary",
            type="array",
            items="string",
            path_role="input",
            examples=(["./sea.nc", "./river.nc"],),
            description=(
                "Boundary files of hydraulik-boundary/1 (`boundary build`), in any "
                "CRS they declare; give the option once per file. A water level "
                "(time series, or a tide whose mean level goes to sfincs.bzs) drives "
                "the cells of --water-level-edge from its places in file order; a "
                "discharge [m3/s] enters at its place, which must lie on a regular "
                "cell of the domain. Water levels are all time series or all tides; "
                "u, v, salinity and temperature are refused."
            ),
        ),
        OptionSpec(
            name="water_level_edge",
            type="string",
            path_role="input",
            examples=("./sea_edge.gpkg",),
            description=(
                "Lines or polygons along the edge of the domain where the water "
                "level of --boundary applies; the edge cells they touch take it "
                "(msk = 2), chosen as --outlet chooses its cells. Required with a "
                "water level, refused without one."
            ),
        ),
        OptionSpec(
            name="water_level_edge_layer",
            type="string",
            description="Layer of --water-level-edge (the first layer when not given).",
        ),
        OptionSpec(
            name="datum_name",
            type="string",
            examples=("PL-EVRF2007-NH",),
            description=(
                "Vertical datum of the elevation rasters, as the boundaries name "
                "theirs. Needs --datum-epoch; required with a water level, which "
                "must be on the same datum and epoch."
            ),
        ),
        OptionSpec(
            name="datum_epoch",
            type="string",
            examples=("2000.0",),
            description="Epoch of --datum-name, for example 2000.0.",
        ),
        OptionSpec(
            name="start",
            type="string",
            examples=("2026-01-01T00:00:00Z",),
            description=(
                "UTC instant (ISO 8601) the model starts (tref and tstart of "
                "SFINCS); inside the span of the time-series boundaries. Default: "
                "the start of that span, or 2000-01-01T00:00:00Z without a time "
                "series."
            ),
        ),
        OptionSpec(
            name="stop",
            type="string",
            examples=("2026-01-02T00:00:00Z",),
            description=(
                "UTC instant (ISO 8601) the model ends; inside the span of the "
                "time-series boundaries. Default: the end of that span, or without a "
                "time series the end of the rain plus --recession-min; a tide "
                "without rain needs it."
            ),
        ),
        OptionSpec(
            name="recession_min",
            type="number",
            unit="min",
            min=0.0,
            description=(
                "Minutes the simulation lasts after the rain, so the water can move "
                "(default 60). Needs --rain; not with --stop or a time-series "
                "boundary, which set the end."
            ),
        ),
        OptionSpec(
            name="outlet",
            type="string",
            path_role="input",
            examples=("./outlet.gpkg",),
            description=(
                "Lines, points or polygons where the water leaves the domain; the "
                "cells they touch on the edge of the domain become outflow cells. "
                "Without it and --water-level-edge the boundary is closed."
            ),
        ),
        OptionSpec(
            name="outlet_layer",
            type="string",
            description="Layer of --outlet (the first layer when not given).",
        ),
        OptionSpec(
            name="observation_points",
            type="string",
            path_role="input",
            examples=("./stations.csv",),
            description=(
                "Stations (CSV: name, x_m, y_m in the CRS of the model) where SFINCS "
                "writes the water level."
            ),
        ),
        OptionSpec(
            name="landcover",
            type="string",
            path_role="input",
            examples=("./data/landcover/1465.gpkg",),
            description=(
                "BDOT10k GeoPackage (`terrain download` writes it to landcover/). "
                "Manning n, and with a soil group the curve number, are made from its "
                "classes (docs/LAND_COVER.md); manning.tif and curve_number.tif go "
                "beside the model. Not with --manning or --manning-raster."
            ),
        ),
        OptionSpec(
            name="hsg",
            type="string",
            path_role="input",
            examples=("./data/soil/hsg.tif",),
            description=(
                "Hydrologic soil groups (GeoTIFF, uint8: 1 A to 4 D, 0 no data; the "
                "nearest cell is taken). Needs --landcover and --rain; not with "
                "--curve-number-raster or --retention-mm-raster. A cell it does not "
                "cover has no curve number unless --default-hsg gives it one."
            ),
        ),
        OptionSpec(
            name="default_hsg",
            type="string",
            enum=(
                ("A", "high infiltration: sand, loamy sand"),
                ("B", "moderate infiltration: loam, silt loam"),
                ("C", "slow infiltration: sandy clay loam"),
                ("D", "very slow infiltration: clay"),
            ),
            examples=("C",),
            description=(
                "Soil group of the cells --hsg does not cover, or of every cell when "
                "there is no --hsg. Needs --landcover and --rain."
            ),
        ),
        OptionSpec(
            name="classes",
            type="string",
            path_role="input",
            examples=("./classes.csv",),
            description=(
                "CSV that replaces values of the shipped class table: a class column "
                "and any of manning_n, cn_a, cn_b, cn_c, cn_d (comma or semicolon, "
                "decimal point or comma); a blank cell keeps the shipped value. Needs "
                "--landcover."
            ),
        ),
        OptionSpec(
            name="building_raise_m",
            type="number",
            unit="m",
            min=0.0,
            examples=(3.0,),
            description=(
                "Height by which the cells that are half or more under roofs are "
                "raised, so the water runs round the buildings (and the roughness of a "
                "roof applies); 0 (default) leaves the buildings as ground that the "
                "water crosses. Needs --landcover."
            ),
        ),
        OptionSpec(
            name="output_dir",
            type="string",
            required=True,
            path_role="output",
            short="-o",
            examples=("./model",),
            description=(
                "Directory for the model files (plain files, created if missing)."
            ),
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace files that already exist.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description=(
                "Plan without effects: the files, the grid, the period and what is "
                "missing."
            ),
        ),
    ),
    result_schema="hydraulik-model/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="model build",
    rules=(
        "Give the terrain in a metric CRS with an EPSG code; the first raster sets "
        "the CRS of the model.",
        "A polygon or a rectangle must lie within the terrain: a cell without "
        "elevation is an error.",
        "Mark where the water leaves with --outlet; without it and a water-level edge "
        "the boundary is closed and all the rain stays in the model.",
        "With --landcover Manning n and the curve number come from the classes of "
        "docs/LAND_COVER.md: literature values that nobody has calibrated. Read "
        "`landcover` of the result and change values with --classes.",
        "The curve number of the land cover needs a soil group: give --hsg (the raster "
        "`terrain download` writes) and, for the cells it does not cover, "
        "--default-hsg; with neither, infiltration is off.",
        "Give --rain, --boundary or both. A water level of --boundary needs "
        "--water-level-edge and the datum of the terrain (--datum-name, "
        "--datum-epoch), which must equal the datum of the level: a level on another "
        "datum is refused, never shifted.",
        "The model runs over the common span of the time-series boundaries; --start "
        "and --stop choose a part of it. Without a time series it starts at "
        "2000-01-01T00:00:00Z or --start, and a tide without rain needs --stop.",
        "Read the notices: the defaults that were applied, the gaps of the curve "
        "numbers and the values filled in the gaps of the boundaries.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik model build --dem ./nmt_1m.tif --dx-m 5 --rain ./rain.csv "
                "--output-dir ./model --json"
            ),
            result={"schema": "hydraulik-model/1"},
        ),
        Example(
            call=(
                "hydraulik model build --dem ./nmt_1m.tif --dx-m 5 --bbox "
                "361500,504000,363000,505500 --crs EPSG:2180 --rain ./rain.csv "
                "--output-dir ./model --check --json"
            ),
            result={"schema": "hydraulik-plan/1"},
        ),
        Example(
            call=(
                "hydraulik model build --dem ./data/elevation/nmt.tif --dx-m 5 "
                "--landcover ./data/landcover/1465.gpkg --hsg ./data/soil/hsg.tif "
                "--default-hsg C --rain ./rain.csv --output-dir ./model --json"
            ),
            result={"schema": "hydraulik-model/1"},
        ),
        Example(
            call=(
                "hydraulik model build --dem ./bay.tif --dx-m 50 --boundary ./sea.nc "
                "--water-level-edge ./sea_edge.gpkg --datum-name PL-EVRF2007-NH "
                "--datum-epoch 2000.0 --output-dir ./model --json"
            ),
            result={
                "schema": "hydraulik-model/1",
                "rain": None,
                "boundary": {"tref": "2026-01-01T00:00:00Z", "filled_values": 0},
            },
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "conflict",
        "data_error",
        "unsupported",
        "io_error",
        "missing_dependency",
        "terminated",
        "cancelled",
        "internal_error",
    ),
    i18n_pl={
        "summary": (
            "Zapisuje katalog modelu SFINCS z terenu, opadu lub warunków brzegowych, "
            "pokrycia terenu i rastrów."
        ),
        "description": (
            "Układa Twoje rastry wysokości (GeoTIFF, układ metryczny z kodem EPSG) na "
            "regularnej siatce komórek --dx-m wyrównanej do --dx-m (średnia komórek "
            "źródłowych, gdy są drobniejsze niż siatka, w przeciwnym razie "
            "interpolacja dwuliniowa) i zapisuje pliki modelu SFINCS w --output-dir: "
            "sfincs.inp, pliki indeksu, maski i wysokości, opad z --rain (tabela "
            "`rainfall build`), warunki brzegowe z --boundary (pliki "
            "hydraulik-boundary/1 z `boundary build`: poziom wody to sfincs.bnd i "
            "sfincs.bzs, pływ także sfincs.bca, przepływ sfincs.src i sfincs.dis) "
            "oraz, gdy podane, współczynnik Manninga n (--manning, --manning-raster "
            "albo pokrycie terenu BDOT10k z --landcover), liczbę krzywej CN SCS "
            "(--curve-number-raster, retencję S w mm z --retention-mm-raster, CN = "
            "25400 / (S + 254), albo pokrycie terenu z hydrologiczną grupą gleby: "
            "--hsg i --default-hsg), komórki odpływu, którędy woda opuszcza obszar "
            "(--outlet), komórki przyjmujące poziom wody warunków brzegowych "
            "(--water-level-edge) i stacje (--observation-points). Pokrycie terenu "
            "jest malowane na siatce około 1 m i uśredniane w każdej komórce "
            "(wartości klas: docs/LAND_COVER.md; --classes je zastępuje, "
            "--building-raise-m podnosi komórki pod dachami); obok modelu powstają "
            "manning.tif i curve_number.tif do kontroli. Obszarem jest --geometry "
            "(wielokąt), --bbox z --crs albo każda komórka z wysokością. Przebieg "
            "obejmuje wspólny okres szeregów czasowych warunków brzegowych (--start i "
            "--stop wybierają jego część), a bez nich trwa tyle co opad plus "
            "--recession-min od 2000-01-01T00:00:00Z albo od --start; opad zaczyna "
            "się wraz z modelem. Użyj, aby przygotować model dla `model run` lub "
            "`model couple`; nie pobiera danych (`terrain download`) ani nie zapisuje "
            "modeli subgrid i quadtree. Niczego się nie zgaduje: komórka obszaru bez "
            "wysokości lub bez n Manninga to błąd, luka w liczbach CN to ostrzeżenie, "
            "poziom wody w innym układzie wysokościowym niż teren jest odrzucany, a "
            "luka w szeregu warunku brzegowego jest wypełniana w czasie i liczona."
        ),
        "rules": [
            "Podaj teren w układzie metrycznym z kodem EPSG; pierwszy raster ustala "
            "układ modelu.",
            "Wielokąt lub prostokąt musi leżeć w obrębie terenu: komórka bez wysokości "
            "to błąd.",
            "Miejsce odpływu wskaż przez --outlet; bez niego i bez brzegu poziomu wody "
            "brzeg jest zamknięty, a cały opad zostaje w modelu.",
            "Z --landcover n Manninga i liczba CN pochodzą z klas z "
            "docs/LAND_COVER.md: wartości z literatury, których nikt nie skalibrował. "
            "Sprawdź `landcover` w wyniku, a wartości zmień przez --classes.",
            "Liczba CN z pokrycia terenu wymaga grupy gleby: podaj --hsg (raster z "
            "`terrain download`) i, dla komórek, których nie obejmuje, --default-hsg; "
            "bez nich infiltracja jest wyłączona.",
            "Podaj --rain, --boundary albo oba. Poziom wody z --boundary wymaga "
            "--water-level-edge i układu wysokościowego terenu (--datum-name, "
            "--datum-epoch), równego układowi poziomu: poziom w innym układzie jest "
            "odrzucany, nigdy przesuwany.",
            "Model obejmuje wspólny okres szeregów czasowych warunków brzegowych; "
            "--start i --stop wybierają jego część. Bez szeregu czasowego zaczyna się "
            "2000-01-01T00:00:00Z albo od --start, a sam pływ bez opadu wymaga --stop.",
            "Przeczytaj uwagi: zastosowane wartości domyślne, luki w liczbach CN i "
            "wartości wypełnione w lukach warunków brzegowych.",
        ],
    },
)

_MODEL_RUN = CommandSpec(
    name="model run",
    operation_id="hydraulik_model_run",
    function="hydraulik.run_model",
    summary="Run SFINCS on a model directory and read its maxima and water balance.",
    description=(
        "Copies the model directory (`model build`) to a staging directory, runs "
        "the external SFINCS there (the executable of the settings or `sfincs` on "
        "PATH, which you built from its GPL source), reads the map, and only "
        "when the run succeeded writes sfincs_map.nc, sfincs_his.nc (when the "
        "model has observation points) and sfincs.log into --output-dir. The "
        "result has the maxima, the flooded areas and the water balance (rain - "
        "infiltration - stored = residual): a closed model must close it, with "
        "outflow cells the residual is the water that left. Use it for one model; "
        "it does not build a model (`model build`) and does not couple a sewer "
        "network (`model couple`). The run is stopped after sfincs.timeout_s."
    ),
    options=(
        OptionSpec(
            name="model",
            type="string",
            required=True,
            path_role="input",
            examples=("./model",),
            description="Model directory with sfincs.inp, written by `model build`.",
        ),
        OptionSpec(
            name="output_dir",
            type="string",
            required=True,
            path_role="output",
            short="-o",
            examples=("./run",),
            description=(
                "Directory for the results (plain files, created when missing); it "
                "may be the model directory."
            ),
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace result files that already exist.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description=(
                "Plan without effects: the files, the engine that would run and "
                "whatever would stop the run."
            ),
        ),
    ),
    result_schema="hydraulik-run/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="model run",
    rules=(
        "Read the notices: a flagged balance means the result is not to be trusted.",
        "The output may be the model directory itself; the inputs are copied.",
    ),
    examples=(
        Example(
            call="hydraulik model run --model ./model --output-dir ./run --json",
            result={"schema": "hydraulik-run/1"},
        ),
        Example(
            call=(
                "hydraulik model run --model ./model --output-dir ./run --check --json"
            ),
            result={"schema": "hydraulik-plan/1"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "conflict",
        "unsupported",
        "data_error",
        "io_error",
        "missing_dependency",
        "calculation_error",
        "terminated",
        "cancelled",
        "internal_error",
    ),
    i18n_pl={
        "summary": (
            "Uruchamia SFINCS na katalogu modelu i odczytuje maksima oraz bilans wody."
        ),
        "description": (
            "Kopiuje katalog modelu (`model build`) do katalogu tymczasowego, "
            "uruchamia w nim zewnętrzny SFINCS (plik wykonywalny z ustawień albo "
            "`sfincs` w PATH, zbudowany przez ciebie ze źródeł na licencji GPL), "
            "odczytuje mapę i dopiero po udanym przebiegu zapisuje sfincs_map.nc, "
            "sfincs_his.nc (gdy model ma punkty obserwacyjne) i sfincs.log w "
            "--output-dir. Wynik ma maksima, powierzchnie zalane i bilans wody "
            "(opad - infiltracja - zmagazynowana = reszta): model zamknięty musi go "
            "zamykać, przy komórkach odpływu reszta to woda, która odpłynęła. Użyj "
            "dla jednego modelu; nie buduje modelu (`model build`) i nie sprzęga "
            "sieci kanalizacyjnej (`model couple`). Przebieg jest zatrzymywany po "
            "sfincs.timeout_s."
        ),
        "rules": [
            "Przeczytaj uwagi: oflagowany bilans to wynik, któremu nie wolno ufać.",
            "Wyjściem może być sam katalog modelu; wejścia są kopiowane.",
        ],
    },
)

_MODEL_COUPLE = CommandSpec(
    name="model couple",
    operation_id="hydraulik_model_couple",
    function="hydraulik.couple_model",
    summary=(
        "Run SFINCS and a SWMM sewer network together and book the water they exchange."
    ),
    description=(
        "Couples a SFINCS model directory (`model build`) with a SWMM network "
        "(--network table, or your own SI input with --inp) through the SFINCS BMI "
        "and pyswmm: every --exchange-interval-s the nodes take water from the cell "
        "they lie on (weir and orifice law of Rubinato et al. 2017) and hand back "
        "what SWMM floods out of a full node. The volumes are exchanged, not the "
        "rates, so the interface adds no mass error; the result books every volume "
        "(rain, infiltration, surface, network, outfall, exchange) and flags a "
        "residual above 1 %. --mode swmm_flooding (default): the nodes have no "
        "surcharge depth, SWMM floods them and the flooded volume returns to the "
        "cell; --mode coordinator: the exchange law spills the node itself, with "
        "relaxation. It needs the SFINCS shared library of your own build (beside "
        "the SFINCS executable, as the recipe installs it, or sfincs.library; "
        "sfincs.qext_unit is `ms` for v2.4.1 and `m3s` for newer builds), pyswmm, "
        "and refuses before any work when one is missing. The run happens in a "
        "process of its own. An optional inflow hydrograph (--inflow, --inflow-node; "
        "the table of `time_min,discharge_m3s` that `hydrolog route network` writes "
        "for a node) enters one node from outside, as the water of a catchment that "
        "the grid does not cover, and has its own term in the balance. Use it to see "
        "how a surcharging sewer returns water to the street; for the surface alone "
        "use `model run`, for the network alone `swmm run`. It is a screening: the "
        "inlet description moves the exchange by 10 to 30 %."
    ),
    options=(
        OptionSpec(
            name="model",
            type="string",
            required=True,
            path_role="input",
            examples=("./model",),
            description=(
                "Model directory with sfincs.inp (regular grid, binary input, "
                "NetCDF output), written by `model build`."
            ),
        ),
        OptionSpec(
            name="network",
            type="string",
            path_role="input",
            one_of="source",
            examples=("./network.csv",),
            description=(
                "Network table (CSV) as for `swmm run`; x_m and y_m are in the CRS "
                "of the model and rim_m is the ground. Exactly one of --network and "
                "--inp."
            ),
        ),
        OptionSpec(
            name="inp",
            type="string",
            path_role="input",
            one_of="source",
            examples=("./sewer.inp",),
            description=(
                "Your own SWMM input (FLOW_UNITS CMS, [COORDINATES] in the CRS of the "
                "model). It is run with a fixed routing step, a clock that matches "
                "SFINCS and the SurDepth of the mode; the copy is network.inp. Exactly "
                "one of --network and --inp."
            ),
        ),
        OptionSpec(
            name="inflow",
            type="string",
            path_role="input",
            examples=("./inflow.csv",),
            description=(
                "Hydrograph table (CSV: time_min, discharge_m3s; elapsed time from the "
                "start of the model run) applied as the lateral inflow of "
                "--inflow-node: water from outside the model, for example the routed "
                "hydrograph of a catchment that the grid does not cover. What lies "
                "beyond the end of the run is cut (a notice)."
            ),
        ),
        OptionSpec(
            name="inflow_node",
            type="string",
            examples=("J1",),
            description=(
                "Node that receives the inflow: a junction of --network, any node of "
                "--inp. It need not lie on the model. Required with --inflow."
            ),
        ),
        OptionSpec(
            name="exchange_interval_s",
            type="integer",
            unit="s",
            min=1,
            description=(
                "Time between two exchanges (default 1); 1 s and 5 s agree to 1.5 %, "
                "30 s halves the exchange of a surcharged network."
            ),
        ),
        OptionSpec(
            name="mode",
            type="string",
            enum=(
                (
                    "swmm_flooding",
                    "SWMM floods a full node and the volume returns to the cell "
                    "(default, EXTRAN)",
                ),
                (
                    "coordinator",
                    "the exchange law spills the node, with relaxation (SLOT)",
                ),
            ),
            description="Who computes the spill from a full node.",
        ),
        OptionSpec(
            name="relaxation",
            type="number",
            min=0.01,
            max=1.0,
            description=(
                "Weight of the new discharge against the previous one (default 1 in "
                "swmm_flooding, 0.1 in coordinator)."
            ),
        ),
        OptionSpec(
            name="rim_tolerance_m",
            type="number",
            unit="m",
            min=0.0,
            description=(
                "Largest difference between the rim of a node and the bed of its "
                "cell; a larger one is refused (default 0.1)."
            ),
        ),
        OptionSpec(
            name="node_area_m2",
            type="number",
            unit="m2",
            min=0.01,
            description=(
                "Area of a node in the exchange law, also SWMM's MIN_SURFAREA "
                "(default 1.167, a manhole)."
            ),
        ),
        OptionSpec(
            name="weir_coefficient",
            type="number",
            min=0.0,
            description="C_w of the free weir (default 0.54, manhole).",
        ),
        OptionSpec(
            name="orifice_coefficient",
            type="number",
            min=0.0,
            description="C_o of the orifice (default 0.167, manhole).",
        ),
        OptionSpec(
            name="routing_step_s",
            type="number",
            unit="s",
            min=0.01,
            max=1.0,
            description=(
                "SWMM's fixed routing step, at most the 1 s stride (default 0.5)."
            ),
        ),
        OptionSpec(
            name="surcharge_method",
            type="string",
            enum=(
                ("EXTRAN", "exact in pressurised flow (default in swmm_flooding)"),
                ("SLOT", "loses 2 to 17 % of the water (default in coordinator)"),
            ),
            description="Network table only: how SWMM treats pressurised flow.",
        ),
        OptionSpec(
            name="output_dir",
            type="string",
            required=True,
            path_role="output",
            short="-o",
            examples=("./coupled",),
            description=(
                "Directory for sfincs_map.nc, sfincs_his.nc (with stations), "
                "sfincs.log, network.inp, network.rpt and coupling.csv (plain files, "
                "created if missing)."
            ),
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace files that already exist.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description=(
                "Plan without effects: the files, the nodes on the domain and what "
                "is missing (the library, pyswmm)."
            ),
        ),
    ),
    result_schema="hydraulik-couple/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="model couple",
    rules=(
        "Run `engines check --require 'model couple'` first: it needs libsfincs and "
        "pyswmm.",
        "Set sfincs.qext_unit to ms for SFINCS v2.4.1 and to m3s for newer builds; a "
        "wrong unit shows as a balance that does not close.",
        "Put each node's rim at the bed of its cell (within --rim-tolerance-m) and "
        "give the coordinates in the CRS of the model.",
        "Read the notices: a flagged balance, a continuity error above 5 %, an "
        "oscillation or a numerical spike mean the result needs a second look.",
        "A hydrograph of --inflow is water from outside the model: do not give the "
        "rain of the same catchment to the surface as well. Its time is elapsed time "
        "from the start of the model run, as in the rain table.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik model couple --model ./model --network ./network.csv "
                "--output-dir ./coupled --json"
            ),
            result={"schema": "hydraulik-couple/1"},
        ),
        Example(
            call=(
                "hydraulik model couple --model ./model --network ./network.csv "
                "--inflow ./inflow.csv --inflow-node J1 --output-dir ./coupled --json"
            ),
            result={"schema": "hydraulik-couple/1"},
        ),
        Example(
            call=(
                "hydraulik model couple --model ./model --inp ./sewer.inp --mode "
                "coordinator --output-dir ./coupled --check --json"
            ),
            result={"schema": "hydraulik-plan/1"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "conflict",
        "data_error",
        "unsupported",
        "io_error",
        "missing_dependency",
        "calculation_error",
        "terminated",
        "cancelled",
        "internal_error",
    ),
    i18n_pl={
        "summary": (
            "Uruchamia SFINCS i sieć kanalizacyjną SWMM razem i księguje wymienianą "
            "wodę."
        ),
        "description": (
            "Sprzęga katalog modelu SFINCS (`model build`) z siecią SWMM (tabela "
            "--network albo własny plik w jednostkach SI, --inp) przez BMI SFINCS i "
            "pyswmm: co --exchange-interval-s węzły pobierają wodę z komórki, na "
            "której leżą (prawo przelewu i otworu wg Rubinato i in. 2017) i oddają to, "
            "co SWMM wylewa z pełnego węzła. Wymieniane są objętości, nie natężenia, "
            "więc granica nie dodaje błędu masy; wynik księguje każdą objętość (opad, "
            "infiltracja, powierzchnia, sieć, wylot, wymiana) i oflagowuje resztę "
            "powyżej 1 %. --mode swmm_flooding (domyślnie): węzły nie mają głębokości "
            "nadpiętrzenia, SWMM je wylewa, a wylana objętość wraca do komórki; "
            "--mode coordinator: prawo wymiany samo wylewa węzeł, z relaksacją. "
            "Wymaga biblioteki dzielonej SFINCS z twojej własnej kompilacji (obok "
            "pliku wykonywalnego SFINCS, jak instaluje ją przepis, albo "
            "sfincs.library; sfincs.qext_unit to `ms` dla v2.4.1 i `m3s` dla "
            "nowszych), pyswmm i odmawia przed jakąkolwiek pracą, gdy czegoś brakuje. "
            "Przebieg odbywa się w osobnym procesie. Opcjonalny hydrogram dopływu "
            "(--inflow, --inflow-node; tabela `time_min,discharge_m3s`, jaką "
            "`hydrolog route network` zapisuje dla węzła) wpływa z zewnątrz do jednego "
            "węzła, jako woda zlewni, której siatka nie obejmuje, i ma w bilansie "
            "osobny składnik. Użyj, aby zobaczyć, jak przeciążona kanalizacja oddaje "
            "wodę na ulicę; samą powierzchnię liczy `model run`, samą sieć `swmm run`. "
            "To rozpoznanie: opis wpustu zmienia wymianę o 10 do 30 %."
        ),
        "rules": [
            "Najpierw `engines check --require 'model couple'`: potrzebne są libsfincs "
            "i pyswmm.",
            "Ustaw sfincs.qext_unit na ms dla SFINCS v2.4.1 i na m3s dla nowszych; "
            "zła jednostka objawia się bilansem, który się nie domyka.",
            "Rzędną obrzeża każdego węzła ustaw na dnie jego komórki (w granicach "
            "--rim-tolerance-m), a współrzędne podaj w układzie modelu.",
            "Przeczytaj uwagi: oflagowany bilans, błąd ciągłości powyżej 5 %, "
            "oscylacja lub szpilka numeryczna oznaczają, że wynik wymaga ponownego "
            "przejrzenia.",
            "Hydrogram z --inflow to woda spoza modelu: nie dawaj powierzchni także "
            "opadu tej samej zlewni. Jego czas liczy się od początku przebiegu modelu, "
            "jak w tabeli opadu.",
        ],
    },
)

_RESULTS_READ = CommandSpec(
    name="results read",
    operation_id="hydraulik_results_read",
    function="hydraulik.read_results",
    summary="Read the maxima, flooded areas and water balance of a SFINCS run.",
    description=(
        "Reads sfincs_map.nc (and sfincs_his.nc) of a run: the grid, the largest "
        "depth and velocity, the area flooded deeper than each threshold, the "
        "maximum at each station and the water balance with its flags. Use it on "
        "a run that `model run` wrote, or on any regular-grid SFINCS output. It "
        "changes nothing. Depths under the wet/dry threshold (huthresh) are not in "
        "the map, so a threshold below it is refused. A run forced at its boundary "
        "(water-level cells or discharge points) lists it in balance.forcing and "
        "raises no residual or gain flag: the water that crossed the boundary is not "
        "in the map."
    ),
    options=(
        OptionSpec(
            name="run",
            type="string",
            required=True,
            path_role="input",
            examples=("./run",),
            description="Directory of a run, or its sfincs_map.nc.",
        ),
        OptionSpec(
            name="thresholds_m",
            type="array",
            items="number",
            unit="m",
            examples=([0.1, 0.3],),
            description=(
                "Depths for which the flooded area is reported (default 0.1 and 0.3)."
            ),
        ),
        OptionSpec(
            name="expected_rain_mm",
            type="number",
            unit="mm",
            min=0.0,
            description=(
                "Depth of the precipitation file, to check the rain SFINCS applied."
            ),
        ),
    ),
    result_schema="hydraulik-results/1",
    effects=Effects(),
    check=None,
    rules=("A flag of the balance is a warning, not an error: read the notices.",),
    examples=(
        Example(
            call="hydraulik results read --run ./run --json",
            result={"schema": "hydraulik-results/1"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "data_error",
        "unsupported",
        "missing_dependency",
        "internal_error",
    ),
    i18n_pl={
        "summary": "Czyta maksima, powierzchnie zalane i bilans wody przebiegu SFINCS.",
        "description": (
            "Czyta sfincs_map.nc (i sfincs_his.nc) przebiegu: siatkę, największą "
            "głębokość i prędkość, powierzchnię zalaną głębiej niż każdy próg, "
            "maksimum na każdej stacji i bilans wody z jego flagami. Użyj dla "
            "przebiegu zapisanego przez `model run` albo dowolnego wyniku SFINCS na "
            "siatce regularnej. Niczego nie zmienia. Głębokości poniżej progu "
            "suchy/mokry (huthresh) nie ma w mapie, więc niższy próg jest odrzucany. "
            "Przebieg wymuszony na brzegu (komórki poziomu wody lub miejsca dopływu) "
            "podaje to w balance.forcing i nie dostaje flagi reszty ani przyrostu: "
            "wody, która przeszła przez brzeg, nie ma w mapie."
        ),
        "rules": ["Flaga bilansu to ostrzeżenie, nie błąd: przeczytaj uwagi."],
    },
)

_RESULTS_EXPORT = CommandSpec(
    name="results export",
    operation_id="hydraulik_results_export",
    function="hydraulik.export_results",
    summary="Write a map of a run as a GeoTIFF, or the station series as a CSV table.",
    description=(
        "Writes to --output one map of a run as a GeoTIFF in the CRS of the model "
        "(max_depth, max_velocity, final_depth, infiltration) or the series of the "
        "stations as a CSV table (stations). Use it to open the result in QGIS or "
        "to hand a flood map on. It computes nothing new; for the numbers use "
        "`results read`. With --check it plans and writes nothing."
    ),
    options=(
        OptionSpec(
            name="run",
            type="string",
            required=True,
            path_role="input",
            examples=("./run",),
            description="Directory of a run, or its sfincs_map.nc.",
        ),
        OptionSpec(
            name="variable",
            type="string",
            required=True,
            enum=(
                ("max_depth", "maximum water depth [m] (GeoTIFF)"),
                ("max_velocity", "maximum flow velocity [m/s] (GeoTIFF)"),
                ("final_depth", "water depth at the last output time [m] (GeoTIFF)"),
                ("infiltration", "infiltration accumulated to the end [m] (GeoTIFF)"),
                ("stations", "level and depth at the stations in time (CSV)"),
            ),
            description="What to export.",
        ),
        OptionSpec(
            name="output",
            type="string",
            required=True,
            path_role="output",
            examples=("./hmax.tif",),
            description="The file to write (exactly one file).",
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace the file when it exists.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan without effects.",
        ),
    ),
    result_schema="hydraulik-export/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="results export",
    rules=("max_depth has no data where the water stayed under huthresh.",),
    examples=(
        Example(
            call=(
                "hydraulik results export --run ./run --variable max_depth "
                "--output ./hmax.tif --json"
            ),
            result={"schema": "hydraulik-export/1", "format": "geotiff"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "conflict",
        "data_error",
        "unsupported",
        "io_error",
        "missing_dependency",
        "internal_error",
    ),
    i18n_pl={
        "summary": (
            "Zapisuje mapę przebiegu jako GeoTIFF albo przebiegi na stacjach jako CSV."
        ),
        "description": (
            "Zapisuje do --output jedną mapę przebiegu jako GeoTIFF w układzie "
            "modelu (max_depth, max_velocity, final_depth, infiltration) albo "
            "przebiegi na stacjach jako tabelę CSV (stations). Użyj, aby otworzyć "
            "wynik w QGIS lub przekazać mapę zalewu dalej. Niczego nie przelicza; "
            "liczby daje `results read`. Z --check tylko planuje i nic nie zapisuje."
        ),
        "rules": ["max_depth nie ma danych tam, gdzie woda nie przekroczyła huthresh."],
    },
)

_SWMM_RUN = CommandSpec(
    name="swmm run",
    operation_id="hydraulik_swmm_run",
    function="hydraulik.run_network",
    summary="Run a SWMM sewer network with an inflow hydrograph and read its peaks.",
    description=(
        "Runs EPA SWMM through pyswmm on a network table (--network, one row per "
        "node) or on your own SWMM input in SI units (--inp, FLOW_UNITS CMS), with "
        "an optional inflow hydrograph at one node (--inflow, --inflow-node; the "
        "table of `time_min,discharge_m3s` that Hydrolog gives). Only when SWMM "
        "finished it writes network.inp and network.rpt into --output-dir. The "
        "result has the water balance of SWMM (inflow, outflow, flooding, storage, "
        "its own continuity error) and the peaks of every node and conduit. Use it "
        "for a sewer network on its own; it does not couple the network with the "
        "surface (`model couple`) and does not read GIS sewer layers. pyswmm runs "
        "one simulation per process."
    ),
    options=(
        OptionSpec(
            name="network",
            type="string",
            path_role="input",
            one_of="source",
            examples=("./network.csv",),
            description=(
                "Network table (CSV): name, x_m, y_m, rim_m, depth_m, to, diameter_m "
                "per node, upstream first, one row with an empty `to` for the "
                "outfall. Exactly one of --network and --inp."
            ),
        ),
        OptionSpec(
            name="inp",
            type="string",
            path_role="input",
            one_of="source",
            examples=("./sewer.inp",),
            description=(
                "Your own SWMM input file with FLOW_UNITS CMS; it runs where it is "
                "and is copied to network.inp. Exactly one of --network and --inp."
            ),
        ),
        OptionSpec(
            name="inflow",
            type="string",
            path_role="input",
            examples=("./inflow.csv",),
            description=(
                "Hydrograph table (CSV: time_min, discharge_m3s) applied as the "
                "lateral inflow of --inflow-node. Required with --network."
            ),
        ),
        OptionSpec(
            name="inflow_node",
            type="string",
            examples=("J1",),
            description="Node that receives the inflow. Required with --inflow.",
        ),
        OptionSpec(
            name="recession_min",
            type="number",
            unit="min",
            min=0.0,
            description=(
                "Network table only: minutes the run lasts after the last time of "
                "the hydrograph (default 10)."
            ),
        ),
        OptionSpec(
            name="routing_step_s",
            type="number",
            unit="s",
            min=0.01,
            description="Network table only: SWMM's fixed routing step (default 0.5).",
        ),
        OptionSpec(
            name="surcharge_method",
            type="string",
            enum=(
                ("EXTRAN", "exact in pressurised flow (default)"),
                (
                    "SLOT",
                    "Preissmann slot; loses 2 to 17 % of the water when pressurised",
                ),
            ),
            description="Network table only: how SWMM treats pressurised flow.",
        ),
        OptionSpec(
            name="output_dir",
            type="string",
            required=True,
            path_role="output",
            short="-o",
            examples=("./swmm",),
            description=(
                "Directory for network.inp and network.rpt (plain files, created "
                "when missing)."
            ),
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace files that already exist.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan without effects: the files, the steps, what is missing.",
        ),
    ),
    result_schema="hydraulik-swmm/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="swmm run",
    rules=(
        "Give exactly one of --network and --inp.",
        "A network table has no inflow of its own: give --inflow and --inflow-node.",
        "Read the notices: a continuity error above 5 % means do not trust the result.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik swmm run --network ./network.csv --inflow ./inflow.csv "
                "--inflow-node J1 --output-dir ./swmm --json"
            ),
            result={"schema": "hydraulik-swmm/1"},
        ),
        Example(
            call=("hydraulik swmm run --inp ./sewer.inp -o ./swmm --check --json"),
            result={"schema": "hydraulik-plan/1"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "conflict",
        "data_error",
        "unsupported",
        "io_error",
        "missing_dependency",
        "terminated",
        "cancelled",
        "internal_error",
    ),
    i18n_pl={
        "summary": (
            "Uruchamia sieć kanalizacyjną w SWMM z hydrogramem dopływu i czyta jej "
            "szczyty."
        ),
        "description": (
            "Uruchamia EPA SWMM przez pyswmm na tabeli sieci (--network, jeden "
            "wiersz na węzeł) albo na własnym pliku SWMM w jednostkach SI (--inp, "
            "FLOW_UNITS CMS), z opcjonalnym hydrogramem dopływu w jednym węźle "
            "(--inflow, --inflow-node; tabela `time_min,discharge_m3s`, jaką daje "
            "Hydrolog). Dopiero po zakończeniu SWMM zapisuje network.inp i "
            "network.rpt w --output-dir. Wynik ma bilans wody SWMM (dopływ, odpływ, "
            "wylewy, zmagazynowana woda, jego własny błąd ciągłości) oraz szczyty "
            "każdego węzła i przewodu. Użyj dla samej sieci kanalizacyjnej; nie "
            "sprzęga sieci z powierzchnią (`model couple`) i nie czyta warstw GIS "
            "kanalizacji. pyswmm uruchamia jedną symulację na proces."
        ),
        "rules": [
            "Podaj dokładnie jedno z --network i --inp.",
            "Tabela sieci nie ma własnego dopływu: podaj --inflow i --inflow-node.",
            "Przeczytaj uwagi: błąd ciągłości powyżej 5 % oznacza wynik niewiarygodny.",
        ],
    },
)

_RAINFALL_BUILD = CommandSpec(
    name="rainfall build",
    operation_id="hydraulik_rainfall_build",
    function="hydraulik.build_rainfall",
    summary=(
        "Write a design rain as a rain table from a Hydrolog shape and a PMAXTP depth."
    ),
    description=(
        "Writes the rain table (`time_min,depth_mm`) that `model build` reads. "
        "Design: a Hydrolog hyetograph shape (--hyetograph-type, the options of "
        "`hydrolog precip hyetograph`) with a depth that you give (--total-mm) or "
        "the PMAXTP depth of IMGW-PIB for --duration-min and --probability-percent, "
        "taken from the document of `obserwator pmaxtp fetch --json` (--pmaxtp, "
        "offline) or fetched for a point through Obserwator (--latitude and "
        "--longitude, needs the network); euler_ii is built from the PMAXTP depths "
        "of every duration at that probability. Document: --hyetograph converts the "
        "result of `hydrolog precip hyetograph --json` as it is. With --check nothing "
        "is fetched. Use it for the design storm of one model; it computes no runoff "
        "(that is Hydrolog) and has no depth for durations that PMAXTP lacks."
    ),
    options=(
        OptionSpec(
            name="hyetograph_type",
            type="string",
            one_of="shape",
            enum=(
                ("block", "uniform intensity over the whole duration"),
                ("triangular", "linear rise to the peak at peak_position, then fall"),
                ("beta", "shape of a Beta density with alpha and beta"),
                (
                    "euler_ii",
                    "Euler type II of ATV-DVWK-A 118 from the PMAXTP depths of every "
                    "duration",
                ),
            ),
            description=(
                "Temporal distribution of the rain, as in `hydrolog precip "
                "hyetograph`. Exactly one of --hyetograph-type and --hyetograph."
            ),
        ),
        OptionSpec(
            name="hyetograph",
            type="string",
            path_role="input",
            one_of="shape",
            examples=("./hyetograph.json",),
            description=(
                "Document of `hydrolog precip hyetograph --json` (the envelope or its "
                "result); it carries its depth, duration and step, so no design "
                "option may be given with it."
            ),
        ),
        OptionSpec(
            name="total_mm",
            type="number",
            unit="mm",
            min=0.0,
            one_of="depth",
            examples=(40.0,),
            description=(
                "Depth of the rain. One source of the depth only; not for euler_ii, "
                "which takes the PMAXTP depths of every duration."
            ),
        ),
        OptionSpec(
            name="pmaxtp",
            type="string",
            path_role="input",
            one_of="depth",
            examples=("./pmaxtp.json",),
            description=(
                "Document of `obserwator pmaxtp fetch --json`: the depth is its "
                "quantile for --duration-min and --probability-percent. One source of "
                "the depth only."
            ),
        ),
        OptionSpec(
            name="latitude",
            type="number",
            unit="deg",
            min=-90.0,
            max=90.0,
            one_of="depth",
            examples=(52.23,),
            description=(
                "Latitude of a point in Poland; the PMAXTP depth is fetched from "
                "IMGW-PIB (network). Needs --longitude. One source of the depth only."
            ),
        ),
        OptionSpec(
            name="longitude",
            type="number",
            unit="deg",
            min=-180.0,
            max=180.0,
            examples=(21.01,),
            description="Longitude of the point of --latitude.",
        ),
        OptionSpec(
            name="method",
            type="string",
            enum=(
                ("POT", "peak over threshold (default, recommended)"),
                ("AMP", "annual maximum precipitation"),
            ),
            description="PMAXTP method for a point (--latitude); POT when not given.",
        ),
        OptionSpec(
            name="probability_percent",
            type="integer",
            unit="percent",
            min=1,
            max=99,
            examples=(10,),
            description=(
                "Probability of exceedance of the PMAXTP depth: 1, 2, 5, 10, 20 or "
                "50. Required with --pmaxtp and --latitude."
            ),
        ),
        OptionSpec(
            name="duration_min",
            type="number",
            unit="min",
            min=0.0,
            examples=(60.0,),
            description=(
                "Length of the rain, a whole number of steps. Required for a design; "
                "for PMAXTP one of 15, 30, 45, 60, 90, 120 or 180."
            ),
        ),
        OptionSpec(
            name="timestep_min",
            type="number",
            unit="min",
            min=0.0,
            description=(
                "Length of a step of the table (default 5); for euler_ii a duration "
                "that PMAXTP gives."
            ),
        ),
        OptionSpec(
            name="alpha",
            type="number",
            min=0.0,
            description="Beta only: shape of the rising limb (Hydrolog default 2).",
        ),
        OptionSpec(
            name="beta",
            type="number",
            min=0.0,
            description="Beta only: shape of the falling limb (Hydrolog default 5).",
        ),
        OptionSpec(
            name="peak_position",
            type="number",
            min=0.0,
            max=1.0,
            description=(
                "Triangular only: position of the peak in the duration, between 0 "
                "and 1 (default 0.5)."
            ),
        ),
        OptionSpec(
            name="output",
            type="string",
            required=True,
            path_role="output",
            examples=("./rain.csv",),
            description="The rain table to write (exactly one file).",
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace the file when it exists.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan without effects and without fetching anything.",
        ),
    ),
    result_schema="hydraulik-rain/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True, network=True),
    check="rainfall build",
    rules=(
        "Take the depth from one source: --total-mm, --pmaxtp or --latitude with "
        "--longitude; euler_ii needs PMAXTP.",
        "PMAXTP gives 15, 30, 45, 60, 90, 120 and 180 min at 1, 2, 5, 10, 20 and 50 %.",
        "Keep attribution and terms_notice with everything made from a PMAXTP depth: "
        "the PMAXTP terms require them; the table and the model carry them on.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik rainfall build --hyetograph-type beta --total-mm 40 "
                "--duration-min 120 --output ./rain.csv --json"
            ),
            result={"schema": "hydraulik-rain/1", "source": "design"},
        ),
        Example(
            call=(
                "hydraulik rainfall build --hyetograph-type beta --latitude 52.23 "
                "--longitude 21.01 --probability-percent 10 --duration-min 60 "
                "--output ./rain.csv --check --json"
            ),
            result={"schema": "hydraulik-plan/1"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "conflict",
        "source_unavailable",
        "missing_dependency",
        "data_error",
        "io_error",
        "calculation_error",
        "no_data",
        "terminated",
        "cancelled",
        "internal_error",
    ),
    i18n_pl={
        "summary": (
            "Zapisuje opad projektowy jako tabelę opadu z kształtu Hydrologa i "
            "wysokości PMAXTP."
        ),
        "description": (
            "Zapisuje tabelę opadu (`time_min,depth_mm`), którą czyta `model build`. "
            "Projekt: kształt hietogramu Hydrologa (--hyetograph-type, opcje "
            "`hydrolog precip hyetograph`) z wysokością podaną (--total-mm) albo "
            "wysokością PMAXTP z IMGW-PIB dla --duration-min i --probability-percent, "
            "z dokumentu `obserwator pmaxtp fetch --json` (--pmaxtp, bez sieci) albo "
            "pobraną dla punktu przez Obserwatora (--latitude i --longitude, wymaga "
            "sieci); euler_ii powstaje z wysokości PMAXTP wszystkich czasów trwania "
            "przy tym prawdopodobieństwie. Dokument: --hyetograph przelicza wynik "
            "`hydrolog precip hyetograph --json` bez zmian. Z --check niczego nie "
            "pobiera. Użyj dla deszczu projektowego jednego modelu; nie liczy odpływu "
            "(to robi Hydrolog) i nie ma wysokości dla czasów trwania, których PMAXTP "
            "nie ma."
        ),
        "rules": [
            "Wysokość weź z jednego źródła: --total-mm, --pmaxtp albo --latitude z "
            "--longitude; euler_ii wymaga PMAXTP.",
            "PMAXTP daje 15, 30, 45, 60, 90, 120 i 180 min przy 1, 2, 5, 10, 20 i "
            "50 %.",
            "Zachowaj attribution i terms_notice przy wszystkim, co powstaje z "
            "wysokości PMAXTP: wymaga ich regulamin PMAXTP; tabela i model niosą je "
            "dalej.",
        ],
    },
)

_BOUNDARY_BUILD = CommandSpec(
    name="boundary build",
    operation_id="hydraulik_boundary_build",
    function="hydraulik.build_boundary",
    summary="Write a producer's series or harmonics as a boundary file of a model.",
    description=(
        "Reads one producer's file and writes it as a hydraulik-boundary/1 NetCDF "
        "file (docs/BOUNDARY.md), the boundary that the engines' writers take. "
        "--hydrograph takes a node hydrograph of `hydrolog route network "
        "--output-dir` (hydrolog_node-hydrograph_<id>.csv, a discharge from --start); "
        "--series the CSV or JSON of `obserwator series export` (sea_level becomes a "
        "water level, Q a discharge); --harmonics the result of `oceanolog tide "
        "harmonics --json` (a harmonic water level on its series_datum). The file has "
        "one place, --name at --x and --y, which is also its boundary. Levels on "
        "different datums are never mixed: a water level always names its datum and "
        "epoch, and only an explicit --datum-shift (the result of `oceanolog sealevel "
        "datum --json`) moves it to another datum. Use it once per gauge or river "
        "mouth; it reads no network and computes no tide or flow."
    ),
    options=(
        OptionSpec(
            name="hydrograph",
            type="string",
            path_role="input",
            one_of="input",
            examples=("./hydrolog_node-hydrograph_J2.csv",),
            description=(
                "Node hydrograph of `hydrolog route network --output-dir` (time_min, "
                "discharge_m3s): a discharge; needs --start. Exactly one of "
                "--hydrograph, --series and --harmonics."
            ),
        ),
        OptionSpec(
            name="series",
            type="string",
            path_role="input",
            one_of="input",
            examples=("./sea_level.csv",),
            description=(
                "CSV or JSON of `obserwator series export` (obserwator-series-csv, "
                "obserwator-series-export/1) with sea_level [m] or Q [m3/s]; a sea "
                "level needs --datum-name and --datum-epoch."
            ),
        ),
        OptionSpec(
            name="harmonics",
            type="string",
            path_role="input",
            one_of="input",
            examples=("./harmonics.json",),
            description=(
                "Result of `oceanolog tide harmonics --json` "
                "(oceanolog-tide-harmonics/1) with one analysis; needs --datum-epoch."
            ),
        ),
        OptionSpec(
            name="name",
            type="string",
            required=True,
            examples=("sea",),
            description="Name of the place and of its boundary, for example sea.",
        ),
        OptionSpec(
            name="x",
            type="number",
            required=True,
            unit="m",
            examples=(501000.0,),
            description=(
                "Easting of the place in --crs (degrees of longitude for a "
                "geographic CRS)."
            ),
        ),
        OptionSpec(
            name="y",
            type="number",
            required=True,
            unit="m",
            examples=(601000.0,),
            description=(
                "Northing of the place in --crs (degrees of latitude for a "
                "geographic CRS)."
            ),
        ),
        OptionSpec(
            name="crs",
            type="string",
            required=True,
            pattern=r"EPSG:[1-9][0-9]*",
            examples=("EPSG:2180",),
            description="CRS of --x and --y as EPSG:<code>, for example EPSG:2180.",
        ),
        OptionSpec(
            name="start",
            type="string",
            examples=("2026-01-01T00:00:00Z",),
            description=(
                "UTC instant (ISO 8601) of minute 0 of the hydrograph. Required with "
                "--hydrograph, refused otherwise."
            ),
        ),
        OptionSpec(
            name="datum_name",
            type="string",
            examples=("PL-EVRF2007-NH",),
            description=(
                "Datum of an Obserwator sea level (the gauge's sea_level_datum); "
                "--series only, not for a discharge."
            ),
        ),
        OptionSpec(
            name="datum_epoch",
            type="string",
            examples=("2000.0",),
            description=(
                "Epoch of the datum: with --datum-name for an Obserwator sea level, "
                "or alone for --harmonics, whose document names its series_datum."
            ),
        ),
        OptionSpec(
            name="datum_shift",
            type="string",
            path_role="input",
            examples=("./datum.json",),
            description=(
                "Result of `oceanolog sealevel datum --json` "
                "(oceanolog-sealevel-datum/1): its shift_m moves the water level from "
                "its series_datum to its datum."
            ),
        ),
        OptionSpec(
            name="constituents",
            type="array",
            items="string",
            examples=(["M2", "S2", "K1", "O1"],),
            description=(
                "Constituents to keep, as the harmonics name them; the significant "
                "ones when not given. --harmonics only."
            ),
        ),
        OptionSpec(
            name="output",
            type="string",
            required=True,
            path_role="output",
            examples=("./sea.nc",),
            description="The boundary file to write, a .nc file (exactly one file).",
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace the file when it exists.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan without effects; the input is read and checked.",
        ),
    ),
    result_schema="hydraulik-boundary/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="boundary build",
    rules=(
        "Give exactly one producer's file: --hydrograph with --start, --series, or "
        "--harmonics with --datum-epoch.",
        "Name the datum of an Obserwator sea level (--datum-name, --datum-epoch): its "
        "exports name none. Never mix levels on different datums; only --datum-shift "
        "moves one.",
        "Keep attribution and terms_notice with everything made from the boundary: "
        "the providers' terms require them, and the file carries them on.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik boundary build --series ./sea_level.csv --name sea "
                "--x 501000 --y 601000 --crs EPSG:2180 --datum-name PL-EVRF2007-NH "
                "--datum-epoch 2000.0 --output ./sea.nc --json"
            ),
            result={"schema": "hydraulik-boundary/1", "kind": "timeSeries"},
        ),
        Example(
            call=(
                "hydraulik boundary build --harmonics ./harmonics.json --name sea "
                "--x 501000 --y 601000 --crs EPSG:2180 --datum-epoch 2000.0 "
                "--datum-shift ./datum.json --constituents M2,S2,K1,O1 "
                "--output ./tide.nc --json"
            ),
            result={"schema": "hydraulik-boundary/1", "kind": "harmonic"},
        ),
        Example(
            call=(
                "hydraulik boundary build --hydrograph "
                "./hydrolog_node-hydrograph_J2.csv --name river --x 501000 "
                "--y 600050 --crs EPSG:2180 --start 2026-01-01T00:00:00Z "
                "--output ./river.nc --check --json"
            ),
            result={"schema": "hydraulik-plan/1"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "conflict",
        "data_error",
        "missing_dependency",
        "io_error",
        "terminated",
        "cancelled",
        "internal_error",
    ),
    i18n_pl={
        "summary": (
            "Zapisuje szereg albo harmoniczne producenta jako plik brzegowy modelu."
        ),
        "description": (
            "Czyta plik jednego producenta i zapisuje go jako plik NetCDF "
            "hydraulik-boundary/1 (docs/BOUNDARY.md), warunek brzegowy, który "
            "przyjmują zapisy silników. --hydrograph przyjmuje hydrogram węzła z "
            "`hydrolog route network --output-dir` (hydrolog_node-hydrograph_<id>.csv, "
            "przepływ od --start); --series CSV albo JSON z `obserwator series export` "
            "(sea_level staje się poziomem wody, Q przepływem); --harmonics wynik "
            "`oceanolog tide harmonics --json` (harmoniczny poziom wody na jego "
            "series_datum). Plik ma jedno miejsce, --name w --x i --y, które jest też "
            "jego brzegiem. Poziomów na różnych układach wysokościowych nigdy się nie "
            "miesza: poziom wody zawsze podaje swój układ i epokę, a na inny układ "
            "przenosi go tylko jawne --datum-shift (wynik `oceanolog sealevel datum "
            "--json`). Użyj raz na wodowskaz albo ujście rzeki; nie korzysta z sieci "
            "i nie liczy pływu ani przepływu."
        ),
        "rules": [
            "Podaj dokładnie jeden plik producenta: --hydrograph z --start, --series "
            "albo --harmonics z --datum-epoch.",
            "Podaj układ wysokościowy poziomu morza z Obserwatora (--datum-name, "
            "--datum-epoch): jego eksporty go nie podają. Nigdy nie mieszaj poziomów "
            "na różnych układach; przenosi je tylko --datum-shift.",
            "Zachowaj attribution i terms_notice przy wszystkim, co powstaje z "
            "warunku brzegowego: wymagają ich regulaminy dostawców, a plik niesie je "
            "dalej.",
        ],
    },
)

_BOUNDARY_READ = CommandSpec(
    name="boundary read",
    operation_id="hydraulik_boundary_read",
    function="hydraulik.read_boundary",
    summary="Describe a boundary file: its places, datum, time and series.",
    description=(
        "Reads a hydraulik-boundary/1 NetCDF file (docs/BOUNDARY.md), written by "
        "`boundary build` or by another producer of the contract such as Koga, and "
        "returns its metadata and a summary of each series (minimum, maximum, missing "
        "values) or its constituents, not the values. Use it to check a boundary "
        "before a model takes it: its places, CRS, datum and period. It changes "
        "nothing. Kinds this version does not read (timeSeriesProfile, qh) are "
        "refused, never averaged."
    ),
    options=(
        OptionSpec(
            name="boundary",
            type="string",
            required=True,
            path_role="input",
            examples=("./sea.nc",),
            description="The hydraulik-boundary/1 NetCDF file.",
        ),
    ),
    result_schema="hydraulik-boundary/1",
    effects=Effects(),
    check=None,
    rules=(
        "Compare the datum of the boundary with the datum of the model's terrain: "
        "a water level on another datum is refused, not converted.",
    ),
    examples=(
        Example(
            call="hydraulik boundary read --boundary ./sea.nc --json",
            result={"schema": "hydraulik-boundary/1", "files": []},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "data_error",
        "missing_dependency",
        "internal_error",
    ),
    i18n_pl={
        "summary": (
            "Opisuje plik brzegowy: jego miejsca, układ wysokościowy, czas i szeregi."
        ),
        "description": (
            "Czyta plik NetCDF hydraulik-boundary/1 (docs/BOUNDARY.md), zapisany przez "
            "`boundary build` albo innego producenta kontraktu, np. Kogę, i zwraca "
            "jego metadane i podsumowanie każdego szeregu (minimum, maksimum, braki) "
            "albo jego składowe, nie wartości. Użyj, aby sprawdzić warunek brzegowy "
            "przed użyciem w modelu: miejsca, układ współrzędnych, układ wysokościowy "
            "i okres. Niczego nie zmienia. Rodzaje, których ta wersja nie czyta "
            "(timeSeriesProfile, qh), są odrzucane, nigdy uśredniane."
        ),
        "rules": [
            "Porównaj układ wysokościowy warunku brzegowego z układem terenu modelu: "
            "poziom wody na innym układzie jest odrzucany, nie przeliczany."
        ],
    },
)

COMMANDS: tuple[CommandSpec, ...] = (
    _COMMANDS_LIST,
    _COMMANDS_SCHEMA,
    _COMMANDS_GUIDE,
    _CONFIG_SHOW,
    _ENGINES_CHECK,
    _TERRAIN_DOWNLOAD,
    _RAINFALL_BUILD,
    _BOUNDARY_BUILD,
    _BOUNDARY_READ,
    _MODEL_BUILD,
    _MODEL_RUN,
    _MODEL_COUPLE,
    _RESULTS_READ,
    _RESULTS_EXPORT,
    _SWMM_RUN,
)
"""Every command of Hydraulik, in the order of ``commands list``."""

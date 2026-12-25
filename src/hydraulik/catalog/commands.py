"""The commands of Hydraulik, declared once (AGI-1.1).

Each entry is a :class:`~hydraulik.catalog.spec.CommandSpec`. The CLI, the public
functions, ``AGENTS.md`` and ``llms.txt`` follow this list; a contract test checks
that they do.
"""

from __future__ import annotations

from hydraulik._formula_constants import CONSTANTS
from hydraulik.catalog.spec import (
    CommandSpec,
    Effects,
    Example,
    OptionSpec,
    RemovedOption,
)

__all__ = ["COMMANDS", "COMMAND_PATTERN"]

_LAW = CONSTANTS["exchange_law"]
"""The constants of the spec ``exchange_law``: the defaults of ``model couple``."""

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
            pl="Nazwa polecenia, `<grupa> <polecenie>`, jak w `commands list`.",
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
            pl="Który przewodnik wygenerować.",
            pl_enum=(
                "AGENTS.md tego repozytorium",
                "llms.txt z odnośnikami do dokumentów",
                "zwarty blok do AGENTS.md innego repozytorium",
            ),
        ),
        OptionSpec(
            name="inject",
            type="string",
            path_role="output",
            description=(
                "AGENTS.md of a consumer repository whose hydraulik block is replaced "
                "(format agents-md-block only)."
            ),
            pl=(
                "AGENTS.md innego repozytorium, w którym zostanie zastąpiony blok "
                "hydraulik (tylko format agents-md-block)."
            ),
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan the injection without changing the file.",
            pl="Zaplanuj wstawienie bez zmiany pliku.",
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
        "found. Do not use it to check that an engine works: use `engines list`."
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
            "silnik działa: użyj `engines list`."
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

_ENGINES_LIST = CommandSpec(
    name="engines list",
    operation_id="hydraulik_engines_list",
    function="hydraulik.list_engines",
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
            pl=(
                "Polecenia, które muszą dać się tu uruchomić; gdy któreś nie może, "
                "wywołanie kończy się błędem missing_dependency."
            ),
            pl_enum=(
                "jest Kartograf",
                "jest zainstalowany Hydrolog",
                "są zainstalowane pakiety rastrów i warstw wektorowych",
                "jest SFINCS i odczyt NetCDF",
                "jest odczyt NetCDF",
                "jest zapis NetCDF i rastrów",
                "jest zainstalowany SWMM (pyswmm)",
                "jest zapis NetCDF i pyproj",
                "jest odczyt NetCDF i pyproj",
                "jest biblioteka SFINCS, pyswmm i odczyt NetCDF",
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
            call="hydraulik engines list --json",
            result={"schema": "hydraulik-engines/1"},
        ),
        Example(
            call="hydraulik engines list --require 'model run' --json",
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
        "or counties of the area) and soil (the hydrologic soil groups of the least "
        "permeable SoilGrids layer of 0 to 100 cm as a GeoTIFF: 1 A, 2 B, 3 C, 4 D, 0 "
        "no data). The area is --bbox with --crs, or "
        "--geometry (a vector file). Before the first byte is fetched Kartograf is "
        "asked for its plan of every product, and a conflict in any of them (a file "
        "that exists, a directory inside a store) fails the whole call; --force "
        "replaces files. A file that Kartograf's own store already has is copied from "
        "it (the notice from_store names its version) and only the rest is downloaded. "
        "It needs a Kartograf that implements the data-output "
        "convention (Nogat DEV section 19: its output_dir is a plain target, "
        "path_role output): an older one is refused with missing_dependency and "
        "`engines list` says so. Poland only. Use it to fetch the inputs of `model "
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
            pl=(
                "Prostokąt obszaru: min_x,min_y,max_x,max_y (x to wschód albo długość "
                "geograficzna) w układzie --crs. Wymaga --crs. Dokładnie jedno z "
                "--bbox i --geometry."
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
            pl=(
                "Układ współrzędnych --bbox, jeden z przyjmowanych przez Kartografa "
                "(EPSG:2180, EPSG:4326, EPSG:2176 do 2179, EPSG:5514, EPSG:3045)."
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
            pl=(
                "Plik wektorowy (GeoPackage albo Shapefile) z obszarem; obszarem jest "
                "jego zasięg."
            ),
        ),
        OptionSpec(
            name="layer",
            type="string",
            examples=("catchment",),
            description="Layer of --geometry (the first layer when not given).",
            pl="Warstwa z --geometry (pierwsza, gdy jej nie podano).",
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
            pl="Co pobrać; bez tej opcji wszystkie trzy.",
            pl_enum=(
                "model terenu NMT 1 m jako jeden GeoTIFF w EPSG:2180",
                "GeoPackage BDOT10k powiatów obszaru",
                "grupy hydrologiczne gleby (HSG) jako GeoTIFF",
            ),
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
            pl=(
                "Katalog na pliki (zwykłe pliki, podkatalog na każdy produkt; "
                "powstaje, gdy go nie ma)."
            ),
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace files that already exist.",
            pl="Zastąp pliki, które już istnieją.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description=(
                "Plan without effects: Kartograf is asked for its plan of every "
                "product; nothing is fetched or written."
            ),
            pl=(
                "Plan bez skutków: Kartograf podaje swój plan dla każdego produktu; "
                "nic nie jest pobierane ani zapisywane."
            ),
        ),
    ),
    result_schema="hydraulik-terrain/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True, network=True),
    check="terrain download",
    computation_version=3,
    rules=(
        "Give --bbox with --crs, or --geometry; the elevation is cut to that area and "
        "the BDOT10k counties that it touches are fetched whole (about 100 MB each).",
        "Run `engines list --require 'terrain download'` first: Kartograf must write "
        "plain files with --output-dir, which versions before the data-output "
        "convention do not.",
        "Keep attribution and terms_notice with what you make of the data: Kartograf "
        "writes the lines G (GUGiK) and SG (SoilGrids) into ATTRIBUTION.txt of each "
        "product directory, and model build carries them on.",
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
            "najsłabiej przepuszczalnej warstwy SoilGrids do 100 cm jako GeoTIFF: 1 A, "
            "2 B, 3 C, 4 D, 0 brak danych). Obszarem jest "
            "--bbox z --crs albo --geometry (plik wektorowy). Przed pobraniem "
            "pierwszego bajtu Kartograf podaje swój plan dla każdego produktu, a "
            "konflikt w którymkolwiek (plik istnieje, katalog w magazynie) przerywa "
            "całe wywołanie; --force zastępuje pliki. Plik, który magazyn Kartografa "
            "już ma, jest z niego kopiowany (uwaga from_store podaje jego wersję), a "
            "pobierana jest tylko reszta. Wymaga Kartografa z konwencją "
            "zapisu danych (Nogat DEV, rozdział 19: jego output_dir to zwykły cel, "
            "path_role output): starszy jest odrzucany błędem missing_dependency, a "
            "`engines list` o tym mówi. Tylko Polska. Użyj do pobrania danych dla "
            "`model build`; nie czyta ani nie zmienia danych."
        ),
        "rules": [
            "Podaj --bbox z --crs albo --geometry; teren jest przycinany do obszaru, a "
            "powiaty BDOT10k, których dotyka, są pobierane w całości (ok. 100 MB "
            "każdy).",
            "Najpierw uruchom `engines list --require 'terrain download'`: Kartograf "
            "musi zapisywać zwykłe pliki przez --output-dir, czego wersje sprzed "
            "konwencji zapisu danych nie robią.",
            "Zachowaj attribution i terms_notice przy tym, co powstaje z danych: "
            "Kartograf zapisuje linie G (GUGiK) i SG (SoilGrids) do ATTRIBUTION.txt "
            "katalogu każdego produktu, a model build niesie je dalej.",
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
        "Writes a SFINCS model into --output-dir: the elevation rasters on a regular "
        "grid of --dx-m cells, the rain of `rainfall build`, the boundaries of "
        "`boundary build`, Manning n and the SCS curve number from rasters or the "
        "BDOT10k land cover, the outflow and water-level edges and the stations. Use "
        "it to make the model for `model run` or `model couple`; not to download data "
        "(`terrain download`). Limits: a regular grid of at most 25 million cells, no "
        "subgrid or quadtree; nothing is guessed: a domain cell without elevation or "
        "Manning n is an error, and a water level on another datum than the terrain is "
        "refused. Inputs: docs/USAGE.md §5; land-cover values: docs/LAND_COVER.md."
    ),
    options=(
        OptionSpec(
            name="dem_file",
            type="array",
            items="string",
            required=True,
            path_role="input",
            examples=(["./nmt_1m.tif"],),
            description=(
                "Elevation rasters [m] (GeoTIFF, projected CRS with an EPSG code, for "
                "Poland EPSG:2180); the first sets the CRS and wins where they "
                "overlap, the next fill its gaps."
            ),
            pl=(
                "Rastry wysokości [m] (GeoTIFF, układ rzutowany z kodem EPSG, dla "
                "Polski EPSG:2180); pierwszy ustala układ i wygrywa tam, gdzie się "
                "nakładają, następne wypełniają jego luki."
            ),
        ),
        OptionSpec(
            name="dx_m",
            type="number",
            required=True,
            unit="m",
            min=0.1,
            examples=(5.0,),
            description="Cell size of the grid [m]; a finer terrain is averaged to it.",
            pl=(
                "Rozmiar komórki siatki [m]; dokładniejszy teren jest do niej "
                "uśredniany."
            ),
        ),
        OptionSpec(
            name="bbox",
            type="array",
            items="number",
            one_of="domain",
            examples=([361500.0, 504000.0, 363000.0, 505500.0],),
            description=(
                "Domain rectangle min_x,min_y,max_x,max_y in --crs (x is east or "
                "longitude); with neither it nor --geometry the domain is every cell "
                "with elevation."
            ),
            pl=(
                "Prostokąt obszaru min_x,min_y,max_x,max_y w --crs (x to wschód albo "
                "długość geograficzna); bez niego i bez --geometry obszarem jest każda "
                "komórka z wysokością."
            ),
        ),
        OptionSpec(
            name="crs",
            type="string",
            examples=("EPSG:2180",),
            description="CRS of --bbox, for example EPSG:2180 or EPSG:4326.",
            pl="Układ współrzędnych --bbox, np. EPSG:2180 albo EPSG:4326.",
        ),
        OptionSpec(
            name="geometry",
            type="string",
            path_role="input",
            one_of="domain",
            examples=("./catchment.gpkg",),
            description=(
                "Domain polygon within the terrain (GeoPackage, GeoJSON, Shapefile): "
                "the cells whose centre lies inside it."
            ),
            pl=(
                "Wielokąt obszaru w granicach terenu (GeoPackage, GeoJSON, Shapefile): "
                "komórki, których środek leży w nim."
            ),
        ),
        OptionSpec(
            name="layer",
            type="string",
            examples=("catchment",),
            description="Layer of --geometry (default: the first).",
            pl="Warstwa z --geometry (domyślnie pierwsza).",
        ),
        OptionSpec(
            name="manning_n",
            type="number",
            unit="s/m^(1/3)",
            min=0.001,
            max=1.0,
            one_of="roughness",
            examples=(0.05,),
            description=(
                "Uniform Manning n [s/m^(1/3)]; 0.04 without a roughness option or "
                "--landcover-file."
            ),
            pl=(
                "Jednakowe n Manninga [s/m^(1/3)]; 0.04 bez opcji szorstkości i bez "
                "--landcover-file."
            ),
        ),
        OptionSpec(
            name="manning_file",
            type="string",
            path_role="input",
            one_of="roughness",
            examples=("./manning.tif",),
            description="Raster of Manning n [s/m^(1/3)] that covers the domain.",
            pl="Raster n Manninga [s/m^(1/3)] pokrywający obszar.",
        ),
        OptionSpec(
            name="curve_number_file",
            type="string",
            path_role="input",
            one_of="infiltration",
            examples=("./cn.tif",),
            description=(
                "Raster of the SCS curve number (spec scs_retention); needs "
                "--rain-file."
            ),
            pl="Raster liczby CN SCS (specyfikacja scs_retention); wymaga --rain-file.",
        ),
        OptionSpec(
            name="retention_file",
            type="string",
            path_role="input",
            one_of="infiltration",
            examples=("./retention.tif",),
            description=(
                "Raster of the SCS retention S [mm] (spec scs_curve_number); needs "
                "--rain-file."
            ),
            pl=(
                "Raster retencji S SCS [mm] (specyfikacja scs_curve_number); wymaga "
                "--rain-file."
            ),
        ),
        OptionSpec(
            name="rain_file",
            type="string",
            path_role="input",
            examples=("./rain.csv",),
            description=(
                "Rain table (time_min, depth_mm) of `rainfall build`; it starts with "
                "the model."
            ),
            pl=(
                "Tabela opadu (time_min, depth_mm) z `rainfall build`; zaczyna się "
                "razem z modelem."
            ),
        ),
        OptionSpec(
            name="boundary_file",
            type="array",
            items="string",
            path_role="input",
            examples=(["./sea.nc", "./river.nc"],),
            description=(
                "A hydraulik-boundary/1 file of `boundary build`, once per file: a "
                "water level [m] drives --water-level-edge-file, a discharge [m3/s] "
                "enters at its place inside the domain, off its edge."
            ),
            pl=(
                "Plik hydraulik-boundary/1 z `boundary build`, raz na plik: poziom "
                "wody [m] działa na --water-level-edge-file, przepływ [m3/s] wpływa w "
                "swoim miejscu wewnątrz obszaru, poza jego krawędzią."
            ),
        ),
        OptionSpec(
            name="water_level_edge_file",
            type="string",
            path_role="input",
            examples=("./sea_edge.gpkg",),
            description=(
                "Lines or polygons; the edge cells of the domain they touch take the "
                "water level of --boundary-file (required with one, refused without)."
            ),
            pl=(
                "Linie albo wielokąty; komórki krawędzi obszaru, których dotykają, "
                "przyjmują poziom wody z --boundary-file (wymagane, gdy jest poziom "
                "wody, odrzucane bez niego)."
            ),
        ),
        OptionSpec(
            name="water_level_edge_layer",
            type="string",
            description="Layer of --water-level-edge-file (default: the first).",
            pl="Warstwa z --water-level-edge-file (domyślnie pierwsza).",
        ),
        OptionSpec(
            name="datum_name",
            type="string",
            examples=("PL-EVRF2007-NH",),
            description=(
                "Vertical datum of the terrain, with --datum-epoch; required with a "
                "water level."
            ),
            pl=(
                "Układ wysokościowy terenu, razem z --datum-epoch; wymagany przy "
                "poziomie wody."
            ),
        ),
        OptionSpec(
            name="datum_epoch",
            type="string",
            examples=("2000.0",),
            description="Epoch of --datum-name, for example 2000.0.",
            pl="Epoka --datum-name, np. 2000.0.",
        ),
        OptionSpec(
            name="start",
            type="string",
            format="date-time",
            examples=("2026-01-01T00:00:00Z",),
            description=(
                "Start (UTC, ISO 8601) inside the span of the time-series boundaries; "
                "default: the start of that span, else 2000-01-01T00:00:00Z."
            ),
            pl=(
                "Początek (UTC, ISO 8601) w okresie szeregów brzegowych; domyślnie "
                "początek tego okresu, a bez niego 2000-01-01T00:00:00Z."
            ),
        ),
        OptionSpec(
            name="end",
            type="string",
            format="date-time",
            examples=("2026-01-02T00:00:00Z",),
            description=(
                "End (UTC, ISO 8601) inside that span; default: its end, else the end "
                "of the rain plus --recession-min."
            ),
            pl=(
                "Koniec (UTC, ISO 8601) w tym okresie; domyślnie jego koniec, a bez "
                "niego koniec opadu plus --recession-min."
            ),
        ),
        OptionSpec(
            name="recession_min",
            type="number",
            unit="min",
            min=0.0,
            description=(
                "Time the model runs after the rain [min], 60 by default; needs "
                "--rain-file, not with --end or a time-series boundary."
            ),
            pl=(
                "Czas, przez jaki model działa po opadzie [min], domyślnie 60; wymaga "
                "--rain-file, nie z --end ani z szeregiem brzegowym."
            ),
        ),
        OptionSpec(
            name="outlet_file",
            type="string",
            path_role="input",
            examples=("./outlet.gpkg",),
            description=(
                "Lines, points or polygons; the edge cells of the domain they touch "
                "become outflow cells."
            ),
            pl=(
                "Linie, punkty albo wielokąty; komórki krawędzi obszaru, których "
                "dotykają, stają się komórkami odpływu."
            ),
        ),
        OptionSpec(
            name="outlet_layer",
            type="string",
            description="Layer of --outlet-file (default: the first).",
            pl="Warstwa z --outlet-file (domyślnie pierwsza).",
        ),
        OptionSpec(
            name="observation_points_file",
            type="string",
            path_role="input",
            examples=("./stations.csv",),
            description=(
                "CSV of stations (name, x_m, y_m [m] in the model CRS) where SFINCS "
                "writes the water level."
            ),
            pl=(
                "CSV stacji (name, x_m, y_m [m] w układzie modelu), w których SFINCS "
                "zapisuje poziom wody."
            ),
        ),
        OptionSpec(
            name="cross_sections_file",
            type="string",
            path_role="input",
            examples=("./sections.gpkg",),
            description=(
                "Lines with a column `name` through which SFINCS writes the discharge; "
                "drawn from the left bank to the right one, the flow downstream is "
                "positive."
            ),
            pl=(
                "Linie z kolumną `name`, przez które SFINCS zapisuje przepływ; dla "
                "linii narysowanej od lewego do prawego brzegu przepływ w dół rzeki "
                "jest dodatni."
            ),
        ),
        OptionSpec(
            name="cross_sections_layer",
            type="string",
            description="Layer of --cross-sections-file (default: the first).",
            pl="Warstwa z --cross-sections-file (domyślnie pierwsza).",
        ),
        OptionSpec(
            name="map_interval_min",
            type="number",
            unit="min",
            min=0.0,
            description=(
                "Time between two maps of the water depth [min]; default: only the "
                "start and the end. The run must be a whole number of intervals."
            ),
            pl=(
                "Czas między mapami głębokości wody [min]; domyślnie tylko początek i "
                "koniec. Przebieg musi mieć całkowitą liczbę odstępów."
            ),
        ),
        OptionSpec(
            name="maxima_interval_min",
            type="number",
            unit="min",
            min=0.0,
            description=(
                "Time between two maps of the maxima [min], each of its own interval; "
                "default: one for the whole run. The run must be a whole number of "
                "intervals."
            ),
            pl=(
                "Czas między mapami maksimów [min], każda z własnego odstępu; "
                "domyślnie jedna z całego przebiegu. Przebieg musi mieć całkowitą "
                "liczbę odstępów."
            ),
        ),
        OptionSpec(
            name="series_interval_s",
            type="number",
            unit="s",
            min=0.0,
            description=(
                "Time between two values at the stations and the cross-sections [s], "
                "60 by default; each is that of the moment, not a mean."
            ),
            pl=(
                "Czas między wartościami na stacjach i w przekrojach [s], domyślnie "
                "60; każda jest z danej chwili, nie średnia."
            ),
        ),
        OptionSpec(
            name="landcover_file",
            type="string",
            path_role="input",
            examples=("./data/landcover/1465.gpkg",),
            description=(
                "BDOT10k GeoPackage of `terrain download` whose classes give Manning "
                "n and, with a soil group, the curve number (checked in "
                "hydraulik_manning.tif and hydraulik_curve-number.tif); not with "
                "--manning-n or --manning-file."
            ),
            pl=(
                "GeoPackage BDOT10k z `terrain download`, którego klasy dają n "
                "Manninga, a z grupą gleby także liczbę CN (do sprawdzenia w "
                "hydraulik_manning.tif i hydraulik_curve-number.tif); nie z "
                "--manning-n ani --manning-file."
            ),
        ),
        OptionSpec(
            name="hsg_file",
            type="string",
            path_role="input",
            examples=("./data/soil/hsg.tif",),
            description=(
                "Raster of soil groups (uint8: 1 A to 4 D, 0 no data; nearest cell; a "
                "wetland of --landcover-file is D); needs --landcover-file and "
                "--rain-file, not with --curve-number-file or --retention-file."
            ),
            pl=(
                "Raster grup gleby (uint8: 1 A do 4 D, 0 brak danych; najbliższa "
                "komórka; mokradło z --landcover-file to D); wymaga --landcover-file i "
                "--rain-file, nie z --curve-number-file ani --retention-file."
            ),
        ),
        OptionSpec(
            name="default_hsg",
            type="string",
            enum=(
                ("A", "high infiltration: sand, loamy sand"),
                ("B", "moderate infiltration: sandy loam"),
                (
                    "C",
                    "slow infiltration: loam, silt loam, silt, sandy clay loam, clay "
                    "loam, silty clay loam",
                ),
                ("D", "very slow infiltration: sandy clay, silty clay, clay"),
            ),
            examples=("C",),
            description=(
                "Soil group where --hsg-file has none, or everywhere without it; needs "
                "--landcover-file and --rain-file."
            ),
            pl=(
                "Grupa gleby tam, gdzie --hsg-file jej nie ma, albo wszędzie bez "
                "niego; wymaga --landcover-file i --rain-file."
            ),
            pl_enum=(
                "duża infiltracja: piasek, piasek gliniasty",
                "umiarkowana infiltracja: glina piaszczysta",
                (
                    "mała infiltracja: glina, glina pylasta, pył, glina "
                    "piaszczysto-ilasta, glina ilasta, glina pylasto-ilasta"
                ),
                "bardzo mała infiltracja: ił piaszczysty, ił pylasty, ił",
            ),
        ),
        OptionSpec(
            name="classes_file",
            type="string",
            path_role="input",
            examples=("./classes.csv",),
            description=(
                "CSV that replaces values of the class table (docs/LAND_COVER.md); "
                "needs --landcover-file."
            ),
            pl=(
                "CSV, który zastępuje wartości tabeli klas (docs/LAND_COVER.md); "
                "wymaga --landcover-file."
            ),
        ),
        OptionSpec(
            name="building_raise_m",
            type="number",
            unit="m",
            min=0.0,
            examples=(3.0,),
            description=(
                "Height [m] that raises cells half or more under roofs, so water runs "
                "round buildings (0, the default: roofs are ground); needs "
                "--landcover-file."
            ),
            pl=(
                "Wysokość [m], o którą są podnoszone komórki w połowie lub więcej pod "
                "dachami, aby woda opływała budynki (0, domyślnie: dachy są gruntem); "
                "wymaga --landcover-file."
            ),
        ),
        OptionSpec(
            name="output_dir",
            type="string",
            required=True,
            path_role="output",
            short="-o",
            examples=("./model",),
            description="Directory for the model files, created if missing.",
            pl="Katalog na pliki modelu; powstaje, gdy go nie ma.",
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace files that already exist.",
            pl="Zastąp pliki, które już istnieją.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description=(
                "Plan without effects: the files, the grid, the period and what is "
                "missing."
            ),
            pl="Plan bez skutków: pliki, siatka, okres i czego brakuje.",
        ),
    ),
    result_schema="hydraulik-model/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="model build",
    computation_version=10,
    rules=(
        "Without --outlet-file and --water-level-edge-file the boundary is closed: "
        "all the rain stays in the model.",
        "Land-cover values are literature values that nobody has calibrated: read "
        "`landcover` of the result and change them with --classes-file.",
        "Give the terrain in a CRS that keeps areas (Poland: EPSG:2180); one more than "
        "1 % off, such as EPSG:3857, is refused. Every area is the projection's.",
        "Infiltration is on only with --curve-number-file, --retention-file, "
        "or --landcover-file with --hsg-file or --default-hsg.",
        "Water levels of --boundary-file are all time series or all tides, on the "
        "datum of the terrain (never shifted); a tide without rain needs --end; u, v, "
        "salinity and temperature are refused.",
        "Read the notices: the defaults applied, the gaps of the curve numbers and the "
        "values filled in the gaps of the boundaries.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik model build --dem-file ./nmt_1m.tif --dx-m 5 --rain-file "
                "./rain.csv --output-dir ./model --json"
            ),
            result={"schema": "hydraulik-model/1"},
        ),
        Example(
            call=(
                "hydraulik model build --dem-file ./nmt_1m.tif --dx-m 5 --bbox "
                "361500,504000,363000,505500 --crs EPSG:2180 --rain-file ./rain.csv "
                "--output-dir ./model --check --json"
            ),
            result={"schema": "hydraulik-plan/1"},
        ),
        Example(
            call=(
                "hydraulik model build --dem-file ./data/elevation/nmt.tif --dx-m 5 "
                "--landcover-file ./data/landcover/1465.gpkg --hsg-file "
                "./data/soil/hsg.tif --default-hsg C --rain-file ./rain.csv "
                "--output-dir ./model --json"
            ),
            result={"schema": "hydraulik-model/1"},
        ),
        Example(
            call=(
                "hydraulik model build --dem-file ./bay.tif --dx-m 50 --boundary-file "
                "./sea.nc --water-level-edge-file ./sea_edge.gpkg --datum-name "
                "PL-EVRF2007-NH --datum-epoch 2000.0 --output-dir ./model --json"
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
            "Zapisuje model SFINCS w --output-dir: rastry wysokości na regularnej "
            "siatce komórek --dx-m, opad z `rainfall build`, warunki brzegowe z "
            "`boundary build`, n Manninga i liczbę CN SCS z rastrów albo pokrycia "
            "terenu BDOT10k, krawędzie odpływu i poziomu wody oraz stacje. Użyj, aby "
            "przygotować model dla `model run` lub `model couple`; nie do pobierania "
            "danych (`terrain download`). Ograniczenia: regularna siatka najwyżej 25 "
            "milionów komórek, bez subgrid i quadtree; niczego się nie zgaduje: "
            "komórka obszaru bez wysokości lub n Manninga to błąd, a poziom wody w "
            "innym układzie wysokościowym niż teren jest odrzucany. Dane wejściowe: "
            "docs/USAGE.md §5; wartości pokrycia terenu: docs/LAND_COVER.md."
        ),
        "rules": [
            "Bez --outlet-file i --water-level-edge-file brzeg jest zamknięty: cały "
            "opad zostaje w modelu.",
            "Wartości pokrycia terenu pochodzą z literatury i nikt ich nie "
            "skalibrował: sprawdź `landcover` w wyniku, a wartości zmień przez "
            "--classes-file.",
            "Podaj teren w układzie, który zachowuje powierzchnie (Polska: EPSG:2180); "
            "układ z błędem ponad 1 %, np. EPSG:3857, jest odrzucany. Każda "
            "powierzchnia jest liczona w odwzorowaniu.",
            "Infiltracja działa tylko z --curve-number-file, --retention-file "
            "albo z --landcover-file i --hsg-file lub --default-hsg.",
            "Poziomy wody z --boundary-file to same szeregi czasowe albo same pływy, w "
            "układzie wysokościowym terenu (nigdy nie przesuwane); pływ bez opadu "
            "wymaga --end; u, v, zasolenie i temperatura są odrzucane.",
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
            name="model_dir",
            type="string",
            required=True,
            path_role="input",
            examples=("./model",),
            description="Model directory with sfincs.inp, written by `model build`.",
            pl="Katalog modelu z sfincs.inp, zapisany przez `model build`.",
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
            pl=(
                "Katalog na wyniki (zwykłe pliki; powstaje, gdy go nie ma); może to "
                "być katalog modelu."
            ),
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace result files that already exist.",
            pl="Zastąp pliki wyników, które już istnieją.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description=(
                "Plan without effects: the files, the engine that would run and "
                "whatever would stop the run."
            ),
            pl=(
                "Plan bez skutków: pliki, silnik, który by działał, i wszystko, co "
                "zatrzymałoby przebieg."
            ),
        ),
    ),
    result_schema="hydraulik-run/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="model run",
    computation_version=6,
    rules=(
        "Read the notices: a flagged balance means the result is not to be trusted.",
        "The output may be the model directory itself; the inputs are copied.",
    ),
    examples=(
        Example(
            call="hydraulik model run --model-dir ./model --output-dir ./run --json",
            result={"schema": "hydraulik-run/1"},
        ),
        Example(
            call=(
                "hydraulik model run --model-dir ./model --output-dir ./run --check "
                "--json"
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
        "(--network-file table, or your own SI input with --inp-file) through the "
        "SFINCS BMI and pyswmm: every --exchange-interval-s the nodes take water from "
        "the cell they lie on (weir and orifice law of Rubinato et al. 2017) and hand "
        "back what SWMM floods out of a full node. The volumes are exchanged, not the "
        "rates, so the interface adds no mass error; the result books every volume "
        "(rain, infiltration, surface, network, outfall, exchange) and flags a "
        "residual above 1 %. --mode swmm_flooding (default): the nodes have no "
        "surcharge depth, SWMM floods them and the flooded volume returns to the "
        "cell; --mode coordinator: the exchange law spills the node itself, with "
        "relaxation. It needs the SFINCS shared library of your own build (beside the "
        "SFINCS executable, as the recipe installs it, or sfincs.library; "
        "sfincs.qext_unit is `ms` for v2.4.1 and `m3s` for newer builds), pyswmm, and "
        "refuses before any work when one is missing. The run happens in a process of "
        "its own. An optional inflow hydrograph (--inflow-file, --inflow-node; the "
        "table of `time_min,discharge_m3_per_s` that `hydrolog route network` writes "
        "for a node) enters one node from outside, as the water of a catchment that "
        "the grid does not cover, and has its own term in the balance. Use it to see "
        "how a surcharging sewer returns water to the street; for the surface alone "
        "use `model run`, for the network alone `swmm run`. It is a screening: the "
        "inlet description moves the exchange by 10 to 30 %."
    ),
    options=(
        OptionSpec(
            name="model_dir",
            type="string",
            required=True,
            path_role="input",
            examples=("./model",),
            description=(
                "Model directory with sfincs.inp (regular grid, binary input, "
                "NetCDF output), written by `model build`."
            ),
            pl=(
                "Katalog modelu z sfincs.inp (siatka regularna, wejście binarne, "
                "wyjście NetCDF), zapisany przez `model build`."
            ),
        ),
        OptionSpec(
            name="network_file",
            type="string",
            path_role="input",
            one_of="source",
            examples=("./network.csv",),
            description=(
                "Network table (CSV) as for `swmm run`; x_m and y_m are in the CRS of "
                "the model and rim_m is the ground. Exactly one of --network-file and "
                "--inp-file."
            ),
            pl=(
                "Tabela sieci (CSV) jak dla `swmm run`; x_m i y_m są w układzie "
                "modelu, a rim_m to teren. Dokładnie jedno z --network-file i "
                "--inp-file."
            ),
        ),
        OptionSpec(
            name="inp_file",
            type="string",
            path_role="input",
            one_of="source",
            examples=("./sewer.inp",),
            description=(
                "Your own SWMM input (FLOW_UNITS CMS, [COORDINATES] in the CRS of the "
                "model). It runs from its own start for as long as SFINCS, with a "
                "fixed routing step and the SurDepth of the mode; the copy is "
                "network.inp. Exactly one of --network-file and --inp-file."
            ),
            pl=(
                "Własny plik SWMM (FLOW_UNITS CMS, [COORDINATES] w układzie modelu). "
                "Działa od własnego początku tak długo jak SFINCS, ze stałym krokiem "
                "obliczeń i SurDepth danego trybu; kopia to network.inp. Dokładnie "
                "jedno z --network-file i --inp-file."
            ),
        ),
        OptionSpec(
            name="inflow_file",
            type="string",
            path_role="input",
            examples=("./inflow.csv",),
            description=(
                "Hydrograph table (CSV: time_min, discharge_m3_per_s; elapsed time "
                "from the start of the model run) applied as the lateral inflow of "
                "--inflow-node: water from outside the model, for example the routed "
                "hydrograph of a catchment that the grid does not cover. What lies "
                "beyond the end of the run is cut (a notice)."
            ),
            pl=(
                "Tabela hydrogramu (CSV: time_min, discharge_m3_per_s; czas od "
                "początku przebiegu modelu) jako dopływ boczny do --inflow-node: woda "
                "spoza modelu, np. hydrogram zlewni, której siatka nie obejmuje. To, "
                "co wykracza poza koniec przebiegu, jest ucinane (z uwagą)."
            ),
        ),
        OptionSpec(
            name="inflow_node",
            type="string",
            examples=("J1",),
            description=(
                "Node that receives the inflow: a junction of --network-file, any "
                "node of --inp-file. It need not lie on the model. Required with "
                "--inflow-file."
            ),
            pl=(
                "Węzeł, do którego wpływa hydrogram: studzienka z --network-file albo "
                "dowolny węzeł z --inp-file. Nie musi leżeć na modelu. Wymagany z "
                "--inflow-file."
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
            pl=(
                "Czas między dwiema wymianami (domyślnie 1); 1 s i 5 s różnią się o "
                "1,5 %, 30 s zmniejsza o połowę wymianę przeciążonej sieci."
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
            pl="Kto liczy wylew z pełnego węzła.",
            pl_enum=(
                (
                    "SWMM wylewa pełny węzeł, a objętość wraca do komórki (domyślnie, "
                    "EXTRAN)"
                ),
                "węzeł wylewa prawo wymiany, z relaksacją (SLOT)",
            ),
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
            pl=(
                "Waga nowego przepływu względem poprzedniego (domyślnie 1 w "
                "swmm_flooding, 0.1 w coordinator)."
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
            pl=(
                "Największa różnica między rzędną obrzeża węzła a dnem jego komórki; "
                "większa jest odrzucana (domyślnie 0.1)."
            ),
        ),
        OptionSpec(
            name="node_area_m2",
            type="number",
            unit="m2",
            min=0.01,
            description=(
                "Area of a node in the exchange law, also SWMM's MIN_SURFAREA "
                f"(default {_LAW['default_node_area']:g}, a manhole)."
            ),
            pl=(
                "Powierzchnia węzła w prawie wymiany, także MIN_SURFAREA w SWMM "
                f"(domyślnie {_LAW['default_node_area']:g}, studzienka)."
            ),
        ),
        OptionSpec(
            name="weir_coefficient",
            type="number",
            min=0.0,
            description=(
                "C_w of the free weir (default "
                f"{_LAW['default_weir_coefficient']:g}, manhole)."
            ),
            pl=(
                "C_w przelewu swobodnego (domyślnie "
                f"{_LAW['default_weir_coefficient']:g}, studzienka)."
            ),
        ),
        OptionSpec(
            name="orifice_coefficient",
            type="number",
            min=0.0,
            description=(
                "C_o of the orifice (default "
                f"{_LAW['default_orifice_coefficient']:g}, manhole)."
            ),
            pl=(
                f"C_o otworu (domyślnie {_LAW['default_orifice_coefficient']:g}, "
                "studzienka)."
            ),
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
            pl=(
                "Stały krok obliczeń SWMM, najwyżej 1 s, czyli krok wymiany (domyślnie "
                "0.5)."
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
            pl="Tylko tabela sieci: jak SWMM traktuje przepływ pod ciśnieniem.",
            pl_enum=(
                "dokładna w przepływie pod ciśnieniem (domyślnie w swmm_flooding)",
                "gubi 2 do 17 % wody (domyślnie w coordinator)",
            ),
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
                "sfincs.log, network.inp, network.rpt and hydraulik_coupling.csv "
                "(plain files, created if missing)."
            ),
            pl=(
                "Katalog na sfincs_map.nc, sfincs_his.nc (ze stacjami), sfincs.log, "
                "network.inp, network.rpt i hydraulik_coupling.csv (zwykłe pliki; "
                "powstaje, gdy go nie ma)."
            ),
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace files that already exist.",
            pl="Zastąp pliki, które już istnieją.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description=(
                "Plan without effects: the files, the nodes on the domain and what "
                "is missing (the library, pyswmm)."
            ),
            pl=(
                "Plan bez skutków: pliki, węzły na obszarze i czego brakuje "
                "(biblioteki, pyswmm)."
            ),
        ),
    ),
    result_schema="hydraulik-couple/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="model couple",
    computation_version=9,
    rules=(
        "Run `engines list --require 'model couple'` first: it needs libsfincs and "
        "pyswmm.",
        "Set sfincs.qext_unit to ms for SFINCS v2.4.1 and to m3s for newer builds; a "
        "wrong unit shows as a balance that does not close.",
        "Put each node's rim at the bed of its cell (within --rim-tolerance-m) and "
        "give the coordinates in the CRS of the model.",
        "Read the notices: a flagged balance, a continuity error above 5 %, an "
        "oscillation or a numerical spike mean the result needs a second look.",
        "A hydrograph of --inflow-file is water from outside the model: do not give "
        "the rain of the same catchment to the surface as well. Its time is elapsed "
        "time from the start of the model run, as in the rain table.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik model couple --model-dir ./model --network-file "
                "./network.csv --output-dir ./coupled --json"
            ),
            result={"schema": "hydraulik-couple/1"},
        ),
        Example(
            call=(
                "hydraulik model couple --model-dir ./model --network-file "
                "./network.csv --inflow-file ./inflow.csv --inflow-node J1 "
                "--output-dir ./coupled --json"
            ),
            result={"schema": "hydraulik-couple/1"},
        ),
        Example(
            call=(
                "hydraulik model couple --model-dir ./model --inp-file ./sewer.inp "
                "--mode coordinator --output-dir ./coupled --check --json"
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
            "--network-file albo własny plik w jednostkach SI, --inp-file) przez BMI "
            "SFINCS i pyswmm: co --exchange-interval-s węzły pobierają wodę z "
            "komórki, na której leżą (prawo przelewu i otworu wg Rubinato i in. 2017) "
            "i oddają to, co SWMM wylewa z pełnego węzła. Wymieniane są objętości, "
            "nie natężenia, więc granica nie dodaje błędu masy; wynik księguje każdą "
            "objętość (opad, infiltracja, powierzchnia, sieć, wylot, wymiana) i "
            "oflagowuje resztę powyżej 1 %. --mode swmm_flooding (domyślnie): węzły "
            "nie mają głębokości nadpiętrzenia, SWMM je wylewa, a wylana objętość "
            "wraca do komórki; --mode coordinator: prawo wymiany samo wylewa węzeł, z "
            "relaksacją. Wymaga biblioteki dzielonej SFINCS z twojej własnej "
            "kompilacji (obok pliku wykonywalnego SFINCS, jak instaluje ją przepis, "
            "albo sfincs.library; sfincs.qext_unit to `ms` dla v2.4.1 i `m3s` dla "
            "nowszych), pyswmm i odmawia przed jakąkolwiek pracą, gdy czegoś brakuje. "
            "Przebieg odbywa się w osobnym procesie. Opcjonalny hydrogram dopływu "
            "(--inflow-file, --inflow-node; tabela `time_min,discharge_m3_per_s`, jaką "
            "`hydrolog route network` zapisuje dla węzła) wpływa z zewnątrz do "
            "jednego węzła, jako woda zlewni, której siatka nie obejmuje, i ma w "
            "bilansie osobny składnik. Użyj, aby zobaczyć, jak przeciążona "
            "kanalizacja oddaje wodę na ulicę; samą powierzchnię liczy `model run`, "
            "samą sieć `swmm run`. To rozpoznanie: opis wpustu zmienia wymianę o 10 "
            "do 30 %."
        ),
        "rules": [
            "Najpierw `engines list --require 'model couple'`: potrzebne są libsfincs "
            "i pyswmm.",
            "Ustaw sfincs.qext_unit na ms dla SFINCS v2.4.1 i na m3s dla nowszych; "
            "zła jednostka objawia się bilansem, który się nie domyka.",
            "Rzędną obrzeża każdego węzła ustaw na dnie jego komórki (w granicach "
            "--rim-tolerance-m), a współrzędne podaj w układzie modelu.",
            "Przeczytaj uwagi: oflagowany bilans, błąd ciągłości powyżej 5 %, "
            "oscylacja lub szpilka numeryczna oznaczają, że wynik wymaga ponownego "
            "przejrzenia.",
            "Hydrogram z --inflow-file to woda spoza modelu: nie dawaj powierzchni "
            "także opadu tej samej zlewni. Jego czas liczy się od początku przebiegu "
            "modelu, jak w tabeli opadu.",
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
            name="run_dir",
            type="string",
            required=True,
            path_role="input",
            examples=("./run",),
            description="Directory of a run, or its sfincs_map.nc.",
            pl="Katalog przebiegu albo jego sfincs_map.nc.",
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
            pl=(
                "Głębokości, dla których jest podawana powierzchnia zalana (domyślnie "
                "0.1 i 0.3)."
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
            pl="Wysokość z pliku opadu, do sprawdzenia opadu, który zastosował SFINCS.",
        ),
    ),
    result_schema="hydraulik-results/1",
    effects=Effects(),
    check=None,
    computation_version=6,
    rules=("A flag of the balance is a warning, not an error: read the notices.",),
    examples=(
        Example(
            call="hydraulik results read --run-dir ./run --json",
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
        "(max_depth, max_water_level, max_velocity, final_depth, infiltration) or the "
        "series of the stations or of the cross-sections as a CSV table (stations, "
        "cross_sections). Use it to open the result in QGIS or to hand a flood map "
        "on. It computes nothing new; for the numbers "
        "use `results read`. With --check it plans and writes nothing."
    ),
    options=(
        OptionSpec(
            name="run_dir",
            type="string",
            required=True,
            path_role="input",
            examples=("./run",),
            description="Directory of a run, or its sfincs_map.nc.",
            pl="Katalog przebiegu albo jego sfincs_map.nc.",
        ),
        OptionSpec(
            name="variable",
            type="string",
            required=True,
            enum=(
                ("max_depth", "maximum water depth [m] (GeoTIFF)"),
                (
                    "max_water_level",
                    "highest water level [m above the datum of the terrain] (GeoTIFF)",
                ),
                ("max_velocity", "maximum flow velocity [m/s] (GeoTIFF)"),
                ("final_depth", "water depth at the last output time [m] (GeoTIFF)"),
                ("infiltration", "infiltration accumulated to the end [m] (GeoTIFF)"),
                ("stations", "level and depth at the stations in time (CSV)"),
                ("cross_sections", "discharge through the cross-sections (CSV)"),
            ),
            description="What to export.",
            pl="Co zapisać.",
            pl_enum=(
                "największa głębokość wody [m] (GeoTIFF)",
                "najwyższy poziom wody [m nad układem wysokości terenu] (GeoTIFF)",
                "największa prędkość przepływu [m/s] (GeoTIFF)",
                "głębokość wody w ostatniej chwili wyjścia [m] (GeoTIFF)",
                "infiltracja od początku do końca [m] (GeoTIFF)",
                "poziom i głębokość na stacjach w czasie (CSV)",
                "przepływ przez przekroje w czasie (CSV)",
            ),
        ),
        OptionSpec(
            name="output",
            type="string",
            required=True,
            path_role="output",
            examples=("./hmax.tif",),
            description="The file to write (exactly one file).",
            pl="Plik do zapisania (dokładnie jeden).",
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace the file when it exists.",
            pl="Zastąp plik, jeśli istnieje.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan without effects.",
            pl="Plan bez skutków.",
        ),
    ),
    result_schema="hydraulik-export/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="results export",
    computation_version=4,
    rules=(
        "max_depth and max_water_level have no data where the water stayed under "
        "huthresh.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik results export --run-dir ./run --variable max_depth "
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
            "modelu (max_depth, max_water_level, max_velocity, final_depth, "
            "infiltration) albo "
            "przebiegi na stacjach lub w przekrojach jako tabelę CSV (stations, "
            "cross_sections). Użyj, aby otworzyć "
            "wynik w QGIS lub przekazać mapę zalewu dalej. Niczego nie przelicza; "
            "liczby daje `results read`. Z --check tylko planuje i nic nie zapisuje."
        ),
        "rules": [
            "max_depth i max_water_level nie mają danych tam, gdzie woda nie "
            "przekroczyła huthresh."
        ],
    },
)

_SWMM_RUN = CommandSpec(
    name="swmm run",
    operation_id="hydraulik_swmm_run",
    function="hydraulik.run_network",
    summary="Run a SWMM sewer network with an inflow hydrograph and read its peaks.",
    description=(
        "Runs EPA SWMM through pyswmm on a network table (--network-file, one row per "
        "node) or on your own SWMM input in SI units (--inp-file, FLOW_UNITS CMS), "
        "with an optional inflow hydrograph at one node (--inflow-file, "
        "--inflow-node; the table of `time_min,discharge_m3_per_s` that Hydrolog "
        "gives). Only when SWMM finished it writes network.inp and network.rpt into "
        "--output-dir. The result has the water balance of SWMM (inflow, outflow, "
        "flooding, storage, its own continuity error) and the peaks of every node and "
        "conduit. Use it for a sewer network on its own; it does not couple the "
        "network with the surface (`model couple`) and does not read GIS sewer layers. "
        "pyswmm runs one simulation per process."
    ),
    options=(
        OptionSpec(
            name="network_file",
            type="string",
            path_role="input",
            one_of="source",
            examples=("./network.csv",),
            description=(
                "Network table (CSV): name, x_m, y_m, rim_m, depth_m, to, diameter_m "
                "per node, upstream first, one row with an empty `to` for the "
                "outfall. Exactly one of --network-file and --inp-file."
            ),
            pl=(
                "Tabela sieci (CSV): name, x_m, y_m, rim_m, depth_m, to, diameter_m "
                "dla każdego węzła, od góry sieci, z jednym wierszem o pustym `to` dla "
                "wylotu. Dokładnie jedno z --network-file i --inp-file."
            ),
        ),
        OptionSpec(
            name="inp_file",
            type="string",
            path_role="input",
            one_of="source",
            examples=("./sewer.inp",),
            description=(
                "Your own SWMM input file with FLOW_UNITS CMS; it runs where it is "
                "and is copied to network.inp. Exactly one of --network-file and "
                "--inp-file."
            ),
            pl=(
                "Własny plik SWMM z FLOW_UNITS CMS; działa tam, gdzie leży, i jest "
                "kopiowany do network.inp. Dokładnie jedno z --network-file i "
                "--inp-file."
            ),
        ),
        OptionSpec(
            name="inflow_file",
            type="string",
            path_role="input",
            examples=("./inflow.csv",),
            description=(
                "Hydrograph table (CSV: time_min, discharge_m3_per_s) applied as the "
                "lateral inflow of --inflow-node. Required with --network-file."
            ),
            pl=(
                "Tabela hydrogramu (CSV: time_min, discharge_m3_per_s) jako dopływ "
                "boczny do --inflow-node. Wymagana z --network-file."
            ),
        ),
        OptionSpec(
            name="inflow_node",
            type="string",
            examples=("J1",),
            description="Node that receives the inflow. Required with --inflow-file.",
            pl="Węzeł, do którego wpływa hydrogram. Wymagany z --inflow-file.",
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
            pl=(
                "Tylko tabela sieci: ile minut trwa przebieg po ostatniej chwili "
                "hydrogramu (domyślnie 10)."
            ),
        ),
        OptionSpec(
            name="routing_step_s",
            type="number",
            unit="s",
            min=0.01,
            description="Network table only: SWMM's fixed routing step (default 0.5).",
            pl="Tylko tabela sieci: stały krok obliczeń SWMM (domyślnie 0.5).",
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
            pl="Tylko tabela sieci: jak SWMM traktuje przepływ pod ciśnieniem.",
            pl_enum=(
                "dokładna w przepływie pod ciśnieniem (domyślnie)",
                "szczelina Preissmanna; pod ciśnieniem gubi 2 do 17 % wody",
            ),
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
            pl=(
                "Katalog na network.inp i network.rpt (zwykłe pliki; powstaje, gdy go "
                "nie ma)."
            ),
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace files that already exist.",
            pl="Zastąp pliki, które już istnieją.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan without effects: the files, the steps, what is missing.",
            pl="Plan bez skutków: pliki, kroki, czego brakuje.",
        ),
    ),
    result_schema="hydraulik-swmm/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="swmm run",
    computation_version=6,
    rules=(
        "Give exactly one of --network-file and --inp-file.",
        (
            "A network table has no inflow of its own: give --inflow-file and "
            "--inflow-node."
        ),
        "Read the notices: a continuity error above 5 % means do not trust the result.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik swmm run --network-file ./network.csv --inflow-file "
                "./inflow.csv --inflow-node J1 --output-dir ./swmm --json"
            ),
            result={"schema": "hydraulik-swmm/1"},
        ),
        Example(
            call=("hydraulik swmm run --inp-file ./sewer.inp -o ./swmm --check --json"),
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
            "Uruchamia EPA SWMM przez pyswmm na tabeli sieci (--network-file, jeden "
            "wiersz na węzeł) albo na własnym pliku SWMM w jednostkach SI (--inp-file, "
            "FLOW_UNITS CMS), z opcjonalnym hydrogramem dopływu w jednym węźle "
            "(--inflow-file, --inflow-node; tabela `time_min,discharge_m3_per_s`, jaką "
            "daje Hydrolog). Dopiero po zakończeniu SWMM zapisuje network.inp i "
            "network.rpt w --output-dir. Wynik ma bilans wody SWMM (dopływ, odpływ, "
            "wylewy, zmagazynowana woda, jego własny błąd ciągłości) oraz szczyty "
            "każdego węzła i przewodu. Użyj dla samej sieci kanalizacyjnej; nie "
            "sprzęga sieci z powierzchnią (`model couple`) i nie czyta warstw GIS "
            "kanalizacji. pyswmm uruchamia jedną symulację na proces."
        ),
        "rules": [
            "Podaj dokładnie jedno z --network-file i --inp-file.",
            (
                "Tabela sieci nie ma własnego dopływu: podaj --inflow-file i "
                "--inflow-node."
            ),
            "Przeczytaj uwagi: błąd ciągłości powyżej 5 % oznacza wynik niewiarygodny.",
        ],
    },
)

_PMAXTP_BY_DOCUMENT = (
    "Hydraulik no longer fetches PMAXTP depths",
    "Run `obserwator pmaxtp fetch --latitude LAT --longitude LON --json > "
    "pmaxtp.json` (Obserwator 3.12.1 or newer; with --method AMP for the annual "
    "maxima), then give --pmaxtp-file pmaxtp.json with --probability-percent.",
    "Uruchom `obserwator pmaxtp fetch --latitude LAT --longitude LON --json > "
    "pmaxtp.json` (wersja 3.12.1 lub nowsza; z --method AMP dla maksimów rocznych), "
    "a potem podaj --pmaxtp-file pmaxtp.json i --probability-percent.",
)
"""Why the options of a point went from ``rainfall build``, and what replaces them."""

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
        "`hydrolog precip hyetograph`) with a depth that you give (--total-mm) or the "
        "PMAXTP depth of IMGW-PIB for --duration-min and --probability-percent, taken "
        "from the document of `obserwator pmaxtp fetch --json` that you bring "
        "(--pmaxtp-file); euler_ii is built from the PMAXTP depths of every duration "
        "at that probability. The result names the edition of the PMAXTP atlas. "
        "Document: --hyetograph-file converts the result of `hydrolog precip "
        "hyetograph --json` as it is. It works offline and fetches no depth. Use it "
        "for the design storm of one model; it computes no runoff (that is Hydrolog) "
        "and has no depth for durations that the document lacks."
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
                "hyetograph`. Exactly one of --hyetograph-type and --hyetograph-file."
            ),
            pl=(
                "Rozkład opadu w czasie, jak w `hydrolog precip hyetograph`. Dokładnie "
                "jedno z --hyetograph-type i --hyetograph-file."
            ),
            pl_enum=(
                "stałe natężenie przez cały czas trwania",
                "liniowy wzrost do szczytu w peak_position, potem spadek",
                "kształt gęstości rozkładu beta z alpha i beta",
                (
                    "Euler typ II wg ATV-DVWK-A 118 z wysokości PMAXTP wszystkich "
                    "czasów trwania"
                ),
            ),
        ),
        OptionSpec(
            name="hyetograph_file",
            type="string",
            path_role="input",
            one_of="shape",
            examples=("./hyetograph.json",),
            description=(
                "Document of `hydrolog precip hyetograph --json` (the envelope or its "
                "result); it carries its depth, duration and step, so no design "
                "option may be given with it."
            ),
            pl=(
                "Dokument `hydrolog precip hyetograph --json` (koperta albo sam "
                "wynik); niesie własną wysokość, czas trwania i krok, więc nie łączy "
                "się z opcjami opadu projektowego."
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
            pl=(
                "Wysokość opadu. Tylko jedno źródło wysokości; nie dla euler_ii, który "
                "bierze wysokości PMAXTP wszystkich czasów trwania."
            ),
        ),
        OptionSpec(
            name="pmaxtp_file",
            type="string",
            path_role="input",
            one_of="depth",
            examples=("./pmaxtp.json",),
            description=(
                "Document of `obserwator pmaxtp fetch --json` (Obserwator 3.12.1 or "
                "newer names the edition of the atlas): the depth is its quantile for "
                "--duration-min and --probability-percent. One source of the depth "
                "only."
            ),
            pl=(
                "Dokument `obserwator pmaxtp fetch --json` (edycję atlasu podaje "
                "Obserwator 3.12.1 lub nowszy): wysokością jest jego kwantyl dla "
                "--duration-min i --probability-percent. Tylko jedno źródło wysokości."
            ),
        ),
        OptionSpec(
            name="probability_percent",
            type="integer",
            unit="%",
            min=1,
            max=99,
            examples=(10,),
            description=(
                "Probability of exceedance of the PMAXTP depth, one the document "
                "has, for example 1 or 10. Required with --pmaxtp-file."
            ),
            pl=(
                "Prawdopodobieństwo przewyższenia wysokości PMAXTP, jedno z podanych w "
                "dokumencie, np. 1 albo 10. Wymagane z --pmaxtp-file."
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
                "with --pmaxtp-file a duration the document has."
            ),
            pl=(
                "Czas trwania opadu, całkowita liczba kroków. Wymagany dla opadu "
                "projektowego; z --pmaxtp-file jeden z czasów w dokumencie."
            ),
        ),
        OptionSpec(
            name="timestep_min",
            type="number",
            unit="min",
            min=0.0,
            description=(
                "Length of a step of the table (default 5); for euler_ii a duration "
                "that the document has."
            ),
            pl=(
                "Długość kroku tabeli (domyślnie 5); dla euler_ii czas trwania, który "
                "jest w dokumencie."
            ),
        ),
        OptionSpec(
            name="alpha",
            type="number",
            min=0.0,
            description="Beta only: shape of the rising limb (Hydrolog default 2).",
            pl="Tylko beta: kształt ramienia wznoszącego (domyślnie w Hydrologu 2).",
        ),
        OptionSpec(
            name="beta",
            type="number",
            min=0.0,
            description="Beta only: shape of the falling limb (Hydrolog default 5).",
            pl="Tylko beta: kształt ramienia opadającego (domyślnie w Hydrologu 5).",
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
            pl=(
                "Tylko triangular: położenie szczytu w czasie trwania, od 0 do 1 "
                "(domyślnie 0.5)."
            ),
        ),
        OptionSpec(
            name="output",
            type="string",
            required=True,
            path_role="output",
            examples=("./rain.csv",),
            description="The rain table to write (exactly one file).",
            pl="Tabela opadu do zapisania (dokładnie jeden plik).",
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace the file when it exists.",
            pl="Zastąp plik, jeśli istnieje.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan without effects.",
            pl="Plan bez skutków.",
        ),
    ),
    result_schema="hydraulik-rain/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True, network=False),
    check="rainfall build",
    rules=(
        "Take the depth from one source, --total-mm or --pmaxtp-file; euler_ii needs "
        "--pmaxtp-file.",
        "For a PMAXTP depth run `obserwator pmaxtp fetch --latitude LAT --longitude "
        "LON --json > pmaxtp.json` first; Hydraulik fetches none.",
        "Say in a report which atlas the depth is of (depth.edition): depths of two "
        "editions are not comparable.",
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
                "hydraulik rainfall build --hyetograph-type beta --pmaxtp-file "
                "./pmaxtp.json --probability-percent 10 --duration-min 60 "
                "--output ./rain.csv --check --json"
            ),
            result={"schema": "hydraulik-plan/1"},
        ),
    ),
    errors=(
        "validation_error",
        "not_found",
        "conflict",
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
            "z przyniesionego dokumentu `obserwator pmaxtp fetch --json` "
            "(--pmaxtp-file); euler_ii powstaje z wysokości PMAXTP wszystkich czasów "
            "trwania przy tym prawdopodobieństwie. Wynik podaje edycję atlasu PMAXTP. "
            "Dokument: --hyetograph-file przelicza wynik `hydrolog precip hyetograph "
            "--json` bez zmian. Działa bez sieci i nie pobiera wysokości. Użyj dla "
            "deszczu projektowego jednego modelu; nie liczy odpływu (to robi "
            "Hydrolog) i nie ma wysokości dla czasów trwania, których nie ma w "
            "dokumencie."
        ),
        "rules": [
            "Wysokość weź z jednego źródła, --total-mm albo --pmaxtp-file; euler_ii "
            "wymaga --pmaxtp-file.",
            "Po wysokość PMAXTP uruchom najpierw `obserwator pmaxtp fetch --latitude "
            "LAT --longitude LON --json > pmaxtp.json`; Hydraulik jej nie pobiera.",
            "Podaj w raporcie, z którego atlasu jest wysokość (depth.edition): "
            "wysokości z dwóch edycji nie są porównywalne.",
            "Zachowaj attribution i terms_notice przy wszystkim, co powstaje z "
            "wysokości PMAXTP: wymaga ich regulamin PMAXTP; tabela i model niosą je "
            "dalej.",
        ],
    },
    computation_version=6,
    removed=tuple(
        RemovedOption(name, *_PMAXTP_BY_DOCUMENT)
        for name in ("latitude", "longitude", "method")
    ),
)

_BOUNDARY_BUILD = CommandSpec(
    name="boundary build",
    operation_id="hydraulik_boundary_build",
    function="hydraulik.build_boundary",
    summary="Write a producer's series or harmonics as a boundary file of a model.",
    description=(
        "Reads one producer's file and writes it as a hydraulik-boundary/1 NetCDF "
        "file (docs/BOUNDARY.md), the boundary that the engines' writers take. "
        "--hydrograph-file takes a node hydrograph of `hydrolog route network "
        "--output-dir` (hydrolog_node-hydrograph_<id>.csv, a discharge from --start); "
        "--series-file the CSV or JSON of `obserwator series export` (sea_level "
        "becomes a water level, Q a discharge); --harmonics-file the result of "
        "`oceanolog tide harmonics --json` (a harmonic water level on the datum it "
        "names). The file has one place, --name at --x and --y, which is also "
        "its boundary. Levels on different datums are never mixed: a water level "
        "always names its datum and epoch, and only an explicit --datum-shift-file "
        "(the result of `oceanolog sealevel datum --json`) moves it to another datum. "
        "Use it once per gauge or river mouth; it reads no network and computes no "
        "tide or flow."
    ),
    options=(
        OptionSpec(
            name="hydrograph_file",
            type="string",
            path_role="input",
            one_of="input",
            examples=("./hydrolog_node-hydrograph_J2.csv",),
            description=(
                "Node hydrograph of `hydrolog route network --output-dir` (time_min, "
                "discharge_m3_per_s): a discharge; needs --start. Exactly one of "
                "--hydrograph-file, --series-file and --harmonics-file."
            ),
            pl=(
                "Hydrogram węzła z `hydrolog route network --output-dir` (time_min, "
                "discharge_m3_per_s): przepływ; wymaga --start. Dokładnie jedno z "
                "--hydrograph-file, --series-file i --harmonics-file."
            ),
        ),
        OptionSpec(
            name="series_file",
            type="string",
            path_role="input",
            one_of="input",
            examples=("./sea_level.csv",),
            description=(
                "CSV or JSON of `obserwator series export` (obserwator-series-csv, "
                "obserwator-series-export/1) with sea_level [m] or Q [m3/s]; a sea "
                "level needs --datum-name and --datum-epoch."
            ),
            pl=(
                "CSV albo JSON z `obserwator series export` (obserwator-series-csv, "
                "obserwator-series-export/1) z sea_level [m] albo Q [m3/s]; poziom "
                "morza wymaga --datum-name i --datum-epoch."
            ),
        ),
        OptionSpec(
            name="harmonics_file",
            type="string",
            path_role="input",
            one_of="input",
            examples=("./harmonics.json",),
            description=(
                "Result of `oceanolog tide harmonics --json` "
                "(oceanolog-tide-harmonics/1) with one analysis; needs --datum-epoch."
            ),
            pl=(
                "Wynik `oceanolog tide harmonics --json` (oceanolog-tide-harmonics/1) "
                "z jedną analizą; wymaga --datum-epoch."
            ),
        ),
        OptionSpec(
            name="name",
            type="string",
            required=True,
            examples=("sea",),
            description="Name of the place and of its boundary, for example sea.",
            pl="Nazwa miejsca i jego brzegu, np. sea.",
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
            pl=(
                "Współrzędna wschodnia miejsca w --crs (stopnie długości w układzie "
                "geograficznym)."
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
            pl=(
                "Współrzędna północna miejsca w --crs (stopnie szerokości w układzie "
                "geograficznym)."
            ),
        ),
        OptionSpec(
            name="crs",
            type="string",
            required=True,
            pattern=r"EPSG:[1-9][0-9]*",
            examples=("EPSG:2180",),
            description="CRS of --x and --y as EPSG:<code>, for example EPSG:2180.",
            pl="Układ współrzędnych --x i --y jako EPSG:<kod>, np. EPSG:2180.",
        ),
        OptionSpec(
            name="start",
            type="string",
            format="date-time",
            examples=("2026-01-01T00:00:00Z",),
            description=(
                "UTC instant (ISO 8601) of minute 0 of the hydrograph. Required with "
                "--hydrograph-file, refused otherwise."
            ),
            pl=(
                "Chwila UTC (ISO 8601) minuty 0 hydrogramu. Wymagana z "
                "--hydrograph-file, w innym razie odrzucana."
            ),
        ),
        OptionSpec(
            name="datum_name",
            type="string",
            examples=("PL-EVRF2007-NH",),
            description=(
                "Datum of an Obserwator sea level (the gauge's sea_level_datum); "
                "--series-file only, not for a discharge."
            ),
            pl=(
                "Układ wysokościowy poziomu morza z Obserwatora (sea_level_datum "
                "wodowskazu); tylko z --series-file, nie dla przepływu."
            ),
        ),
        OptionSpec(
            name="datum_epoch",
            type="string",
            examples=("2000.0",),
            description=(
                "Epoch of the datum: with --datum-name for an Obserwator sea level, "
                "or alone for --harmonics-file, whose document names its datum."
            ),
            pl=(
                "Epoka układu wysokościowego: z --datum-name dla poziomu morza z "
                "Obserwatora albo sama dla --harmonics-file, którego dokument podaje "
                "swój układ."
            ),
        ),
        OptionSpec(
            name="datum_shift_file",
            type="string",
            path_role="input",
            examples=("./datum.json",),
            description=(
                "Result of `oceanolog sealevel datum --json` "
                "(oceanolog-sealevel-datum/1): its shift_m moves the water level from "
                "the datum of its input to the datum of its result."
            ),
            pl=(
                "Wynik `oceanolog sealevel datum --json` (oceanolog-sealevel-datum/1): "
                "jego shift_m przenosi poziom wody z układu szeregu na układ wyniku."
            ),
        ),
        OptionSpec(
            name="constituents",
            type="array",
            items="string",
            examples=(["M2", "S2", "K1", "O1"],),
            description=(
                "Constituents to keep, as the harmonics name them; the significant "
                "ones when not given. --harmonics-file only."
            ),
            pl=(
                "Składowe do zachowania, nazwane jak w harmonicznych; bez tej opcji "
                "istotne. Tylko z --harmonics-file."
            ),
        ),
        OptionSpec(
            name="output",
            type="string",
            required=True,
            path_role="output",
            examples=("./sea.nc",),
            description="The boundary file to write, a .nc file (exactly one file).",
            pl="Plik brzegowy do zapisania, .nc (dokładnie jeden plik).",
        ),
        OptionSpec(
            name="force",
            type="boolean",
            default=False,
            description="Replace the file when it exists.",
            pl="Zastąp plik, jeśli istnieje.",
        ),
        OptionSpec(
            name="check",
            type="boolean",
            default=False,
            description="Plan without effects; the input is read and checked.",
            pl="Plan bez skutków; wejście jest czytane i sprawdzane.",
        ),
    ),
    result_schema="hydraulik-boundary/1",
    effects=Effects(read_only=False, writes="replace", idempotent=True),
    check="boundary build",
    computation_version=5,
    rules=(
        "Give exactly one producer's file: --hydrograph-file with --start, "
        "--series-file, or --harmonics-file with --datum-epoch.",
        "Name the datum of an Obserwator sea level (--datum-name, --datum-epoch): its "
        "exports name none. Never mix levels on different datums; only "
        "--datum-shift-file moves one.",
        "Keep attribution and terms_notice with everything made from the boundary: "
        "the providers' terms require them, and the file carries them on.",
    ),
    examples=(
        Example(
            call=(
                "hydraulik boundary build --series-file ./sea_level.csv --name sea "
                "--x 501000 --y 601000 --crs EPSG:2180 --datum-name PL-EVRF2007-NH "
                "--datum-epoch 2000.0 --output ./sea.nc --json"
            ),
            result={"schema": "hydraulik-boundary/1", "kind": "timeSeries"},
        ),
        Example(
            call=(
                "hydraulik boundary build --harmonics-file ./harmonics.json --name sea "
                "--x 501000 --y 601000 --crs EPSG:2180 --datum-epoch 2000.0 "
                "--datum-shift-file ./datum.json --constituents M2,S2,K1,O1 "
                "--output ./tide.nc --json"
            ),
            result={"schema": "hydraulik-boundary/1", "kind": "harmonic"},
        ),
        Example(
            call=(
                "hydraulik boundary build --hydrograph-file "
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
            "przyjmują zapisy silników. --hydrograph-file przyjmuje hydrogram węzła z "
            "`hydrolog route network --output-dir` "
            "(hydrolog_node-hydrograph_<id>.csv, przepływ od --start); --series-file "
            "CSV albo JSON z `obserwator series export` (sea_level staje się poziomem "
            "wody, Q przepływem); --harmonics-file wynik `oceanolog tide harmonics "
            "--json` (harmoniczny poziom wody w układzie, który podaje). Plik ma jedno "
            "miejsce, --name w --x i --y, które jest też jego brzegiem. Poziomów na "
            "różnych układach wysokościowych nigdy się nie miesza: poziom wody zawsze "
            "podaje swój układ i epokę, a na inny układ przenosi go tylko jawne "
            "--datum-shift-file (wynik `oceanolog sealevel datum --json`). Użyj raz "
            "na wodowskaz albo ujście rzeki; nie korzysta z sieci i nie liczy pływu "
            "ani przepływu."
        ),
        "rules": [
            "Podaj dokładnie jeden plik producenta: --hydrograph-file z --start, "
            "--series-file albo --harmonics-file z --datum-epoch.",
            "Podaj układ wysokościowy poziomu morza z Obserwatora (--datum-name, "
            "--datum-epoch): jego eksporty go nie podają. Nigdy nie mieszaj poziomów "
            "na różnych układach; przenosi je tylko --datum-shift-file.",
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
            name="boundary_file",
            type="string",
            required=True,
            path_role="input",
            examples=("./sea.nc",),
            description="The hydraulik-boundary/1 NetCDF file.",
            pl="Plik NetCDF hydraulik-boundary/1.",
        ),
    ),
    result_schema="hydraulik-boundary/1",
    effects=Effects(),
    check=None,
    computation_version=4,
    rules=(
        "Compare the datum of the boundary with the datum of the model's terrain: "
        "a water level on another datum is refused, not converted.",
    ),
    examples=(
        Example(
            call="hydraulik boundary read --boundary-file ./sea.nc --json",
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
    _ENGINES_LIST,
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

"""Translation resources of the human-readable output (DEV-2.3, AGI-9.1).

The keys are English identifiers; ``EN`` and ``PL`` hold the same keys (a contract
test checks it). Machine output (``--json``, the error document on the last line of
stderr) never uses these texts (AGI-9.2).
"""

from __future__ import annotations

from typing import Final, Literal

__all__ = [
    "DETAILS_PL",
    "EN",
    "NOTICES_PL",
    "PL",
    "REASONS_PL",
    "VALUES_PL",
    "text",
]

EN: Final[dict[str, str]] = {
    "status.ok": "ok",
    "status.partial": "partial: some units failed",
    "status.failed": "failed: no unit succeeded",
    "status.cancelled": "cancelled",
    "check.header": "Plan (nothing was written)",
    "result.header": "Result",
    "error.label": "Error",
    "hint.label": "Hint",
    "notices.header": "Notices",
    "items.header": "Units",
    "level.warning": "Warning",
    "value.true": "yes",
    "value.false": "no",
    "value.empty": "(none)",
    "help.usage": "usage: ",
    "help.program": (
        "Build SFINCS flood models, run the engines and couple them with a SWMM sewer "
        "network."
    ),
    "help.root_usage": "[general options] <group> <command> [options]",
    "help.group_usage": "<command> [options]",
    "help.options_word": "[options]",
    "help.groups": "groups of commands",
    "help.group_word": "<group>",
    "help.verb_word": "<command>",
    "help.group": "The commands of the group {group}.",
    "help.verbs": "commands",
    "help.options": "options",
    "help.general": "general options",
    "help.help": "show this help and exit",
    "help.version": "show the version and exit",
    "help.json": "print one JSON document (hydraulik-result/1) on stdout",
    "help.lang": (
        "language of the help and the output for people (pl by default, or the setting "
        "lang); JSON is always English"
    ),
    "help.verbose": "log debug messages on stderr",
    "help.quiet": "log errors only on stderr",
    "help.values": "Values:",
    "help.required": "Required.",
    "help.default": "Default:",
    "help.examples": "examples:",
}

PL: Final[dict[str, str]] = {
    "status.ok": "OK",
    "status.partial": "częściowo: część jednostek zakończyła się błędem",
    "status.failed": "niepowodzenie: żadna jednostka się nie powiodła",
    "status.cancelled": "anulowano",
    "check.header": "Plan (nic nie zapisano)",
    "result.header": "Wynik",
    "error.label": "Błąd",
    "hint.label": "Wskazówka",
    "notices.header": "Uwagi",
    "items.header": "Jednostki",
    "level.warning": "Uwaga",
    "value.true": "tak",
    "value.false": "nie",
    "value.empty": "(brak)",
    "help.usage": "użycie: ",
    "help.program": (
        "Buduje modele powodziowe SFINCS, uruchamia silniki i sprzęga je z siecią "
        "kanalizacyjną SWMM."
    ),
    "help.root_usage": "[opcje ogólne] <grupa> <polecenie> [opcje]",
    "help.group_usage": "<polecenie> [opcje]",
    "help.options_word": "[opcje]",
    "help.groups": "grupy poleceń",
    "help.group_word": "<grupa>",
    "help.verb_word": "<polecenie>",
    "help.group": "Polecenia grupy {group}.",
    "help.verbs": "polecenia",
    "help.options": "opcje",
    "help.general": "opcje ogólne",
    "help.help": "pokaż tę pomoc i zakończ",
    "help.version": "pokaż wersję i zakończ",
    "help.json": "wypisz jeden dokument JSON (hydraulik-result/1) na stdout",
    "help.lang": (
        "język pomocy i wyjścia dla ludzi (domyślnie pl albo ustawienie lang); JSON "
        "jest zawsze po angielsku"
    ),
    "help.verbose": "zapisuj na stderr komunikaty diagnostyczne (debug)",
    "help.quiet": "zapisuj na stderr tylko błędy",
    "help.values": "Wartości:",
    "help.required": "Wymagana.",
    "help.default": "Domyślnie:",
    "help.examples": "przykłady:",
}

# Polish explanation of the reasons (details.reason); the title of the code stands for
# one that has none.
REASONS_PL: Final[dict[str, str]] = {
    "output_exists": "Plik wynikowy już istnieje; użyj --force, aby go zastąpić.",
    "duplicate_output_name": "Dwa pliki wynikowe miałyby tę samą nazwę.",
    "store_file_broken": (
        "Pliku magazynu nie da się odczytać albo nie zgadza się jego suma SHA-256."
    ),
    "output_in_store": "Katalog należy do magazynu innego narzędzia Nogat.",
    "output_inside_model": (
        "Katalog wyników leży w katalogu modelu, który przebieg kopiuje; podaj sam "
        "katalog modelu albo katalog obok niego."
    ),
    "missing_option": "Brakuje wymaganej opcji.",
    "unknown_option": "Nieznana opcja.",
    "removed_option": "Ta opcja została usunięta; wskazówka podaje, co ją zastępuje.",
    "unknown_command": "Nieznane polecenie; zobacz `hydraulik commands list`.",
    "wrong_type": "Wartość ma zły typ.",
    "not_allowed": "Wartość spoza dozwolonego zbioru.",
    "out_of_range": "Wartość poza dozwolonym zakresem.",
    "outside_physical_range": (
        "Wartość poza zakresem fizycznym wzoru; zobacz docs/FORMULAS.md."
    ),
    "precondition_failed": (
        "Wartości nie spełniają warunku wzoru, bez którego wynik nie istnieje; "
        "zobacz docs/FORMULAS.md."
    ),
    "exclusive_options": "Opcje wykluczają się wzajemnie.",
    "usage": "Błędne wywołanie polecenia.",
    "missing_value": "Opcja wymaga wartości.",
    "repeated_option": "Opcja przyjmuje jedną wartość, a podano ją więcej razy.",
    "unexpected_argument": "Słowo nie należy do żadnej opcji.",
    "engine_missing": "Nie znaleziono silnika; zobacz `hydraulik engines list`.",
    "engine_failed": "Silnik zakończył pracę błędem.",
    "invalid_settings_file": "Plik ustawień nie jest poprawnym TOML.",
    "unknown_setting": "Nieznane ustawienie.",
    "invalid_setting": "Nieprawidłowa wartość ustawienia.",
    "path_missing": "Plik lub katalog nie istnieje.",
    "engine_timeout": "SFINCS przekroczył limit czasu i został zatrzymany.",
    "engine_unavailable": "Nie udało się uruchomić silnika.",
    "extra_missing": "Brakuje pakietu Pythona z dodatku Hydraulika.",
    "model_missing": "W katalogu nie ma modelu SFINCS (sfincs.inp).",
    "results_missing": "Nie ma wyników przebiegu SFINCS (sfincs_map.nc).",
    "map_layout": "Mapa nie jest siatką regularną SFINCS.",
    "below_huthresh": "Próg głębokości jest niższy niż próg suchy/mokry modelu.",
    "invalid_inp": "Plik wejściowy jest niepoprawny.",
    "output_format": "Model nie zapisuje wyników w formacie NetCDF.",
    "unknown_node": "Sieć nie ma takiego węzła.",
    "inflow_required": "Tabela sieci nie ma własnego dopływu; podaj --inflow-file.",
    "option_not_applicable": "Opcja nie dotyczy wybranego źródła lub kształtu.",
    "invalid_network_table": "Tabela sieci jest niepoprawna.",
    "invalid_hydrograph": "Tabela hydrogramu jest niepoprawna.",
    "flow_units": "Plik SWMM musi używać jednostek SI (FLOW_UNITS CMS).",
    "invalid_rain_table": "Tabela opadu jest niepoprawna.",
    "invalid_hyetograph": (
        "Hietogram jest niepoprawny; podaj wynik `hydrolog precip hyetograph`."
    ),
    "invalid_pmaxtp": (
        "Dokument PMAXTP jest niepoprawny; podaj wynik "
        "`obserwator pmaxtp fetch --json`."
    ),
    "pmaxtp_no_data": (
        "PMAXTP nie ma wysokości dla tego czasu trwania i prawdopodobieństwa."
    ),
    "hydrolog_failed": "Hydrolog nie policzył hietogramu.",
    "invalid_bbox": (
        "Prostokąt --bbox to min_x,min_y,max_x,max_y, minima poniżej maksimów."
    ),
    "invalid_crs": (
        "Nie rozpoznano układu współrzędnych; podaj kod EPSG, np. EPSG:2180."
    ),
    "crs_missing": "Plik nie ma układu współrzędnych; przypisz go danym.",
    "crs_not_supported": (
        "Model wymaga układu rzutowanego w metrach z kodem EPSG (dla Polski EPSG:2180)."
    ),
    "area_distorted": (
        "Układ współrzędnych zniekształca tu powierzchnie o ponad 1 %, więc model "
        "miałby złą ilość wody; przelicz teren do EPSG:2180: "
        "gdalwarp -t_srs EPSG:2180 -r bilinear wejscie.tif wyjscie.tif."
    ),
    "raster_unreadable": (
        "GDAL nie odczytał rastra; podaj GeoTIFF z układem współrzędnych."
    ),
    "vector_unreadable": (
        "Nie odczytano warstwy wektorowej; sprawdź plik i nazwę warstwy."
    ),
    "empty_geometry": "Warstwa nie zawiera żadnej geometrii.",
    "empty_domain": "Obszar modelu nie zawiera żadnej komórki.",
    "grid_too_large": (
        "Siatka miałaby ponad 25 mln komórek; zwiększ --dx-m lub zmniejsz obszar."
    ),
    "dem_gaps": "Część obszaru nie ma wysokości; podaj rastry pokrywające cały obszar.",
    "nodata_undeclared": (
        "Raster wysokości ma kod braku danych, którego nie deklaruje (na przykład "
        "-9999); zadeklaruj go: gdal_translate -a_nodata -9999 wejscie.tif "
        "wyjscie.tif."
    ),
    "unit_mismatch": "Pasmo rastra ma jednostkę innej wielkości niż oczekiwana.",
    "manning_gaps": (
        "Część obszaru nie ma współczynnika Manninga; raster musi pokrywać obszar."
    ),
    "cn_gaps": "Raster infiltracji nie pokrywa żadnej komórki obszaru.",
    "invalid_hsg": (
        "Raster gleb ma kod, który nie jest grupą hydrologiczną: oczekiwane są 1 (A) "
        "do 4 (D) i 0 dla braku danych."
    ),
    "invalid_classes_table": (
        "Tabela klas pokrycia terenu jest niepoprawna; zobacz docs/LAND_COVER.md."
    ),
    "invalid_mapping": (
        "Tabela przypisania warstw BDOT10k do klas pokrycia terenu jest niepoprawna."
    ),
    "landcover_layers_missing": (
        "Plik nie ma warstw pokrycia terenu BDOT10k (OT_PT*_A); podaj GeoPackage "
        "z `terrain download`."
    ),
    "outlet_outside_domain": "Odpływ (--outlet-file) nie dotyka obszaru modelu.",
    "outlet_not_on_edge": (
        "Odpływ leży wewnątrz obszaru; woda może wypłynąć tylko brzegiem."
    ),
    "station_outside_domain": "Stacja leży poza obszarem modelu.",
    "water_level_edge_outside_domain": (
        "Brzeg poziomu wody (--water-level-edge-file) nie dotyka obszaru modelu."
    ),
    "water_level_edge_not_on_edge": (
        "Brzeg poziomu wody leży wewnątrz obszaru; poziom przyjmują tylko komórki "
        "brzegowe."
    ),
    "water_level_edge_overlaps_outlet": (
        "Ta sama komórka byłaby odpływem (--outlet-file) i brzegiem poziomu wody; "
        "rozdziel je."
    ),
    "water_level_edge_isolated": (
        "Komórka brzegu poziomu wody nie ma zwykłej komórki obok, której mogłaby "
        "przekazać poziom."
    ),
    "source_outside_domain": (
        "Miejsce dopływu (przepływ z warunku brzegowego) leży poza obszarem modelu."
    ),
    "source_on_boundary": (
        "Miejsce dopływu leży na komórce brzegowej, której poziom ustala brzeg; "
        "przesuń je na zwykłą komórkę."
    ),
    "duplicate_boundary": "Ten sam plik brzegowy podano dwa razy.",
    "mixed_water_level_kinds": (
        "Poziomy wody modelu muszą być wszystkie szeregami czasowymi albo wszystkie "
        "składowymi pływu."
    ),
    "boundary_quantity_unsupported": (
        "Plik brzegowy ma wielkość, której ten silnik nie przyjmuje (SFINCS: tylko "
        "poziom wody i przepływ)."
    ),
    "constituent_unsupported": (
        "Składowej pływu nie ma w tablicy 235 składowych Delft3D; pomiń ją "
        "(--constituents)."
    ),
    "constituents_differ": (
        "Pliki pływu mają różne składowe; SFINCS czyta jedną listę dla wszystkich "
        "punktów brzegu."
    ),
    "no_common_period": (
        "Szeregi czasowe warunków brzegowych nie mają wspólnego okresu."
    ),
    "invalid_cross_sections": (
        "Plik przekrojów jest niepoprawny; każdy przekrój to jedna linia z nazwą w "
        "kolumnie name, narysowana od lewego do prawego brzegu."
    ),
    "cross_section_outside_domain": "Przekrój nie przecina żadnej komórki obszaru.",
    "cross_section_too_long": (
        "Przekrój przecina więcej niż 1000 ścian komórek, a SFINCS tylu nie zmieści."
    ),
    "invalid_station_table": "Tabela stacji jest niepoprawna (kolumny name, x_m, y_m).",
    "no_exchange_nodes": (
        "Żaden węzeł sieci nie leży na aktywnej komórce modelu; sprawdź układ i obszar."
    ),
    "rim_mismatch": (
        "Rzędna obrzeża węzła różni się od dna komórki o więcej niż --rim-tolerance-m."
    ),
    "swmm_time": (
        "SWMM i SFINCS nie są w tej samej chwili; przebiegi muszą trwać tyle samo."
    ),
    "qext_unit_mismatch": (
        "Ustawienie sfincs.qext_unit podaje inną jednostkę niż ta, której używa "
        "biblioteka SFINCS; usuń je, jednostka jest mierzona."
    ),
    "qext_unit_unknown": (
        "Biblioteka SFINCS przyjmuje qext w nieznanej jednostce, więc sprzężenie "
        "nie ruszy."
    ),
    "qext_probe_failed": "Nie udało się wypróbować biblioteki SFINCS.",
    "bmi_failed": (
        "Wywołanie biblioteki SFINCS (BMI) zakończyło się błędem; zobacz sfincs.log."
    ),
    "cell_numbering": (
        "Biblioteka SFINCS numeruje komórki inaczej niż plik indeksu; "
        "obsługiwane są tylko siatki regularne."
    ),
    "one_model_per_process": "SFINCS uruchamia jeden model na proces.",
    "model_layout": "Model nie jest regularną siatką w trybie wejścia binarnego.",
    "invalid_index": "Plik indeksu modelu nie pasuje do siatki.",
    "invalid_job": "Plik zadania sprzężenia jest niepoprawny.",
    "engine_incompatible": (
        "Zainstalowany Kartograf nie zapisuje zwykłych plików (--output-dir) albo "
        "nie ma opcji, której to polecenie potrzebuje; użyj wersji z konwencją "
        "zapisu danych."
    ),
    "kartograf_timeout": (
        "Kartograf przekroczył limit czasu i został zatrzymany; zwiększ "
        "kartograf.timeout_s albo zmniejsz obszar."
    ),
    "kartograf_failed": "Kartograf zakończył pracę bez dokumentu błędu.",
    "kartograf_output": (
        "Kartograf odpowiedział czymś, co nie jest dokumentem kartograf-result/1."
    ),
    "not_a_file": "--output musi wskazywać plik, nie katalog.",
    "invalid_time": (
        "Chwila nie jest datą ISO 8601 ze strefą czasu; zapisz ją jak "
        "2026-01-01T00:00:00Z."
    ),
    "time_without_zone": (
        "Chwila nie podaje strefy czasu; zakończ ją literą Z (UTC) albo przesunięciem, "
        "np. +01:00."
    ),
    "invalid_times": "Chwile szeregu muszą być co najmniej dwie i rosnąć.",
    "invalid_values": "Szereg albo składowa ma wartość nieskończoną lub brakującą.",
    "invalid_place": "Każde miejsce musi mieć nazwę i brzeg.",
    "duplicate_place": "Miejsce o tej nazwie występuje dwa razy.",
    "invalid_coordinates": "Miejsce nie ma poprawnych współrzędnych.",
    "place_without_values": "Miejsce nie ma żadnej wartości.",
    "datum_missing": (
        "Poziom wody nie podaje układu wysokościowego i epoki; podaj je "
        "(--datum-name, --datum-epoch)."
    ),
    "names_disagree": (
        "Dokument ma jedno pole pod dawną i obecną nazwą z różnymi wartościami; zostaw "
        "obecną."
    ),
    "datum_mismatch": (
        "Poziomy wody są na różnych układach wysokościowych; przenieś jeden jawnie "
        "(--datum-shift-file z wynikiem `oceanolog sealevel datum`)."
    ),
    "datum_without_water_level": (
        "Układ wysokościowy dotyczy tylko poziomu wody, a plik go nie ma."
    ),
    "invalid_series": (
        "Szereg jest niepoprawny; podaj eksport `obserwator series export`."
    ),
    "unsupported_variable": (
        "Hydraulik czyta z szeregu tylko sea_level [m] i Q [m3/s]."
    ),
    "invalid_harmonics": (
        "Składowe pływu są niepoprawne; podaj wynik `oceanolog tide harmonics --json`."
    ),
    "several_analyses": (
        "Dokument ma kilka analiz; warunek brzegowy bierze jedną (--periods record)."
    ),
    "unknown_constituent": "Analiza nie ma takiej składowej pływu.",
    "duplicate_constituent": "Składowa pływu jest podana dwa razy.",
    "no_constituents": (
        "Nie zostaje żadna składowa pływu; wskaż je (--constituents) albo przeanalizuj "
        "dłuższy szereg."
    ),
    "invalid_datum_shift": (
        "Dokument przesunięcia układu jest niepoprawny; podaj wynik "
        "`oceanolog sealevel datum --json`."
    ),
    "invalid_netcdf": "Plik nie jest czytelnym plikiem NetCDF.",
    "not_a_boundary_file": "Plik NetCDF nie jest plikiem hydraulik-boundary/1.",
    "invalid_boundary": (
        "Plik brzegowy łamie kontrakt hydraulik-boundary/1; zobacz docs/BOUNDARY.md."
    ),
    "boundary_kind_unsupported": (
        "Ta wersja nie czyta tego rodzaju warunku brzegowego (timeSeriesProfile, qh)."
    ),
    "ambiguous_model": "W katalogu jest kilka modeli D-Flow FM; wskaż jeden plik .mdu.",
    "bathymetry_gap": "Próbki batymetrii nie obejmują wszystkich punktów siatki.",
    "boundary_off_edge": "Linia brzegowa nie leży na brzegu siatki modelu.",
    "check_without_inject": (
        "--check wymaga --inject: samo wypisanie tekstu nie zmienia plików."
    ),
    "duplicate_node": "Nazwy węzłów sieci się powtarzają.",
    "elevation_gap": "Aktywna komórka modelu nie ma wysokości.",
    "field_missing": "Warstwa nie ma pola, które wskazano.",
    "geographic_crs_unsupported": (
        "Model D-Flow FM wymaga układu rzutowanego, a podano geograficzny (stopnie)."
    ),
    "image_missing": "Instalacja D-Flow FM w Dockerze wymaga nazwy obrazu.",
    "inject_needs_block": "--inject działa tylko z --format agents-md-block.",
    "invalid_domain": "Obszar modelu nie jest jednym poprawnym poligonem.",
    "invalid_his": "Plik wyników w punktach (his) nie ma oczekiwanego układu.",
    "invalid_map": "Mapa wyników nie ma oczekiwanego układu.",
    "invalid_mdu": "Plik .mdu ma niepoprawną wartość.",
    "invalid_precip": "Nie odczytano wiersza pliku opadu modelu.",
    "invalid_rain": "Opad wymaga dodatniego kroku czasu i nieujemnych wysokości.",
    "invalid_stage_series": (
        "Szereg poziomów wylotu jest niepoprawny: czas musi rosnąć, a kroki być "
        "dodatnie."
    ),
    "invalid_station_name": "Nazwa punktu obserwacji jest pusta albo ma cudzysłów.",
    "invalid_time_units": (
        "Jednostka czasu pliku nie ma postaci „<jednostka> since <data>”."
    ),
    "invalid_zone": (
        "Strefa zagęszczenia siatki musi być poligonem z dodatnim rozmiarem."
    ),
    "mdu_missing": "W katalogu nie ma modelu D-Flow FM (.mdu).",
    "mesh_interpolation": (
        "Interpolacja dna zwróciła wartości dla innych węzłów siatki."
    ),
    "mesh_not_orthogonal": "Siatka nie jest dość ortogonalna dla D-Flow FM.",
    "no_check_mode": "To polecenie niczego nie zapisuje, więc nie ma planu (--check).",
    "no_places": "Szereg nie ma żadnego miejsca.",
    "not_a_directory": "--output-dir musi wskazywać katalog, a nie plik.",
    "outflow_outside_domain": (
        "Komórka odpływu leży poza aktywnym obszarem albo żadna komórka nie jest "
        "aktywna."
    ),
    "output_missing": "Przebieg nie utworzył zapowiedzianego pliku.",
    "output_size_mismatch": (
        "Zapisany plik ma inny rozmiar niż oczekiwany; wynik nie trafił na miejsce."
    ),
    "output_unwritable": (
        "Nie można zapisać w katalogu wyników; sprawdź uprawnienia i wolne miejsce."
    ),
    "outside_grid": "Punkt obserwacji leży poza siatką modelu.",
    "previous_run": "Katalog ma wyniki wcześniejszego przebiegu.",
    "settings_file_missing": "Nie ma wskazanego pliku ustawień.",
    "shape_mismatch": (
        "Wymiary danych nie zgadzają się z siatką albo z listą chwil i miejsc."
    ),
    "unplanned_output": "Przebieg próbował zapisać plik, którego nie było w planie.",
    "unsafe_output_name": "Nazwa pliku wynikowego jest niedozwolona.",
    "pattern_mismatch": "Wartość nie ma wymaganej postaci.",
}

DETAILS_PL: Final[dict[str, str]] = {
    "allowed": "dozwolone",
    "bbox": "prostokąt",
    "cells": "komórki",
    "code": "kod",
    "command": "polecenie",
    "crs": "układ współrzędnych",
    "directory": "katalog",
    "engine": "silnik",
    "exit_code": "kod wyjścia",
    "expected": "oczekiwano",
    "extra": "dodatek",
    "extras": "dodatki",
    "files": "pliki",
    "flag": "opcja",
    "limit": "granica",
    "line": "wiersz",
    "max": "najwięcej",
    "min": "najmniej",
    "missing": "brakuje",
    "module": "pakiet",
    "modules": "pakiety",
    "name": "nazwa",
    "node": "węzeł",
    "option": "opcja",
    "options": "opcje",
    "path": "ścieżka",
    "paths": "ścieżki",
    "setting": "ustawienie",
    "source": "źródło",
    "value": "wartość",
}
"""How the output for people names the keys of ``details``; the others stay keys."""

VALUES_PL: Final[dict[str, str]] = {
    "a number": "liczba",
    "a whole number": "liczba całkowita",
    "comma-separated integer values": "liczby całkowite po przecinku",
    "comma-separated number values": "liczby po przecinku",
    "comma-separated string values": "teksty po przecinku",
    "no value": "opcja bez wartości",
}
"""The words of ``details.expected`` in Polish."""

NOTICES_PL: Final[dict[str, str]] = {
    "outside_applicability": "{formula}: wartości poza zakresem stosowania wzoru",
    "unreferenced_formula": (
        "{formula}: wzór nie ma przypadku odniesienia ani niezależnego sprawdzenia "
        "(CMP-5.1)"
    ),
}
"""The notices of the formulas, by their code; the fields are of ``details``."""


def text(key: str, lang: Literal["pl", "en"]) -> str:
    """Return the text of ``key`` in ``lang``.

    Parameters
    ----------
    key : str
        English identifier from :data:`EN`.
    lang : {"pl", "en"}
        Language.

    Returns
    -------
    str
        The translation; the English text when Polish has none.

    Examples
    --------
    >>> text("error.label", "pl")
    'Błąd'
    """
    return (PL if lang == "pl" else EN).get(key) or EN[key]

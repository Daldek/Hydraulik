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
    "status.partial": "częściowo: część elementów zakończyła się błędem",
    "status.failed": "niepowodzenie: wszystkie elementy zakończyły się błędem",
    "status.cancelled": "anulowano",
    "check.header": "Plan (nic nie zapisano)",
    "result.header": "Wynik",
    "error.label": "Błąd",
    "hint.label": "Wskazówka",
    "notices.header": "Uwagi",
    "items.header": "Elementy",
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
        "język pomocy i komunikatów (domyślnie pl albo ustawienie lang); JSON jest "
        "zawsze po angielsku"
    ),
    "help.verbose": "wypisuj na stderr także komunikaty diagnostyczne (debug)",
    "help.quiet": "wypisuj na stderr tylko błędy",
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
        "Katalog wyników leży w katalogu modelu, a ten jest kopiowany przed "
        "obliczeniami; podaj sam katalog modelu albo katalog obok niego."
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
        "Wartości nie spełniają warunku wzoru, więc wyniku nie da się obliczyć; "
        "zobacz docs/FORMULAS.md."
    ),
    "exclusive_options": "Opcje wykluczają się wzajemnie.",
    "usage": "Błędne wywołanie polecenia.",
    "missing_value": "Opcja wymaga wartości.",
    "repeated_option": "Opcja przyjmuje jedną wartość, a podano ją więcej razy.",
    "unexpected_argument": "Słowo nie należy do żadnej opcji.",
    "engine_missing": "Nie znaleziono silnika; zobacz `hydraulik engines list`.",
    "engine_failed": "Silnik zakończył pracę błędem.",
    "invalid_settings_file": (
        "Plik ustawień nie jest poprawnym plikiem TOML; popraw jego składnię albo usuń "
        "go."
    ),
    "unknown_setting": "Nieznane ustawienie.",
    "invalid_setting": "Nieprawidłowa wartość ustawienia.",
    "path_missing": "Plik lub katalog nie istnieje.",
    "engine_timeout": (
        "Silnik przekroczył limit czasu i został zatrzymany; zwiększ limit "
        "(sfincs.timeout_s albo dflowfm.timeout_s) albo rozmiar komórek modelu."
    ),
    "engine_unavailable": "Nie udało się uruchomić silnika.",
    "extra_missing": (
        "Brakuje pakietu Pythona, który instaluje podany niżej dodatek Hydraulika."
    ),
    "model_missing": "W katalogu nie ma modelu SFINCS (sfincs.inp).",
    "results_missing": (
        "Nie ma wyników obliczeń SFINCS (sfincs_map.nc); wskaż katalog, który zapisało "
        "`hydraulik model run`."
    ),
    "map_layout": "Mapa nie jest siatką regularną SFINCS.",
    "below_huthresh": (
        "Próg głębokości jest niższy niż głębokość, od której model uznaje komórkę za "
        "mokrą (huthresh)."
    ),
    "invalid_inp": "Plik wejściowy jest niepoprawny.",
    "output_format": "Model nie zapisuje wyników w formacie NetCDF.",
    "unknown_node": "Sieć nie ma takiego węzła.",
    "inflow_required": "Tabela sieci nie ma własnego dopływu; podaj --inflow-file.",
    "option_not_applicable": "Opcja nie dotyczy wybranego źródła lub kształtu.",
    "invalid_network_table": "Tabela sieci jest niepoprawna.",
    "invalid_hydrograph": "Tabela hydrogramu jest niepoprawna.",
    "flow_units": (
        "Plik SWMM musi używać jednostek SI (FLOW_UNITS CMS); przelicz go w SWMM."
    ),
    "invalid_rain_table": "Tabela opadu jest niepoprawna.",
    "invalid_hyetograph": (
        "Hietogram jest niepoprawny; podaj wynik `hydrolog precip hyetograph`."
    ),
    "invalid_pmaxtp": (
        "Dokument PMAXTP jest niepoprawny; podaj wynik "
        "`obserwator pmaxtp fetch --json`."
    ),
    "pmaxtp_no_data": (
        "PMAXTP nie podaje wysokości opadu dla tego czasu trwania i "
        "prawdopodobieństwa; wybierz inne."
    ),
    "hydrolog_failed": "Hydrolog nie policzył hietogramu.",
    "invalid_bbox": (
        "Prostokąt --bbox to min_x,min_y,max_x,max_y; każde minimum musi być mniejsze "
        "od swojego maksimum."
    ),
    "invalid_crs": (
        "Nie rozpoznano układu współrzędnych; podaj kod EPSG, np. EPSG:2180."
    ),
    "crs_missing": "Plik nie ma układu współrzędnych; przypisz go danym.",
    "crs_not_supported": (
        "Model wymaga układu współrzędnych płaskich w metrach, z kodem EPSG (dla "
        "Polski EPSG:2180)."
    ),
    "area_distorted": (
        "Układ współrzędnych zniekształca tu powierzchnie o ponad 1 %, więc model "
        "miałby błędną objętość wody; przelicz teren do EPSG:2180: "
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
    "unit_mismatch": (
        "Raster ma jednostkę innej wielkości niż oczekiwana; podaj właściwy raster "
        "albo popraw jednostkę zapisaną w pliku."
    ),
    "manning_gaps": (
        "Część obszaru nie ma współczynnika Manninga; podaj raster pokrywający cały "
        "obszar albo jedną wartość --manning-n."
    ),
    "cn_gaps": (
        "Raster infiltracji albo gleb nie pokrywa żadnej komórki obszaru; sprawdź jego "
        "układ współrzędnych i zasięg."
    ),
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
        "Brzeg z zadanym poziomem wody (--water-level-edge-file) nie dotyka obszaru "
        "modelu; poprowadź go wzdłuż boku obszaru."
    ),
    "water_level_edge_not_on_edge": (
        "Brzeg z zadanym poziomem wody leży wewnątrz obszaru; poziom przyjmują tylko "
        "komórki na krawędzi obszaru."
    ),
    "water_level_edge_overlaps_outlet": (
        "Ta sama komórka byłaby odpływem (--outlet-file) i brzegiem z zadanym poziomem "
        "wody; rozdziel je."
    ),
    "water_level_edge_isolated": (
        "Komórka brzegu z zadanym poziomem wody nie sąsiaduje z żadną komórką wnętrza, "
        "której mogłaby przekazać ten poziom; pomiń ją."
    ),
    "source_outside_domain": (
        "Miejsce dopływu (przepływ z warunku brzegowego) leży poza obszarem modelu."
    ),
    "source_on_boundary": (
        "Miejsce dopływu leży w komórce brzegowej, której poziom wody narzuca warunek "
        "brzegowy; przesuń je w głąb obszaru."
    ),
    "duplicate_boundary": "Ten sam plik warunku brzegowego podano dwa razy.",
    "mixed_water_level_kinds": (
        "Poziomy wody modelu muszą być jednego rodzaju: albo same szeregi czasowe, "
        "albo same składowe pływu."
    ),
    "boundary_quantity_unsupported": (
        "Plik warunku brzegowego ma wielkość, której ten silnik nie przyjmuje (SFINCS: "
        "tylko poziom wody i przepływ)."
    ),
    "constituent_unsupported": (
        "Składowej pływu nie ma w tablicy 235 składowych Delft3D; pomiń ją "
        "(--constituents)."
    ),
    "constituents_differ": (
        "Pliki pływu mają różne składowe, a SFINCS czyta jedną listę dla wszystkich "
        "punktów brzegu; podaj wszędzie te same (--constituents)."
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
        "Przekrój przecina ponad 1000 ścian komórek, a SFINCS przyjmuje najwyżej tyle; "
        "skróć go albo podziel."
    ),
    "invalid_station_table": "Tabela stacji jest niepoprawna (kolumny name, x_m, y_m).",
    "no_exchange_nodes": (
        "Żaden węzeł sieci nie leży na aktywnej komórce modelu; sprawdź, czy sieć i "
        "model mają ten sam układ współrzędnych i czy obszar modelu obejmuje węzły."
    ),
    "rim_mismatch": (
        "Rzędna obrzeża węzła (włazu studzienki) różni się od rzędnej terenu w komórce "
        "o więcej niż --rim-tolerance-m."
    ),
    "swmm_time": (
        "Obliczenia SWMM kończą się w innej chwili niż obliczenia SFINCS; muszą trwać "
        "tyle samo."
    ),
    "qext_unit_mismatch": (
        "Ustawienie sfincs.qext_unit podaje inną jednostkę niż ta, której używa "
        "biblioteka SFINCS; usuń je, bo Hydraulik sam rozpoznaje jednostkę."
    ),
    "qext_unit_unknown": (
        "Biblioteka SFINCS przyjmuje dopływ (qext) w nierozpoznanej jednostce, więc "
        "modeli nie da się sprzęgnąć; zbuduj SFINCS 2.4.1 lub nowszy według "
        "`hydraulik engines list`."
    ),
    "qext_probe_failed": (
        "Nie udało się wypróbować biblioteki SFINCS; zbuduj ją na tym komputerze z "
        "opcją --enable-shared."
    ),
    "bmi_failed": (
        "Wywołanie biblioteki SFINCS (BMI) zakończyło się błędem; zobacz sfincs.log."
    ),
    "cell_numbering": (
        "Biblioteka SFINCS numeruje komórki inaczej niż plik indeksu; "
        "obsługiwane są tylko siatki regularne."
    ),
    "one_model_per_process": (
        "SFINCS liczy w jednym procesie tylko jeden model; następny uruchom w nowym."
    ),
    "model_layout": (
        "Model nie ma regularnej siatki z binarnymi plikami wejściowymi; zbuduj go "
        "poleceniem `hydraulik model build`."
    ),
    "invalid_index": "Plik indeksu modelu nie pasuje do siatki.",
    "invalid_job": "Plik zadania sprzężenia jest niepoprawny.",
    "engine_incompatible": (
        "Zainstalowany Kartograf nie zapisuje plików do wskazanego katalogu "
        "(--output-dir) albo nie ma opcji, której to polecenie potrzebuje; zainstaluj "
        "nowszą wersję."
    ),
    "kartograf_timeout": (
        "Kartograf przekroczył limit czasu i został zatrzymany; zwiększ "
        "kartograf.timeout_s albo zmniejsz obszar."
    ),
    "kartograf_failed": "Kartograf zakończył pracę bez dokumentu błędu.",
    "kartograf_output": (
        "Odpowiedź Kartografa nie jest dokumentem kartograf-result/1; sprawdź, czy "
        "jego wersja nie jest za stara."
    ),
    "not_a_file": "--output musi wskazywać plik, nie katalog.",
    "invalid_time": (
        "To nie jest czas w zapisie ISO 8601 ze strefą czasową; zapisz go jak "
        "2026-01-01T00:00:00Z."
    ),
    "time_without_zone": (
        "Czas nie ma strefy czasowej; zakończ go literą Z (UTC) albo przesunięciem, "
        "np. +01:00."
    ),
    "invalid_times": "Szereg musi mieć co najmniej dwa czasy, ułożone rosnąco.",
    "invalid_values": "Szereg albo składowa ma wartość nieskończoną lub brakującą.",
    "invalid_place": (
        "Każde miejsce warunku brzegowego musi mieć nazwę i wskazany brzeg modelu."
    ),
    "duplicate_place": "Miejsce o tej nazwie występuje dwa razy.",
    "invalid_coordinates": "Miejsce nie ma poprawnych współrzędnych.",
    "place_without_values": "Miejsce nie ma żadnej wartości.",
    "datum_missing": (
        "Dane poziomu wody nie mają podanego układu wysokościowego i epoki; podaj je "
        "(--datum-name, --datum-epoch)."
    ),
    "names_disagree": (
        "Dokument ma jedno pole pod dawną i obecną nazwą z różnymi wartościami; zostaw "
        "obecną."
    ),
    "datum_mismatch": (
        "Poziomy wody są w różnych układach wysokościowych; przelicz jeden z nich "
        "(--datum-shift-file z wynikiem `oceanolog sealevel datum`)."
    ),
    "datum_without_water_level": (
        "Układ wysokościowy dotyczy tylko poziomu wody, a plik go nie ma."
    ),
    "invalid_series": (
        "Szereg jest niepoprawny; podaj eksport `obserwator series export`."
    ),
    "unsupported_variable": (
        "Hydraulik czyta z szeregu tylko poziom morza (sea_level [m]) i przepływ "
        "(Q [m3/s])."
    ),
    "invalid_harmonics": (
        "Składowe pływu są niepoprawne; podaj wynik `oceanolog tide harmonics --json`."
    ),
    "several_analyses": (
        "Dokument ma kilka analiz, a warunek brzegowy powstaje z jednej; uruchom "
        "`oceanolog tide harmonics --periods record`."
    ),
    "unknown_constituent": "Analiza nie ma takiej składowej pływu.",
    "duplicate_constituent": "Składowa pływu jest podana dwa razy.",
    "no_constituents": (
        "Nie zostaje żadna składowa pływu; wskaż składowe (--constituents) albo "
        "przeanalizuj dłuższy szereg."
    ),
    "invalid_datum_shift": (
        "Dokument przesunięcia układu jest niepoprawny; podaj wynik "
        "`oceanolog sealevel datum --json`."
    ),
    "invalid_netcdf": (
        "Pliku nie da się odczytać jako NetCDF: jest uszkodzony albo ma inny format."
    ),
    "not_a_boundary_file": (
        "Plik NetCDF nie jest warunkiem brzegowym (hydraulik-boundary/1); zapisuje go "
        "`hydraulik boundary build`."
    ),
    "invalid_boundary": (
        "Plik warunku brzegowego nie jest zgodny z formatem hydraulik-boundary/1; "
        "zobacz docs/BOUNDARY.md."
    ),
    "boundary_kind_unsupported": (
        "Ta wersja nie czyta takiego warunku brzegowego: profilu pionowego "
        "(timeSeriesProfile) ani krzywej przepływu (qh)."
    ),
    "ambiguous_model": "W katalogu jest kilka modeli D-Flow FM; wskaż jeden plik .mdu.",
    "bathymetry_gap": (
        "Pomiary dna (batymetria) nie obejmują wszystkich punktów siatki; podaj je dla "
        "całego obszaru."
    ),
    "boundary_off_edge": (
        "Linia warunku brzegowego nie leży na brzegu siatki modelu; poprowadź ją po "
        "brzegu obszaru."
    ),
    "check_without_inject": (
        "--check wymaga --inject: samo wypisanie tekstu nie zmienia plików."
    ),
    "duplicate_node": "Nazwy węzłów sieci się powtarzają.",
    "elevation_gap": "Aktywna komórka modelu nie ma wysokości.",
    "field_missing": "Warstwa nie ma pola, które wskazano.",
    "geographic_crs_unsupported": (
        "Model D-Flow FM wymaga układu współrzędnych płaskich w metrach (dla Polski "
        "EPSG:2180), a podano geograficzny (stopnie)."
    ),
    "image_missing": "Instalacja D-Flow FM w Dockerze wymaga nazwy obrazu.",
    "inject_needs_block": "--inject działa tylko z --format agents-md-block.",
    "invalid_domain": (
        "Obszar modelu nie jest jednym poprawnym wielokątem; wyspy są w nim otworami."
    ),
    "invalid_his": "Plik wyników w punktach (his) nie ma oczekiwanego układu.",
    "invalid_map": "Mapa wyników nie ma oczekiwanego układu.",
    "invalid_mdu": "Plik .mdu ma niepoprawną wartość.",
    "invalid_precip": "Nie odczytano wiersza pliku opadu modelu.",
    "invalid_rain": "Opad wymaga dodatniego kroku czasu i nieujemnych wysokości.",
    "invalid_stage_series": (
        "Szereg poziomów wody w wylocie sieci jest niepoprawny: każdy czas musi być "
        "późniejszy od poprzedniego."
    ),
    "invalid_station_name": "Nazwa stacji jest pusta, za długa albo ma cudzysłów.",
    "invalid_time_units": (
        "Jednostka czasu w pliku nie ma postaci „<jednostka> since <data>”, np. "
        "„seconds since 2026-01-01”."
    ),
    "invalid_zone": (
        "Strefa zagęszczenia siatki musi być wielokątem z dodatnim rozmiarem komórki."
    ),
    "mdu_missing": "W katalogu nie ma modelu D-Flow FM (.mdu).",
    "mesh_interpolation": (
        "Interpolacja dna zwróciła wartości dla innych węzłów siatki."
    ),
    "mesh_not_orthogonal": (
        "Siatka nie jest dość ortogonalna dla D-Flow FM; zmień rozmiar komórek, strefy "
        "zagęszczenia albo otwory w pobliżu podanego punktu."
    ),
    "no_check_mode": "To polecenie niczego nie zapisuje, więc nie ma planu (--check).",
    "no_places": "Warunek brzegowy musi mieć co najmniej jedno miejsce.",
    "not_a_directory": "--output-dir musi wskazywać katalog, a nie plik.",
    "outflow_outside_domain": (
        "Komórka odpływu leży poza aktywnym obszarem albo żadna komórka nie jest "
        "aktywna."
    ),
    "output_missing": "Przebieg nie utworzył zapowiedzianego pliku.",
    "output_size_mismatch": (
        "Zapisany plik ma inny rozmiar niż oczekiwany, więc wyniku nie zachowano."
    ),
    "output_unwritable": (
        "Nie można zapisać w katalogu wyników; sprawdź uprawnienia i wolne miejsce."
    ),
    "outside_grid": "Stacja leży poza siatką modelu.",
    "previous_run": (
        "Katalog ma wyniki wcześniejszych obliczeń; usuń je albo wybierz pusty katalog."
    ),
    "settings_file_missing": "Nie ma wskazanego pliku ustawień.",
    "shape_mismatch": (
        "Wymiary danych nie zgadzają się z siatką albo z listą czasów i miejsc."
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
    "limit": "limit",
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
    "comma-separated integer values": "liczby całkowite rozdzielone przecinkami",
    "comma-separated number values": "liczby rozdzielone przecinkami",
    "comma-separated string values": "teksty rozdzielone przecinkami",
    "no value": "opcja bez wartości",
}
"""The words of ``details.expected`` in Polish."""

NOTICES_PL: Final[dict[str, str]] = {
    "outside_applicability": "{formula}: wartości poza zakresem stosowania wzoru",
    "unreferenced_formula": (
        "{formula}: wzoru nie sprawdzono ani na przypadku odniesienia, ani "
        "niezależnym obliczeniem"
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

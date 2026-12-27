"""Provider attribution: merging the lines of several inputs, and the directory file."""

from pathlib import Path

from hydraulik.attribution import (
    PMAXTP,
    Attribution,
    line_code,
    read_attribution_file,
    read_csv_attribution,
)

S = (
    "Źródłem pochodzenia danych jest Instytut Meteorologii i Gospodarki Wodnej – "
    "Państwowy Instytut Badawczy"
)
P = (
    "Dane Instytutu Meteorologii i Gospodarki Wodnej – Państwowego Instytutu "
    "Badawczego zostały przetworzone"
)
C = (
    "Źródło danych: Český hydrometeorologický ústav (ČHMÚ), https://opendata.chmi.cz, "
    "licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"
)
CP = "Dane ČHMÚ zostały przetworzone"
CP_OLD = "Dane ČHMÚ zostały przetworzone (przeliczone na sumy dobowe)"
E = (
    "We acknowledge the E-OBS dataset and the data providers in the ECA&D project "
    "(https://www.ecad.eu). Cornes, R., G. van der Schrier, E.J.M. van den Besselaar, "
    "and P.D. Jones. 2018: An Ensemble Version of the E-OBS Temperature and "
    "Precipitation Datasets, J. Geophys. Res. Atmos., 123. doi:10.1029/2017JD028200"
)
SG = (
    "Źródło: ISRIC – World Soil Information, SoilGrids, licencja CC BY 4.0 "
    "(https://creativecommons.org/licenses/by/4.0/); dane przetworzone"
)
RD = "Regulamin danych IMGW-PIB: https://danepubliczne.imgw.pl/regulations"
RH = "Regulamin serwisu hydrologicznego IMGW-PIB: https://hydro.imgw.pl/#/regulamin"
RK = "Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne"
RE = "Regulamin danych E-OBS: https://www.ecad.eu/documents/ECAD_datapolicy.pdf"
RW = (
    "Regulamin danych PIG-PIB: https://www.pgi.gov.pl/rejestry-i-bazy-danych-"
    "geologicznych/zasady-korzystania-z-isp.html"
)
CC_BY = "licencja CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/)"
L_FULL = (
    "Źródło danych: Brzezińska, W., Marcinkowski, P., Dolich, A., Perz, A. E., "
    "Maharjan, A., Piniewski, M., Kardel, I., Loritz, R., & Wrzesiński, D. (2026). "
    "CAMELS-PL: hydro-meteorological time series and landscape attributes for 869 "
    "catchments in Poland (Version 2.1.0) [Dataset]. Zenodo. "
    f"https://doi.org/10.5281/zenodo.23275336, {CC_BY}"
)
OWN = "Źródło danych: sieć pomiarowa gminy"


def g(products: str, period: str, date: str) -> str:
    """The line G of GUGiK with its values."""
    return (
        f"Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, {products} "
        f"(wytworzono {period}, pozyskano {date}); dane przetworzone"
    )


def w(period: str, date: str) -> str:
    """The line W of PIG-PIB with its values."""
    return (
        "Źródło danych: Państwowy Instytut Geologiczny – Państwowy Instytut Badawczy "
        "(PIG-PIB), Monitoring Wód Podziemnych państwowej służby geologicznej "
        f"(wytworzono {period}, pozyskano {date}), {CC_BY}"
    )


def z(products: str, date: str) -> str:
    """The line Z of ČÚZK with its values."""
    return (
        f"Źródło: Český úřad zeměměřický a katastrální (ČÚZK), {products} "
        f"(pozyskano {date}), {CC_BY}; dane przetworzone"
    )


def l_old(version: str, year: str, doi: str) -> str:
    """The L of standards 1.2 to 1.5, which Kartograf 0.9 wrote."""
    return (
        f"Źródło danych: CAMELS-PL {version} (Brzezińska i in., {year}), "
        f"https://doi.org/{doi}, {CC_BY}"
    )


def test_merged_lines_follow_the_order_of_the_standard_whatever_the_inputs() -> None:
    station = Attribution((CP_OLD, "Own note", P, S), (RD,))

    merged = Attribution.of(PMAXTP, station, PMAXTP)

    assert merged.lines == (S, P, *PMAXTP.lines, CP, "Own note")
    assert merged.notice == (RD, RK)


def test_every_row_takes_its_place_each_text_before_its_processed_text() -> None:
    wp = "Dane PIG-PIB zostały przetworzone"
    found = [
        OWN,
        z("RÚIAN", "2026-10-01"),
        SG,
        wp,
        g("NMT", "2021", "2026-11-02"),
        w("2025–2026", "2026-11-20"),
        E,
        CP,
        C,
    ]

    merged = Attribution.from_lines([*found, RW, RE, RK, RH, RD])

    assert merged.lines == (
        C,
        CP,
        E,
        w("2025–2026", "2026-11-20"),
        wp,
        g("NMT", "2021", "2026-11-02"),
        SG,
        z("RÚIAN", "2026-10-01"),
        OWN,
    )
    assert merged.notice == (RD, RH, RK, RE, RW)


def test_one_g_names_every_product_once_with_its_years_and_days_first_to_last() -> None:
    elevation = Attribution((g("NMT", "2021", "2026-11-02"),))
    landcover = Attribution((g("BDOT10k, NMT", "2024–2025", "2026-12-13"),))
    borders = Attribution((g("PRG", "2023", "2026-12-01"),))

    merged = Attribution.of(elevation, landcover, borders, elevation)

    assert merged.lines == (
        g("NMT, BDOT10k, PRG", "2021–2025", "2026-11-02 – 2026-12-13"),
    )


def test_a_value_that_names_no_year_or_day_adds_none() -> None:
    cutout = g("NMT", "b.d.", "2026-12-12")
    package = g("BDOT10k", "2025", "b.d.")

    assert Attribution.of(Attribution((cutout,)), Attribution((package,))).lines == (
        g("NMT, BDOT10k", "2025", "2026-12-12"),
    )
    unknown = Attribution((g("NMT", "b.d.", "b.d."), g("PRG", "b.d.", "b.d.")))
    assert Attribution.of(unknown).lines == (g("NMT, PRG", "b.d.", "b.d."),)


def test_the_lines_of_other_rows_with_products_and_days_merge_as_g_does() -> None:
    merged = Attribution.of(
        Attribution((z("RÚIAN", "2026-10-01"), w("2025", "2026-11-20"))),
        Attribution((z("ZABAGED, RÚIAN", "2026-09-30"), w("2026", "2026-11-21"))),
    )

    assert merged.lines == (
        w("2025–2026", "2026-11-20 – 2026-11-21"),
        z("RÚIAN, ZABAGED", "2026-09-30 – 2026-10-01"),
    )


def published(line: str) -> str:
    """The line of the same data in a file as its provider publishes it (GO, ZO)."""
    who = "GUGiK" if "GUGiK" in line else "ČÚZK"
    return line.replace(
        "dane przetworzone", f"pliki w postaci opublikowanej przez {who}, bez zmian"
    )


def test_a_product_of_a_file_as_published_says_that_its_data_were_processed() -> None:
    sheet = published(g("NMT", "2025", "2026-12-27"))
    package = g("BDOT10k", "2024", "2026-12-20")
    laz = published(z("DMR 5G", "2026-12-27"))

    read = Attribution.from_lines([laz, package, sheet, OWN])

    # the files as they are: a line for each kind, GO before G
    assert read.lines == (sheet, package, laz, OWN)
    assert [line_code(line) for line in read.lines] == ["GO", "G", "ZO", None]
    assert read.processed().lines == (
        g("NMT, BDOT10k", "2024–2025", "2026-12-20 – 2026-12-27"),
        z("DMR 5G", "2026-12-27"),
        OWN,
    )


def test_every_reader_of_an_input_gives_the_lines_of_what_is_made_from_it(
    tmp_path: Path,
) -> None:
    line = g("NMT", "2025", "2026-12-27")
    sheet = published(line)
    (tmp_path / "ATTRIBUTION.txt").write_text(f"{sheet}\n", encoding="utf-8")
    table = tmp_path / "heights.csv"
    table.write_text(f'x_m,attribution\n1,"{sheet}"\n', encoding="utf-8")

    assert read_attribution_file(tmp_path).lines == (line,)
    assert read_csv_attribution(table).lines == (line,)
    assert Attribution.from_tags({"attribution": sheet}).lines == (line,)
    assert Attribution.from_document({"attribution": [sheet]}).lines == (line,)
    # what the files of the directory are, for the one who places or adds to them
    assert read_attribution_file(tmp_path, as_written=True).lines == (sheet,)


def test_an_l_of_an_earlier_standard_is_l_kept_as_read_until_its_full_l_comes() -> None:
    older = l_old("2.0.0", "2025", "10.5281/zenodo.1")
    same = l_old("2.1.0", "2026", "10.5281/zenodo.23275336")

    alone = Attribution.of(Attribution((OWN, older, S)))
    both = Attribution.of(Attribution((same, S)), Attribution((L_FULL, older)))

    assert alone.lines == (S, older, OWN)
    assert both.lines == (S, L_FULL, older)


def test_a_line_is_known_by_its_row_whatever_its_values() -> None:
    assert line_code(g("NMT, BDOT10k", "b.d.", "2026-12-12")) == "G"
    assert line_code(SG) == "SG"
    assert line_code(CP_OLD) == "CP"
    assert line_code(l_old("2.0.0", "2025", "10.5281/zenodo.1")) == "L"
    assert line_code(RW) == "RW"
    assert line_code(OWN) is None


def test_the_attribution_file_reads_back_into_the_two_lists(tmp_path: Path) -> None:
    both = Attribution.of(PMAXTP, Attribution((S, P), (RD,)))
    (tmp_path / "ATTRIBUTION.txt").write_text(both.to_file(), encoding="utf-8")

    assert read_attribution_file(tmp_path) == both
    assert read_attribution_file(tmp_path / "missing") == Attribution()


def test_the_tags_of_a_geotiff_read_back_into_the_two_lists() -> None:
    both = Attribution.of(PMAXTP, Attribution((SG, g("NMT", "b.d.", "2026-12-12"))))

    assert Attribution.from_tags(both.to_tags()) == both
    assert Attribution.from_tags({"variable": "max_depth"}) == Attribution()


def test_a_file_from_before_eco_065_reads_without_the_retired_lines(
    tmp_path: Path,
) -> None:
    old = [
        S,
        "Dane pochodzą z serwisu hydrologicznego IMGW-PIB https://hydro.imgw.pl",
        "Dane IMGW-PIB można wykorzystywać nieodpłatnie do celów prywatnych "
        "(niezarobkowych). Wykorzystanie w działalności gospodarczej, na stronach z "
        "reklamami lub do celów wymienionych w regulaminie (m.in. planowanie w "
        "gospodarowaniu wodami, art. 317 Prawa wodnego) wymaga umowy z IMGW-PIB.",
        "Regulamin: https://danepubliczne.imgw.pl/regulations",
        "Regulamin: https://hydro.imgw.pl/#/regulamin",
        "Regulamin: https://klimat.imgw.pl/opady-maksymalne",
        "Regulamin: https://example.org/terms",
    ]
    (tmp_path / "ATTRIBUTION.txt").write_text("\n".join(old), encoding="utf-8")

    assert read_attribution_file(tmp_path) == Attribution((S,), (RD, RH, RK))


def test_a_terms_line_of_another_provider_is_kept_as_a_terms_line() -> None:
    own = "Regulamin serwisu przykładowego: https://example.org/terms"

    read = Attribution.from_lines([own, S, RK])

    assert read == Attribution((S,), (RK, own))

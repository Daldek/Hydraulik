"""The lines of Nogat DEV §20 that the data providers' terms require, kept in one place.

The table of provider lines and the terms lines of DEV §20 (standard 1.9) are data,
copied byte for byte from the standard into ``_data/provider_lines.json``: 24 rows,
each a text and, where its provider asks for one, its processed text, and the terms
lines RD, RH, RK, RE and RW (DEV-20.4, DEV-20.7). Every surface of Hydraulik takes the
lines from here (ADR-0012); they are verbatim and never translated. PMAXTP, the design
rainfall depths of IMGW-PIB, has terms of its own: a work made with the data names the
source with the address of the page (PS), cites the monograph of the project (M) and,
once the data are processed, says so (PP), and the terms line RK links the terms. A
design rain, a model, a run and every map or table made from them are processed data,
so they carry the lines of :data:`PMAXTP`.

Both lists travel with the data, in the forms of DEV-20.5:

* JSON: the fields ``attribution`` and ``terms_notice`` of every result document made
  from provider data; read from the same fields of a producer's document (the envelope
  or its ``result``) when Hydraulik reads one;
* CSV: the trailing columns ``attribution`` and ``terms_notice``, one line per cell from
  the first data row down, empty below; when the table has fewer rows than lines, the
  rest is joined into the last cell with newlines. Obserwator's columns
  ``attribution_source`` and ``attribution_processed`` are read as attribution too;
* a directory: the file :data:`ATTRIBUTION_NAME`, the attribution and then the notice,
  one line per line, the two lists told apart by the terms lines' own form,
  „Regulamin <whose terms>: <address>”. Hydraulik writes it into a model, run or
  network-run directory, which ``model run``, ``model couple`` and ``results`` read
  back; ``model build`` reads the one beside each of its inputs, where a plain write of
  Kartograf leaves the lines of its data (G of GUGiK, SG of ISRIC SoilGrids);
* GeoTIFF: the metadata tags ``attribution`` and ``terms_notice``, lines joined by
  newlines.

Lines from several inputs are merged, each once, in the order of DEV-20.4 and
DEV-20.7: the lines of the table in its order, each text before its processed text,
then the line of a provider the table does not hold, in the order first seen; the
terms lines in their order, then any other terms line. A line with values (G, Z, MM,
MR, RC, VZ, GU, W, L, OM, CS, CD, EH) is recognised by the pattern of its row. The
lines of one row whose only values are products, years and days (G, Z, W, MM, RC, VZ,
GU) become one line in the place of the first of them: it names the products once, in
the order they came, and the years and the days from the first to the last, as
Kartograf's ``merge_lines`` does, so one G names „NMT, BDOT10k”. A line in the wording
of an earlier standard is read as DEV-20.4 says: „Dane ČHMÚ zostały przetworzone (…)”
is the canonical CP, and an L of standards 1.2 to 1.5 is ranked as L and passed on as
read, since only Kartograf holds the citations of the releases (it goes when the full L
of its release is there).

A file as GUGiK or ČÚZK publishes it has the line GO or ZO, which says that nothing was
changed (DEV-20.18). Everything Hydraulik makes is processed data, so the readers of its
inputs give G or Z instead (:meth:`Attribution.processed`); only ``terrain download``,
which places the files of Kartograf as they are, and a file ``ATTRIBUTION.txt`` that is
merged into keep GO and ZO as written. Lines that ECO-065 retired, which older products
and stored files still hold, are dropped as they are read: the line naming
hydro.imgw.pl, the sentence on the conditions of use and the terms lines of the old form
„Regulamin: <address>”, of which those of IMGW-PIB and PMAXTP are read as their new
form.
"""

from __future__ import annotations

import csv
import functools
import io
import json
import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from importlib import resources
from pathlib import Path
from typing import Final

__all__ = [
    "ATTRIBUTION_NAME",
    "CSV_COLUMNS",
    "PMAXTP",
    "PMAXTP_MONOGRAPH",
    "PMAXTP_PROCESSED",
    "PMAXTP_SOURCE",
    "PMAXTP_TERMS",
    "Attribution",
    "line_code",
    "read_attribution_file",
    "read_csv_attribution",
    "read_raster_attribution",
]

ATTRIBUTION_NAME: Final = "ATTRIBUTION.txt"
"""The file of a directory that holds the attribution of its data (DEV-20.5)."""

CSV_COLUMNS: Final = ("attribution", "terms_notice")
"""The trailing columns of a CSV table that carry the two lists."""

_OBSERWATOR_COLUMNS: Final = ("attribution_source", "attribution_processed")

_PLACEHOLDER: Final = re.compile(r"\{([a-z]+)\}")
_JOINED: Final = frozenset({"products", "period", "date"})
"""The values of a row whose lines merge into one (G, Z, W, MM, RC, VZ, GU)."""
_RELEASE: Final = "doi"
"""The value of L that names the release its data come from (DEV-20.4)."""
_PRODUCTS_JOIN: Final = ", "
_YEARS_JOIN: Final = "\u2013"  # an en dash: 2020–2025
_DAYS_JOIN: Final = " \u2013 "  # a spaced en dash: 2026-03-24 – 2026-10-29
_UNKNOWN: Final = "b.d."
"""A year or a day that no line names, as Kartograf writes it („brak danych”)."""
_YEAR: Final = re.compile(r"\d{4}")
_DAY: Final = re.compile(r"\d{4}-\d{2}-\d{2}")
_TERMS_FORM: Final = re.compile(r"Regulamin [^:]+: \S+")
"""A terms line of DEV-20.7: „Regulamin <whose terms>: <address>”."""
_OTHER: Final = (2, 0, 0)
"""The rank of a line the table does not hold: after every line of the table."""


@dataclass(frozen=True)
class _Line:
    """One line of DEV §20: its code, its text (a template) and its place.

    ``rank`` orders the lines of a list: ``(0, order, 0)`` the text of a row of the
    table, ``(0, order, 1)`` its processed text, ``(1, position, 0)`` a terms line.
    ``pattern`` matches the lines the template stands for, a group for each value;
    ``formers`` match the wordings of earlier standards that DEV-20.4 reads as it.
    ``replaced_by`` is the code of the processed text that stands in place of this
    text (G of GO, Z of ZO; DEV-20.18), not beside it.
    """

    code: str
    text: str
    rank: tuple[int, int, int]
    pattern: re.Pattern[str]
    names: frozenset[str]
    formers: tuple[re.Pattern[str], ...]
    replaced_by: str | None = None

    @property
    def joined(self) -> bool:
        """bool: whether the lines of this row merge into one (its values are G's)."""
        return bool(self.names) and self.names <= _JOINED

    def fill(self, values: Mapping[str, str]) -> str:
        """Return the line with its placeholders filled from ``values``."""
        return _PLACEHOLDER.sub(lambda found: values[found[1]], self.text)


def _pattern(text: str) -> re.Pattern[str]:
    """Return the pattern of the lines of a template, a group for each placeholder."""
    parts = _PLACEHOLDER.split(text)
    return re.compile(
        "".join(
            re.escape(part) if index % 2 == 0 else f"(?P<{part}>.+?)"
            for index, part in enumerate(parts)
        )
    )


def _line(
    code: str,
    text: str,
    rank: tuple[int, int, int],
    formers: Iterable[str] = (),
    replaced_by: str | None = None,
) -> _Line:
    return _Line(
        code,
        text,
        rank,
        _pattern(text),
        frozenset(_PLACEHOLDER.findall(text)),
        tuple(_pattern(former) for former in formers),
        replaced_by,
    )


def _load() -> dict[str, _Line]:
    """Return the lines of the standard by code, in the order of their ranks."""
    data = json.loads(
        resources.files("hydraulik")
        .joinpath("_data", "provider_lines.json")
        .read_text(encoding="utf-8")
    )
    table: dict[str, _Line] = {}
    for row in data["lines"]:
        order = int(row["order"])
        table[row["code"]] = _line(
            row["code"],
            row["text"],
            (0, order, 0),
            row.get("former", ()),
            row["processed_code"] if row.get("processed_replaces") else None,
        )
        if "processed_code" in row:
            code = row["processed_code"]
            table[code] = _line(
                code, row["processed"], (0, order, 1), row.get("processed_former", ())
            )
    for position, row in enumerate(data["terms"]):
        table[row["code"]] = _line(row["code"], row["text"], (1, position, 0))
    return table


_TABLE: Final = _load()

PMAXTP_SOURCE: Final = _TABLE["PS"].text
"""The source of PMAXTP data, the line PS (ust. 1 of the PMAXTP terms)."""

PMAXTP_PROCESSED: Final = _TABLE["PP"].text
"""The mark of processed PMAXTP data, the line PP (ust. 2 of the PMAXTP terms)."""

PMAXTP_MONOGRAPH: Final = _TABLE["M"].text
"""The monograph of the PMAXTP project that ust. 1 of the terms asks to cite (M)."""

PMAXTP_TERMS: Final = _TABLE["RK"].text
"""The terms of PMAXTP, the line RK of the terms notice."""

_RETIRED_TERMS_PREFIX: Final = "Regulamin: "

_RETIRED: Final[Mapping[str, str]] = {
    f"{_RETIRED_TERMS_PREFIX}{address}": _TABLE[code].text
    for code, address in (
        ("RD", "https://danepubliczne.imgw.pl/regulations"),
        ("RH", "https://hydro.imgw.pl/#/regulamin"),
        ("RK", "https://klimat.imgw.pl/opady-maksymalne"),
    )
}
"""The old terms lines of DEV-20 and the lines that replace them (ECO-065)."""

_DROPPED: Final = frozenset(
    {
        "Dane pochodzą z serwisu hydrologicznego IMGW-PIB https://hydro.imgw.pl",
        (
            "Dane IMGW-PIB można wykorzystywać nieodpłatnie do celów prywatnych "
            "(niezarobkowych). Wykorzystanie w działalności gospodarczej, na stronach "
            "z reklamami lub do celów wymienionych w regulaminie (m.in. planowanie w "
            "gospodarowaniu wodami, art. 317 Prawa wodnego) wymaga umowy z IMGW-PIB."
        ),
    }
)
"""The two lines that ECO-065 retired (H and N of DEV-20 then), carried no more."""


@functools.lru_cache(maxsize=512)
def _known(line: str) -> _Line | None:
    """Return the line of DEV §20 that ``line`` is, whatever its values.

    The first line of the table whose pattern, or the pattern of one of its former
    wordings, matches the whole line; ``None`` for a line the table does not hold.
    """
    for known in _TABLE.values():
        if known.pattern.fullmatch(line) or any(
            former.fullmatch(line) for former in known.formers
        ):
            return known
    return None


def line_code(line: str) -> str | None:
    """Return the code of DEV §20 of a line, whatever its values.

    Parameters
    ----------
    line : str
        A line as a product carries it.

    Returns
    -------
    str or None
        The code of the text or the processed text of its row, or of its terms line
        (``G``, ``SG``, ``CP``, ``RK``); ``None`` for a line the table does not hold.

    Examples
    --------
    >>> line_code(PMAXTP_TERMS)
    'RK'
    >>> line_code("Dane ČHMÚ zostały przetworzone (sumy dobowe)")
    'CP'
    """
    known = _known(line.strip())
    return None if known is None else known.code


def _current(line: str) -> str | None:
    """Return the line as DEV §20 has it now; ``None`` for a line ECO-065 retired.

    A line in the former wording of a row whose line has no values is that line: an
    old CP „Dane ČHMÚ zostały przetworzone (…)” is the canonical CP (DEV-20.4). An L of
    an earlier standard stays as it is: its full form needs the citation of the
    release, which only Kartograf holds.
    """
    if line in _DROPPED:
        return None
    if line.startswith(_RETIRED_TERMS_PREFIX):
        return _RETIRED.get(line)
    known = _known(line)
    if known is not None and not known.names and line != known.text:
        return known.text
    return line


def _processed(line: str) -> str:
    """Return the line of processed data in place of one of files as published."""
    known = _known(line)
    if known is None or known.replaced_by is None:
        return line
    found = known.pattern.fullmatch(line)
    assert found is not None  # the row has no former wording
    return _TABLE[known.replaced_by].fill(found.groupdict())


def _years(text: str) -> set[int]:
    """Return the years of a ``<period>``: one, or the first and the last; none else."""
    parts = text.split(_YEARS_JOIN)
    if len(parts) > 2 or not all(_YEAR.fullmatch(part) for part in parts):
        return set()
    return {int(part) for part in parts}


def _days(text: str) -> set[str]:
    """Return the days of a ``<date>``: one, or the first and the last; none else."""
    parts = text.split(_DAYS_JOIN)
    if len(parts) > 2 or not all(_DAY.fullmatch(part) for part in parts):
        return set()
    return set(parts)


def _span(values: Sequence[str], join: str) -> str:
    """Return the first and the last of sorted ``values``, one when they are equal."""
    if not values:
        return _UNKNOWN
    first, last = values[0], values[-1]
    return first if first == last else f"{first}{join}{last}"


def _joined(row: _Line, lines: Sequence[str]) -> str:
    """Return one line of ``row`` naming the products, years and days of ``lines``.

    The products each once, in the order they came; the years and the days from the
    first to the last. A value that names no year or day (``b.d.``) adds none, and
    ``b.d.`` stays when no line names one.
    """
    products: dict[str, None] = {}
    years: set[int] = set()
    days: set[str] = set()
    for line in lines:
        found = row.pattern.fullmatch(line)
        assert found is not None  # the lines of the row
        values = found.groupdict()
        products.update(dict.fromkeys(values.get("products", "").split(_PRODUCTS_JOIN)))
        years |= _years(values.get("period", ""))
        days |= _days(values.get("date", ""))
    return row.fill(
        {
            "products": _PRODUCTS_JOIN.join(name for name in products if name),
            "period": _span([str(year) for year in sorted(years)], _YEARS_JOIN),
            "date": _span(sorted(days), _DAYS_JOIN),
        }
    )


def _release(known: _Line, line: str) -> str | None:
    """Return the release a line of its row names in the current wording, or None."""
    if _RELEASE not in known.names:
        return None
    found = known.pattern.fullmatch(line)
    return None if found is None else found[_RELEASE]


def _former_release(known: _Line, line: str) -> str | None:
    """Return the release a line in a former wording of its row names, or None."""
    for former in known.formers:
        found = former.fullmatch(line)
        if found is not None and _RELEASE in found.groupdict():
            return found[_RELEASE]
    return None


def _merge(groups: Iterable[Iterable[str]]) -> tuple[str, ...]:
    """Merge lines, each once, in the order of DEV-20.4 and DEV-20.7.

    The lines of one row whose values are products, years and days become one line
    in the place of the first of them (:func:`_joined`); a line in the former wording
    of L goes when the full L of the same release is there.
    """
    found: dict[str, _Line | None] = {}
    for group in groups:
        for line in group:
            text = _current(line.strip())
            if text and text not in found:
                found[text] = _known(text)
    rows: dict[str, list[str]] = {}
    released: set[str] = set()
    for text, known in found.items():
        if known is None:
            continue
        if known.joined:
            rows.setdefault(known.code, []).append(text)
        release = _release(known, text)
        if release is not None:
            released.add(release)
    ranked: list[tuple[tuple[int, int, int], int, str]] = []
    for number, (text, known) in enumerate(found.items()):
        if known is None:
            ranked.append((_OTHER, number, text))
            continue
        if known.joined:
            lines = rows[known.code]
            if text != lines[0]:
                continue  # merged into the line of the first of its row
            if len(lines) > 1:
                text = _joined(known, lines)
        elif _release(known, text) is None and _former_release(known, text) in released:
            continue  # the full line of the same release is there
        ranked.append((known.rank, number, text))
    return tuple(dict.fromkeys(text for _, _, text in sorted(ranked)))


def _is_terms(line: str) -> bool:
    return _TERMS_FORM.fullmatch(line) is not None


def _cells(lines: Sequence[str], rows: int) -> list[str]:
    """Spread lines over ``rows`` cells, the rest joined into the last one."""
    if rows <= 0:
        return []
    if len(lines) <= rows:
        return [*lines, *([""] * (rows - len(lines)))]
    return [*lines[: rows - 1], "\n".join(lines[rows - 1 :])]


@dataclass(frozen=True)
class Attribution:
    """What a product must say about the data it was made from.

    Attributes
    ----------
    lines : tuple of str
        The attribution (``attribution``): the lines of the providers, in the order of
        Nogat DEV-20.4.
    notice : tuple of str
        The terms notice (``terms_notice``): the links to the terms that apply.

    Examples
    --------
    >>> Attribution.of(Attribution(("a",)), Attribution(("a", "b"))).lines
    ('a', 'b')
    """

    lines: tuple[str, ...] = ()
    notice: tuple[str, ...] = ()

    def __bool__(self) -> bool:
        """bool: whether there is anything to say."""
        return bool(self.lines or self.notice)

    @classmethod
    def of(cls, *parts: Attribution) -> Attribution:
        """Merge several attributions, each line once, in the order of DEV §20.

        Parameters
        ----------
        *parts : Attribution
            The attributions of the inputs.

        Returns
        -------
        Attribution
            Their union: the lines of the table in its order, a line of another
            provider after them in the order first seen; the lines of one row with
            products, years and days merged into one.
        """
        return cls(
            _merge(part.lines for part in parts), _merge(part.notice for part in parts)
        )

    def processed(self) -> Attribution:
        """Return the lines of a product made from the data these lines are of.

        Returns
        -------
        Attribution
            G in place of GO and Z in place of ZO, with the same products, years and
            days, merged with the G or Z that is there; every other line as it is.
        """
        return Attribution(_merge([map(_processed, self.lines)]), self.notice)

    @classmethod
    def from_lines(cls, lines: Iterable[str]) -> Attribution:
        """Read the lines of a file: terms lines go to ``notice``, others to ``lines``.

        Every line stays as written, GO and ZO too.

        Parameters
        ----------
        lines : iterable of str
            The lines, in any order.

        Returns
        -------
        Attribution
            The two lists.

        Examples
        --------
        >>> Attribution.from_lines([PMAXTP_SOURCE, PMAXTP_TERMS]).notice
        ('Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne',)
        """
        merged = _merge([lines])
        return cls(
            tuple(line for line in merged if not _is_terms(line)),
            tuple(line for line in merged if _is_terms(line)),
        )

    @classmethod
    def from_document(cls, document: object) -> Attribution:
        """Read ``attribution`` and ``terms_notice`` of a producer's JSON document.

        Parameters
        ----------
        document : object
            A parsed document: an envelope (``<tool>-result/1``) whose ``result`` may
            have the fields too, or the domain document alone.

        Returns
        -------
        Attribution
            The lines of both places, merged; empty when there are none.

        Examples
        --------
        >>> Attribution.from_document(
        ...     {"attribution": ["a"], "result": {"attribution": ["a", "b"]}}
        ... ).lines
        ('a', 'b')
        """
        if not isinstance(document, Mapping):
            return cls()
        places = [document]
        body = document.get("result")
        if isinstance(body, Mapping):
            places.append(body)

        def strings(key: str) -> list[list[str]]:
            return [
                [item for item in value if isinstance(item, str)]
                for value in (place.get(key) for place in places)
                if isinstance(value, list)
            ]

        return cls(
            _merge(strings("attribution")), _merge(strings("terms_notice"))
        ).processed()

    @classmethod
    def from_tags(cls, tags: Mapping[str, str]) -> Attribution:
        """Read the GeoTIFF metadata tags ``attribution`` and ``terms_notice``.

        Parameters
        ----------
        tags : mapping of str to str
            The tags of a raster, each list joined by newlines (:meth:`to_tags`).

        Returns
        -------
        Attribution
            The lines of both tags, merged; empty when the raster has neither.

        Examples
        --------
        >>> Attribution.from_tags({"terms_notice": PMAXTP_TERMS}).notice
        ('Regulamin danych PMAXTP: https://klimat.imgw.pl/opady-maksymalne',)
        """
        return cls(
            _merge([tags.get("attribution", "").splitlines()]),
            _merge([tags.get("terms_notice", "").splitlines()]),
        ).processed()

    def header(self) -> tuple[str, ...]:
        """Return the CSV columns to append; none when there is nothing to say."""
        return CSV_COLUMNS if self else ()

    def columns(self, rows: int) -> list[tuple[str, ...]]:
        r"""Return the cells of the trailing CSV columns for a table of ``rows`` rows.

        Parameters
        ----------
        rows : int
            Number of data rows of the table.

        Returns
        -------
        list of tuple of str
            For each row, the cells to append (``attribution``, ``terms_notice``);
            empty tuples when there is nothing to say.

        Examples
        --------
        >>> Attribution(("a", "b", "c"), ("n",)).columns(2)
        [('a', 'n'), ('b\nc', '')]
        """
        if not self:
            return [() for _ in range(rows)]
        return list(
            zip(_cells(self.lines, rows), _cells(self.notice, rows), strict=True)
        )

    def to_file(self) -> str:
        """Return the text of :data:`ATTRIBUTION_NAME`, one line per line.

        Returns
        -------
        str
            The attribution, then the notice, each line ending in a newline.
        """
        return "".join(f"{line}\n" for line in self.lines + self.notice)

    def to_tags(self) -> dict[str, str]:
        """Return the GeoTIFF metadata tags, the lines joined by newlines.

        Returns
        -------
        dict of str to str
            ``attribution`` and ``terms_notice``, each only when it has lines.
        """
        tags = {"attribution": "\n".join(self.lines)} if self.lines else {}
        if self.notice:
            tags["terms_notice"] = "\n".join(self.notice)
        return tags


PMAXTP: Final = Attribution(
    (PMAXTP_SOURCE, PMAXTP_PROCESSED, PMAXTP_MONOGRAPH),
    (PMAXTP_TERMS,),
)
"""What a product made from PMAXTP data carries, in the order of Nogat DEV §20."""


def read_csv_attribution(path: str | Path) -> Attribution:
    r"""Return the attribution of the trailing columns of a CSV table.

    Parameters
    ----------
    path : str or Path
        The table.

    Returns
    -------
    Attribution
        The lines of ``attribution`` (and of Obserwator's ``attribution_source`` and
        ``attribution_processed``) and of ``terms_notice``; empty when the table has
        none of them, is missing or is not UTF-8 CSV (reading the table reports that).

    Examples
    --------
    >>> import tempfile, pathlib
    >>> with tempfile.TemporaryDirectory() as tmp:
    ...     p = pathlib.Path(tmp) / "rain.csv"
    ...     _ = p.write_text('time_min,depth_mm,attribution\n5,1,"a\nb"\n10,2,\n')
    ...     read_csv_attribution(p).lines
    ('a', 'b')
    """
    try:
        text = Path(path).read_text(encoding="utf-8-sig")
        rows = list(csv.DictReader(io.StringIO(text, newline="")))
    except (OSError, UnicodeDecodeError, csv.Error):
        return Attribution()

    def column(*names: str) -> list[str]:
        return [
            line
            for row in rows
            for name in names
            for line in (row.get(name) or "").splitlines()
        ]

    return Attribution(
        _merge([column("attribution", *_OBSERWATOR_COLUMNS)]),
        _merge([column("terms_notice")]),
    ).processed()


def read_attribution_file(directory: Path, *, as_written: bool = False) -> Attribution:
    """Return the attribution of a directory: a model, a run, or that of an input.

    Parameters
    ----------
    directory : Path
        The directory.
    as_written : bool, optional
        Keep GO and ZO, for a caller that tells what the files of the directory are or
        merges into the file; the default gives the lines of what is made from them
        (:meth:`Attribution.processed`).

    Returns
    -------
    Attribution
        The lines of its :data:`ATTRIBUTION_NAME`; empty when there is none.
    """
    path = directory / ATTRIBUTION_NAME
    if not path.is_file():
        return Attribution()
    found = Attribution.from_lines(path.read_text(encoding="utf-8-sig").splitlines())
    return found if as_written else found.processed()


def read_raster_attribution(path: str | Path) -> Attribution:
    """Return the attribution of the GeoTIFF tags of a raster (extra ``model``).

    Parameters
    ----------
    path : str or Path
        The raster.

    Returns
    -------
    Attribution
        The lines of its tags ``attribution`` and ``terms_notice``; empty when it has
        neither or cannot be read (reading the raster reports that).

    Raises
    ------
    MissingDependencyError
        If rasterio is not installed (extra ``model``).
    """
    from hydraulik._optional import require

    rasterio = require("rasterio", "model")
    try:
        with rasterio.open(path) as source:
            tags = source.tags()
    except Exception:  # noqa: BLE001 - rasterio raises several error types
        return Attribution()
    return Attribution.from_tags(tags)

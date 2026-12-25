# ADR-0011: The `rainfall` extra pins the producers' development heads by commit and declares their development range

- Status: accepted (2026-10-24); amended by [ADR-0024](0024-pmaxtp-from-a-document-the-user-brings.md)
  on 2026-12-24: the extra no longer installs Obserwator
- Date: 2026-10-25
- Requirements: REL-5.3, REL-5.6, DEV-10.6, ECO-051, ECO-053, [ADR-0010](0010-producer-testing-modules.md)

## Context

The `rainfall` extra pinned the tags Hydrolog v0.7.0 and IMGWTools (now Obserwator) v2.1.1. Both
are behind the data-output convention: v0.7.0 has no `route network` and no `hydrolog.testing`
(the contract module of [ADR-0010](0010-producer-testing-modules.md) skipped), and IMGWTools 3.0.0 made `method` of `fetch_pmaxtp` keyword-only.
The releases that carry these changes (Hydrolog 1.0.0, IMGWTools 3.0.0) are not tagged and the
commits are not pushed.

## Decision

- **Pin the commits** (REL-5.3): Hydrolog `6bf2c5f12aaf477257253c7af031e4c3fd23d4f0` (branch
  `feature/routing-network`, 1.0.0.dev0) and IMGWTools `97c10570bb306630616012e968cb222dfa39cb1a`
  (branch `feature/data-output`, 3.0.0). The pins are in `[tool.uv.sources]` and `uv.lock`.
- **Declare the range in the extra** (REL-5.6): `hydrolog>=1.0.0.dev0,<2` and
  `imgwtools>=3.0.0.dev0,<4`. A direct URL requirement cannot carry a version range, so the range
  stays in the requirement and the commit moves to `[tool.uv.sources]`; the published metadata
  then holds only the range. Hydraulik checks no producer version at run time (`engines check`
  reports the installed versions); if a check is added it reads this range with
  `SpecifierSet(range).contains(version, prereleases=True)`, not a copy of it.
- **The release pull request** narrows the ranges to `>=1.0.0,<2` and `>=3.0.0,<4`, deletes the two
  `[tool.uv.sources]` entries (or points them at the tags) and runs `uv lock` and the gate.
- **`tests/contract/test_hydrolog_testing.py` imports `hydrolog.testing`** and no longer skips; a
  pin without it fails the gate.
- **`fetch_pmaxtp` passes `method` by keyword.** The unit-test fakes of the function take `method`
  as keyword-only too, so a positional call fails in the tests as it does against the real
  function.
- **`hietogram_euler_ii.json` is re-recorded** from the real command (it now has the `inputs`
  member of the envelope).

## Consequences

- `uv lock` and `uv sync --locked` resolve the two commits only on a machine whose uv git cache
  holds them; CI and the Docker build fail until the producers
  push the commits.
- The gate shows no skipped contract module.

## Errata

**Erratum 1 (2026-10-25):** both producers pushed their heads, so GitHub has the commits and `uv
lock`, `uv sync --locked`, CI and the Docker build resolve them without a local git cache. The
pins are Hydrolog `2a5ba1ac175cc710a8d6a23f477e09ca7257974a` (branch `feature/routing-schematic`, 1.0.0.dev0; it holds
`feature/routing-network` and the schematic) and IMGWTools `4faf884f1f695635e1589c9ebb3b6d4ad34073f1` (branch
`feature/data-output`, 3.0.0). The `Consequences` item about unpushed commits no longer applies.
IMGWTools accepts a fractional PMAXTP probability in `get_precipitation` since `277f68d`;
Hydraulik does not call it and reads the tables itself, which had read a key as its digits only
(`"0.5"` became 5 and met `"5"` of the same table). `_quantiles` now keeps the fraction (a whole
percentage stays an `int`, so `row.get(50)` finds `"50"`); the options of `rainfall build` still
take the six whole probabilities of the catalog.

**Erratum 2 (2026-10-25):** the IMGWTools pin is now `71bae778a6573019a0b8da6498b4429f0e03ddfb`,
the head of the same branch, which is on GitHub. The head only flushes stray stdout to stderr
before its MCP server leaves stdio; Hydraulik calls `imgwtools.fetch_pmaxtp` of the library, so
nothing in Hydraulik changes.

**Erratum 3 (2026-11-03):** IMGWTools is called Obserwator (its ADR-009, Nogat ECO-057). The
extra requires `obserwator>=3.0.0.dev0,<4` and `[tool.uv.sources]` pins
`obserwator = { git = "https://github.com/Daldek/IMGWTools", rev =
"651d4d73dc6e6a2a2a75ec8476a35ee050ed787d" }` (branch `feature/obserwator`, 3.0.0; the repository
URL stays until the repository is renamed). Hydraulik calls `obserwator.fetch_pmaxtp` and catches
`ObserwatorError` and its subclasses; the PMAXTP document is the `obserwator-result/1` envelope
that `obserwator pmaxtp fetch` prints, and the store marker it refuses to write into is
`obserwator-store.json`. The release pull request narrows the range to `>=3.0.0,<4` as above.

**Erratum 4 (2026-12-10):** both producers are
released, Hydrolog as `0.y` (the 1.0.0 that this ADR expected became 0.8.0 by the
decision of 2026-11-14), so the extra pins their release tags (REL-5.1) with the
compatible ranges of REL-5.2: `hydrolog>=0.14.0,<0.15` at `tag = "v0.14.0"` and
`obserwator>=3.9.4,<4` at `tag = "v3.9.4"`. Hydrolog 0.12.0 removed the names Hydraulik
called (Nogat ECO-101):
`BlockHyetograph`, `TriangularHyetograph`, `BetaHyetograph` and `EulerIIHyetograph`, the
command `precip hyetograph` with its `hyetograph_type` and `hydrolog.testing`'s
`hyetograph_envelope` replace the `…Hietogram…` names, and Hydraulik's own options take
the same word (`--hyetograph-type`, `--hyetograph`). Two earlier changes of Hydrolog 0.9.0
reach Hydraulik with the pin: an Euler II storm is built from a depth-duration curve
(ATV-DVWK-A 118), which `rainfall build` takes from the PMAXTP depths of every duration,
and a duration must be a whole number of steps. Hydrolog 0.9.0 also names a node's table
of `route network --output-dir` `hydrolog_node-hydrograph_<id>.csv`. The fixtures are
recorded again from v0.14.0: `tests/fixtures/hydrolog` (the same bytes under the new
names) and `tests/fixtures/rain/hyetograph_beta.json`, the default envelope of
`hydrolog.testing`, which replaces `hietogram_euler_ii.json`.

**Erratum 5 (2026-12-23):** the extra requires both producers by address,
`hydrolog @ git+https://github.com/Daldek/Hydrolog@v0.14.0` and
`obserwator @ git+https://github.com/Daldek/Obserwator@v3.9.4`, the same tags, and their
`[tool.uv.sources]` entries are gone. Only uv reads that table: for pip the published
metadata held a bare name that is not on PyPI. The ranges leave the metadata with it;
nothing read them, as the decision above says.

**Erratum 6 (2026-12-25):** the extra requires Hydrolog v0.17.1, and the development group
Szkarpawa v0.7.0, the tag that Hydrolog's own metadata names, so the two move together. What
Hydraulik calls is the same: the storms of `rainfall build`, the node table of `route network`
and `hydrolog.testing` give the same numbers, so no `computation_version` rises and the
fixtures recorded from v0.14.0 stay. Statystyk comes in at v0.4.0 and Tuga at v0.1.0 through
the two; Meteorolog is no longer among them.

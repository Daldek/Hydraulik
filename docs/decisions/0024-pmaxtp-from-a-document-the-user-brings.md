# ADR-0024: A PMAXTP depth comes only from a document the user brings

- Status: accepted
- Date: 2026-12-24
- Amends: [ADR-0010](0010-producer-testing-modules.md) (the fake of `fetch_pmaxtp`),
  [ADR-0011](0011-producer-commit-pins.md) (Obserwator in the extra `rainfall`),
  [ADR-0012](0012-provider-attribution.md) (the two ways to a PMAXTP depth) and
  [ADR-0021](0021-formulas-and-reference-corpus.md) (the recorded PMAXTP answer of the
  corpus)

## Context

`rainfall build` took the PMAXTP depth of IMGW-PIB in two ways: from the document of
`obserwator pmaxtp fetch --json`, and for a point through the library Obserwator, over the
network. PMAXTP has terms of its own, and whether they allow a commercial use is not
settled; a tool that fetches the depths by itself makes that question part of every model.
Obserwator is the ecosystem's one tool that talks to IMGW-PIB.

In 2026 IMGW-PIB replaced the atlas: its depths now come from the series of 1996-2025,
before from those of 1986-2015, and at the points Obserwator compared they differ by up to
19 %. Obserwator 3.12.1 writes the edition and the time of the answer into its document;
the library call of the pinned version gave the former depths without saying so.

## Options considered

| Option | Verdict |
|---|---|
| A. Only the document that the user fetches with Obserwator and passes on; the result names its edition | Chosen |
| B. Keep the call and pin Obserwator 3.12.1 | Rejected: Hydraulik would go on fetching data whose commercial use is not settled, and the pin would follow every atlas |
| C. Remove PMAXTP altogether, with only a typed depth | Rejected: a typed depth loses the point, the edition and the lines the terms require, and an Euler type II storm needs the whole curve |

## Decision

1. `rainfall build` has no `--latitude`, `--longitude` and `--method`, the library no
   `fetch_pmaxtp`, and no extra installs Obserwator. The command declares no network.
2. The removed options are refused with the reason `removed_option` and a hint that names
   `obserwator pmaxtp fetch` and `--pmaxtp`. They are kept in `CommandSpec.removed`, which no
   schema, help text or snapshot shows. They are not aliases: nothing they did still works.
3. `read_pmaxtp_document` stays. The depth block of the result has `edition` and
   `fetched_at` as the document names them, `null` when it does not.
4. A document without an edition is read, with the warning `pmaxtp_edition_unknown`. It is
   not labelled 1986-2015: Obserwator up to 3.12.0 gave those depths, but a document can
   come from elsewhere.
5. The document's `attribution` and `terms_notice`, with the lines of PMAXTP, travel with
   the rain as before (ADR-0012).

## Consequences

- Breaking for calls with a point; the [CHANGELOG](../CHANGELOG.md) gives the two commands
  that replace one.
- Passing a depth on by hand is no permission: the PMAXTP terms bind the user of the depth
  as they did, and Hydraulik says nothing about a commercial use.
- The durations and probabilities are those of the document (the present atlas has 5 min to
  72 h); Hydraulik holds no list of its own.
- The rain table and the model carry the provider's lines, not the edition: the wording of
  the lines is the standard's. The edition is in the result of `rainfall build`.
- A result of `rainfall build` depends only on its inputs, so the reference corpus needs no
  recorded answer.

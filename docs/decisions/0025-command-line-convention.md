# ADR-0025: The command line of the ecosystem's convention, with the old names until 0.3.0

- Status: accepted
- Date: 2026-12-24
- Amended by: [ADR-0027](0027-the-present-field-names-are-written.md) (2026-12-24)
- Amends: [ADR-0020](0020-models-root.md) (the source strings of `settings[]`)

## Context

Nogat's AGI §3 gives every tool one command line: the same words for the same things, the
same general flags, the same reasons in an error, help in Polish and English. Hydraulik's
own names differed (`--dem`, `--model`, `--stop`, `engines check`), its help was English
only, and argparse took shortened flags and the last of two values without a word.

## Options considered

| Option | Verdict |
|---|---|
| A. The convention in Hydraulik's own parser, the old names declared in the catalog and taken for one minor version | Chosen |
| B. Move the command line to Szkarpawa | Rejected for now: a change of the whole catalog and the result documents, for the same command line |
| C. New names without the old ones | Rejected: a call that worked in 0.1.0 would fail (AGI-3.20) |
| D. The old names in the parser only | Rejected: `run_command` and the functions of the library take the same names as the options (AGI-1.2), so they need them too |

## Decision

1. `OptionSpec.old_names` and `CommandSpec.old_names` declare the former names.
   `commands schema` does not show them; `--help` and `interface/cli.json` do.
2. `hydraulik.catalog.old_names` turns them into the current ones for the command line,
   `run_command` and the public functions, and adds the notice `deprecated`. The old and
   the new name of one option together are refused.
3. `REMOVED_IN` (`0.3.0`) is the version that removes all of them. 0.2.0, the version that
   renames, takes both. 0.3.0 has removed them, with `old_names`, `REMOVED_IN` and the module
   of point 2.
4. The entry point finds the two words of the command itself, so an unknown one has the
   reason `unknown_command`; argparse reads only the options of the command found.
5. `source` of a setting in `config show` is `option`, `env`, `file` or `default`, and
   `name` is the variable or the table (DEV-18.6). `hydraulik-config/1` keeps its number,
   as the standard fixes it.

## Consequences

- Texts of options exist in both languages in the catalog; a contract test asks for them.
- The fields of the result documents keep their names (`landcover`, `boundary`).
- `details.option` names the current option, so the commands whose refusals name a renamed
  one raise their `computation_version`; no computed value changes.

"""Summarise the last mutation run of the Tier A formula modules (Nogat CMP-7.1).

``uv run mutmut run`` mutates the modules that ``only_mutate`` of ``[tool.mutmut]`` in
``pyproject.toml`` names and runs their ``formula`` tests with the Hypothesis profile
``gate``. This script reads the verdict of each mutant (``mutmut results``) and prints a
Markdown table: per module, its mutants, those a test killed (a test failed or timed
out), those that survived (no test failed, no test reached them, or the run did not
finish them), the ``# pragma: no mutate`` annotations of its source (each gives its
reason; mutmut makes no mutant there) and its score, the killed share of its mutants.
It names every surviving mutant and exits 1 when one is left (CMP-9.3: no unannotated
surviving mutant in Tier A).

Usage::

    uv run mutmut run
    uv run scripts/mutation_scores.py            # the summary; exit 1 on a survivor
    uv run scripts/mutation_scores.py --write    # and record the scores

``--write`` records the scores in ``tests/fixtures/formulas/mutation-scores.json``,
which ``scripts/generate_formulas.py`` shows in ``docs/FORMULAS.md``.
"""

import argparse
import json
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCORES = ROOT / "tests" / "fixtures" / "formulas" / "mutation-scores.json"
PRAGMA = "# pragma: no mutate"
KILLED = frozenset({"killed", "timeout"})


@dataclass(frozen=True)
class Module:
    """The verdicts of the mutants of one formula module."""

    name: str
    verdicts: dict[str, str]
    annotations: int

    @property
    def killed(self) -> int:
        """Return the number of mutants a test killed."""
        return sum(status in KILLED for status in self.verdicts.values())

    @property
    def survivors(self) -> dict[str, str]:
        """Return the verdict of each mutant no test killed, by its name."""
        return {
            name: status
            for name, status in sorted(self.verdicts.items())
            if status not in KILLED
        }

    @property
    def score(self) -> float:
        """Return the killed share of the mutants, 0 to 1."""
        return self.killed / len(self.verdicts) if self.verdicts else 0.0


def sources() -> dict[str, Path]:
    """Return the source file of each module that mutmut mutates, by module name."""
    settings = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    return {
        ".".join(Path(path).relative_to("src").with_suffix("").parts): ROOT / path
        for path in settings["tool"]["mutmut"]["only_mutate"]
    }


def verdicts() -> dict[str, str]:
    """Return the verdict of each mutant of the last run, by the mutant's name."""
    done = subprocess.run(
        [sys.executable, "-m", "mutmut", "results", "--all", "true"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    found = {}
    for line in done.stdout.splitlines():
        name, colon, status = line.strip().partition(": ")
        if colon and "__mutmut_" in name:
            found[name] = status
    return found


def annotations(path: Path) -> int:
    """Return the ``# pragma: no mutate`` comments of a source, end markers aside."""
    lines = path.read_text(encoding="utf-8").splitlines()
    rests = [line.partition(PRAGMA)[2].strip() for line in lines if PRAGMA in line]
    return sum(not rest.startswith("end") for rest in rests)


def modules(found: dict[str, str]) -> list[Module]:
    """Return the verdicts of each module, in the order of ``only_mutate``."""
    return [
        Module(
            name,
            {key: v for key, v in found.items() if key.rpartition(".")[0] == name},
            annotations(path),
        )
        for name, path in sources().items()
    ]


def markdown(found: list[Module]) -> str:
    """Return the summary of the run as Markdown."""
    lines = [
        "## Mutation testing of the Tier A formulas (CMP-7.1)",
        "",
        "| Module | Mutants | Killed | Survived | Annotations | Score |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| `{m.name}` | {len(m.verdicts)} | {m.killed} | {len(m.survivors)} | "
        f"{m.annotations} | {m.score:.1%} |"
        for m in found
    ]
    left = [(name, status) for m in found for name, status in m.survivors.items()]
    lines += ["", "Surviving mutants:" if left else "No mutant survived."]
    lines += [
        f"- `{name}` ({status}): `uv run mutmut show {name}`" for name, status in left
    ]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    """Print the summary and, with ``--write``, record the scores; 1 on a survivor."""
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--write", action="store_true", help="record the scores of the modules"
    )
    args = parser.parse_args(argv)
    found = modules(verdicts())
    if missing := [m.name for m in found if not m.verdicts]:
        print(f"no mutants of {', '.join(missing)}: run `uv run mutmut run`")
        return 1
    print(markdown(found), end="")
    if args.write:
        scores = {m.name: round(m.score, 4) for m in found}
        SCORES.write_text(
            json.dumps(scores, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
            newline="\n",
        )
    return 1 if any(m.survivors for m in found) else 0


if __name__ == "__main__":
    sys.exit(main())

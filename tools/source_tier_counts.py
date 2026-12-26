"""Print how many stored values rest on a source of each tier, read from the data files.

For each parameter file under `src/anesthesia_sim/data/`, the stored values are
listed by the tier of the `sources` entry adopted as their authority - tier 1
(primary), 2 (secondary) or 3 (reference implementation), numbered as
`docs/PARAMETERS.md` § "Source hierarchy" numbers them - with each entry's citation
beside the values it covers, or under "no adopted source". Then the totals over
all files, which are the counts that `docs/MODEL.md` § "How sources are ranked"
and `docs/PARAMETERS.md` § "Where this project stands" state in prose, and how many
`sources` entries are adopted, by tier, and how many are cited without being
adopted.

It prints, and never checks or edits the prose. That is the project owner's
decision of 2026-09-13, recorded on `PL-9LXK`: a tool editing the paragraph
would be guessing at its rounding and its phrasing.
`tests/reference/test_source_tier_count_figures.py` compares both sentences with
`totals()` instead, so a count left behind fails the test suite and no tool
rewrites prose (`PL-WLBJ`).

The link from a stored value to its source is each entry's `authority_for`
(`PL-9LXK`, 2026-09-30), which the loader in `core/parameters.py` and
`check_source_tiers` in `tools/doc_check.py` validate. This runs that check
first and prints no count while it reports anything: a value counted under two
tiers, or under none because its path was misspelt, is a plausible wrong
number. What a stored value is comes from `doc_check` too - `_leaf_numbers`,
the set `check_provenance` holds the provenance table to - so the rows counted
here cannot drift from the table's.

Exits 1 when it refuses to count, and 2 when there is no data directory.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

import doc_check
from check_support import repository_root

#: The tiers in the order `docs/PARAMETERS.md` § "Source hierarchy" numbers them.
TIERS = tuple(enumerate(doc_check.SOURCE_TIERS, start=1))
LABELS = {tier: f"tier {number} ({tier.replace('-', ' ')})" for number, tier in TIERS}


class Totals(NamedTuple):
    """How many stored values rest on an adopted source of each tier.

    `tests/reference/test_source_tier_count_figures.py` compares these with the counts
    that `docs/MODEL.md` and `docs/PARAMETERS.md` state in prose, so the prose
    and the printed report are worked out by the same code (`PL-WLBJ`).
    """

    #: The count for each tier, keyed as `doc_check.SOURCE_TIERS` names them.
    by_tier: Mapping[str, int]
    #: Values no adopted entry covers.
    with_no_adopted_source: int

    @property
    def stored(self) -> int:
        """Every stored value, whether or not an adopted source covers it."""

        return sum(self.by_tier.values()) + self.with_no_adopted_source


def parameter_documents(root: Path) -> dict[str, Any]:
    """Each parameter file under the package's data directory, read as JSON.

    Raises `ValueError` where a file cannot be read, naming it, because a count
    taken from the files that could be read would be wrong rather than partial.
    """

    documents: dict[str, Any] = {}
    for data_path in doc_check.parameter_data_files(root):
        relative = data_path.relative_to(root / doc_check.PACKAGE_ROOT).as_posix()
        try:
            documents[relative] = json.loads(data_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ValueError(f"{relative}: cannot be read as JSON ({error})") from error

    return documents


def stored_value_tiers(documents: Mapping[str, Any]) -> dict[str, dict[str, str | None]]:
    """For each file, the tier of the source adopted for each stored value.

    The tier is None for a value that no adopted entry covers.

    Raises `ValueError` where an entry that is cited and not adopted claims a
    value, or where two adopted entries claim the same one. Either way the value
    belongs to no single tier, and counting it under one would be a plausible
    wrong number. `doc_check.check_source_tiers` reports the same faults with
    the rest of its report, and `main` runs it first.
    """

    tiers: dict[str, dict[str, str | None]] = {}
    for relative, document in documents.items():
        sources = document["sources"]
        adopted: dict[str, str] = {}
        for entry in sources:
            if not entry["adopted"]:
                continue
            for path in entry["authority_for"]:
                if path in adopted:
                    raise ValueError(
                        f"{relative}: {path} rests on two adopted entries, so it belongs to "
                        "no single tier"
                    )
                adopted[path] = entry["tier"]

        for entry in sources:
            if entry["adopted"]:
                continue
            for path in entry["authority_for"]:
                if path not in adopted:
                    raise ValueError(
                        f"{relative}: {path} rests on an entry that is cited and not adopted, "
                        "so it belongs to no tier and to no count"
                    )

        tiers[relative] = {
            leaf: adopted.get(leaf) for leaf, _value in doc_check._leaf_numbers(document)
        }

    return tiers


def totals(documents: Mapping[str, Any]) -> Totals:
    """The stored values of every file, by the tier of the source adopted for each."""

    by_tier = dict.fromkeys(doc_check.SOURCE_TIERS, 0)
    with_no_adopted_source = 0
    for file_tiers in stored_value_tiers(documents).values():
        for tier in file_tiers.values():
            if tier is None:
                with_no_adopted_source += 1
            else:
                by_tier[tier] += 1

    return Totals(by_tier=by_tier, with_no_adopted_source=with_no_adopted_source)


def _stored(count: int) -> str:
    return f"{count} stored value{'' if count == 1 else 's'}"


def _refuse(problems: Sequence[str]) -> int:
    print("source_tier_counts: no counts printed, until these are fixed:", file=sys.stderr)
    for problem in problems:
        print(f"  {problem}", file=sys.stderr)
    print("`python3 tools/doc_check.py check` gives the full report.", file=sys.stderr)
    return 1


def _format(documents: Mapping[str, Any]) -> str:
    """The per-file groups and the totals, for documents that pass `check_source_tiers`."""
    tiers = stored_value_tiers(documents)
    counts = totals(documents)
    lines = [
        "Stored values by the tier of the source adopted for each, read from each sources "
        f"entry's authority_for under {doc_check.PACKAGE_ROOT}/data/.",
        "",
    ]
    adopted = dict.fromkeys(doc_check.SOURCE_TIERS, 0)
    cited = 0
    for relative, document in documents.items():
        sources = document["sources"]
        file_tiers = tiers[relative]
        authority = {
            path: index
            for index, entry in enumerate(sources)
            if entry["adopted"]
            for path in entry["authority_for"]
        }
        lines.append(f"{relative}: {_stored(len(file_tiers))}")
        for tier in doc_check.SOURCE_TIERS:
            count = sum(1 for adopted_tier in file_tiers.values() if adopted_tier == tier)
            if count:
                covered = [
                    (
                        doc_check._short_citation(entry),
                        [leaf for leaf in file_tiers if authority.get(leaf) == index],
                    )
                    for index, entry in enumerate(sources)
                    if entry["adopted"] and entry["tier"] == tier
                ]
                lines.append(f"  {LABELS[tier]}: {count}")
                lines.extend(f"    {citation}: {', '.join(named)}" for citation, named in covered)
        unnamed = [leaf for leaf, adopted_tier in file_tiers.items() if adopted_tier is None]
        if unnamed:
            lines.append(f"  no adopted source: {len(unnamed)}")
            lines.append(f"    {', '.join(unnamed)}")
        for entry in sources:
            if entry["adopted"]:
                adopted[entry["tier"]] += 1
            else:
                cited += 1

    by_tier = ", ".join(f"{counts.by_tier[tier]} {LABELS[tier]}" for tier in doc_check.SOURCE_TIERS)
    entries = ", ".join(f"{adopted[tier]} tier {number}" for number, tier in TIERS)
    lines.append("")
    lines.append(
        f"All files: {_stored(counts.stored)} - {by_tier}, "
        f"{counts.with_no_adopted_source} with no adopted source."
    )
    lines.append(
        f"sources entries: {sum(adopted.values()) + cited} - {sum(adopted.values())} adopted "
        f"({entries}), {cited} cited and not adopted."
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    root = repository_root(argv, __doc__)
    data_root = root / doc_check.PACKAGE_ROOT / "data"
    if not data_root.is_dir():
        print(f"source_tier_counts: no data directory at {data_root}", file=sys.stderr)
        return 2

    try:
        documents = parameter_documents(root)
    except ValueError as error:
        return _refuse([str(error)])

    report = doc_check.Report()
    doc_check.check_source_tiers(root, report)
    if report.errors:
        return _refuse(report.errors)

    try:
        report_text = _format(documents)
    except ValueError as error:
        return _refuse([str(error)])

    print(report_text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

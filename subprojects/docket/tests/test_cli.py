"""Tests for the command line, exercised end to end against a temporary store.

The helpers below build scratch repositories with real git, one per test. That
is affordable only because the repository root's `conftest.py` keeps the
developer's global git configuration out of them: with it reaching in, a
single `commit.gpgsign = true` made every commit here cost about fifteen times
as much, and the bill looked
like it belonged to these helpers rather than to a setting none of them names
(`PL-YRYR`, measured 2026-09-21).
"""

from __future__ import annotations

import argparse
import ast
import inspect
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace as with_fields
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from docket import arming, claims, cli, render, vcs
from docket.checks import STATUS_REQUIREMENTS, brief_gaps
from docket.claims import SESSION_VARIABLE, Holdings
from docket.cli import _run_forge_command, build_parser, main, merge_shared
from docket.config import Config
from docket.model import parse_item, recurrence_count
from docket.release import TAG_SCRIPT, notes_ids, tag_confirmation
from docket.store import filename_for, read_items
from docket.vcs import FETCHED, Fetch, leading_ids, lost, records_on_base

READY = """---
id: PL-B1B1
title: A ready item
priority: P1
effort: S
status: ready
classes: perf
touches: a.py
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""


def _store(tmp_path: Path, *documents: str, positional: bool = False) -> Path:
    """A store holding `documents`, each under the name `docket` would give it.

    `positional` names each `item-N.md` instead, for a test that never runs
    `check` and reads its files back by position. Such a name has drifted from
    its title, which `check` refuses since `PL-3GKR`.
    """
    items = tmp_path / "items"
    items.mkdir()
    for index, document in enumerate(documents):
        path = items / (f"item-{index}.md" if positional else _filename(document, index))
        if path.exists():  # a duplicate id, which a broken-store test writes on purpose
            path = items / f"item-{index}.md"
        path.write_text(document, encoding="utf-8")
        _FIRST_WRITTEN.setdefault(items, path)
    return items


#: The first file each `_store` call wrote, which `_item_text` reads back.
_FIRST_WRITTEN: dict[Path, Path] = {}


def _filename(document: str, index: int = 0) -> str:
    """The name `docket` would give `document`, since a drifted one is an error (`PL-3GKR`).

    A document with no id or title has no such name, so it falls back to its
    position in the store, which is what every test wrote before the promotion.
    """
    item = parse_item(document)
    return filename_for(item) if item.identifier and item.title else f"item-{index}.md"


def _own_settings(root: Path) -> None:
    """Give the repository at `root` a `docket.toml`, so its store is read under its own settings.

    For a test pinning an answer's exact text: a store read under library
    defaults ends its answer with a line saying so (`PL-N0MH`), and these
    stores are otherwise read under defaults, having no config of their own.
    """
    (root / "docket.toml").write_text("[docket]\n", encoding="utf-8")


def _run(*args: str) -> int:
    return main([*args, "--no-git", "--today", "2026-08-24"])


def _run_with_git(*args: str) -> int:
    """`_run` for a test of a git read itself, which `--no-git` stops (`PL-NGBM`)."""
    return main([*args, "--today", "2026-08-24"])


def _fetch_stub(fetched: list[Path]) -> Callable[..., Fetch]:
    """A `fetch_remote` that records where it was asked and answers as a remote would."""

    def fetch(where: Path, *, runner: object = None) -> Fetch:
        fetched.append(where)
        return Fetch(FETCHED)

    return fetch


@pytest.fixture(autouse=True)
def _no_session(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the session running the suite from deciding `mine` for any claim read here.

    `test_claims.py`'s fixture, for the release fixtures below that cut under a
    claim: a claim's `mine` is decided by this variable where it carries a token.
    """
    monkeypatch.delenv(SESSION_VARIABLE, raising=False)


def test_new_captures_several_ideas_in_one_call(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Interruptions rarely carry exactly one thought."""
    store = _store(tmp_path)
    assert _run("new", "First idea", "Second idea", "--items", str(store)) == 0

    written = sorted(store.glob("*.md"))
    assert len(written) == 2
    assert len({p.name.split("-")[1] for p in written}) == 2


def test_a_captures_problem_line_keeps_an_angle_bracket_placeholder(tmp_path: Path) -> None:
    """`PL-PRSF`: the brief opens with the title, and GitHub drops `<n>` as a tag.

    `PL-LF2C`'s own page read `refs/pull//head` in its Problem line while its
    front matter kept the placeholder. The front matter keeps the title as
    typed; the Problem line escapes the `<` a renderer would take for a tag,
    and leaves a code span as it stands.
    """
    store = _store(tmp_path)
    title = "Compare against refs/pull/<n>/head, as `git show <base>:<path>` does"

    assert _run("new", title, "--items", str(store)) == 0

    (written,) = store.glob("*.md")
    item = parse_item(written.read_text(encoding="utf-8"), written.name)
    assert item.title == title
    assert item.body.strip() == (
        "**Problem.** Compare against refs/pull/\\<n>/head, as `git show <base>:<path>` does"
    )


def test_touches_before_the_title_no_longer_swallows_it(tmp_path: Path) -> None:
    """The capture path is the one place in this project meant to be frictionless.

    `--touches` was `nargs="*"`, so it consumed the title and argparse then
    reported the title as missing - naming the one thing that had been supplied.
    Capture has to work when usage is nearly spent and a thought is one
    interruption from gone, so a plausible argument order failing is friction in
    exactly the wrong place (`PL-YNCW`).
    """
    store = _store(tmp_path)

    # The brief's own reproduction, unquoted path and all: under `nargs="*"` this
    # raised `SystemExit` from argparse's "the following arguments are required:
    # title", having just been handed one.
    exit_code = _run(
        "new",
        "--feature",
        "parallel-sessions",
        "--touches",
        "src/a.py",
        "Some title",
        "--items",
        str(store),
    )

    assert exit_code == 0
    written = sorted(store.glob("*.md"))
    assert len(written) == 1
    body = written[0].read_text()
    assert "title: Some title" in body
    assert "touches: src/a.py" in body
    assert "feature: parallel-sessions" in body


def test_touches_may_be_repeated_as_well_as_comma_separated(tmp_path: Path) -> None:
    """Both spellings reach the same field, so neither order has to be remembered."""
    store = _store(tmp_path)

    assert (
        _run(
            "new",
            "--touches",
            "src/a.py",
            "--touches",
            "src/b.py,src/c.py",
            "One idea",
            "--items",
            str(store),
        )
        == 0
    )

    assert "touches: src/a.py, src/b.py, src/c.py" in next(store.glob("*.md")).read_text()


CLUSTERED = """---
id: PL-G5G5
title: alpha beta gamma delta epsilon zeta
priority: P2
effort: M
status: ready
classes: defect
touches: z.py
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""

SUPPRESSION = """---
id: PL-C1C1
title: verify's suppression check reads prose as code
priority: P2
effort: M
status: ready
classes: defect
touches: subprojects/docket/src/docket/verify.py
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""


def test_new_names_an_existing_item_with_a_near_identical_title(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The warning that was missing while one defect was diagnosed five times.

    `PL-LBR6` sat `ready` for six days with the `docket record` rename
    diagnosed while `PL-5QLP` and `PL-QMC0` were filed as fresh discoveries of
    it, and the suppression-check defect was captured five times across two
    days. Every one of those sessions ran this command, which held the title,
    the store and the session's attention, and said nothing.

    **It warns and still files.** The capture rule is unconditional, so the
    exit code, the id and the written file are all unchanged - a session whose
    finding is a genuine second instance must not be stopped, and neither must
    one that stops reading after the first line.
    """
    store = _store(tmp_path, SUPPRESSION)

    exit_code = _run(
        "new",
        "--touches",
        "subprojects/docket/src/docket/verify.py",
        "verify's suppression check reads every added line as code",
        "--items",
        str(store),
    )

    assert exit_code == 0
    assert len(sorted(store.glob("*.md"))) == 2

    printed = capsys.readouterr().out
    assert "PL-C1C1" in printed
    assert "(ready)" in printed
    assert "subprojects/docket/src/docket/verify.py" in printed


def test_new_records_the_filing_on_the_item_it_matched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The evidence written down, instead of waiting for a session to notice it.

    `PL-STC4`'s brief documents its own duplication three separate times in its
    own prose and nothing was promoted until a session read the cluster by
    hand, five captures in. The entry carries the date and the capture's id so
    a reader can open both briefs and decide, which is the judgment a
    similarity score may not make.
    """
    store = _store(tmp_path, SUPPRESSION)

    assert (
        _run(
            "new",
            "--touches",
            "subprojects/docket/src/docket/verify.py",
            "verify's suppression check reads every added line as code",
            "--items",
            str(store),
        )
        == 0
    )

    matched = next(p for p in store.glob("*.md") if "PL-C1C1" in p.read_text())
    filed = next(p for p in store.glob("*.md") if p != matched)
    identifier = parse_item(filed.read_text()).identifier
    assert f"recurrences: 2026-08-24 {identifier}" in matched.read_text()
    assert "Recorded on PL-C1C1: 1 filing matched to it" in capsys.readouterr().out


def test_a_second_filing_extends_the_line_the_first_one_wrote(tmp_path: Path) -> None:
    """The counter accumulates on one item rather than starting over.

    Two entries on one line, because that is what `recurrence_count` reads and
    what `plan.recurring` counts to three. The append is byte-faithful for the
    reason `PL-7K8Y` established - `verify.sanctioned_queue_edit` reads a key
    a re-render moves as an edit, so re-rendering the file would fail the
    close-out of any worker that captured a finding, which `CLAUDE.md` requires
    unconditionally.

    The two capture titles share little with each other and a lot with the
    target, so the second filing matches the target rather than the first
    capture - which is the real ranking, not a contrivance: a session filing
    two unrelated findings against one module is the ordinary case.
    """
    store = _store(tmp_path, CLUSTERED)

    assert _run("new", "--touches", "z.py", "alpha beta gamma theta", "--items", str(store)) == 0
    assert _run("new", "--touches", "z.py", "delta epsilon zeta kappa", "--items", str(store)) == 0

    matched = next(p for p in store.glob("*.md") if "PL-G5G5" in p.read_text())
    assert matched.read_text().count("recurrences: ") == 1
    assert len(parse_item(matched.read_text()).recurrences) == 2


MATCHED = """---
id: PL-D2D2
title: alpha beta gamma delta epsilon zeta
priority: P3
effort: S
status: ready
classes: defect
touches: z.py
added: 2026-08-01
recurrences: 2026-08-20 PL-F6F6, 2026-08-21 PL-G7G7
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""

#: The item whose brief says why a match was wrong. It declares the store
#: directory, which is where `_store` writes every item, so the path advisory
#: stays silent - the condition it fires on is tested separately.
WITHDRAWING = """---
id: PL-H8H8
title: the brief that says why that match was wrong
priority: P3
effort: S
status: ready
classes: infra
touches: items
added: 2026-08-22
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""


def test_a_recurrence_entry_can_be_withdrawn(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The correction the field had no path for at all, and what shape it takes.

    Two filings were matched onto `PL-SHTR` on shared vocabulary alone, both
    measured afterwards at below the similarity floor `#794` shipped - so the
    matches were false, the field is deliberately outside `docket set`, and
    nothing could unwrite one. A false entry inflates an item toward the
    generator tier, which ranks above every band but `P0` (`PL-34BG`).

    **The entry is annotated, not deleted**, which is the half a deletion
    cannot do: the file goes on saying the match was made and records that it
    was disowned, on this date, citing the brief that says why. A deleted entry
    would leave a file reading as though `docket new` had never matched
    anything, which is a quieter record than the one that was there before.
    """
    store = _store(tmp_path, MATCHED, WITHDRAWING)
    matched = next(p for p in store.glob("*.md") if "PL-D2D2" in p.read_text())
    before = matched.read_text()

    exit_code = _run(
        "withdraw", "PL-D2D2", "PL-F6F6", "--because", "PL-H8H8", "--items", str(store)
    )

    assert exit_code == 0
    after = matched.read_text()
    assert (
        "recurrences: 2026-08-20 PL-F6F6 withdrawn 2026-08-24 PL-H8H8, 2026-08-21 PL-G7G7\n"
        in after
    )
    # Every other byte where it was: the withdrawal's diff is one line, for the
    # reason the append's is (`PL-7K8Y`).
    assert (
        after.replace("2026-08-20 PL-F6F6 withdrawn 2026-08-24 PL-H8H8", "2026-08-20 PL-F6F6")
        == before
    )
    printed = capsys.readouterr().out
    assert "the 2026-08-20 filing from PL-F6F6" in printed
    assert "PL-D2D2 now counts 1 filing" in printed


def test_a_withdrawn_entry_stops_counting_toward_the_generator_tier(tmp_path: Path) -> None:
    """The whole point of the correction: the count the store reports goes down.

    The entry stays in the file, so this is the property that has to be read
    from the count rather than from the text - `docket show` prints the
    withdrawn match under its own heading, outside the filings.
    """
    store = _store(tmp_path, MATCHED, WITHDRAWING)

    assert (
        _run("withdraw", "PL-D2D2", "PL-F6F6", "--because", "PL-H8H8", "--items", str(store)) == 0
    )
    assert (
        _run("withdraw", "PL-D2D2", "PL-G7G7", "--because", "PL-H8H8", "--items", str(store)) == 0
    )

    item = next(p for p in store.glob("*.md") if "PL-D2D2" in p.read_text())
    read = parse_item(item.read_text(encoding="utf-8"), item.name)
    assert recurrence_count(read) == 0
    assert "PL-F6F6" in item.read_text() and "PL-G7G7" in item.read_text()


def test_withdrawing_an_entry_twice_changes_nothing_and_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A re-run is safe, because the state it asks for is the state that holds.

    Exit 0 rather than a refusal: a command that has to be run exactly once is
    one a session cannot put in a `verify:` line or re-run after a conflict.
    What it must not do is stack a second withdrawal onto the entry, which
    would make the record read as two events.
    """
    store = _store(tmp_path, MATCHED, WITHDRAWING)
    assert (
        _run("withdraw", "PL-D2D2", "PL-F6F6", "--because", "PL-H8H8", "--items", str(store)) == 0
    )
    matched = next(p for p in store.glob("*.md") if "PL-D2D2" in p.read_text())
    once = matched.read_text()
    capsys.readouterr()

    exit_code = _run(
        "withdraw", "PL-D2D2", "PL-F6F6", "--because", "PL-H8H8", "--items", str(store)
    )

    assert exit_code == 0
    assert matched.read_text() == once
    assert "was already withdrawn from PL-D2D2 on 2026-08-24" in capsys.readouterr().out


def test_withdrawing_a_filing_the_item_never_recorded_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A mistyped id writes nothing, and the refusal names what is recorded.

    The alternative is the failure this command exists to correct, one step
    further on: a session that meant to disown one match silently annotating
    nothing, and reading the exit code as proof the entry is gone.
    """
    store = _store(tmp_path, MATCHED, WITHDRAWING)
    matched = next(p for p in store.glob("*.md") if "PL-D2D2" in p.read_text())
    before = matched.read_text()

    exit_code = _run(
        "withdraw", "PL-D2D2", "PL-J9J9", "--because", "PL-H8H8", "--items", str(store)
    )

    assert exit_code == 1
    assert matched.read_text() == before
    assert "records no filing from PL-J9J9; it records PL-F6F6, PL-G7G7" in capsys.readouterr().out


def test_a_withdrawal_warns_where_the_brief_has_not_declared_the_file_it_changes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The `REJECT` this saves, at the only moment anything knows to speak.

    A withdrawal is not exempt from the close-out audit the way `docket new`'s
    append is - it is a deliberate act with something to gain, so the item
    doing it declares the file like any other work. Unsaid, that is a rejected
    close-out at the end of a branch for a path one command would have fixed.

    Silent in the test above, where the brief declares the store: an advisory
    that fires every run is one nobody reads (`PL-ZBJ0`).
    """
    undeclared = WITHDRAWING.replace("touches: items\n", "touches: a.py\n")
    store = _store(tmp_path, MATCHED, undeclared, positional=True)

    assert (
        _run("withdraw", "PL-D2D2", "PL-F6F6", "--because", "PL-H8H8", "--items", str(store)) == 0
    )

    printed = capsys.readouterr().out
    assert "PL-H8H8 does not declare items/item-0.md" in printed
    assert "outside its commission" in printed


def test_new_infers_candidate_paths_from_the_working_tree(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The hole the fifth filing of the suppression defect fell straight through.

    Nine of thirteen known duplicate pairs share a declared `touches` path and
    the shared-path key finds them; **all four misses are `PL-0KQP`**, which
    `bin/docket new` wrote with no `touches` at all. The session that filed it
    was on a branch whose commits touch
    `subprojects/docket/src/docket/verify.py` - the exact path all four items it
    duplicates declare. The information was there and nothing read it.

    No new argument, no prompt, no refusal: the capture is written exactly as it
    would have been, and the warning is the only difference.
    """
    root = tmp_path / "repo"
    store = root / "items"
    store.mkdir(parents=True)
    (store / "existing.md").write_text(SUPPRESSION, encoding="utf-8")
    target = root / "subprojects" / "docket" / "src" / "docket"
    target.mkdir(parents=True)
    (target / "verify.py").write_text("# the module this session is changing\n", encoding="utf-8")
    for command in (
        ["git", "init", "-q", str(root)],
        ["git", "-C", str(root), "config", "user.email", "t@example.com"],
        ["git", "-C", str(root), "config", "user.name", "T"],
        ["git", "-C", str(root), "add", "-A"],
        ["git", "-C", str(root), "commit", "-qm", "base"],
    ):
        subprocess.run(command, check=True, capture_output=True)
    # Uncommitted, which is where a session usually is when it notices something.
    (target / "verify.py").write_text("# now being changed\n", encoding="utf-8")

    exit_code = main(
        [
            "new",
            "verify's suppression check reads every added line as code",
            "--items",
            str(store),
            "--today",
            "2026-08-24",
        ]
    )

    assert exit_code == 0
    printed = capsys.readouterr().out
    assert "PL-C1C1" in printed
    assert "a path this branch is changing" in printed, "the key's source is named"


def _changing_verify_py(root: Path, *, claimed: bool) -> Path:
    """A repository on a branch changing the file `SUPPRESSION` declares, and its store.

    With `claimed`, the branch's one commit claims `PL-C1C1`, as `bin/docket
    claim` writes it.
    """
    store = root / "items"
    store.mkdir(parents=True)
    (store / "existing.md").write_text(SUPPRESSION, encoding="utf-8")
    target = root / "subprojects" / "docket" / "src" / "docket"
    target.mkdir(parents=True)
    (target / "verify.py").write_text("# the module this session is changing\n", encoding="utf-8")
    git = ["git", "-C", str(root)]
    commands = [
        ["git", "init", "-q", "-b", "main", str(root)],
        [*git, "config", "user.email", "t@example.com"],
        [*git, "config", "user.name", "T"],
        [*git, "add", "-A"],
        [*git, "commit", "-qm", "base"],
        [*git, "switch", "-qc", "claude/work"],
    ]
    if claimed:
        claim = "PL-C1C1: start\n\nClaim: PL-C1C1 claude/work cse_test"
        commands.append([*git, "commit", "-q", "--allow-empty", "-m", claim])
    for command in commands:
        subprocess.run(command, check=True, capture_output=True)
    (target / "verify.py").write_text("# now being changed\n", encoding="utf-8")
    return store


def test_new_records_nothing_on_an_item_this_branch_claims(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A capture made while working an item is not a second filing of it (`PL-PNSV`).

    `PL-F67Q` was filed on the branch that was working `PL-S86L`. It declared
    no `touches`, so the search keyed on the files that branch was changing,
    which were `PL-S86L`'s own, and recorded the capture as a recurrence of the
    item in hand. A recurrence is a filing by a session that did not know the
    item existed, and this session was working it. The same capture on a
    branch that claims nothing is still matched and recorded, so the claim is
    the only thing that decides it.
    """
    title = "verify's suppression check reads every added line as code"
    unclaimed = _changing_verify_py(tmp_path / "unclaimed", claimed=False)
    claimed = _changing_verify_py(tmp_path / "claimed", claimed=True)

    assert _run_with_git("new", title, "--items", str(unclaimed)) == 0
    assert "Recorded on PL-C1C1" in capsys.readouterr().out
    assert "recurrences:" in (unclaimed / "existing.md").read_text(encoding="utf-8")

    assert _run_with_git("new", title, "--items", str(claimed)) == 0
    printed = capsys.readouterr().out
    assert "PL-C1C1" not in printed, "the item in hand is not offered as an earlier filing"
    assert "recurrences:" not in (claimed / "existing.md").read_text(encoding="utf-8")


def _filed_once(root: Path, *, on_base: bool) -> tuple[Path, Path]:
    """A store holding one capture that declares `verify.py`, and that capture's file.

    The capture is filed on the branch `claude/work` and left uncommitted, as a
    session that has just run `bin/docket new` leaves it. With `on_base`, it is
    filed and committed on `main` before the branch forks, so the branch did
    not add it.
    """
    store = root / "items"
    store.mkdir(parents=True)
    (store / "README.md").write_text("The store.\n", encoding="utf-8")
    git = ["git", "-C", str(root)]
    for command in (
        ["git", "init", "-q", "-b", "main", str(root)],
        [*git, "config", "user.email", "t@example.com"],
        [*git, "config", "user.name", "T"],
        [*git, "add", "-A"],
        [*git, "commit", "-qm", "base"],
    ):
        subprocess.run(command, check=True, capture_output=True)
    if not on_base:
        subprocess.run([*git, "switch", "-qc", "claude/work"], check=True, capture_output=True)
    title = "verify's suppression check reads every added line as code"
    assert _run_with_git("new", "--touches", VERIFY_PY, title, "--items", str(store)) == 0
    (first,) = (path for path in store.glob("*.md") if path.name != "README.md")
    if on_base:
        for command in (
            [*git, "add", "-A"],
            [*git, "commit", "-qm", "file it"],
            [*git, "switch", "-qc", "claude/work"],
        ):
            subprocess.run(command, check=True, capture_output=True)
    return store, first


VERIFY_PY = "subprojects/docket/src/docket/verify.py"


def test_new_records_the_pull_request_open_on_its_branch(tmp_path: Path) -> None:
    """`filed-pr:` is the one record of which pull request added an item (`PL-C47M`).

    Written from the forge's answer for the branch, and not at all under
    `--no-remote` or where the forge names no pull request for the branch.
    """
    store = tmp_path / "items"
    store.mkdir()
    git = ["git", "-C", str(tmp_path)]
    for command in (
        ["git", "init", "-q", "-b", "claude/work", str(tmp_path)],
        [*git, "config", "user.email", "t@example.com"],
        [*git, "config", "user.name", "T"],
        [*git, "commit", "-q", "--allow-empty", "-m", "base"],
    ):
        subprocess.run(command, check=True, capture_output=True)
    _forge(tmp_path, 'printf "claude/other 12\\nclaude/work 2238\\n"')

    assert _run_with_git("new", "Found while building", "--items", str(store)) == 0
    assert _run_with_git("new", "Filed offline", "--no-remote", "--items", str(store)) == 0
    _forge(tmp_path, 'printf "claude/other 12\\n"')
    assert _run_with_git("new", "Nothing open here", "--items", str(store)) == 0

    filed = {item.title: item.filed_pr for item in read_items(store)}
    assert filed == {"Found while building": "2238", "Filed offline": "", "Nothing open here": ""}


def test_new_records_nothing_on_an_item_this_branch_filed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A second finding filed beside the first is not a second filing of it (`PL-8MRM`).

    A session files several findings with one `--touches` value, and each one
    after the first shares that path with the ones before it. `#1830` filed
    `PL-0889`, `PL-KHXB` and `PL-MLPT` that way under one feature, and the chain
    the matches recorded made `PL-0889` the one item the digest named as filed
    more than once. A recurrence is a filing by a session that did not know the
    item existed, and this session wrote it. That holds while the first capture
    is uncommitted and after it is committed on the branch. The same capture
    made against an item filed on `main` is still recorded, so the branch having
    added the file is the only thing that decides it.
    """
    again = "verify's suppression check reads every added line as code too"
    store, first = _filed_once(tmp_path / "branch", on_base=False)
    identifier = first.name[:7]
    capsys.readouterr()

    assert _run_with_git("new", "--touches", VERIFY_PY, again, "--items", str(store)) == 0
    assert identifier not in capsys.readouterr().out, "the uncommitted capture is not offered"
    assert "recurrences:" not in first.read_text(encoding="utf-8")

    git = ["git", "-C", str(tmp_path / "branch")]
    subprocess.run([*git, "add", "-A"], check=True, capture_output=True)
    subprocess.run([*git, "commit", "-qm", "file them"], check=True, capture_output=True)
    assert _run_with_git("new", "--touches", VERIFY_PY, again, "--items", str(store)) == 0
    assert identifier not in capsys.readouterr().out, "the committed capture is not offered"
    assert "recurrences:" not in first.read_text(encoding="utf-8")

    store, first = _filed_once(tmp_path / "base", on_base=True)
    capsys.readouterr()
    assert _run_with_git("new", "--touches", VERIFY_PY, again, "--items", str(store)) == 0
    assert f"Recorded on {first.name[:7]}" in capsys.readouterr().out
    assert "recurrences:" in first.read_text(encoding="utf-8")


def test_a_capture_with_no_git_to_read_is_written_exactly_as_before(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Capture is frictionless or it is not capture.

    A reading git cannot answer leaves the search with no key, so it finds
    nothing and says nothing - rather than falling back to scoring titles
    across the store, which is the refuted key and would fire on the sixteen
    recurring triage passes.
    """
    store = _store(tmp_path, SUPPRESSION)

    assert _run("new", "verify's suppression check reads prose as code", "--items", str(store)) == 0

    assert "PL-C1C1" not in capsys.readouterr().out
    assert len(sorted(store.glob("*.md"))) == 2


def test_new_says_nothing_about_an_item_declaring_a_different_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The refuted key, pinned shut at the command rather than only in the module.

    Title closeness alone catches 0 of 13 known duplicate pairs at any usable
    threshold and finds the sixteen recurring triage passes instead
    (`PL-TZ7T`). So a capture whose title all but matches an open item's is
    still not warned about when the two declare different paths, and a change
    that reversed the key would be a silently worse command rather than a
    failing test.
    """
    store = _store(tmp_path, SUPPRESSION)

    exit_code = _run(
        "new",
        "--touches",
        "src/anesthesia_sim/core/tissue.py",
        "verify's suppression check reads prose as code",
        "--items",
        str(store),
    )

    assert exit_code == 0
    assert "PL-C1C1" not in capsys.readouterr().out


def test_new_on_a_clean_tree_is_shown_the_item_its_title_names(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A capture with no paths still meets the item its title names (`PL-9VPH`).

    The store is `items/` beneath the root here, not the setting's
    `docs/items/`, so the declared item file matches only if the command hands
    the search the store it was pointed at. Both name one item, so the filing
    is recorded as well as shown.
    """
    stranded = """---
id: PL-B2B2
title: A ratification on PL-C1C1 exists only on a branch no pull request took
priority: P2
effort: S
status: ready
classes: housekeeping
touches: items/PL-C1C1-verify-s-suppression-check-reads-prose-as-code.md
added: 2026-08-01
---

**Problem.** x
"""
    store = _store(tmp_path, SUPPRESSION, stranded)

    title = "Carry PL-C1C1's ratification across from the branch no pull request took"
    assert _run("new", title, "--items", str(store)) == 0

    printed = capsys.readouterr().out
    assert "PL-B2B2 (ready)" in printed
    assert "declares the item file of PL-C1C1, an item this capture names" in printed
    assert "Recorded on PL-B2B2: 1 filing matched to it" in printed


def test_new_shows_an_untriaged_capture_sharing_its_feature_and_records_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--feature` reaches the search, and the feature alone is never a recurrence (`PL-TS7L`).

    Two captures on a clean tree, as `PL-5F76` and `PL-YZ17` were filed: the
    first declares no `touches`, and the second meets it on the feature.
    """
    store = _store(tmp_path)
    first = (
        "A simulation step below about 4.8e-304 s fails SimulationState construction with"
        " OverflowError rather than SimulationConfigurationError"
    )
    second = (
        "A simulation step below about 4.8e-304 s makes maximum_step_count raise OverflowError,"
        " outside the simulator's exception hierarchy"
    )

    assert _run("new", "--feature", "numerical-domain", first, "--items", str(store)) == 0
    capsys.readouterr()
    assert _run("new", "--feature", "numerical-domain", second, "--items", str(store)) == 0

    printed = capsys.readouterr().out
    assert "shares feature numerical-domain, so nothing is recorded on it" in printed
    assert "Recorded on" not in printed
    assert not any("recurrences:" in path.read_text() for path in store.glob("*.md"))


def test_a_space_separated_second_path_is_refused_rather_than_captured_as_a_title(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The failure the parser fix would otherwise have made silent.

    With `--touches` no longer variadic, a space-separated second path lands in
    the title, which would capture an item called `src/b.py` and write it. A loud
    refusal naming the value is the only acceptable outcome; the rule is narrow
    enough that a title anybody meant to write cannot trip it, because a real
    title has a space in it (`PL-YNCW`).
    """
    store = _store(tmp_path)

    exit_code = _run(
        "new", "--touches", "src/a.py", "src/b.py", "Some title", "--items", str(store)
    )

    assert exit_code == 1
    assert list(store.glob("*.md")) == []
    output = capsys.readouterr().out
    assert "src/b.py" in output
    assert "reads as a path rather than a title" in output
    assert "--touches a.py,b.py" in output


def test_a_title_with_a_space_is_never_read_as_a_path(tmp_path: Path) -> None:
    """The guard above may not refuse an ordinary capture that mentions a file."""
    store = _store(tmp_path)

    assert (
        _run(
            "new",
            "--touches",
            "src/a.py",
            "src/controller.py holds the run's storage as well",
            "--items",
            str(store),
        )
        == 0
    )

    assert len(list(store.glob("*.md"))) == 1


def test_a_captured_idea_needs_no_priority(tmp_path: Path) -> None:
    store = _store(tmp_path)
    _run("new", "Half an idea", "--items", str(store))

    assert _run("check", "--items", str(store)) == 0


def test_a_brief_written_into_a_captured_item_leaves_no_template_above_it(tmp_path: Path) -> None:
    """`PL-D188`: capture writes the one line that is true, so appending composes.

    A session holding the brief appends it below what capture wrote. That is
    the operation it was performing when it stranded the four-heading template,
    and it is now the correct one - what is left is a well-formed brief rather
    than a dead stub above one, with nothing to delete before `check` reads the
    item the way its author wrote it.
    """
    store = _store(tmp_path)
    assert _run("new", "The induction curve looks wrong at low flows", "--items", str(store)) == 0

    captured = next(store.glob("*.md"))
    body = captured.read_text(encoding="utf-8")
    assert body.rstrip().endswith("**Problem.** The induction curve looks wrong at low flows")
    assert "**Why it matters.**" not in body

    captured.write_text(
        body
        + "\n**Why it matters.** It is the first curve a resident is shown.\n"
        + "\n**Where.** The uptake model.\n"
        + "\n**Done when.** It matches the published case.\n",
        encoding="utf-8",
    )

    assert _run("check", "--items", str(store)) == 0
    assert captured.read_text(encoding="utf-8").count("**Problem.**") == 1


def test_new_seed_is_not_double_written(tmp_path: Path) -> None:
    """`PL-JL2M`: a seed carrying no empty heading is one no brief can be stranded above.

    Two candidates were on the table - a seed that cannot be double-written,
    and a checker tolerating the double write by accepting any occurrence with
    text under it. The first is preferred because it removes the failure rather
    than detecting it afterwards, and because the second would pass a stub
    whose real brief was never written. What holds it is this: the seed carries
    no heading with nothing under it, so an appended brief has nothing to
    strand, and the sections it has yet to supply report as honestly missing.
    """
    store = _store(tmp_path)
    assert _run("new", "A seed that cannot strand a brief", "--items", str(store)) == 0

    body = next(store.glob("*.md")).read_text(encoding="utf-8").split("---\n")[2]
    missing, empty, stub = brief_gaps(body)

    assert empty == []
    assert stub is None
    assert missing == ["**Why it matters.**", "**Done when.**"]


CAPTURED_OVER_A_TEMPLATE = """---
id: PL-V3V3
title: An idea briefed underneath the headings capture used to write
status: untriaged
added: 2026-08-20
---

**Problem.** An idea briefed underneath the headings capture used to write

**Why it matters.**

**Where.**

**Done when.**

**Problem.** The real brief, written below the template rather than over it.

**Why it matters.** The stub is what the checker reads.

**Done when.** The stub is gone.
"""


def test_a_stub_left_above_a_brief_fails_the_check_while_the_item_is_untriaged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-D188`: caught in the session that wrote it, not at a triage pass weeks on.

    The brief checks exempt an untriaged capture, and rightly - demanding a
    brief at the moment an idea occurs is how ideas stop being written down.
    This one is exempt from that exemption because it demands nothing: writing
    less can never trigger it, only writing a brief and leaving a template
    above it. `make docket` is what a session runs after editing the store, so
    the shape is reported to the session that created it.
    """
    store = _store(tmp_path, CAPTURED_OVER_A_TEMPLATE)

    assert _run("check", "--items", str(store)) == 1
    output = capsys.readouterr().out
    assert "the capture template is still above the brief" in output
    assert "brief has nothing under" not in output


def test_check_exits_nonzero_on_a_broken_store(tmp_path: Path) -> None:
    store = _store(tmp_path, READY, READY)

    assert _run("check", "--items", str(store)) == 1


def test_check_exits_zero_on_a_clean_store(tmp_path: Path) -> None:
    assert _run("check", "--items", str(_store(tmp_path, READY))) == 0


def test_check_names_the_config_file_it_loaded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Which policy a store was read under is a fact about the run (`PL-K5PW`).

    Named on the run that found its config as well as on the run that did not,
    so that the two are distinguishable: silence would read the same as a
    version of the command that reports nothing, and it is the difference
    between the two lines that carries the diagnosis. Pinning the found case to
    the exact path is what makes a regression of `PL-P757` - root resolution
    moving again, so a different `docket.toml` is read - fail here rather than
    pass quietly.
    """
    store = _store(tmp_path, READY)
    (tmp_path / "docket.toml").write_text("[docket]\n", encoding="utf-8")

    assert _run("check", "--items", str(store)) == 0
    line = capsys.readouterr().out.splitlines()[1]
    assert line.strip() == f"settings: {tmp_path / 'docket.toml'}"


def test_check_says_when_it_found_no_config_beside_the_store(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The half that carries the diagnosis (`PL-K5PW`, filed twice).

    A store whose repository holds no `docket.toml` runs on package defaults,
    which is a supported way to use this tool and not a fault. What was missing
    was any way to tell that from the output: `PL-P757` put the whole of this
    project's store on defaults by resolving the root from the store's parent,
    and that was the quietest of the three failures it caused - found only
    incidentally, because no run said which policy it had been read under.

    So this pins the text a reader needs to reach that conclusion, not merely
    that some line appears. The store here is clean, so the line stands alone
    rather than beside findings it would explain: what is under test is that
    the reading is named, not that a wrong policy produced errors.
    """
    store = _store(tmp_path, READY)
    assert not (tmp_path / "docket.toml").exists()

    assert _run("check", "--items", str(store)) == 0
    line = capsys.readouterr().out.splitlines()[1]
    assert line.strip().startswith(f"settings: no {tmp_path / 'docket.toml'},")
    assert "library defaults govern this run" in line


def test_check_names_its_settings_once(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`check`'s report names the settings, so the line every other command ends with is not added.

    `main` says the settings at the foot of every command that read the store
    (`PL-N0MH`), and `check` is the one whose own report already says it,
    under the headline where it is context for the counts. Twice would be one
    fact in two places, and the second in the wrong one.
    """
    store = _store(tmp_path, READY)

    assert _run("check", "--items", str(store)) == 0
    assert capsys.readouterr().out.count("settings:") == 1


def test_next_names_the_settings_it_ran_under(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`next` read under library defaults says so, and read under its own config says nothing.

    Only `check` used to name its settings (`PL-K5PW`), so `next` pointed at a
    store whose repository has no `docket.toml` ranked it under the package's
    values - no `workflow_paths`, no `generator_paths`, a top band of 5 - and
    nothing on its answer said so (`PL-N0MH`). The line names the path it
    looked for, which is the whole of the diagnosis.

    Silent where the config was found: `check` pins the path it read on every
    run, and a line naming it on every `next` would change no decision.
    """
    store = _store(tmp_path, READY)

    assert _run("next", "--items", str(store)) == 0
    last = capsys.readouterr().out.rstrip().splitlines()[-1]
    assert last.startswith(f"settings: no {tmp_path / 'docket.toml'},")
    assert "library defaults governed this answer" in last

    _own_settings(tmp_path)
    assert _run("next", "--items", str(store)) == 0
    assert "settings:" not in capsys.readouterr().out


@pytest.mark.parametrize("command", ["digest", "status", "list", "trend", "show PL-B1B1"])
def test_a_command_reading_a_store_under_library_defaults_says_so(
    command: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The rest of the commands `PL-N0MH` names, and `show`, end the same way `next` does.

    Said once, by `main`, for every command that loaded an item, so no command
    has a line of its own to forget; `trend` refuses a store with no
    `workflow_paths` and still says what it was read under, since the refusal
    is the defaults' answer too.
    """
    store = _store(tmp_path, READY)

    _run(*command.split(), "--items", str(store))
    last = capsys.readouterr().out.rstrip().splitlines()[-1]
    assert last.startswith(f"settings: no {tmp_path / 'docket.toml'},")

    _own_settings(tmp_path)
    _run(*command.split(), "--items", str(store))
    assert "settings:" not in capsys.readouterr().out


def test_every_store_read_in_the_cli_goes_through_load() -> None:
    """`read_items` is called by `_load` alone, so every command that reads the store is marked.

    `_say_settings` speaks for a command whose invocation `_load` marked as
    having read an item, which is complete only while no command reads the
    store round it (`PL-N0MH`). A second call to `read_items` would answer
    under the settings and never say which.
    """
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    callers = sorted(
        function.name
        for function in ast.walk(tree)
        if isinstance(function, ast.FunctionDef)
        for node in ast.walk(function)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "read_items"
    )
    assert callers == ["_load"]


#: A `ready` item whose `verify:` is a command in the form written before
#: 2026-11-21. The command leaves a file behind if anything runs it.
MARKING = """---
id: PL-M4RK
title: An item whose command leaves a trace
priority: P1
effort: S
status: ready
classes: perf
touches: a.py
verify: touch ran.marker && false
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""


def test_check_runs_no_item_s_command(tmp_path: Path) -> None:
    """`check` reads an open item's command as text and never runs it (`PL-QTZG`)."""
    store = _store(tmp_path, MARKING)

    assert _run("check", "--items", str(store)) == 0
    assert not (tmp_path / "ran.marker").exists()


def test_verify_refuses_a_base_no_candidate_resolved(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The commission audit is a claim about a base, so a guessed one voids it.

    `PL-73P0`, and worse than the silent clean it was filed as. `changed_paths`
    asks for `diff --name-only <base>...HEAD`, discards the exit status, and
    `_run` returns git's *combined* output - so on a checkout with no default
    branch the audit reads git's three-line fatal message as three changed
    paths. Measured 2026-09-22: it reported `fatal: ambiguous argument
    'main...HEAD'...` as a path outside the commission, and named neither of
    the two files the branch had actually changed.

    A real repository rather than an injected runner, because what is under
    test is the whole path from `default_base`'s probe through to the refusal.
    """
    subprocess.run(
        ["git", "init", "--quiet", "--initial-branch=feature", str(tmp_path)], check=True
    )
    for setting, value in (("user.email", "t@example.invalid"), ("user.name", "Test")):
        subprocess.run(["git", "config", setting, value], cwd=tmp_path, check=True)
    store = tmp_path / "docs" / "items"
    store.mkdir(parents=True)
    (store / _filename(MARKING)).write_text(MARKING, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "--quiet", "-m", "PL-M4RK Seed"], cwd=tmp_path, check=True)

    assert _run_with_git("verify", "PL-M4RK", "--items", str(store)) == 1
    out = capsys.readouterr().out
    assert "no candidate default branch resolved" in out
    assert "--base <ref>" in out
    # What it must no longer do: report git's own complaint as a finding about
    # the branch, on a check whose whole job is to certify that branch's scope.
    assert "fatal:" not in out
    assert "ambiguous argument" not in out


def test_verify_refusal_says_a_base_resolved_past_an_unanswered_candidate() -> None:
    """A real ref reached past a silence is not called unresolved (`PL-27VL`).

    `default_base` hands back `GuessedBase("main")` when `origin/main` went
    unanswered and the local `main` resolved, and `GUESSED_BASE` only when
    nothing resolved. The refusal names which one happened.
    """
    past_a_silence = cli._guessed_base_refusal(vcs.GuessedBase("main"))
    assert past_a_silence.startswith(
        "Cannot verify: `main` resolved only after git did not answer a candidate ahead of it"
    )
    assert "no candidate default branch resolved" not in past_a_silence
    nothing = cli._guessed_base_refusal(vcs.GUESSED_BASE)
    assert nothing.startswith("Cannot verify: no candidate default branch resolved here")


def test_verify_names_self_when_the_claim_is_this_sessions_own(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-PFK1`: a bare run refused on a commission check says `--self` asks the question.

    The close-out sets the item's own `status:` and `closed:`, which a delegated
    review refuses, so a session that reached `verify` by any route but the
    skill's close-out met a `REJECT` on correct work and nothing naming the
    flag. Whose branch it is is the claim's session token: a reviewer's
    differs, and the run the line points at has nothing to point at, so
    neither hears it.
    """
    root = tmp_path / "repo"
    store = root / "docs" / "items"
    store.mkdir(parents=True)

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    git("-c", "init.defaultBranch=main", "init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "T")
    (root / "docket.toml").write_text('[docket]\ncheck_command = "true"\n', encoding="utf-8")
    item = store / "PL-K7QX-do-the-thing.md"
    ready = READY.replace("PL-B1B1", "PL-K7QX")
    item.write_text(ready, encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "base")
    git("checkout", "-q", "-b", "claude/work")
    git(
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        "PL-K7QX: start\n\nClaim: PL-K7QX claude/work cse_ours",
    )
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    item.write_text(
        ready.replace("status: ready", "status: done").replace(
            "added:", "closed: 2026-08-24\nadded:"
        )
        + "\n**Built 2026-08-24.** The value is set.\n",
        encoding="utf-8",
    )
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: do the thing and close it")
    ran = ["verify", "PL-K7QX", "--items", str(store), "--base", "main", "--today", "2026-08-24"]
    said = (
        "This branch's claim on PL-K7QX is this session's own, so this is a self-audit run as a "
        "delegated review: `bin/docket verify --self PL-K7QX` reports the commission checks that "
        "refuse below instead of refusing on them.\nPL-K7QX A ready item\n"
    )

    monkeypatch.setenv(SESSION_VARIABLE, "cse_ours")
    assert main(ran) == 1
    out = capsys.readouterr().out
    assert out.startswith(said), out
    assert "FAIL  item front matter unchanged - closed, status" in out

    monkeypatch.setenv(SESSION_VARIABLE, "cse_reviewer")
    assert main(ran) == 1
    assert "this session's own" not in capsys.readouterr().out

    monkeypatch.setenv(SESSION_VARIABLE, "cse_ours")
    assert main([*ran, "--self"]) == 0
    assert "this session's own" not in capsys.readouterr().out


def _branch_closing_one(tmp_path: Path, token: str) -> tuple[Path, list[str]]:
    """A branch that closes `PL-K7QX` under a claim by session `token`, and the run auditing it.

    `PL-C2C2` is closed on the base and edited here, so it is changed and not
    this branch's closure. `PL-D3D3` is edited and stays open.
    """
    root = tmp_path / "repo"
    store = root / "docs" / "items"
    store.mkdir(parents=True)

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    def closed(text: str) -> str:
        return text.replace("status: ready", "status: done").replace(
            "added:", "closed: 2026-08-24\nadded:"
        )

    git("-c", "init.defaultBranch=main", "init", "-q")
    git("config", "user.email", "t@example.com")
    git("config", "user.name", "T")
    (root / "docket.toml").write_text('[docket]\ncheck_command = "true"\n', encoding="utf-8")
    texts = {key: READY.replace("PL-B1B1", key) for key in ("PL-K7QX", "PL-C2C2", "PL-D3D3")}
    texts["PL-C2C2"] = closed(texts["PL-C2C2"])
    for key, text in texts.items():
        (store / f"{key}-x.md").write_text(text, encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "base")
    git("checkout", "-q", "-b", "claude/work")
    claim = f"PL-K7QX: start\n\nClaim: PL-K7QX claude/work {token}"
    git("commit", "-q", "--allow-empty", "-m", claim)
    built = "\n**Built 2026-08-24.** The value is set.\n"
    texts["PL-K7QX"] = closed(texts["PL-K7QX"]) + built
    for key, text in texts.items():
        (store / f"{key}-x.md").write_text(f"{text}\nA line more.\n", encoding="utf-8")
    (root / "a.py").write_text("VALUE = 1\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: do the thing and close it")
    return root, ["verify", "--items", str(store), "--base", "main", "--today", "2026-08-24"]


@pytest.mark.parametrize("flag", [(), ("--self",)])
def test_verify_with_no_id_audits_what_this_branch_closes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
    flag: tuple[str, ...],
) -> None:
    """`PL-XNJ5`: the branch records which items it closes and whose claim holds them."""
    _, ran = _branch_closing_one(tmp_path, "cse_ours")
    monkeypatch.setenv(SESSION_VARIABLE, "cse_ours")

    assert main([*ran, *flag]) == 0
    by_itself = capsys.readouterr().out
    assert main([*ran, "PL-K7QX", "--self"]) == 0

    assert by_itself == ("Auditing what this branch closes: PL-K7QX.\n\n" + capsys.readouterr().out)


def test_verify_with_no_id_refuses_a_branch_another_session_claimed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    _, ran = _branch_closing_one(tmp_path, "cse_theirs")
    monkeypatch.setenv(SESSION_VARIABLE, "cse_ours")

    assert main(ran) == 1

    out = capsys.readouterr().out
    assert "another session claimed PL-K7QX on this branch" in out
    assert "`bin/docket verify PL-K7QX` reviews its work" in out
    assert "ACCEPT" not in out


def test_verify_with_no_id_refuses_a_branch_that_closes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Exit 1, since an audit of nothing must not read as one that passed."""
    root, ran = _branch_closing_one(tmp_path, "cse_ours")
    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True)

    assert main(ran) == 1

    assert "this branch closes no item that main holds open" in capsys.readouterr().out


def test_digest_is_silent_on_an_empty_store(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Session start must never be noisy."""
    _run("digest", "--items", str(_store(tmp_path)))

    assert capsys.readouterr().out == ""


def test_digest_still_reports_the_queue_when_there_is_no_roadmap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A SessionStart hook degrades rather than failing: no plan, still a digest."""
    _run("digest", "--items", str(_store(tmp_path, READY)))
    out = capsys.readouterr().out

    assert "Docket:" in out
    assert "Plan:" not in out


def test_next_explains_why(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _run("next", "--items", str(_store(tmp_path, READY)))
    out = capsys.readouterr().out

    assert "PL-B1B1" in out
    assert "Highest-priority work" in out


def test_next_computes_the_flight_report_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`next` asked twice, and every ask shells out to git per branch ref (`PL-PMT7`).

    `cmd_next` and `cmd_digest` each reached the report twice - once through
    `_offered`, once directly. Measured on a four-core container, `next` issued 26
    git subprocesses where `flight` and `status` issued 13, and roughly 180 ms of
    its ~460 ms was the repeated work.

    Asserted as a count of computations rather than as a duration, because the
    duration is the machine's and the count is the defect. `digest` is checked
    beside it: the two shared the shape and a cache that only covered one would
    leave the other paying.
    """
    calls: list[str] = []

    def counted(
        root: Path,
        *,
        now: datetime,
        items_dir: str = "docs/items",
        remote: object = None,
        runner: object = None,
    ) -> Holdings:
        calls.append(items_dir)
        return Holdings(now=now)

    monkeypatch.setattr("docket.cli.holdings", counted)
    store = str(_store(tmp_path, READY))
    # `_run` passes `--no-git`, which short-circuits the read this is about, so
    # the parser is driven directly here.
    ran = ["--items", store, "--today", "2026-08-24"]

    main([*ran, "next"])
    assert len(calls) == 1

    calls.clear()
    main([*ran, "digest"])
    assert len(calls) == 1


def test_the_flight_cache_does_not_outlive_one_invocation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One process, one answer - and never an answer carried into the next command.

    The cache lives on the `argparse` namespace precisely so that its lifetime is
    the invocation's. A module-level cache would be faster still and wrong: a
    caller ranking against a stale view of what is in flight hands a session an
    item another session is holding, which is the collision the read exists to
    prevent.
    """
    calls: list[str] = []

    def counted(
        root: Path,
        *,
        now: datetime,
        items_dir: str = "docs/items",
        remote: object = None,
        runner: object = None,
    ) -> Holdings:
        calls.append(items_dir)
        return Holdings(now=now)

    monkeypatch.setattr("docket.cli.holdings", counted)
    store = str(_store(tmp_path, READY))
    ran = ["--items", store, "--today", "2026-08-24"]

    main([*ran, "next"])
    main([*ran, "next"])

    assert len(calls) == 2


def test_a_digest_offering_a_release_reads_who_holds_what_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`_cuts` walked the refs a second time for the release train (`PL-1WV7`).

    Three finished items make the digest print `Releasable:`, which is the one
    digest that reads the release train. `_cuts` built its own `Holdings` for
    it, beside the one `_holdings` caches for the in-flight read, so that
    digest walked every unlanded ref twice. Counted rather than timed, as the
    flight cache's test above is.
    """
    calls: list[str] = []

    def counted(
        root: Path,
        *,
        now: datetime,
        items_dir: str = "docs/items",
        remote: object = None,
        runner: object = None,
    ) -> Holdings:
        calls.append(items_dir)
        return Holdings(now=now)

    monkeypatch.setattr("docket.cli.holdings", counted)
    (tmp_path / "pyproject.toml").write_text('version = "0.2.5"\n', encoding="utf-8")
    finished = [DONE.replace("PL-D1D1", ident) for ident in ("PL-D1D1", "PL-D2D2", "PL-D3D3")]
    store = str(_store(tmp_path, *finished))

    assert main(["--items", store, "--today", "2026-08-24", "digest"]) == 0

    assert "Releasable: 3 finished item(s)" in capsys.readouterr().out
    assert calls == ["items"]


@pytest.mark.parametrize("unbuffered", [True, False], ids=["unbuffered", "buffered"])
def test_a_reader_that_stops_early_ends_the_command_quietly(
    tmp_path: Path, unbuffered: bool
) -> None:
    """`bin/docket next | head -3` must not end in a traceback (`PL-VJPJ`).

    Driven as a real process on a real pipe, because each half of the defect
    lived where no in-process call reaches. Unbuffered, which is how these
    sessions run Python, the first `print` after the reader went raised a
    traceback. Buffered, as in a terminal, nothing raised until the
    interpreter's own flush at exit, which printed "Exception ignored" and
    changed the status to 120. The read end is closed before the command
    starts, so the first write fails on every run rather than whenever `head`
    happens to exit, and the status proves that write was attempted at all.
    """
    argv = ["next", "--items", str(_store(tmp_path, READY)), "--no-git", "--today", "2026-08-24"]
    env = {name: value for name, value in os.environ.items() if name != "PYTHONUNBUFFERED"}
    env["PYTHONPATH"] = str(Path(cli.__file__).resolve().parents[1])
    if unbuffered:
        env["PYTHONUNBUFFERED"] = "1"
    read_end, write_end = os.pipe()
    os.close(read_end)
    try:
        done = subprocess.run(
            [sys.executable, "-m", "docket", *argv],
            stdout=write_end,
            stderr=subprocess.PIPE,
            env=env,
            text=True,
            check=False,
        )
    finally:
        os.close(write_end)

    assert done.stderr == ""
    assert done.returncode == cli.READER_CLOSED


def test_concurrent_never_certifies_a_pair_as_safe(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`touches` is a prediction; the wording must not imply otherwise."""
    _run("concurrent", "--items", str(_store(tmp_path, READY)))
    out = capsys.readouterr().out

    assert "not a guarantee" in out


def test_show_reports_a_missing_item_rather_than_guessing(tmp_path: Path) -> None:
    assert _run("show", "PL-Z9Z9", "--items", str(_store(tmp_path, READY))) == 1


def test_release_ships_nothing_when_nothing_is_finished(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run("release", "--items", str(_store(tmp_path, READY))) == 0
    assert "Nothing to release" in capsys.readouterr().out


def test_release_needs_no_list_of_items(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The store knows what is finished; requiring it to be named loses work."""
    done = READY.replace("status: ready", "status: done\ncommit: abc1234\nclosed: 2026-08-24")
    (tmp_path / "pyproject.toml").write_text('version = "0.2.2"\n', encoding="utf-8")
    store = _store(tmp_path, done)

    assert _run("release", "--dry-run", "--items", str(store)) == 0
    out = capsys.readouterr().out
    assert "1 finished item(s)" in out
    assert "PL-B1B1" in out
    assert "Dry run: nothing was changed." in out


def test_release_infers_the_version_from_what_shipped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A patch for fixes; a minor when new functionality went out."""
    feature = READY.replace("classes: perf", "classes: feature").replace(
        "status: ready", "status: done\ncommit: abc1234\nclosed: 2026-08-24"
    )
    (tmp_path / "pyproject.toml").write_text('version = "0.2.2"\n', encoding="utf-8")

    _run("release", "--dry-run", "--items", str(_store(tmp_path, feature)))

    assert "0.2.2 -> 0.3.0" in capsys.readouterr().out


def test_status_leads_with_features_not_items(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nobody chooses what to do next by reading twenty item titles."""
    grouped = READY.replace("status: ready", "status: ready\nfeature: chart-readout")
    _run("status", "--items", str(_store(tmp_path, grouped)))
    out = capsys.readouterr().out

    assert "chart-readout" in out


def test_status_and_feature_print_each_feature_s_description(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-Q3BN`: the registry's line follows the feature's name in both answers."""
    grouped = READY.replace("status: ready", "status: ready\nfeature: chart-readout")
    store = _store(tmp_path, grouped)
    (tmp_path / "docket.toml").write_text(
        '[docket]\nfeatures_file = "features.toml"\n', encoding="utf-8"
    )
    (tmp_path / "features.toml").write_text(
        'chart-readout = "The chart\'s axes and notices."\n', encoding="utf-8"
    )

    _run("status", "--items", str(store))
    status = capsys.readouterr().out
    _run("feature", "chart-readout", "--items", str(store))
    feature = capsys.readouterr().out

    assert "    The chart's axes and notices." in status
    assert "chart-readout: 0/1 done (1 left)\n  The chart's axes and notices.\n" in feature


def test_new_refuses_a_feature_the_registry_does_not_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-Q3BN`: refused with nothing written, and the message names the line to add."""
    store = _store(tmp_path)
    (tmp_path / "docket.toml").write_text(
        '[docket]\nfeatures_file = "features.toml"\n', encoding="utf-8"
    )
    (tmp_path / "features.toml").write_text('chart-readout = "The chart."\n', encoding="utf-8")

    refused = _run("new", "--no-git", "--items", str(store), "--feature", "chart", "A finding")
    message = capsys.readouterr().out
    listed = _run("new", "--no-git", "--items", str(store), "--feature", "chart-readout", "B")

    assert refused == 1
    assert "feature 'chart' is not in features.toml" in message
    assert 'chart = "<what belongs in it' in message
    assert [p.name.split("-")[2] for p in store.iterdir()] == ["b.md"]
    assert listed == 0


def test_new_redirects_a_folded_feature_and_suggests_one_when_none_is_given(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-LRWK`: a merged name is refused with the name to use, and a bare capture is offered
    the features its title reads like, without being refused."""
    grouped = READY.replace("status: ready", "status: ready\nfeature: chart-readout").replace(
        "title: A ready item", "title: The chart axis tick labels are cut"
    )
    store = _store(tmp_path, grouped)
    (tmp_path / "docket.toml").write_text(
        '[docket]\nfeatures_file = "features.toml"\n', encoding="utf-8"
    )
    (tmp_path / "features.toml").write_text(
        'chart-readout = "The chart\'s axes."\nchart-axes = { use = "chart-readout" }\n',
        encoding="utf-8",
    )

    refused = _run("new", "--no-git", "--items", str(store), "--feature", "chart-axes", "A")
    redirect = capsys.readouterr().out
    filed = _run("new", "--no-git", "--items", str(store), "The chart axis labels overlap")
    suggestion = capsys.readouterr().out
    _run("feature", "--similar", "--items", str(store))
    similar = capsys.readouterr().out

    assert refused == 1
    assert "was merged into 'chart-readout'" in redirect
    assert filed == 0
    assert "The features its title reads most like: chart-readout." in suggestion
    assert "-> chart-readout  The chart axis labels overlap" in similar


def test_release_refuses_to_invent_a_version_under_a_manual_policy(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A plausible wrong version is a provenance error, not a convenience."""
    done = READY.replace("status: ready", "status: done\ncommit: abc1234\nclosed: 2026-08-24")
    (tmp_path / "pyproject.toml").write_text('version = "0.2.2"\n', encoding="utf-8")
    (tmp_path / "docket.toml").write_text('[docket]\nversion_policy = "manual"\n', encoding="utf-8")
    store = _store(tmp_path, done)

    assert _run("release", "--items", str(store)) == 1
    out = capsys.readouterr().out
    assert "Name the version" in out
    assert "PL-B1B1" in out


def _delegable_store(tmp_path: Path) -> Path:
    """A store holding two delegable items and three that must not be offered."""
    items = tmp_path / "docs" / "items"
    items.mkdir(parents=True)
    # Config is resolved from the store's parent, not the working directory,
    # so it belongs beside `docs/` here.
    (items.parent / "docket.toml").write_text(
        '[docket]\nprotected_paths = ["src/core"]\n', encoding="utf-8"
    )
    brief = "**Problem.** P\n**Why it matters.** W\n**Done when.** D\n"
    for ident, extra in (
        ("PL-8888", "verify: pytest tests/test_a.py\ntouches: tests/test_a.py\n"),
        # No command: an open item names none, and is offered all the same.
        ("PL-BBBB", "touches: tests/test_b.py\n"),
        ("PL-CCCC", "verify: pytest\ntouches: src/core/x.py\n"),  # protected
        ("PL-DDDD", "verify: pytest\ntouches: tests/test_d.py\nclasses: safety\n"),
        # A gate path, and deliberately from the package default rather than
        # from the config written above: this is the end-to-end guard that
        # `cmd_delegable` passes `gate_paths` through at all, which no unit
        # test of `Item.delegability` can see (`PL-S2L4`).
        ("PL-GGFF", "verify: pytest\ntouches: Makefile\n"),
    ):
        (items / f"{ident}-x.md").write_text(
            f"---\nid: {ident}\ntitle: Item {ident}\npriority: P1\neffort: S\n"
            f"status: ready\n{extra}added: 2026-08-01\n---\n\n{brief}",
            encoding="utf-8",
        )
    return items


def test_delegable_lists_only_what_qualifies(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three of the five items must not be offered, each for a different reason."""
    assert main(["--items", str(_delegable_store(tmp_path)), "--no-git", "delegable"]) == 0
    out = capsys.readouterr().out
    assert "PL-8888" in out
    assert "verify: pytest tests/test_a.py" in out
    assert "PL-BBBB" in out
    for excluded in ("PL-CCCC", "PL-DDDD", "PL-GGFF"):
        assert excluded not in out


def test_delegable_ids_prints_the_same_list_and_nothing_else(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--ids` is the list a script reads, so stdout holds one id per line and no prose."""
    items = _delegable_store(tmp_path)
    assert main(["--items", str(items), "--no-git", "delegable", "--ids"]) == 0
    assert capsys.readouterr().out == "PL-8888\nPL-BBBB\n"


def test_delegable_sends_the_worker_to_the_instructions_that_qualify_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """This one line is the whole delivery path for the decision-section rule.

    `docs/worker.md` carries the rule that a `**Decision needed.**` heading on
    an offered item is a record of a settled question rather than a live one -
    the answer is written underneath it, 16 to 46 lines below across the four
    items that carried the section on 2026-09-22. Without that rule a worker
    meets the heading, reads it as an unclear brief under "Stop. Do not guess.",
    and returns the item: the round trip `delegable` exists to remove
    (`PL-NJ9M`).

    The listing cannot annotate the items themselves, and deliberately does not
    try. Nothing in the front matter distinguishes an answered decision section
    from an open one - that reading is prose, which is the judgment half - so
    the guidance is standing rather than per-item. Which makes this footer the
    only thing carrying it to a worker, and it was untested.
    """
    assert main(["--items", str(_delegable_store(tmp_path)), "--no-git", "delegable"]) == 0
    assert "docs/worker.md" in capsys.readouterr().out


def test_delegable_says_so_when_nothing_qualifies(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An empty result must read as 'nothing to do', not as a broken command."""
    items = tmp_path / "docs" / "items"
    items.mkdir(parents=True)
    (items / "PL-GGGG-x.md").write_text(
        "---\nid: PL-GGGG\ntitle: Item\npriority: P1\neffort: S\nstatus: ready\n"
        "touches: tests/x.py\nadded: 2026-08-01\n---\n\n"
        "**Problem.** P\n**Why it matters.** W\n**Done when.** D\n",
        encoding="utf-8",
    )
    assert main(["--items", str(items), "--no-git", "delegable"]) == 0
    assert "Nothing is delegable" in capsys.readouterr().out


def test_shared_options_work_on_either_side_of_the_subcommand() -> None:
    """The before-subcommand form was silently dropped, and dropped quietly.

    A subparser's defaults are written after the top-level options are parsed,
    so an ordinary `default=None` overwrote a value the user had supplied and
    the tool answered about the wrong store with no sign anything was ignored.
    """
    before = merge_shared(build_parser().parse_args(["--items", "/tmp/x", "--no-git", "check"]))
    after = merge_shared(build_parser().parse_args(["check", "--items", "/tmp/x", "--no-git"]))
    assert str(before.items) == str(after.items) == "/tmp/x"
    assert before.no_git is after.no_git is True


def test_shared_options_still_have_defaults_when_given_nowhere() -> None:
    args = merge_shared(build_parser().parse_args(["check"]))
    assert args.items is None
    assert args.today is None
    assert args.no_git is False


WAVE_ROADMAP = """# Roadmap

## The plan

### The timeline

| # | Step | What it is | Size |
| --- | --- | --- | --- |
| 1 | **v0.3.0 — the foundation** | Gate 0's frozen list. | 2 M |
| 2 | **v0.4.0 — the teachable case** | Scoped below. | 5 M |

## Milestone after next: v0.4.0 - the teachable case

### Goal

Make the model teachable.

### Debt gate: the frozen list

**Frozen 2026-08-25.**

- PL-B1B1 (S) The one entry on this gate

### Required scope

A displayed clinical unit.

### Definition of done

The user can run one case.

### Explicitly out of scope for v0.4.0

Forking.
"""


def _wave_project(tmp_path: Path, *documents: str) -> Path:
    store = _store(tmp_path, *documents)
    (tmp_path / "pyproject.toml").write_text('version = "0.2.5"\n', encoding="utf-8")
    (tmp_path / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")
    return store


def test_wave_reports_the_beat_from_the_plan_and_the_store(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _wave_project(tmp_path, READY)
    assert _run("wave", "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert "Version   0.2.5" in out
    assert "step 1 of 2: v0.3.0 — the foundation" in out
    assert "1 entry, 1 id" in out
    assert "0 cleared, 1 open" in out
    assert "clear the gate" in out


def test_next_leads_with_what_the_current_step_names(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """End to end: `next` reads the plan, not only the queue.

    The gate entry is `P3` here and the item the roadmap names nowhere is
    `P1`, so a ranking that only sorted by band would lead with the second.
    """
    store = _wave_project(
        tmp_path,
        READY.replace("priority: P1", "priority: P3"),
        READY.replace("PL-B1B1", "PL-C2C2").replace("A ready item", "Work no milestone names"),
    )
    assert _run("next", "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert out.index("PL-B1B1") < out.index("PL-C2C2")
    # Named as the roadmap arranges it rather than as "the current step": this
    # fixture puts the gate under v0.4.0 and the step on v0.3.0, and calling
    # the first the second is what PL-1J0P fixed.
    assert "On the debt gate recorded under v0.4.0 — the teachable case" in out
    assert "the project stands on v0.3.0 — the foundation" in out
    assert "clears it" not in out
    assert "the step the project is on" not in out


def test_the_payoff_advisory_follows_the_plan_the_way_next_does(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`check` must resolve the same roadmap `next` does, from the repository root.

    PL-B1B1 is `P3` and named by the current step; the three others are `P1`
    and named nowhere, so they fill the offering on band alone. A `check` that
    looked for ROADMAP.md beside the store instead of above it would find no
    plan, rank by band, and advise about the wrong three. It read the `verify:`
    advisory until that retired with its date (`PL-Z34C`); the `payoff:` one
    is drawn from the same offering.
    """
    store = _wave_project(
        tmp_path,
        READY.replace("priority: P1", "priority: P3"),
        *(
            READY.replace("PL-B1B1", other).replace("A ready item", "Named nowhere")
            for other in ("PL-C2C2", "PL-D3D3", "PL-F4F4")
        ),
    )
    (tmp_path / "docket.toml").write_text(
        "[docket]\npayoff_required_from = 2026-08-02\n", encoding="utf-8"
    )

    assert _run("check", "--items", str(store)) == 0
    out = capsys.readouterr().out
    assert "PL-B1B1" in out
    assert "3 of 4 ready item(s)" in out


def test_wave_says_there_is_no_plan_rather_than_reporting_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A project with no roadmap has no position to report, and saying so is
    the honest answer; printing a beat anyway would be inventing one."""
    store = _store(tmp_path, READY)
    assert _run("wave", "--items", str(store)) == 1
    assert "no ROADMAP.md to read" in capsys.readouterr().out


def test_wave_exits_nonzero_when_the_gate_names_an_item_that_is_not_there(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _wave_project(tmp_path)
    assert _run("wave", "--items", str(store)) == 1
    assert "not in the store" in capsys.readouterr().out


def test_wave_exits_nonzero_when_a_list_it_reads_was_not_read_whole(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A gate entry carried on from the margin is declined, so its count may be short.

    `PL-MFVV`: the walker declines it rather than read it short, and `wave`
    says so and exits non-zero, as it does for a timeline that does not parse.
    """
    store = _wave_project(tmp_path, READY)
    (tmp_path / "ROADMAP.md").write_text(
        WAVE_ROADMAP.replace("The one entry on this gate", "The one entry\non this gate"),
        encoding="utf-8",
    )

    assert _run("wave", "--items", str(store)) == 1
    assert "was not read whole" in capsys.readouterr().out


DONE = """---
id: PL-D1D1
title: A finished item
priority: P2
effort: S
status: done
classes: perf
touches: a.py
added: 2026-08-01
closed: 2026-08-20
commit: abc1234
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""


#: The release item every cut below is made under. Untriaged, so it changes no
#: count a release test asserts: a cut ships finished work only.
TRAIN_ITEM = """---
id: PL-TR4N
title: Cut the release
status: untriaged
resource: release-train
added: 2026-08-01
---

**Problem.** Cut the release
"""

#: The branch those cuts are made from, named the way a session names one.
TRAIN_BRANCH = "claude/pl-tr4n-cut-the-release"


def _hold_the_train(root: Path, store: str = "items") -> None:
    """Move `root` onto a branch whose live claim on a release item holds the release train.

    `bin/docket release` refuses a branch holding no train claim (`PL-331V`),
    so every fixture that cuts takes this step first, as release mode does.
    The claim is the empty commit `claim` writes, dated by the clock so its
    lease is live when the command reads it.
    """

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("checkout", "-q", "-b", TRAIN_BRANCH)
    (root / store / "PL-TR4N-cut-the-release.md").write_text(TRAIN_ITEM, encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "PL-TR4N: file the release")
    git("commit", "-q", "--allow-empty", "-m", f"PL-TR4N: start\n\nClaim: PL-TR4N {TRAIN_BRANCH}")


def _release_repo(tmp_path: Path, *tag_names: str, git: bool = True) -> Path:
    """A repository with one unreleased item, a version, and the tags given.

    `git=False` leaves it a plain directory, which is how a real `git tag
    --list` is made to fail: it exits 128 outside a repository, and how that
    exit is classified is half of what the refusal below is tested on.

    With git, the checkout is left on `TRAIN_BRANCH` holding the release train,
    and `main` is the base the tags sit on.
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    (root / "items" / "done.md").write_text(DONE, encoding="utf-8")
    (root / "pyproject.toml").write_text('[project]\nversion = "0.2.5"\n', encoding="utf-8")
    if not git:
        return root
    # A real git checkout, built by running real git from `PATH`: the release
    # commands read tags and refs, so a stub would test the stub.
    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        subprocess.run(["git", "config", name, value], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True, capture_output=True)
    for tag in tag_names:
        subprocess.run(["git", "tag", tag], cwd=root, check=True, capture_output=True)
    _hold_the_train(root)
    return root


def test_a_release_is_refused_while_the_previous_one_is_untagged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Cutting on top of an untagged release extends a gap nothing can close later."""
    root = _release_repo(tmp_path, "v0.2.3")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 1
    out = capsys.readouterr().out
    assert "v0.2.5 shipped and carries no tag" in out
    assert f"  python3 {TAG_SCRIPT} --apply" in out, out
    assert "main has no commit adding docs/releases/v0.2.5.md" in out
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text()


def test_the_untagged_warning_names_the_commit_the_tag_script_will_tag(tmp_path: Path) -> None:
    """`PL-QHCW`: the script is printed, and the commit it will tag from here is named under it.

    The cut is followed by another merge, which is the commit `origin/main` -
    what the warning once had a reader tag - would have named instead.
    """
    root = _release_repo(tmp_path, "v0.2.3")

    def git(*args: str) -> str:
        done = subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)
        return done.stdout.strip()

    git("checkout", "-q", "main")
    notes = root / "docs" / "releases" / "v0.2.5.md"
    notes.parent.mkdir(parents=True)
    notes.write_text("## v0.2.5\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "PL-TR4N: cut v0.2.5")
    cut = git("rev-parse", "--short", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "PL-D1D1: the next merge")
    git("checkout", "-q", TRAIN_BRANCH)

    warning = cli._untagged_warning("0.2.5", root, vcs._run_git)

    assert f"  python3 {TAG_SCRIPT} --apply" in warning, warning
    assert f"From main here, that is {cut} PL-TR4N: cut v0.2.5." in warning
    # A session can neither start the workflow nor push the tag, so it asks the owner.
    assert "ask the project owner to start a new run on main\nfrom Actions" in warning, warning
    assert f"  {tag_confirmation('0.2.5')}" in warning, warning


def test_a_release_is_refused_where_git_will_not_say_which_tags_exist(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A silence is not "this project does not tag", and this gate turns on that.

    `is_untagged` holds a project with no tags to nothing, which is right for a
    repository that answered and was free passage for one that did not: the
    same empty set came back from a `git tag --list` that failed, so the one
    gate guarding a gap nothing can repair afterwards skipped itself with
    nothing said (`PL-ZPDM`).

    The untagged warning is deliberately not what prints. It asserts a specific
    fact - v0.2.5 carries no tag - which is exactly what has not been
    established here, and sends the operator to push a tag that may exist.
    """
    root = _release_repo(tmp_path, git=False)

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 1

    printed = capsys.readouterr().out
    assert "Cannot tell whether v0.2.5 is tagged" in printed
    assert "shipped and carries no tag" not in printed
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text()


def test_a_release_proceeds_once_the_previous_one_is_tagged(tmp_path: Path) -> None:
    root = _release_repo(tmp_path, "v0.2.5")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0
    assert 'version = "0.2.6"' in (root / "pyproject.toml").read_text()


def test_a_cut_does_not_rename_the_files_it_stamps(tmp_path: Path) -> None:
    """`milestone:` is a field write like `pr:`, and renamed for the same reason.

    A release stamps a whole batch in one commit, so one drifted name among
    them put a rename nobody asked for into the commit a release tag points at
    (`PL-LBR6`). `done.md` is the shape: a file whose name its title no longer
    generates.
    """
    root = _release_repo(tmp_path, "v0.2.5")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0

    stamped = root / "items" / "done.md"
    assert sorted(path.name for path in (root / "items").glob("*.md")) == [
        "PL-TR4N-cut-the-release.md",
        "done.md",
    ]
    assert "milestone: v0.2.6" in stamped.read_text(encoding="utf-8")


def test_a_dry_run_warns_about_the_missing_tag_and_still_shows_the_notes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Withholding the preview would not make the tag appear."""
    root = _release_repo(tmp_path, "v0.2.3")

    assert main(["release", "0.2.6", "--dry-run", "--items", str(root / "items")]) == 0
    output = capsys.readouterr().out
    assert "carries no tag" in output
    assert "PL-D1D1" in output


def test_a_project_that_has_never_tagged_is_not_refused(tmp_path: Path) -> None:
    root = _release_repo(tmp_path)

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0


def test_a_cut_from_a_store_at_the_repository_root_refuses_on_who_holds_the_train(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The one decline `_holdings` does not make for itself (`PL-1WV7`).

    A store git addresses as the empty prefix cannot be asked who holds the
    release train, and `_holdings` passes that prefix straight to the read. So
    `cmd_release` keeps its own decline when it takes the shared read, and the
    guard refuses on the reason rather than cutting on a read that never asked.
    """
    root = tmp_path / "repo"
    root.mkdir()
    (root / "done.md").write_text(DONE, encoding="utf-8")
    (root / "pyproject.toml").write_text('[project]\nversion = "0.2.5"\n', encoding="utf-8")
    for command in (
        ["git", "-c", "init.defaultBranch=main", "init", "-q"],
        ["git", "config", "user.email", "t@example.com"],
        ["git", "config", "user.name", "T"],
        ["git", "add", "-A"],
        ["git", "commit", "-qm", "base"],
        ["git", "tag", "v0.2.5"],
    ):
        subprocess.run(command, cwd=root, check=True, capture_output=True)
    _hold_the_train(root, store="")

    assert main(["release", "0.2.6", "--items", str(root)]) == 1

    printed = capsys.readouterr().out
    assert (
        "Cannot check whether another session is already cutting: "
        "the store is not below the repository root."
    ) in printed
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text(encoding="utf-8")


def test_a_release_the_default_branch_already_holds_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-66FP: two sessions cut v0.3.7, and no guard could see the second one.

    A release carries no item id, so a read of item ids alone is blind to
    it. What the default branch already holds is the
    part of that which is certain, and this is the command proving it is read
    from git as git actually spells it.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True, capture_output=True)
    notes = root / "docs" / "releases"
    notes.mkdir(parents=True)
    (notes / "v0.2.6.md").write_text("## v0.2.6\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", "Release v0.2.6"], cwd=root, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "checkout", "-q", TRAIN_BRANCH], cwd=root, check=True, capture_output=True
    )

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 1
    output = capsys.readouterr().out
    assert "v0.2.6 is already released on" in output
    assert "docs/releases/v0.2.6.md is on it" in output
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text()


def test_a_base_already_bumped_to_the_version_refuses_it_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The version field catches a release landed without notes this can read."""
    root = _release_repo(tmp_path, "v0.2.5")

    assert main(["release", "0.2.5", "--items", str(root / "items")]) == 1
    assert "its pyproject.toml already reads 0.2.5" in capsys.readouterr().out


def test_a_dry_run_says_the_release_is_already_out_and_still_shows_the_notes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Withholding the preview would not un-ship what already shipped."""
    root = _release_repo(tmp_path, "v0.2.5")

    assert main(["release", "0.2.5", "--dry-run", "--items", str(root / "items")]) == 0
    output = capsys.readouterr().out
    assert "is already released on" in output
    assert "PL-D1D1" in output


def test_a_version_the_default_branch_has_not_seen_is_cut_as_before(tmp_path: Path) -> None:
    root = _release_repo(tmp_path, "v0.2.5")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0
    assert (root / "docs" / "releases" / "v0.2.6.md").is_file()


@pytest.mark.parametrize("dry_run", [False, True], ids=["cut", "dry-run"])
def test_a_version_the_roadmap_reserves_is_refused_on_the_cut_path(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], dry_run: bool
) -> None:
    """PL-Z85N: the digest withheld a reserved number and the cut path cut it.

    `release_offer` answered only for the digest, so a session asked to cut
    0.6.0, or reading the withheld number as the next one, was not stopped -
    and a dry run exited 0 printing a command that filed a release item under
    it. The dry run is refused too: a wrong number, not a state to review.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")
    flags = ["--dry-run"] if dry_run else []

    assert main(["release", "0.3.0", *flags, "--items", str(root / "items")]) == 1

    out = capsys.readouterr().out
    assert 'Cannot cut v0.3.0: the roadmap gives 0.3.0 to "the foundation"' in out
    assert "## v0.3.0" not in out
    assert "milestone:" not in (root / "items" / "done.md").read_text(encoding="utf-8")
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text(encoding="utf-8")
    assert not (root / "docs" / "releases").exists()


def test_the_reservation_is_asked_without_git(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The roadmap is read from the tree, so `--no-git` skips the git guards, not this one."""
    root = _release_repo(tmp_path, git=False)
    (root / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")

    assert main(["release", "0.3.0", "--no-git", "--items", str(root / "items")]) == 1
    assert 'the roadmap gives 0.3.0 to "the foundation"' in capsys.readouterr().out


def test_a_number_the_roadmap_leaves_free_is_cut_beside_a_reserved_one(tmp_path: Path) -> None:
    """A patch of unrelated finished work is legitimate while a milestone waits ahead."""
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0
    assert (root / "docs" / "releases" / "v0.2.6.md").is_file()


GATE_CLEARED = DONE.replace("PL-D1D1", "PL-B1B1").replace(
    "title: A finished item", "title: The one entry on this gate"
)


@pytest.mark.parametrize("dry_run", [False, True], ids=["cut", "dry-run"])
def test_a_patch_is_refused_while_the_milestone_is_ready_to_release(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], dry_run: bool
) -> None:
    """PL-FLXP: a patch cut while the milestone waited shipped the milestone's work.

    With the gate's one entry done, `wave`'s beat is `release v0.3.0`, and
    the finished items are that release's. v0.6.20 to v0.6.24 were each cut
    as a patch at that point while v0.7.0 waited on its owner's test drive.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")
    (root / "items" / "gate.md").write_text(GATE_CLEARED, encoding="utf-8")
    flags = ["--dry-run"] if dry_run else []

    assert main(["release", "0.2.6", *flags, "--items", str(root / "items")]) == 1

    out = capsys.readouterr().out
    assert 'Cannot cut v0.2.6: the roadmap is ready to release 0.3.0, "the foundation"' in out
    assert "The 2 item(s) finished since 0.2.5 are that release's to ship." in out
    assert "## v0.2.6" not in out
    assert "milestone:" not in (root / "items" / "done.md").read_text(encoding="utf-8")
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text(encoding="utf-8")
    assert not (root / "docs" / "releases").exists()


def _everything_shipped_in(root: Path, version: str) -> None:
    """Stamp every finished item into `version`, with its notes, as a patch cut leaves it."""
    for path in (root / "items").glob("*.md"):
        text = path.read_text(encoding="utf-8")
        if "status: done" in text and "PL-TR4N" not in text:
            stamped = text.replace("status: done\n", f"status: done\nmilestone: v{version}\n")
            path.write_text(stamped, encoding="utf-8")
    notes = root / "docs" / "releases"
    notes.mkdir(parents=True, exist_ok=True)
    (notes / f"v{version}.md").write_text(f"## v{version} - 2026-08-21\n", encoding="utf-8")


def test_a_ready_milestone_is_cut_with_no_item_finished_since_the_last_tag(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-FLXP: a patch cut first left the milestone with `Nothing to release`.

    That answer exited 0, so the milestone could never be cut afterwards. The
    milestone's work went out in the releases before it, and its notes say so.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")
    (root / "items" / "gate.md").write_text(GATE_CLEARED, encoding="utf-8")
    _everything_shipped_in(root, "0.2.5")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0
    advice = capsys.readouterr().out
    assert "Nothing to release: no finished work since 0.2.5." in advice
    assert 'ready to release 0.3.0, "the foundation"' in advice
    assert "`make release VERSION=0.3.0`" in advice

    assert main(["release", "0.3.0", "--items", str(root / "items")]) == 0

    notes = (root / "docs" / "releases" / "v0.3.0.md").read_text(encoding="utf-8")
    assert "No item finished after the release before this one." in notes
    assert not notes_ids(notes)
    assert 'version = "0.3.0"' in (root / "pyproject.toml").read_text(encoding="utf-8")


def test_a_cut_of_no_items_that_stopped_before_its_notes_is_reported_and_finished(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-WWQR`: nothing was stamped, so nothing said that the cut was unfinished.

    `check` and `status` were silent, and running the cut again said "Nothing
    to release" and exited 0 while the release had no notes.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")
    (root / "items" / "gate.md").write_text(GATE_CLEARED, encoding="utf-8")
    _everything_shipped_in(root, "0.2.5")
    where = ("--items", str(root / "items"))

    def stop(version: str) -> str:
        raise _ContainerLost("the container went away")

    # The one call the cut makes between moving the version and writing the notes.
    monkeypatch.setattr(cli, "notes_name", stop)
    with pytest.raises(_ContainerLost):
        main(["release", "0.3.0", *where])
    monkeypatch.undo()
    assert 'version = "0.3.0"' in (root / "pyproject.toml").read_text(encoding="utf-8")
    left = "the project's version is already 0.3.0 and docs/releases/v0.3.0.md was never written"
    capsys.readouterr()

    assert main(["check", *where]) == 1
    assert left in capsys.readouterr().out
    assert main(["status", *where]) == 0
    assert f"Unreleased: a cut of v0.3.0 was interrupted: {left}." in capsys.readouterr().out
    assert main(["release", "0.3.1", *where]) == 1
    refusal = capsys.readouterr().out
    assert "Cutting v0.3.1 on top would leave v0.3.0 with no notes." in refusal
    assert "make release VERSION=0.3.0" in refusal

    assert main(["release", *where]) == 0

    assert f"Resuming an interrupted cut of v0.3.0: {left}." in capsys.readouterr().out
    notes = (root / "docs" / "releases" / "v0.3.0.md").read_text(encoding="utf-8")
    assert "No item finished after the release before this one." in notes
    main(["check", *where])
    assert left not in capsys.readouterr().out


def test_nothing_to_release_stays_the_answer_when_no_milestone_is_ready(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """With the gate open the plan asks for no release, so naming it changes nothing."""
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")
    _everything_shipped_in(root, "0.2.5")

    assert main(["release", "0.3.0", "--items", str(root / "items")]) == 0
    out = capsys.readouterr().out
    assert "Nothing to release: no finished work since 0.2.5." in out
    assert "ready to release" not in out
    assert not (root / "docs" / "releases" / "v0.3.0.md").exists()


def test_a_reserved_version_the_default_branch_has_shipped_is_answered_by_the_base(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A branch behind the base still reads the number as reserved, and is wrong.

    Asked ahead of the base, the reservation told a stale branch the milestone
    was unreleased when the base had released it. What the base holds is the
    certain answer, so it is asked first and the reservation not at all.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True, capture_output=True)
    notes = root / "docs" / "releases"
    notes.mkdir(parents=True)
    (notes / "v0.3.0.md").write_text("## v0.3.0\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", "Release v0.3.0"], cwd=root, check=True, capture_output=True
    )
    subprocess.run(
        ["git", "checkout", "-q", TRAIN_BRANCH], cwd=root, check=True, capture_output=True
    )
    (root / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")

    assert main(["release", "0.3.0", "--items", str(root / "items")]) == 1

    out = capsys.readouterr().out
    assert "v0.3.0 is already released on" in out
    assert "the roadmap gives" not in out


def test_a_roadmap_not_read_whole_refuses_the_cut_rather_than_calling_the_number_free(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A row the parser skipped reserves nothing it can see, so silence is not "free".

    v0.3.0's row lost its bold and it has no section, so the one statement
    reserving it goes unread. The dry run is let through with the warning, as
    it is where the tag list could not be read.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    unbolded = WAVE_ROADMAP.replace("**v0.3.0 — the foundation**", "v0.3.0 — the foundation")
    (root / "ROADMAP.md").write_text(unbolded, encoding="utf-8")

    assert main(["release", "0.3.0", "--items", str(root / "items")]) == 1
    out = capsys.readouterr().out
    assert "Cannot tell whether the roadmap reserves v0.3.0" in out
    assert "timeline step 'v0.3.0 — the foundation' is not bold" in out
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text(encoding="utf-8")

    assert main(["release", "0.3.0", "--dry-run", "--items", str(root / "items")]) == 0
    assert "Cannot tell whether the roadmap reserves v0.3.0" in capsys.readouterr().out


def _side_cut(root: Path, version: str) -> None:
    """A second branch carrying a release nobody has merged, left off the base."""
    base = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    subprocess.run(["git", "checkout", "-qb", "sidecut"], cwd=root, check=True, capture_output=True)
    notes = root / "docs" / "releases"
    notes.mkdir(parents=True, exist_ok=True)
    (notes / f"v{version}.md").write_text(f"## v{version}\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", f"Release v{version}"], cwd=root, check=True, capture_output=True
    )
    subprocess.run(["git", "checkout", "-q", base], cwd=root, check=True, capture_output=True)


def test_a_release_another_branch_is_already_cutting_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-66FP: the half the default branch cannot see, which is the half that raced.

    The v0.3.7 collision was between two *unmerged* cuts, so a check reading
    only the base would have passed both.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    _side_cut(root, "0.2.6")

    assert main(["release", "0.2.6", "--no-fetch", "--items", str(root / "items")]) == 1
    output = capsys.readouterr().out
    assert "A release is already being cut on a branch nothing has merged" in output
    assert "sidecut is cutting v0.2.6" in output
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text()


def test_a_cut_of_a_different_version_is_refused_too(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two concurrent releases under different numbers is the worse case, not the safer one.

    Both stamp `milestone:` onto an overlapping set of items, so whichever
    merges second claims work the first already shipped.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    _side_cut(root, "0.2.6")

    assert main(["release", "0.3.0", "--no-fetch", "--items", str(root / "items")]) == 1
    assert "sidecut is cutting v0.2.6" in capsys.readouterr().out


def test_a_dry_run_names_the_parallel_cut_and_still_shows_the_notes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _release_repo(tmp_path, "v0.2.5")
    _side_cut(root, "0.2.6")

    assert (
        main(["release", "0.2.6", "--no-fetch", "--dry-run", "--items", str(root / "items")]) == 0
    )
    output = capsys.readouterr().out
    assert "already being cut" in output
    assert "PL-D1D1" in output


def test_a_cut_this_checkout_is_carrying_does_not_refuse_it_to_itself(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A session told to yield to itself would stop for nobody."""
    root = _release_repo(tmp_path, "v0.2.5")
    _side_cut(root, "0.2.6")
    subprocess.run(["git", "merge", "-q", "sidecut"], cwd=root, check=True, capture_output=True)

    assert main(["release", "0.3.0", "--no-fetch", "--items", str(root / "items")]) == 0
    assert "already being cut" not in capsys.readouterr().out


def test_a_cut_is_refused_where_the_duplicate_guards_could_not_be_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A git that does not answer must not read as "nobody else is cutting".

    Both guards above look for *evidence* of a parallel cut, so their clean
    answer and their unread answer are the same shape - nothing found. Before
    `PL-Q9Z1` gave the runner a failure channel the two were the same value as
    well, so a silence passed the guard that exists to stop the v0.3.7
    collision (`PL-66FP`). The silence here is real rather than an empty
    string: `answered` is what separates them.
    """
    from docket import vcs

    # No parallel cut exists here: the point is that the guard cannot *tell*,
    # and a real one would be found by the branch above this refusal.
    root = _release_repo(tmp_path, "v0.2.5")
    truthful = vcs._run_git

    def mute_the_notes_listing(args: list[str], where: Path) -> str:
        return vcs.SILENT if "ls-tree" in args else truthful(args, where)

    monkeypatch.setattr(vcs, "_run_git", mute_the_notes_listing)

    assert main(["release", "0.2.6", "--no-fetch", "--items", str(root / "items")]) == 1
    output = capsys.readouterr().out
    assert "Cannot check whether another session is already cutting" in output
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text()


def test_a_release_refreshes_the_refs_before_deciding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PL-66FP: without this, neither release guard is worth asking.

    The session that lost the v0.3.7 race cut from a checkout that did not yet
    hold an item merged eight minutes before the winning release landed, so
    every ref it could read was older than the collision it was in. The item
    assumed the session-start fetch was enough; it was not.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    fetched: list[Path] = []
    monkeypatch.setattr("docket.cli.fetch_remote", _fetch_stub(fetched))

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0
    assert fetched == [root]


def test_no_fetch_is_honored_for_a_caller_that_refreshed_or_cannot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _release_repo(tmp_path, "v0.2.5")
    fetched: list[Path] = []
    monkeypatch.setattr("docket.cli.fetch_remote", _fetch_stub(fetched))

    assert main(["release", "0.2.6", "--no-fetch", "--items", str(root / "items")]) == 0
    assert fetched == []


def test_no_git_skips_the_release_guards_entirely(tmp_path: Path) -> None:
    root = _release_repo(tmp_path, "v0.2.5")
    _side_cut(root, "0.2.6")

    assert main(["release", "0.2.6", "--no-git", "--items", str(root / "items")]) == 0


def test_a_version_file_the_bump_rejects_leaves_the_items_unstamped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-DL1X: a bump the version file rejects strands no stamp.

    Every item was stamped before the version moved, so a version file the
    bump rejects left the store recording a release that never happened - and
    the next run then reported nothing to release, because the work it would
    have shipped claimed to have shipped already.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 1

    assert "no version field to bump" in capsys.readouterr().out
    assert "milestone:" not in (root / "items" / "done.md").read_text(encoding="utf-8")
    assert not (root / "docs" / "releases").exists()


def test_a_missing_version_file_leaves_the_items_unstamped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The other way the bump fails, and the one a project adopting docket meets."""
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "pyproject.toml").unlink()

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 1

    assert "Cannot bump pyproject.toml" in capsys.readouterr().out
    assert "milestone:" not in (root / "items" / "done.md").read_text(encoding="utf-8")


RELEASE_ROADMAP = """# Roadmap

## Versioning decision

| Version | Status | Milestone |
| --- | --- | --- |
| v0.2.5 | Completed / current baseline | The current one. |

## Current baseline: v0.2.5

What it is.
"""


class _ContainerLost(Exception):
    """The container going away part way through a write, as a raisable thing.

    Not `KeyboardInterrupt`, which pytest treats as a signal to abandon the
    whole session rather than as a failure a test can assert on. What the
    tests below need is only that the writes stop part way and the tree is
    left in the state that leaves.
    """


def _interruptible_repo(tmp_path: Path, count: int) -> Path:
    """A release repository holding `count` finished items instead of one."""
    root = _release_repo(tmp_path, "v0.2.5")
    for index in range(count - 1):
        identifier = f"PL-G{index}G{index}"
        (root / "items" / f"done-{index}.md").write_text(
            DONE.replace("PL-D1D1", identifier).replace(
                "title: A finished item", f"title: Another finished item {index}"
            ),
            encoding="utf-8",
        )
    return root


def _interrupt_after(monkeypatch: pytest.MonkeyPatch, written: int) -> None:
    """Stop `cmd_release`'s stamp loop part way through, as a lost container does."""
    real = cli.rewrite_item
    seen = 0

    def stop(*args: object, **kwargs: object) -> Path:
        nonlocal seen
        if seen >= written:
            raise _ContainerLost("the container went away")
        seen += 1
        return real(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(cli, "rewrite_item", stop)


def test_a_cut_interrupted_inside_the_stamp_loop_is_resumed_whole(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-1MKQ: the re-run used to cut a short release under the full one's name.

    The stamps are written a file at a time and the notes after the whole
    loop, so an interruption inside it leaves work stamped for a release that
    does not exist. `unreleased` reads a stamped item as already shipped, so
    the second run saw only the remainder, wrote notes naming it, bumped and
    exited 0 - a 33-item release recorded as 7, which a person caught by
    reading the two counts side by side and no check would have caught at all.
    """
    root = _interruptible_repo(tmp_path, 4)
    _interrupt_after(monkeypatch, 3)

    with pytest.raises(_ContainerLost):
        main(["release", "0.2.6", "--items", str(root / "items")])

    stamped = [
        path
        for path in (root / "items").glob("*.md")
        if "milestone: v0.2.6" in path.read_text(encoding="utf-8")
    ]
    assert len(stamped) == 3
    assert not (root / "docs" / "releases" / "v0.2.6.md").exists()
    assert 'version = "0.2.5"' in (root / "pyproject.toml").read_text(encoding="utf-8")

    monkeypatch.undo()
    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0

    out = capsys.readouterr().out
    assert "Resuming an interrupted cut of v0.2.6: 3 of these 4 item(s)" in out
    assert "4 finished item(s)" in out
    notes = (root / "docs" / "releases" / "v0.2.6.md").read_text(encoding="utf-8")
    assert sorted(notes_ids(notes)) == ["PL-D1D1", "PL-G0G0", "PL-G1G1", "PL-G2G2"]
    assert 'version = "0.2.6"' in (root / "pyproject.toml").read_text(encoding="utf-8")


def test_a_cut_interrupted_after_its_bump_still_writes_the_notes_it_owes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The other side of the loop, and the one that used to have no way forward.

    Every item stamped and the version moved leaves nothing unreleased at all,
    so the re-run reported "Nothing to release" and exited 0 while the release
    it was asked for had no notes. The untagged guard would have refused it
    first, naming the version being finished as one that shipped without a tag.
    """
    root = _interruptible_repo(tmp_path, 3)

    # The one call `cmd_release` makes between `bump.write()` and the notes
    # write, so raising here leaves exactly the state that gap leaves.
    def stop(version: str) -> str:
        raise _ContainerLost("the container went away")

    monkeypatch.setattr(cli, "notes_name", stop)
    with pytest.raises(_ContainerLost):
        main(["release", "0.2.6", "--items", str(root / "items")])
    monkeypatch.undo()

    assert 'version = "0.2.6"' in (root / "pyproject.toml").read_text(encoding="utf-8")
    assert not (root / "docs" / "releases" / "v0.2.6.md").exists()
    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0
    notes = (root / "docs" / "releases" / "v0.2.6.md").read_text(encoding="utf-8")
    assert notes.count("\n- PL-") == 3


def test_a_different_version_is_refused_while_a_cut_is_unfinished(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two numbers over one unfinished cut makes both sets of notes wrong."""
    root = _interruptible_repo(tmp_path, 4)
    _interrupt_after(monkeypatch, 2)
    with pytest.raises(_ContainerLost):
        main(["release", "0.2.6", "--items", str(root / "items")])
    monkeypatch.undo()

    assert main(["release", "0.2.7", "--items", str(root / "items")]) == 1

    out = capsys.readouterr().out
    assert "A cut of v0.2.6 was interrupted" in out
    assert "make release VERSION=0.2.6" in out
    assert not (root / "docs" / "releases" / "v0.2.7.md").exists()


def _cut_stopped_after(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, count: int, stamped: int
) -> Path:
    """A repository whose cut of v0.2.6 stamped `stamped` of `count` items and wrote no notes."""
    root = _interruptible_repo(tmp_path, count)
    _interrupt_after(monkeypatch, stamped)
    with pytest.raises(_ContainerLost):
        main(["release", "0.2.6", "--items", str(root / "items")])
    monkeypatch.undo()
    return root


def test_the_digest_names_an_interrupted_cut_behind_the_releasable_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-1BS2: the digest offered what an unfinished cut had not reached as a release.

    `readiness` leaves the stamps out by contract, so a six-item cut stopped
    after two read `Releasable: 4 finished item(s) since 0.2.5` with an offer
    beside it, and nothing said a cut was half made. The line names the
    version, the notes never written and the command that finishes it.
    """
    root = _cut_stopped_after(tmp_path, monkeypatch, 6, 2)
    capsys.readouterr()

    assert main(["digest", "--items", str(root / "items")]) == 0

    out = capsys.readouterr().out
    assert (
        "Releasable: a cut of v0.2.6 was interrupted: 2 item(s) carry `milestone: v0.2.6` "
        "and docs/releases/v0.2.6.md was never written. Finish it before offering another "
        "- `make release VERSION=0.2.6` cuts all 6."
    ) in out
    assert "4 finished item(s)" not in out
    assert "Offer" not in out


def test_the_digest_names_an_interrupted_cut_that_left_nothing_unstamped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Stopped after its bump, a cut leaves no remainder, and the line used to be absent."""
    root = _interruptible_repo(tmp_path, 3)

    def stop(version: str) -> str:
        raise _ContainerLost("the container went away")

    monkeypatch.setattr(cli, "notes_name", stop)
    with pytest.raises(_ContainerLost):
        main(["release", "0.2.6", "--items", str(root / "items")])
    monkeypatch.undo()
    capsys.readouterr()

    assert main(["digest", "--items", str(root / "items")]) == 0

    out = capsys.readouterr().out
    assert "Releasable: a cut of v0.2.6 was interrupted: 3 item(s) carry" in out
    assert "`make release VERSION=0.2.6` cuts all 3." in out


def test_status_names_an_interrupted_cut_the_way_the_digest_does(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-1BS2: `status` read the same short remainder as `Unreleased:`."""
    root = _cut_stopped_after(tmp_path, monkeypatch, 6, 2)
    capsys.readouterr()

    assert main(["status", "--items", str(root / "items")]) == 0

    out = capsys.readouterr().out
    assert "Unreleased: a cut of v0.2.6 was interrupted: 2 item(s) carry" in out
    assert "`make release VERSION=0.2.6` cuts all 6." in out
    assert "Next version would be" not in out


def test_check_reports_a_release_whose_notes_were_never_written(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The detection half, which holds wherever the resume is not re-run."""
    root = _interruptible_repo(tmp_path, 4)
    (root / "docs" / "releases").mkdir(parents=True)
    (root / "docs" / "releases" / "v0.2.5.md").write_text("## v0.2.5\n", encoding="utf-8")
    _interrupt_after(monkeypatch, 3)
    with pytest.raises(_ContainerLost):
        main(["release", "0.2.6", "--items", str(root / "items")])
    monkeypatch.undo()

    assert main(["check", "--items", str(root / "items"), "--today", "2026-08-24"]) == 1

    out = capsys.readouterr().out
    assert "3 item(s) carry `milestone: v0.2.6`" in out
    assert "docs/releases/v0.2.6.md was never written" in out


def test_check_reports_notes_that_name_work_the_store_does_not_stamp(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The milder inverse, and the same two files disagreeing."""
    root = _release_repo(tmp_path, "v0.2.5")
    notes = root / "docs" / "releases"
    notes.mkdir(parents=True)
    (notes / "v0.2.5.md").write_text("## v0.2.5\n\n- PL-D1D1 A finished item\n", encoding="utf-8")

    assert main(["check", "--items", str(root / "items"), "--today", "2026-08-24"]) == 1
    assert "names 1 item(s) that do not carry `milestone: v0.2.5`" in capsys.readouterr().out


def test_a_cut_release_names_the_roadmap_edits_it_did_not_write(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-8HJ2: the sequence used to end in a test failure nobody had caused."""
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "ROADMAP.md").write_text(RELEASE_ROADMAP, encoding="utf-8")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0
    out = capsys.readouterr().out
    assert "the version table has no row for v0.2.6" in out
    assert "still marked" in out
    assert "still names v0.2.5" in out
    assert "make check" in out
    assert f"  {tag_confirmation('v0.2.6')}" in out, out
    assert "MERGE_COMMIT" not in out


def test_no_command_the_release_prints_carries_a_shell_redirection(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A placeholder a shell eats is worse than no placeholder at all.

    `git tag -a v0.3.1 <merge commit> -m "v0.3.1"` never reached git: a shell
    reads `<merge` as input redirection from a file named `merge`, so zsh answered
    "no such file or directory: merge", which names neither git nor the tag nor
    the thing that is missing. The advisory fires once per release at the moment
    somebody is copying it, and the release cannot be finished until the tag lands
    (`PL-HKF4`).

    Asserted over every indented command line rather than over the one string, so
    a placeholder added to a different instruction is caught too.
    """
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "ROADMAP.md").write_text(RELEASE_ROADMAP, encoding="utf-8")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0

    for line in capsys.readouterr().out.splitlines():
        if line.startswith("  git ") or line.startswith("  make "):
            assert "<" not in line and ">" not in line, line


def test_a_release_whose_roadmap_is_already_written_says_nothing_is_owed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _release_repo(tmp_path, "v0.2.5")
    (root / "ROADMAP.md").write_text(RELEASE_ROADMAP.replace("v0.2.5", "v0.2.6"), encoding="utf-8")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0
    assert "nothing is owed there" in capsys.readouterr().out


def test_a_project_with_no_roadmap_still_gets_the_rest_of_the_hand_off(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The roadmap is this project's convention, not a requirement of the tool."""
    root = _release_repo(tmp_path, "v0.2.5")

    assert main(["release", "0.2.6", "--items", str(root / "items")]) == 0
    out = capsys.readouterr().out
    assert "Stale in" not in out
    assert "refs/tags/v0.2.6" in out


UNTRIAGED = """---
id: PL-V1V1
title: An idea nobody has weighed yet
status: untriaged
added: 2026-08-20
---

**Problem.** The induction curve looks wrong at low flows.
"""


def _triage(tmp_path: Path, *documents: str, config: str = "") -> str:
    store = _store(tmp_path, *documents)
    if config:
        (tmp_path / "docket.toml").write_text(config, encoding="utf-8")
    assert _run("triage", "--items", str(store)) == 0
    return store.name


def test_triage_prints_the_body_and_what_is_still_unset(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A title alone cannot be triaged by someone who was not there."""
    _triage(tmp_path, UNTRIAGED, READY)
    output = capsys.readouterr().out

    assert "PL-V1V1" in output
    assert "induction curve looks wrong" in output
    assert "priority*" in output and "effort*" in output
    assert "**Why it matters.**" in output  # the brief sections still missing


def test_triage_prints_a_brief_line_holding_a_line_separator_as_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A U+2028 ends no line in CommonMark (0.31.2 § 2.1), so the brief is printed as written.

    Cut by `str.splitlines()`, the line was printed as two (`PL-BBYJ`).
    """
    _triage(tmp_path, UNTRIAGED.replace("at low flows.", "at low\u2028flows."), READY)
    output = capsys.readouterr().out

    assert "    **Problem.** The induction curve looks wrong at low\u2028flows.\n" in output


def test_triage_states_the_payoff_rule_before_a_pass_writes_ready(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A rule that fires at `ready` has to be stated where `ready` gets written.

    `triage` is the command whose job is to print the rules the answers must
    satisfy, and a pass that learns about `payoff:` from the refusal instead has
    been told too late (`PL-WYKF`).
    """
    _triage(tmp_path, UNTRIAGED, config="[docket]\npayoff_required_from = 2026-08-01\n")
    output = capsys.readouterr().out

    assert "must carry a `payoff:`" in output
    assert "every item has a consequence" in output


def test_triage_says_nothing_about_a_payoff_where_the_rule_is_off(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _triage(tmp_path, UNTRIAGED)

    assert "payoff" not in capsys.readouterr().out


STUBBED = """---
id: PL-V2V2
title: An idea captured over the format's own headings
status: untriaged
added: 2026-08-20
---

**Problem.** The stub above a real brief, which is how `PL-RWZV` was written.

**Why it matters.**

**Done when.**
"""


def test_triage_reads_the_brief_exactly_as_the_checker_will(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-RWZV`: two readings of one rule, and the README promises there is one.

    `triage` had its own literal-substring test, so it would have called this
    brief complete a moment before `docket check` errored on it - and would
    have demanded a section from an item whose heading merely continued past
    the words. Both now come from `brief_gaps`.
    """
    _triage(tmp_path, STUBBED)
    output = capsys.readouterr().out

    assert "brief has nothing under: **Why it matters.**, **Done when.**" in output
    assert "brief still missing" not in output


def test_triage_names_the_stub_rather_than_reporting_an_empty_section(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One author for the rule, so `triage` and `check` cannot disagree about it."""
    _triage(tmp_path, CAPTURED_OVER_A_TEMPLATE)
    output = capsys.readouterr().out

    assert "the capture template is still above the brief" in output
    assert "brief has nothing under:" not in output


def test_triage_states_the_rules_the_answers_must_satisfy(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The point is the rules being present, not a session recalling them."""
    _triage(
        tmp_path,
        UNTRIAGED,
        READY,
        config=(
            '[docket]\nprotected_paths = ["src/core"]\nverify_required_at_close_from = 2026-08-01\n'
        ),
    )
    output = capsys.readouterr().out

    assert "force P0 or P1" in output
    assert "the top band is P1, holding 1 startable of the 5" in output
    assert "src/core" in output
    assert "written into `tests:` when the item closes" in output


def test_triage_states_the_rules_a_chosen_status_adds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The block is presented as complete, so an enforced rule missing from it misleads.

    `checks.py` errors on an item at `needs-decision` with no `**Decision
    needed.**` section, and the rules block never said so - a session that
    trusted it wrote the edit, ran `make docket` and found out afterwards
    (`PL-F4JS`). The same held for the two `dropped` fields and for
    `blocked-by`.
    """
    _triage(tmp_path, UNTRIAGED, READY)
    output = capsys.readouterr().out

    for status, rule in STATUS_REQUIREMENTS:
        assert rule in output, f"the {status} rule is enforced but not printed"


@pytest.mark.parametrize("status", [status for status, _ in STATUS_REQUIREMENTS])
def test_every_status_rule_the_triage_block_prints_is_one_check_enforces(
    tmp_path: Path, status: str
) -> None:
    """The table is prose; this is what stops it drifting from the checker.

    Printing a rule nobody enforces is the same defect as enforcing one nobody
    prints - both leave a session unable to trust the block - so each entry is
    pinned to a refusal here rather than to the wording of `checks.py`.
    """
    document = f"""---
id: PL-S1S1
title: An item at a status that demands more of it
priority: P2
effort: S
status: {status}
classes: perf
touches: a.py
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""

    assert _run("check", "--items", str(_store(tmp_path, document))) == 1


def test_triage_leaves_a_project_that_declares_no_protected_paths_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _triage(tmp_path, UNTRIAGED)

    assert "non-delegable" not in capsys.readouterr().out


def test_triage_decides_nothing_and_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Priority, effort, classes and feature are judgment and stay with the session."""
    store = _store(tmp_path, UNTRIAGED, positional=True)
    before = (store / "item-0.md").read_text()

    assert _run("triage", "--items", str(store)) == 0

    assert (store / "item-0.md").read_text() == before
    assert "priority: " not in capsys.readouterr().out


WORKFLOW_TOOLS = '[docket]\nworkflow_paths = ["tools"]\n'

CROSSING = """---
id: PL-C1C1
title: A tool and the simulator code it reads disagree
status: untriaged
touches: tools/check.py, src/model.py
added: 2026-08-20
---

**Problem.** The check reads a constant the model renamed.
"""

SIMULATOR_ONLY = """---
id: PL-S3S3
title: The model rounds a concentration too early
status: untriaged
touches: src/model.py
added: 2026-08-20
---

**Problem.** A displayed value loses a significant figure.
"""


def test_triage_marks_a_crossing_item_as_owing_a_generator_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-4NZ7`: keyed on the workflow lane, a capture reaching both halves was never asked.

    `triage.md` asked where an item came from only of one triaged into the
    workflow lane, and an item touching a tool and the simulator is `crossing`.
    The mark keys on the apparatus path instead and names only that path.
    """
    _triage(tmp_path, CROSSING, config=WORKFLOW_TOOLS)
    output = capsys.readouterr().out

    assert (
        "Owes a Generator check, whatever its lane: it touches tools/check.py, under "
        "workflow_paths." in output
    )
    assert output.count("Owes a Generator check") == 1


def test_triage_marks_a_product_defect_as_owing_a_generator_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-K5CX`: keyed on apparatus paths alone, no product defect was asked.

    `PL-R4Y2`'s second sweep found two product heads among 56 product defects,
    none of which triage had asked which fact it misread. A product path owes
    the question unless the work is classed only as new work, and an item with
    no classes is asked, since nothing says it is new work.
    """
    feature = SIMULATOR_ONLY.replace("id: PL-S3S3", "id: PL-S4S4").replace(
        "touches:", "classes: feature\ntouches:"
    )
    _triage(tmp_path, SIMULATOR_ONLY, feature, config=WORKFLOW_TOOLS)
    output = capsys.readouterr().out

    assert (
        "Owes a Generator check: it touches src/model.py, a product path, on work not "
        "classed only as new work." in output
    )
    assert output.count("Owes a Generator check") == 1


def test_triage_says_a_generator_check_waits_on_touches_capture_left_unset(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Silence would read as "not owed" about an item nobody has placed yet."""
    _triage(tmp_path, UNTRIAGED, config=WORKFLOW_TOOLS)

    assert "Generator check: undecided until `touches` is set" in capsys.readouterr().out


def test_triage_does_not_ask_again_where_the_brief_answers_the_generator_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    answered = CROSSING.replace(
        "renamed.\n", "renamed.\n\n**Generator check.** A one-off: the rename was asked for.\n"
    )
    _triage(tmp_path, answered, config=WORKFLOW_TOOLS)
    output = capsys.readouterr().out

    assert "Generator check answered in the brief; it touches tools/check.py." in output
    assert "Owes a Generator check" not in output


def test_triage_asks_no_generator_check_where_no_workflow_paths_are_declared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _triage(tmp_path, UNTRIAGED, CROSSING)

    assert "Generator check" not in capsys.readouterr().out


GENERATOR_CAPTURE = """---
id: PL-G1G1
title: A tool reads a field the store renamed
status: untriaged
added: 2026-08-20
---

**Problem.** The check reads a field the store renamed.
**Why it matters.** Its answer is wrong.
**Done when.** It reads the new name.
"""

TRIAGED = ("--priority", "P2", "--effort", "S", "--classes", "defect", "--status", "ready")


def _set_under_workflow_paths(tmp_path: Path, document: str, *args: str) -> Path:
    """One `set` on the item in `document`, in a store placing `tools/` as apparatus."""
    store = _store(tmp_path, document)
    (tmp_path / "docket.toml").write_text(WORKFLOW_TOOLS, encoding="utf-8")
    assert _run("set", parse_item(document).identifier, *args, "--items", str(store)) == 0
    return store


def test_set_names_the_paths_a_triage_write_leaves_owing_a_generator_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-6WPD`: the write that sets the paths takes the item off the list the mark prints on.

    The capture had no `touches`, so `triage` could only call its check
    undecided, and one `set` wrote the paths and the status together. The line
    names the apparatus path and not the simulator one, as the mark does.
    """
    _set_under_workflow_paths(
        tmp_path, GENERATOR_CAPTURE, "--touches", "tools/check.py, src/model.py", *TRIAGED
    )

    out = capsys.readouterr().out
    assert (
        "PL-G1G1: owes a Generator check, whatever its lane: it touches tools/check.py, "
        "under workflow_paths\n"
    ) in out
    assert "one **Generator check.** line" in out


def test_set_calls_a_generator_check_undecided_where_triage_ends_with_no_touches(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Silence would read as "not owed", and nothing would ask again.

    The first `touches` written afterwards is the write that decides it, so it
    is read as a triage write whatever the status.
    """
    store = _set_under_workflow_paths(tmp_path, GENERATOR_CAPTURE, *TRIAGED)
    assert (
        "PL-G1G1: leaves triage declaring no `touches`, so whether it owes a Generator "
        "check is undecided\n"
    ) in capsys.readouterr().out

    assert _run("set", "PL-G1G1", "--touches", "tools/check.py", "--items", str(store)) == 0
    assert "PL-G1G1: owes a Generator check" in capsys.readouterr().out


def test_set_names_the_product_paths_a_triage_write_leaves_owing_a_generator_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-K5CX`: a product defect leaves triage owing the question, as the mark says."""
    _set_under_workflow_paths(tmp_path, GENERATOR_CAPTURE, "--touches", "src/model.py", *TRIAGED)

    assert (
        "PL-G1G1: owes a Generator check: it touches src/model.py, a product path, on work "
        "not classed only as new work\n"
    ) in capsys.readouterr().out


@pytest.mark.parametrize(
    ("document", "args"),
    [
        (
            GENERATOR_CAPTURE.replace(
                "new name.\n", "new name.\n**Generator check.** A one-off: the rename was asked.\n"
            ),
            ("--touches", "tools/check.py", *TRIAGED),
        ),
        (
            GENERATOR_CAPTURE,
            ("--touches", "src/model.py", *TRIAGED[:4], "--classes", "feature", *TRIAGED[6:]),
        ),
        (
            READY.replace("touches: a.py", "touches: tools/check.py"),
            ("--touches", "tools/check.py, tools/other.py", "--overwrite"),
        ),
        (
            GENERATOR_CAPTURE,
            ("--status", "dropped", "--reason", "a duplicate", "--closed", "2026-08-24"),
        ),
        (
            READY.replace("touches: a.py\n", "").replace(
                "**Done when.** z\n", "**Done when.** z\n**Decision needed.** Which of two.\n"
            ),
            ("--status", "needs-decision"),
        ),
    ],
    ids=[
        "the brief answers it",
        "a product feature",
        "a rewrite after triage",
        "a drop, undecided",
        "triage ended before",
    ],
)
def test_set_says_nothing_of_a_generator_check_where_the_write_leaves_none_to_ask(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], document: str, args: tuple[str, ...]
) -> None:
    """Asked only where a triage write leaves it owed or undecided.

    A rewrite after triage is not asked: 118 of the 169 open triaged items on
    `workflow_paths` carried no answer on 2026-09-30, most triaged before the
    rule, so a start or a close-out rewriting their paths would be told of a
    check nothing asks. Undecided is not said of a drop, whose remedy - writing
    `touches` - is triage's step for an item that will be worked, nor of an item
    triage had already left before this write.
    """
    _set_under_workflow_paths(tmp_path, document, *args)

    assert "Generator check" not in capsys.readouterr().out


def _featured(identifier: str, status: str, **extra: str) -> str:
    """One item carrying a feature, at the status a progress listing has to draw."""
    fields = {
        "id": identifier,
        "title": f"An item that is {status}",
        "priority": "P2",
        "effort": "S",
        "status": status,
        "classes": "perf",
        "feature": "chart-readout",
        "touches": "a.py",
        "added": "2026-08-01",
        **extra,
    }
    front = "".join(f"{key}: {value}\n" for key, value in fields.items())
    return f"---\n{front}---\n\n**Problem.** x\n**Why it matters.** y\n**Done when.** z\n"


def test_feature_draws_a_dropped_entry_distinctly_from_an_open_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Counting the boxes has to reproduce the two figures printed above them.

    `bin/docket feature teachable-case` printed "18/28 done (9 left)" over ten
    empty boxes: the tenth was `dropped`, correctly outside both counts and drawn
    identically to the nine that were open. A reader counting to check the number
    gets the wrong answer and cannot tell which of the two is lying (`PL-VFVW`).
    """
    store = _store(
        tmp_path,
        _featured("PL-D0D0", "done", closed="2026-08-10"),
        _featured("PL-Q0Q0", "ready"),
        _featured("PL-X0X0", "dropped", closed="2026-08-11", reason="superseded"),
    )

    assert _run("feature", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "chart-readout: 1/3 done (1 left)" in output
    assert "[x] PL-D0D0" in output
    assert "[ ] PL-Q0Q0" in output
    assert "[-] PL-X0X0" in output
    # The counts and the marks are now two renderings that agree: one `[x]` for
    # the numerator, one `[ ]` for what is left, three lines for the denominator.
    assert output.count("[x]") == 1
    assert output.count("[ ]") == 1


def test_triage_says_so_when_nothing_is_waiting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _triage(tmp_path, READY)

    assert "Nothing is untriaged." in capsys.readouterr().out


DEBT = """---
id: PL-G1G1
title: A defect in the milestone's own scope
priority: P2
effort: M
status: ready
classes: defect
feature: teachable-case
touches: a.py
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""


def test_gate_splits_the_store_s_open_debt_by_the_feature_it_carries(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Recording Gate 0 by hand was a full pass over 48 items; this is that pass."""
    store = _store(tmp_path, READY, DEBT)

    assert _run("gate", "--feature", "teachable-case", "--items", str(store)) == 0

    output = capsys.readouterr().out
    before, _, after = output.partition("Carrying `teachable-case`")
    assert "PL-B1B1" in before and "PL-G1G1" not in before
    assert "PL-G1G1" in after
    assert "1 M" in after


def test_gate_names_its_split_for_the_feature_and_never_for_the_roadmap_rule(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-RFHH`. `bin/docket wave` prints "cleared by the milestone itself" for
    the roadmap's test - `Required scope` names the id - and this printed the
    same phrase over a feature split that differs from it in both directions,
    so `PL-YVP7` was filed on the wrong one of the two. Each command now names
    the test it ran, and this one says where the other answer is."""
    store = _store(tmp_path, READY, DEBT)

    assert _run("gate", "--feature", "teachable-case", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "milestone itself" not in output
    assert "2 open debt items in the store, split by whether each carries" in output
    assert "bin/docket wave" in output and "Required scope" in output


def test_gate_over_a_store_with_no_debt_does_not_imply_debt_without_the_feature() -> None:
    """The list is every open debt item, so an empty one means the store holds
    none; naming the feature in that message said there was debt without it."""
    from docket.plan import Gate
    from docket.render import format_gate

    printed = format_gate(Gate(feature="teachable-case", inside=[], outside=[]), ("defect",))

    assert printed == "No open debt in the store. Nothing to clear."


def test_gate_writes_nothing_and_reaches_no_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Freezing the list stays a deliberate act; the command removes the typing."""
    store = _store(tmp_path, READY, DEBT)
    before = {path.name: path.read_text() for path in store.glob("*.md")}

    assert _run("gate", "--feature", "teachable-case", "--items", str(store)) == 0

    assert {path.name: path.read_text() for path in store.glob("*.md")} == before
    assert "not decided here" in capsys.readouterr().out


def _lanes_gate_listed(printed: str) -> dict[str, str]:
    """Each id `docket gate` printed, against the lane heading it sits under."""
    listed: dict[str, str] = {}
    lane = ""
    for line in printed.splitlines():
        # regex: these two read lines of the command's printed report, a lane
        # heading and an item line, whose fields only their spacing separates.
        if heading := re.match(r"  (\w+) - \d+ \(", line):
            lane = heading.group(1)
        # regex: an item line of the printed report, as the comment above says.
        elif item := re.match(r"    P\d \S+ (PL-\w+) ", line):
            listed[item.group(1)] = lane
    return listed


def test_gate_reports_lanes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`PL-M26Q`. The lane split is what decides how a gate is worked - whether
    it divides into two sessions' worth, and how evenly - and freezing Gate 1
    took a script importing `docket.model` to get it. Each group now carries
    its lane counts beside its sizes and lists its items lane by lane, and the
    lane is the one `docket next` reads: what `gate` lists under a lane is what
    `next` offers in it, and what it lists under neither is what `next` sets
    aside by name."""
    store = _laned_store(tmp_path)
    # Declaring no `touches`, and carrying the feature, so the fourth lane and
    # the second group are read too.
    (store / "PL-N0WH-x.md").write_text(
        "---\nid: PL-N0WH\ntitle: Item PL-N0WH\npriority: P2\neffort: M\nstatus: ready\n"
        "classes: perf\nfeature: halted-step\nadded: 2026-08-01\n---\n\n"
        "**Problem.** P\n**Why it matters.** W\n**Done when.** D\n",
        encoding="utf-8",
    )

    assert _run("gate", "--feature", "halted-step", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert (
        "Not carrying `halted-step` - 3 (3 S; 1 product, 1 workflow, 1 crossing, 0 unplaced):"
        in out
    )
    assert "Carrying `halted-step` - 1 (1 M; 0 product, 0 workflow, 0 crossing, 1 unplaced):" in out
    listed = _lanes_gate_listed(out)
    assert listed == {
        "PL-PR0D": "product",
        "PL-W0RK": "workflow",
        "PL-B0TH": "crossing",
        "PL-N0WH": "unplaced",
    }

    for lane in ("product", "workflow"):
        assert _run("next", lane, "--items", str(store)) == 0
        answer = capsys.readouterr().out
        offered = answer.partition("Set aside")[0]
        assert {i for i in listed if i in offered} == {i for i, at in listed.items() if at == lane}
        assert "reaching both halves (1): PL-B0TH." in answer
        assert "declaring no `touches` (1): PL-N0WH." in answer


def test_gate_says_why_it_prints_no_lanes_where_no_boundary_is_declared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fail closed, as `Item.lane` does, and say so. Without `workflow_paths`
    every item reads `unplaced`, which printed would say the store's items
    declare no `touches` - and a split left out silently reads as one the
    command never makes."""
    store = _store(tmp_path, READY, DEBT)

    assert _run("gate", "--feature", "teachable-case", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert "No lane split: no `workflow_paths` are declared" in out
    assert "unplaced" not in out
    assert "Carrying `teachable-case` - 1 (1 M):" in out


FROZEN_ROADMAP = """# Plan

## v0.6.0 - the layout

### Debt gate: the frozen list

- PL-PR0D (S) A debt entry, which the debt lists print
- PL-F3TR (M) A feature entry the gate deferred
- PL-XD0N (S) A docs entry still on the list
"""


def test_gate_prints_each_open_frozen_entry_the_debt_lists_leave_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-JV5Q` and `PL-QWF8`. A frozen entry stays one whatever its classes
    become, and the next freeze carries it, but `gate` listed open debt alone:
    Gate 2's `PL-5B1N` and `PL-B396` were reclassed after the freeze, so Gate
    3's freeze would have dropped both, and no command printed either's lane.
    The last frozen list's open entries that are not debt are a third group,
    laned as the other two are, with the ones its gate deferred marked by the
    field that defers them - and an entry the debt lists already print, or an
    item the list does not hold, is not repeated there."""
    store = _laned_store(tmp_path)
    (store.parent / "ROADMAP.md").write_text(FROZEN_ROADMAP, encoding="utf-8")
    for ident, fields in (
        (
            "PL-F3TR",
            "effort: M\nclasses: feature\ntouches: src/app/chart.py\n"
            "deferred-from: v0.6.0 - deferred on beat 3's terms\n",
        ),
        ("PL-XD0N", "effort: S\nclasses: docs\ntouches: tools/doc_check.py\n"),
        ("PL-N0TL", "effort: S\nclasses: feature\ntouches: src/app/chart.py\n"),
    ):
        (store / f"{ident}-x.md").write_text(
            f"---\nid: {ident}\ntitle: Item {ident}\npriority: P2\nstatus: ready\n{fields}"
            "added: 2026-08-01\n---\n\n**Problem.** P\n**Why it matters.** W\n**Done when.** D\n",
            encoding="utf-8",
        )

    assert _run("gate", "--items", str(store)) == 0
    out = capsys.readouterr().out

    _, _, frozen = out.partition("Open on v0.6.0's frozen list and not debt - 2 (1 M, 1 S; ")
    assert frozen.startswith("1 product, 1 workflow, 0 crossing, 0 unplaced):")
    assert _lanes_gate_listed(frozen) == {"PL-F3TR": "product", "PL-XD0N": "workflow"}
    assert "PL-F3TR Item PL-F3TR (deferred from v0.6.0, feature)" in frozen
    assert "PL-XD0N Item PL-XD0N (docs)" in frozen
    assert "PL-PR0D" in out.partition(frozen)[0] and "PL-PR0D" not in frozen
    assert "PL-N0TL" not in out
    assert "so the next freeze" in out and "carries the last group with the debt" in out


def test_gate_with_no_open_debt_still_prints_the_frozen_entries_a_freeze_carries(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An empty debt list said "Nothing to clear" and stopped, which is the
    freeze dropping a non-debt deferral by another route."""
    feature = READY.replace("classes: perf", "classes: feature").replace("PL-B1B1", "PL-F3TR")
    store = _store(tmp_path, feature)
    (tmp_path / "ROADMAP.md").write_text(FROZEN_ROADMAP, encoding="utf-8")

    assert _run("gate", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert out.startswith("No open debt in the store.\n")
    assert "Nothing to clear" not in out
    assert "Open on v0.6.0's frozen list and not debt - 1 (" in out and "PL-F3TR" in out


def _branched_repo(tmp_path: Path, store: str = "items") -> Path:
    """A repository whose second branch carries an item `main` has never seen.

    Real git, for the same reason `_release_repo` uses it: the injected-runner
    tests assert the filtering, and only a real checkout proves the commands
    are spelled in a way git accepts.

    `store` places the queue under the root, one level down by default and two
    for `PL-P757`, whose symptom only appears where the two differ.
    """
    root = tmp_path / "repo"
    (root / store).mkdir(parents=True)
    (root / store / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))
    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        subprocess.run(["git", "config", name, value], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "checkout", "-qb", "abandoned"], cwd=root, check=True, capture_output=True
    )
    (root / store / "PL-K7QX-lost.md").write_text(
        READY.replace("PL-B1B1", "PL-K7QX").replace("A ready item", "A lost thought")
    )
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "capture"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True, capture_output=True)
    return root


def test_stranded_finds_an_item_that_exists_only_on_a_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _branched_repo(tmp_path)

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert "PL-K7QX  A lost thought" in out
    assert "only on: abandoned" in out
    assert "git checkout abandoned -- items/PL-K7QX-lost.md" in out


@pytest.mark.parametrize(
    ("forge", "said", "recovered"),
    [
        (
            "echo abandoned 1199",
            "carried: pull request #1199 is open on abandoned; wait for it to merge rather than "
            "recovering a copy, which would be a second add of the same file",
            False,
        ),
        ("echo elsewhere 1200", "", True),
        ("", "Whether a pull request is open on these branches was not asked here", True),
    ],
)
def test_stranded_hands_an_item_a_pull_request_carries_the_pull_request_not_a_checkout(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], forge: str, said: str, recovered: bool
) -> None:
    """PL-MTHC: where a pull request carries the item, the recovery `stranded` gave is a second add.

    `PL-8ZGY` was copied off the branch `#1199` was open on, and the merge that
    brought `#1199` in kept the copy whole, dropping the corrections it had
    landed. A forge naming the branch withholds the `git checkout`; one naming
    another branch leaves it; and a forge nobody asked leaves it with a line
    saying the question went unasked, rather than reading as "none is open".
    """
    root = _branched_repo(tmp_path)
    if forge:
        _forge(root, forge)

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert "only on: abandoned" in out
    assert said in out
    assert ("git checkout abandoned -- items/PL-K7QX-lost.md" in out) is recovered
    assert ("was not asked here" in out) is not bool(forge)


def test_stranded_says_the_forge_went_unasked_above_the_checkout_it_qualifies(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-X3NY`: the caveat sits above the `git checkout`, as the stale-base one does.

    Beneath the list it reached a reader who had already been handed the
    command it exists to qualify - the order `format_stranded` refuses for an
    unrefreshed base, for the same reason.
    """
    root = _branched_repo(tmp_path)

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert out.index("was not asked here") < out.index("recover: git checkout abandoned")


def test_settings_are_read_from_the_repository_root_not_the_store_s_parent(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-P757's third symptom, and the quietest of the three.

    `_load` resolves settings from the project that owns the store, so that
    `--items` pointed at another project's queue is not answered under this
    project's policy. Taking the store's parent for that project's root made
    the rule true only one level down: `--items docs/items` looked for
    `docket.toml` in `docs/`, found none, and ran on the package defaults -
    so `check` judged this repository's own queue against a vocabulary,
    a band limit and a path partition nobody wrote.

    `known_classes` is the observable end of it: declared, it replaces the
    derived vocabulary entirely, so a class that is only in the file is
    accepted when the file was read and an error when it was not.
    """
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    (root / "docket.toml").write_text('[docket]\nknown_classes = ["weather"]\n', encoding="utf-8")
    store = root / "docs" / "items"
    store.mkdir(parents=True)
    forecast = READY.replace("PL-B1B1", "PL-0001").replace("classes: perf", "classes: weather")
    (store / _filename(forecast)).write_text(forecast, encoding="utf-8")

    assert _run("check", "--items", str(store)) == 0

    assert "weather" not in capsys.readouterr().out, "the declared vocabulary was read"


def test_stranded_reads_a_store_two_levels_down(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-P757's second symptom, from the same wrong root.

    `git ls-tree` run from a subdirectory prints paths relative to *that*
    directory, while `<rev>:<path>` is always resolved from the repository
    root. With the root taken as `docs/`, the listing said
    `items/PL-K7QX-lost.md` and the `show` for it found nothing - so every
    finding printed as `(title unreadable)`, and the recovery line handed over
    a path that checks out nothing from the root it would be pasted at.
    """
    root = _branched_repo(tmp_path, store="docs/items")

    assert main(["--items", str(root / "docs" / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert "PL-K7QX  A lost thought" in out
    assert "(title unreadable)" not in out
    assert "git checkout abandoned -- docs/items/PL-K7QX-lost.md" in out


def test_stranded_reports_nothing_when_every_branch_has_landed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _branched_repo(tmp_path)
    subprocess.run(["git", "merge", "-q", "abandoned"], cwd=root, check=True, capture_output=True)

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    assert "No item exists only on a branch" in capsys.readouterr().out


def test_stranded_states_both_halves_of_its_predicate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The store half is part of the claim, so the sentence carries it (`PL-Z6M3`).

    An item this checkout's store holds is never reported, so that a session
    is not told about its own capture - which also silences the session that
    has just recovered a stranded item while the default branch still lacks
    it. Checked out on the branch that carries it, `PL-K7QX` is in the store
    and absent from `main`: the answer is empty, and says what it is empty of.
    """
    root = _branched_repo(tmp_path)
    subprocess.run(
        ["git", "checkout", "-q", "abandoned"], cwd=root, check=True, capture_output=True
    )
    # The premise, read from git rather than assumed: the store holds the item
    # and the default branch does not.
    on_main = subprocess.run(
        ["git", "ls-tree", "--name-only", "main", "items/"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "PL-K7QX" not in on_main
    assert (root / "items" / "PL-K7QX-lost.md").is_file()

    assert main(["--items", str(root / "items"), "stranded", "--no-fetch"]) == 0

    out = capsys.readouterr().out
    assert "No item exists only on a branch and outside this checkout's store" in out
    assert "not listed even where the default branch lacks it" in out
    assert "No item exists only on a branch," not in out, "the one-part claim is gone"

    # The finding case names both halves too, from a checkout whose store lacks it.
    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True, capture_output=True)

    assert main(["--items", str(root / "items"), "stranded", "--no-fetch"]) == 0

    out = capsys.readouterr().out
    assert "1 item exists only on a branch and outside this checkout's store" in out
    assert "no item missing from both the default branch and this checkout's store" in out


def test_stranded_refreshes_the_base_before_deciding_anything_is_lost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-39B7: the finding is a claim about what the base does not hold.

    Read against a base eight minutes old, an item merged in those eight
    minutes reads as existing only on a branch - and the recovery this command
    prints then overwrites the merged copy with the older one, which is what
    was run on 2026-09-05 (`PL-KBFN`).
    """
    root = _branched_repo(tmp_path)
    fetched: list[Path] = []
    monkeypatch.setattr("docket.cli.fetch_remote", _fetch_stub(fetched))

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    assert fetched == [root]
    assert "Nothing refreshed the refs" not in capsys.readouterr().out


def test_stranded_says_so_when_told_not_to_refresh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A checkout with no network still gets an answer, and is told what it rests on.

    The repository has a remote, because a checkout without one has nothing a
    fetch could refresh and the caveat stays silent there (`PL-XBV4`).
    """
    root = _branched_repo(tmp_path)
    subprocess.run(
        ["git", "remote", "add", "origin", str(root)], cwd=root, check=True, capture_output=True
    )
    fetched: list[Path] = []
    monkeypatch.setattr("docket.cli.fetch_remote", _fetch_stub(fetched))

    assert main(["--items", str(root / "items"), "stranded", "--no-fetch"]) == 0

    out = capsys.readouterr().out
    assert fetched == []
    assert "Nothing refreshed the refs for this answer (`--no-fetch`)" in out
    # Above the recovery command, not under it: a reader who has reached the
    # `git checkout` has already made the decision the caveat informs.
    assert out.index("Nothing refreshed") < out.index("git checkout abandoned")


def _pushed_after_merge_repo(tmp_path: Path) -> Path:
    """A repository in the geometry that loses a commit, built with real git.

    The sequence is the one observed on `#284`: a branch commits its work, the
    pull request squash-merges that head, and the session then pushes one more
    commit to the same branch. Nothing merges a merged pull request a second
    time, so the last commit lands nowhere - and it touches no item file, which
    is what made it invisible to every check this project ran (`PL-3D2M`).

    Real git rather than the injected runner, for the reason `_branched_repo`
    gives: the rules are asserted in `test_vcs.py`, and only a checkout proves
    the commands are spelled in a way git accepts.
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    (root / "items" / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "base")

    git("checkout", "-qb", "claude/pl-k7qx-do-the-thing")
    (root / "work.py").write_text("the change the pull request took\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: the work the pull request took")

    git("checkout", "-q", "main")
    git("merge", "-q", "--squash", "claude/pl-k7qx-do-the-thing")
    git("commit", "-qm", "PL-K7QX: the work the pull request took (#1)")

    git("checkout", "-q", "claude/pl-k7qx-do-the-thing")
    (root / "rule.md").write_text("the behavior change the owner asked for\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: the rule pushed after the merge")
    git("checkout", "-q", "main")
    return root


def test_stranded_reports_a_commit_pushed_after_its_pull_request_merged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _pushed_after_merge_repo(tmp_path)

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert "claude/pl-k7qx-do-the-thing  (1 file of its work already landed)" in out
    assert "PL-K7QX: the rule pushed after the merge" in out
    assert "    rule.md" in out
    # The commit is replayed rather than its file checked out, which would
    # overwrite whatever the base has changed in that file since (`PL-GHHW`).
    pushed = subprocess.run(
        ["git", "rev-parse", "claude/pl-k7qx-do-the-thing"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    assert f"recover: git cherry-pick {pushed[:9]}\n" in out
    assert "git checkout claude/pl-k7qx-do-the-thing" not in out
    # The commit the pull request did take is not offered for recovery.
    assert "work.py" not in out


@pytest.mark.parametrize(
    ("forge", "carried"),
    [("echo claude/pl-k7qx-do-the-thing 1302", True), ("", False)],
    ids=["open-on-it", "unasked"],
)
def test_stranded_names_the_pull_request_carrying_a_commit_pushed_after_a_merge(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], forge: str, carried: bool
) -> None:
    """`PL-X3NY`: a second pull request on the branch merges what the first one left.

    By file content alone, a branch that carried on under a new pull request
    after its first merged reads exactly as work left behind, and the
    cherry-pick it was handed would land the commits a second time.
    """
    root = _pushed_after_merge_repo(tmp_path)
    if forge:
        _forge(root, forge)

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert "PL-K7QX: the rule pushed after the merge" in out
    carries = (
        "carried: pull request #1302 is open on claude/pl-k7qx-do-the-thing; "
        "it merges these commits, so nothing is left behind"
    )
    assert (carries in out) is carried
    assert ("recover: git cherry-pick" in out) is not carried
    assert ("was not asked here" in out) is not carried
    # The list is judged by file content too, so it names the exact check rather
    # than claiming nothing else reports such a commit (`PL-CZR6`).
    assert (
        "These were judged by file content, which can miss such a commit or name one whose "
        "change landed: `python3 tools/left_behind_check.py --all` is the exact answer"
    ) in out


def test_stranded_is_silent_when_the_merge_took_the_commit_and_merged_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The shape that made this check fire falsely on its first live run.

    A branch commits, the base moves on to edit the same file, and the squash
    merge writes the combined text. The branch's copy of that file then matches
    nothing the base has ever held, so a content comparison calls it work left
    behind - while the base is in fact *ahead* of the branch. Observed on
    `origin/claude/snapshot-run-history-copy-dw6djz` carrying the v0.3.8
    release commit, squash-merged as `#312` while `#311` edited the same
    `ROADMAP.md` prose (`PL-JHJ3`).

    Real git, because the confusion is entirely in what a squash against a
    moved base writes, and an injected runner cannot produce that.
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    (root / "items" / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))
    (root / "NOTES.md").write_text("first line\n")

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "base")

    git("checkout", "-qb", "claude/pl-k7qx-release")
    (root / "NOTES.md").write_text("first line\nthe branch's own paragraph\n")
    (root / "shipped.md").write_text("what the branch shipped\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: the release commit")

    # The base moves on, editing the same file, and the squash writes the
    # combined text - so the branch's copy of NOTES.md is on no tree the base
    # has held, while every line of it is.
    git("checkout", "-q", "main")
    (root / "NOTES.md").write_text("first line\nan edit that landed first\n")
    git("add", "-A")
    git("commit", "-qm", "PL-0TH3: an edit that landed first (#1)")
    (root / "NOTES.md").write_text(
        "first line\nan edit that landed first\nthe branch's own paragraph\n"
    )
    (root / "shipped.md").write_text("what the branch shipped\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: the release commit (#2)")

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert "No branch carries work its own pull request left behind" in out
    assert "claude/pl-k7qx-release" not in out


def test_stranded_leaves_a_branch_whose_work_is_all_unlanded_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An ordinary live branch, which must not read as work left behind."""
    root = _branched_repo(tmp_path)

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    assert "No branch carries work its own pull request left behind" in capsys.readouterr().out


def test_the_left_behind_clear_line_names_the_exact_check(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-CZR6`: the all-clear says it was judged by file content, and where the exact answer is.

    The geometry is one `vcs.orphaned` is silent on by design. The branch's
    work squash-merges against a base that edited another line of the same
    file, so the base never holds a whole commit of the branch; a commit pushed
    afterwards is then merged by nothing and reported by nothing here. The
    closing line used to state that as a clean result, while
    `tools/left_behind_check.py`, reading the head the pull request froze,
    names the commit.

    Real git, because the silence is in what a squash against a moved base
    writes, and an injected runner cannot produce that.
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    (root / "items" / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))
    (root / "F.txt").write_text("one\ntwo\nthree\n")

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "base")

    git("checkout", "-qb", "claude/pl-k7qx-do-the-thing")
    (root / "F.txt").write_text("ONE\ntwo\nthree\n")
    git("commit", "-qam", "PL-K7QX: the work the pull request took")

    git("checkout", "-q", "main")
    (root / "F.txt").write_text("one\ntwo\nTHREE\n")
    git("commit", "-qam", "PL-0TH3: another line of the same file (#1)")
    git("merge", "-q", "--squash", "claude/pl-k7qx-do-the-thing")
    git("commit", "-qm", "PL-K7QX: the work the pull request took (#2)")

    git("checkout", "-q", "claude/pl-k7qx-do-the-thing")
    (root / "H.txt").write_text("the change pushed after the merge\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: pushed after the merge")
    git("checkout", "-q", "main")

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert (
        "No branch carries work its own pull request left behind, judged by file content "
        "across the 1 unmerged branch ref read.\n"
        "File content can miss a commit pushed after the merge: "
        "`python3 tools/left_behind_check.py --all` is the exact answer, comparing each "
        "branch on origin with the head its merged pull request froze, and it wins where "
        "the two disagree.\n"
    ) in out


def _repo_with_items(root: Path) -> Callable[..., None]:
    """A repository at `root` holding one item, and a `git` that runs in it."""
    (root / "items").mkdir(parents=True)
    (root / "items" / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "base")
    return git


def test_stranded_names_a_ref_whose_fork_point_a_shallow_clone_lacks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-WDQN`: the left-behind half counts a ref it could not read as read, and names it.

    A depth-1 clone holds a branch's tip without the commit it forked from, so
    no merge base resolves and `vcs.orphaned` puts the ref in `unreadable`. Its
    all-clear still counted it, "across the 1 unmerged branch ref read", over
    the one ref it never read. Real git, because the missing fork point is a
    property of the clone.
    """
    origin = tmp_path / "origin"
    git = _repo_with_items(origin)
    git("checkout", "-qb", "claude/old-work")
    (origin / "work.py").write_text("work on the branch\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: work on the branch")
    git("checkout", "-q", "main")
    for number in range(4):
        (origin / f"f{number}").write_text(f"main {number}\n")
        git("add", "-A")
        git("commit", "-qm", f"main {number}")
    work = tmp_path / "work"
    subprocess.run(
        ["git", "clone", "-q", "--depth=1", "--no-single-branch", origin.as_uri(), str(work)],
        check=True,
        capture_output=True,
    )

    assert main(["--items", str(work / "items"), "stranded", "--no-fetch"]) == 0

    out = capsys.readouterr().out
    assert "across the 1 unmerged branch ref read" not in out
    assert "judged by file content across the 0 unmerged branch refs read." in out
    assert (
        "1 unmerged branch ref could not be compared with the default branch on the history "
        "this checkout holds, so it is not among the refs read and what its commits carry is "
        "unknown:\n"
        "  origin/claude/old-work\n"
        "This clone is shallow: `git fetch --unshallow origin` brings the history in, and "
        "`bin/docket stranded` then reads it.\n"
    ) in out + "\n"


def test_stranded_hands_no_fetch_to_a_ref_a_full_clone_cannot_compare(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A full clone's ref with no fork point shares no history with the base; no fetch helps.

    An orphan branch stands in for a rewritten one: either way git finds no
    merge base in a checkout that holds every commit, and the deepening advice
    `branch_state` once gave a rewritten clone did nothing there (`PL-WDQN`).
    """
    root = tmp_path / "repo"
    git = _repo_with_items(root)
    git("checkout", "-q", "--orphan", "claude/unrelated")
    (root / "other.py").write_text("an unrelated root\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: an unrelated root")
    git("checkout", "-q", "main")

    assert main(["--items", str(root / "items"), "stranded", "--no-fetch"]) == 0

    out = capsys.readouterr().out
    assert "  claude/unrelated\n" in out
    assert (
        "This clone is not shallow, so it shares no history git can find with the default "
        "branch, as a rewritten or unrelated history does, and no fetch lets it be read."
    ) in out
    assert "--unshallow" not in out


def _queue_repo(tmp_path: Path) -> tuple[Path, Callable[..., None]]:
    """An empty repository whose store sits where `--items` puts the root.

    `--items <root>/items` makes the store's parent the repository root, which
    is the convention every fixture above follows and what both halves of this
    command read the queue at.
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    return root, git


def _edited_on_a_branch_repo(tmp_path: Path) -> Path:
    """An item `main` holds, with a section of it on `claude/pl-0001-a-fourth-instance` alone."""
    root, git = _queue_repo(tmp_path)
    item = root / "items" / "PL-0001-on-main.md"
    item.write_text(READY.replace("PL-B1B1", "PL-0001"))
    git("add", "-A")
    git("commit", "-qm", "PL-0001: file the item")

    git("checkout", "-qb", "claude/pl-0001-a-fourth-instance")
    item.write_text(item.read_text() + "\n**Found again.** A fourth instance, unreported.\n")
    git("add", "-A")
    git("commit", "-qm", "PL-0001: record the fourth instance")
    git("checkout", "-q", "main")
    return root


def test_stranded_hands_a_diff_for_an_item_edited_only_on_a_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-KSCW`: the item is on `main` and a section of it is on a branch alone.

    A `git checkout` is the wrong recovery here and the whole reason the two
    findings print separately: the base holds a copy of its own, so restoring
    the branch's over it discards whatever landed since.
    """
    root = _edited_on_a_branch_repo(tmp_path)

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert "1 item the default branch holds, edited only on a branch" in out
    assert "PL-0001  A ready item" in out
    assert "edited on: claude/pl-0001-a-fourth-instance" in out
    assert (
        "read: git diff main:items/PL-0001-on-main.md "
        "claude/pl-0001-a-fourth-instance:items/PL-0001-on-main.md"
    ) in out
    # The recovery a reader must never be handed for a file the base holds.
    assert "git checkout" not in out


@pytest.mark.parametrize(
    ("forge", "carried", "unasked"),
    [
        ("echo claude/pl-0001-a-fourth-instance 1300", True, False),
        ("echo elsewhere 1301", False, False),
        ("", False, True),
    ],
    ids=["open-on-it", "open-elsewhere", "unasked"],
)
def test_stranded_hands_an_edit_a_pull_request_carries_the_pull_request_not_a_diff(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], forge: str, carried: bool, unasked: bool
) -> None:
    """`PL-X3NY`: an edit on a branch with a pull request open is in flight, not left behind.

    The diff `PL-KSCW` hands an edit invites carrying it across by hand, which
    for work a pull request is about to merge is a second edit of the same
    lines. The forge's answer that splits the items above splits these too: a
    forge naming another branch leaves the diff, and one nobody asked is said
    above the list rather than read as "none is open".
    """
    root = _edited_on_a_branch_repo(tmp_path)
    if forge:
        _forge(root, forge)

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert "edited on: claude/pl-0001-a-fourth-instance" in out
    carries = (
        "carried: pull request #1300 is open on claude/pl-0001-a-fourth-instance; "
        "the edit arrives when it merges"
    )
    assert (carries in out) is carried
    assert ("read: git diff main:items/PL-0001-on-main.md" in out) is not carried
    # The note explaining the diff goes with it.
    assert ("A diff rather than a recovery command" in out) is not carried
    assert ("was not asked here" in out) is unasked


def test_stranded_does_not_offer_to_restore_a_copy_the_base_has_closed_since(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-MBTZ`, in the geometry that produced it, built with real git.

    A release branch's work squash-merged; the branch then wrote an item file
    of its own, and `main` closed that item by another route - so the branch's
    `untriaged` copy is a blob `main` has never held, and the two-dot diff
    `_superseded` reads sees the older `status:` line as an *addition* and
    calls the path outstanding. The recovery printed for it was a `git
    checkout` replacing `main`'s `done` copy with the branch's untriaged one,
    discarding the `closed:` and `pr:` the closure recorded (`PL-KBFN`,
    `PL-39B7`).
    """
    root, git = _queue_repo(tmp_path)
    (root / "items" / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))
    git("add", "-A")
    git("commit", "-qm", "base")

    git("checkout", "-qb", "claude/pl-k7qx-cut-the-release")
    (root / "work.py").write_text("the change the pull request took\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: the work the pull request took")

    git("checkout", "-q", "main")
    git("merge", "-q", "--squash", "claude/pl-k7qx-cut-the-release")
    git("commit", "-qm", "PL-K7QX: the work the pull request took (#1)")

    # The branch files the release-tag item after its own merge, so its blob is
    # one `main` has never held; `main` files and closes a copy of its own.
    tag = root / "items" / "PL-K7QX-tag-the-release.md"
    filed = READY.replace("PL-B1B1", "PL-K7QX").replace("status: ready", "status: untriaged")
    git("checkout", "-q", "claude/pl-k7qx-cut-the-release")
    tag.write_text(filed)
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: file the tag item")

    git("checkout", "-q", "main")
    tag.write_text(filed.replace("status: untriaged", "status: done\nclosed: 2026-09-13\npr: 549"))
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: tag the release (#2)")

    assert main(["--items", str(root / "items"), "stranded"]) == 0

    out = capsys.readouterr().out
    assert "No branch carries work its own pull request left behind" in out
    assert "PL-K7QX-tag-the-release.md" not in out
    assert "git checkout" not in out


def test_stranded_says_so_when_it_was_told_not_to_ask_git(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Silence would read as a clean answer; it is an unasked question."""
    assert _run("stranded", "--items", str(_store(tmp_path, READY))) == 0

    assert "branch detection is off" in capsys.readouterr().out


# The name a web harness gives a branch: built from the opening prompt, so it
# carries no item id and cannot be renamed afterwards.
BRANCH = "roadmap-release-write-failure-nhsjwo"


def _flight_repo(
    tmp_path: Path,
    subject: str,
    wrote: str = "src/scratch.txt",
    store: str = "items",
    when: str = "2026-08-20T12:00:00+00:00",
) -> Path:
    """A repository whose one live branch is named the way the harness names one.

    Real git, for the reason `_branched_repo` uses it: the injected-runner
    tests in `test_vcs.py` assert the rules, and only a real checkout proves
    that `--source`, `%cI`, `--name-only` and the merge-base guard are spelled
    in a way git accepts. The commit dates are fixed so the reported age is too.

    `wrote` is the file the branch's commit changes, which is what says whether
    that commit was implementing the item its subject leads with or only
    recording something into the queue. It defaults outside the store, because
    a commit that reaches past the queue is what every test here but one means
    by a branch mid-item. A commit modelled as implementing records a `Claim:`
    trailer for each id its subject leads with, as `bin/docket claim` would
    have; one modelled as a capture records none, and since `PL-CH3Z` a leading
    id alone claims nothing.

    `store` is where the queue sits under the root, and defaults to the one
    level down every other test here happened to use - which is why `PL-P757`
    went unseen for as long as it did. The nested form is this project's own.

    `when` dates both commits, so a test can place the branch's last commit
    minutes before the instant it reads the age at (`PL-3QM9`).
    """
    root = tmp_path / "repo"
    (root / store).mkdir(parents=True)
    (root / store / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))
    dated = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}

    def git(*args: str, env: dict[str, str] | None = None) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=env)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "base", env=dated)
    git("checkout", "-qb", BRANCH)
    written = root / wrote
    written.parent.mkdir(parents=True, exist_ok=True)
    written.write_text("work in progress\n")
    git("add", "-A")
    ids = () if written.is_relative_to(root / store) else leading_ids(subject)
    trailers = "\n".join(f"Claim: {key} {BRANCH}" for key in ids)
    git("commit", "-qm", f"{subject}\n\n{trailers}" if trailers else subject, env=dated)
    git("checkout", "-q", "main")
    return root


def test_flight_finds_work_on_a_branch_whose_name_carries_no_id(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The case the command exists for: a harness-named branch, mid-item."""
    root = _flight_repo(tmp_path, "PL-K7QX Do the thing")

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "flight"]) == 0

    out = capsys.readouterr().out
    assert "PL-K7QX  roadmap-release-write-failure-nhsjwo" in out
    assert "last commit 3 days ago" in out


def test_a_branch_committed_an_hour_ago_is_not_reported_a_day_old(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-3QM9 as it was observed: a commit at 23:34, read at 00:29.

    Subtracting calendar dates counted the midnight between them, so a session
    that had committed under an hour before read "last commit 1 day ago" - the
    direction that reads a live session as abandoned work.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing", when="2026-09-20T23:34:46+00:00")
    argv = ["--items", str(root / "items"), "--now", "2026-09-21T00:29:00+00:00", "flight"]

    assert main([*argv, "--no-remote"]) == 0

    row = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("PL-0001"))
    assert row.endswith("last commit 54 minutes ago")
    assert "day" not in row


def _forge(root: Path, command: str) -> None:
    """Point the repository's `open_pull_requests_command` at `command`."""
    (root / "docket.toml").write_text(f"[docket]\nopen_pull_requests_command = '{command}'\n")


def test_a_branch_minutes_old_carries_its_pull_request_rather_than_a_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-7TVT: in its first hour an age cannot tell a live session from an ended one.

    PR #757 sat green for 25 minutes after its session was archived, and every
    row said only how old the branch was, under a closing line telling the
    reader the age was what separated the two. The pull request is the fact
    that separates part of it, so the row carries it, and the closing line
    says what an age cannot say instead of what to conclude from one.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing", when="2026-09-22T10:00:00+00:00")
    _forge(root, f'printf "{BRANCH} 757\\n"')

    argv = ["--items", str(root / "items"), "--now", "2026-09-22T10:07:30+00:00", "flight"]
    assert main(argv) == 0

    out = capsys.readouterr().out
    row = next(line for line in out.splitlines() if line.startswith("PL-0001"))
    assert "last commit 7 minutes ago" in row
    assert row.endswith("pull request #757 open")
    assert "A branch outlives its session, so no row here says anybody is still on it" in out
    assert "the work is written and waits on review" in out
    assert "the age is what separates them" not in out
    assert "do not start" not in out


def test_a_forge_that_answered_with_nothing_open_says_so_on_the_row(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """ "None open" and "could not look" are opposite answers, and each row says which."""
    root = _flight_repo(tmp_path, "PL-0001 Do the thing", when="2026-09-22T10:00:00+00:00")
    _forge(root, "true")
    argv = ["--items", str(root / "items"), "--now", "2026-09-22T10:07:30+00:00", "flight"]

    assert main(argv) == 0
    answered = capsys.readouterr().out
    _forge(root, "false")
    assert main(argv) == 0
    unanswered = capsys.readouterr().out

    assert next(line for line in answered.splitlines() if line.startswith("PL-0001")).endswith(
        "no pull request open"
    )
    assert "could not be read here" not in answered
    assert next(line for line in unanswered.splitlines() if line.startswith("PL-0001")).endswith(
        "last commit 7 minutes ago"
    )
    assert "pull request open" not in unanswered
    assert "Whether a pull request is open for any of them could not be read here" in unanswered


def test_flight_moves_a_branch_that_closed_its_item_into_the_settled_rows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-Q664`'s rows, end to end, read from the holds since `PL-N162`.

    The close-out releases the branch's claim, so the row it keeps in flight
    is the disposition the same status move made; a pull request open on the
    branch puts it back among the live rows, waiting on review.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing", when="2026-09-22T10:00:00+00:00")
    closed = READY.replace("PL-B1B1", "PL-0001").replace("status: ready", "status: done")
    _commit_on(
        root,
        BRANCH,
        {"items/PL-0001-on-main.md": closed},
        "PL-0001 Close it out",
        "2026-09-22T11:00:00+00:00",
    )
    argv = ["--items", str(root / "items"), "--now", "2026-09-22T12:00:00+00:00", "flight"]

    _forge(root, "true")
    assert main(argv) == 0
    settled = capsys.readouterr().out
    _forge(root, f'printf "{BRANCH} 812\\n"')
    assert main(argv) == 0
    reviewing = capsys.readouterr().out

    assert "No branch is carrying an item anybody is still working." in settled
    assert (
        "On 1 branch every item it carries is already closed, and no pull request is open for it"
        in settled
    )
    assert f"  {BRANCH}  PL-0001  last commit 1 hour ago" in settled
    assert "already closed" not in reviewing
    row = next(line for line in reviewing.splitlines() if line.startswith("PL-0001"))
    assert row.endswith("pull request #812 open")


def test_now_without_an_offset_is_refused_rather_than_guessed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An age is a subtraction, and a reference meaning two instants is PL-3QM9 again."""
    with pytest.raises(SystemExit):
        main(["--items", str(tmp_path), "--now", "2026-09-21T00:29:00", "flight"])
    assert "carries no UTC offset" in capsys.readouterr().err


def test_flight_ignores_a_branch_that_only_wrote_to_the_queue(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Against real git: a commit that records no claim claims nothing, whatever its subject.

    A capture leads with the id it files and writes only the queue, and
    `_flight_repo` models it without a `Claim:` trailer, as a session filing
    one would have committed it. Once the old rule read its subject where the
    tree predated the record; `PL-CH3Z` deleted that, so only the trailer is
    asked (queue item PL-X3WZ).
    """
    root = _flight_repo(tmp_path, "PL-K7QX Do the thing", wrote="items/PL-K7QX-a-note.md")

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "flight"]) == 0

    assert "PL-K7QX" not in capsys.readouterr().out


def test_files_in_flight_lists_both_names_of_a_rename(tmp_path: Path) -> None:
    """Against real git: a branch that moves a file has changed the path it left.

    git prints a rename as its new name alone, so the observed half of
    `concurrent` told a session working in the old path that no branch had
    touched it (`PL-KR69`). The fakes in `test_vcs.py` answer whatever they are
    asked, so only a real checkout shows which names git prints.
    """
    root = tmp_path / "repo"
    (root / "src").mkdir(parents=True)
    (root / "src" / "moved.py").write_text("VALUE = 1\n")

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "base")
    git("checkout", "-qb", BRANCH)
    (root / "tools").mkdir()
    git("mv", "src/moved.py", "tools/moved.py")
    git("commit", "-qm", "PL-K7QX move it")
    git("checkout", "-q", "main")
    report = vcs.FlightReport(branches=(vcs.Branch(name=BRANCH, item_id="PL-K7QX"),), base="main")

    files = vcs.files_in_flight(root, report)

    assert [entry.paths for entry in files.branches] == [("src/moved.py", "tools/moved.py")]


def test_a_nested_store_reads_the_same_in_flight_answer_as_the_default(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """PL-P757: `--items docs/items` is this project's own layout, and it read wrong.

    The root was derived as the store's *parent*, which is the root only where
    the store sits one level below it - the layout every other test in this
    file happens to use. Two levels down it resolved to `docs/`, so the queue
    prefix became `items/` where git prints `docs/items/...`, nothing matched,
    and a commit whose whole diff is inside the queue came back as work. Exit
    zero, and the mark is indistinguishable from a real one.

    The two invocations below differ in nothing but how the root is found: the
    default `items_dir` is already `docs/items`, so they are asking about the
    same store and their answers have to be the same string.
    """
    root = _flight_repo(
        tmp_path, "PL-K7QX Do the thing", wrote="docs/items/PL-K7QX-a-note.md", store="docs/items"
    )
    # The two runs name a missing config by two spellings of one path, relative
    # to where each ran; given one, neither names it.
    _own_settings(root)

    assert main(["--items", str(root / "docs" / "items"), "--today", "2026-08-23", "flight"]) == 0
    pointed = capsys.readouterr().out
    monkeypatch.chdir(root)
    assert main(["--today", "2026-08-23", "flight"]) == 0
    found = capsys.readouterr().out

    assert "PL-K7QX" not in found, "the reading that was already right, pinned"
    assert pointed == found


def test_show_marks_an_item_a_branch_has_in_flight(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-5KR2: the guard against two sessions doing one item reaches `show`.

    `plan.recommend` excludes in-flight ids, so a session that arrived through
    `next` is covered. One handed an item by name never calls `next`, and
    `triage`, `check` and `show` all said nothing - so the path where a person
    chose the work was the path with no check.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing")

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"IN FLIGHT on {BRANCH}" in out
    # What the branch holds, not that somebody holds it: a branch outlives its
    # session, so the line may not presume one (`PL-7TVT`).
    assert "live claim, made 2026-08-20 12:00 UTC; last commit 3 days ago" in out
    assert "That branch has claimed PL-0001, so starting it here would redo its work." in out
    assert "does not say anybody is still on it" in out
    assert "do not start" not in out
    assert "PL-0001" in out.splitlines()[0]


def test_show_does_not_tell_a_session_to_stop_working_its_own_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The false alarm the precedence read removes.

    Re-reading the item you are implementing is the commonest reason to run
    `show` twice, and the answer was "do not start it again" - a warning about
    the reader's own work, printed at the moment a session is most likely to
    look and least able to act on it.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing")
    subprocess.run(["git", "checkout", "-q", BRANCH], cwd=root, check=True, capture_output=True)

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"IN FLIGHT on this branch ({BRANCH})" in out
    assert "do not start" not in out


def test_show_reads_a_branch_ahead_of_its_tracking_ref_as_this_session(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The case a name comparison gets wrong, against real refs.

    `git log --source` credits a commit two refs reach to one of them, and
    which one is not the command-line order - so a branch one merge ahead of
    its own tracking ref has its claim reported under `origin/...` and a check
    on the branch *name* concludes somebody else is holding it. That is a
    session told to stand down from its own work, which is the failure the
    containment test exists to prevent.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing")
    remote = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, capture_output=True)

    # Dated inside the claim's lease: an undated commit takes the wall clock,
    # and a gap longer than the term would break the chain it renews.
    dated = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-21T12:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-21T12:00:00+00:00",
    }

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=dated)

    git("remote", "add", "origin", str(remote))
    git("push", "-q", "origin", "main", BRANCH)
    git("checkout", "-q", BRANCH)
    (root / "items" / "later.txt").write_text("unpushed\n")
    git("add", "-A")
    git("commit", "-qm", "carry on without pushing")

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert "IN FLIGHT on this branch" in out
    assert "do not start" not in out


def test_show_says_which_branch_holds_an_item_two_are_carrying(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-YHD3: the second session is told it is the second, from real refs.

    Real git rather than an injected runner, because what is being proved here
    is that two branches claiming one item produce one order git can actually
    be asked for - `Holdings.order`, on `(%aI, hash)` - against a checkout
    whose HEAD is the later of the two. The second commit records its claim
    in a `Claim:` trailer naming its branch, as `bin/docket claim` writes one.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing")
    later = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-21T09:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-21T09:00:00+00:00",
    }

    def git(*args: str, env: dict[str, str] | None = None) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=env)

    git("checkout", "-qb", "claude/pl-0001-second", "main")
    (root / "src").mkdir()
    (root / "src" / "second.txt").write_text("the other session\n")
    git("add", "-A")
    message = "PL-0001 Do the thing as well\n\nClaim: PL-0001 claude/pl-0001-second"
    git("commit", "-qm", message, env=later)

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert "PL-0001 is claimed on 2 branches" in out
    assert "which session yields" in out
    assert f"holds it  {BRANCH}" in out
    assert "yields    claude/pl-0001-second (this branch)" in out
    assert "This branch yields" in out
    assert "made 2026-08-20 12:00 UTC" in out
    assert "made 2026-08-21 09:00 UTC" in out


def test_triage_names_an_item_already_in_flight(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-PRHN: two sessions triaged one pair of items and collided at merge.

    Triage is the more exposed entry point rather than the less. `show` guards
    the path where a session has *chosen* an item; triage is what a session
    runs straight off a digest that reports the untriaged count and nothing
    about who is holding those items. The branch is named, not merely the fact
    of one, because the reader has to be able to tell another session's work
    from its own without leaving the output.
    """
    root = _flight_repo(tmp_path, "PL-V1V1 Triage it")
    (root / "items" / "PL-V1V1-untriaged.md").write_text(UNTRIAGED, encoding="utf-8")

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "triage"]) == 0

    out = capsys.readouterr().out
    assert f"IN FLIGHT on {BRANCH} - triaging it here as well collides at merge." in out
    # Reported, not withheld: the mark is bounded by what has been pushed, so
    # it advises and the item stays answerable underneath it.
    assert "induction curve looks wrong" in out


def test_triage_names_the_refs_that_bound_its_in_flight_answer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unmarked item means "no ref proved it", never "no ref carries it".

    Silence about a ref the checkout could not read presents a partial reading
    as a complete one - which is the collapse that makes the mark trusted in
    exactly the case it is least entitled to be.
    """
    root = _flight_repo(tmp_path, "PL-K7QX Do the thing")
    for args in (
        ["checkout", "-q", "--orphan", "unrelated"],
        ["commit", "-qm", "PL-V1V1 Triage it"],
    ):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True, capture_output=True)
    (root / "items" / "PL-V1V1-untriaged.md").write_text(UNTRIAGED, encoding="utf-8")

    assert main(["--items", str(root / "items"), "triage"]) == 0

    out = capsys.readouterr().out
    assert "1 ref could not be compared with main" in out
    assert "`bin/docket flight` names it." in out
    assert "IN FLIGHT" not in out


def test_triage_names_an_item_whose_file_a_branch_has_already_edited(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-N1JK: two sessions triaged one pair of items and collided at merge.

    The mark above this one cannot fire for a triage pass. A pass that fills in
    fields writes nothing outside the queue and records no claim - so the two
    sessions each
    fetched, each ran `show`, and each were told correctly that nothing was in
    flight. Against real git rather than an injected runner, because what is
    being proved here is that `--name-only` names the item file in a shape the
    walk parses into an id.
    """
    root = _flight_repo(tmp_path, "PL-V1V1 Triage it", wrote="items/PL-V1V1-untriaged.md")
    (root / "items" / "PL-V1V1-untriaged.md").write_text(UNTRIAGED, encoding="utf-8")

    assert main(["--items", str(root / "items"), "triage"]) == 0

    out = capsys.readouterr().out
    assert f"Its file is already edited on {BRANCH}." in out
    assert "a second resolution of the same file, so skip it." in out
    # The weaker mark, worded as the weaker mark: `IN FLIGHT` means work is on
    # a branch, and reading a capture commit as work is what PL-X3WZ removed.
    assert "IN FLIGHT" not in out
    assert "induction curve looks wrong" in out


def test_show_names_the_branch_that_has_already_edited_the_item_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Naming an item reaches `show` and nothing else, so the warning lives here.

    It has to say the opposite of what `IN FLIGHT` says about starting: the
    item is startable, and one file of it will need resolving.
    """
    root = _flight_repo(tmp_path, "PL-0001 Capture a note", wrote="items/PL-0001-on-main.md")

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"Its file is already edited on {BRANCH} (last commit 3 days ago)." in out
    assert "PL-0001 is startable" in out
    assert "IN FLIGHT" not in out


@pytest.mark.parametrize(
    ("status", "extra"),
    [("done", "\nclosed: 2026-08-21"), ("blocked", "")],
    ids=["done", "blocked"],
)
def test_show_calls_an_edited_item_startable_only_when_its_status_allows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], status: str, extra: str
) -> None:
    """The edit says nothing about the item's status, so the line may not either (`PL-9F8B`).

    `PL-6T44` (`done`) and `PL-MB2W` (`blocked`) were both called startable,
    from the command a session runs to learn about one item. The collision
    is still true of either, so the warning stays; the invitation goes.
    """
    root = _flight_repo(tmp_path, "PL-0001 Capture a note", wrote="items/PL-0001-on-main.md")
    # The default branch moves the item on after the branch forked, as a
    # closure or a block lands while somebody's edit to its file sits unmerged.
    (root / "items" / "PL-0001-on-main.md").write_text(
        READY.replace("PL-B1B1", "PL-0001")
        .replace("status: ready", f"status: {status}")
        .replace("added: 2026-08-01", f"added: 2026-08-01{extra}")
    )
    dated = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-21T12:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-21T12:00:00+00:00",
    }
    subprocess.run(
        ["git", "commit", "-qam", f"PL-0001 {status}"],
        cwd=root,
        check=True,
        capture_output=True,
        env=dated,
    )

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert out.splitlines()[1].endswith(f"· {status}"), "the premise: show read the status"
    assert f"Its file is already edited on {BRANCH} (last commit 3 days ago)." in out
    assert "a second edit to the same file collides" in out
    assert "startable" not in out


#: A second branch writing `PL-0001`'s file, named the way the harness names one
#: so that it lists ahead of `BRANCH`: the order `PL-1X2C`'s pair was read in.
OWN = "claude/second-promotion-k2v7qd"


def _carry(root: Path, name: str, *, new: bool = True) -> None:
    """Check `name` out and commit a valid edit to `PL-0001`'s file on it, leaving it checked out.

    Cut from `main` when `new`, so it edits the file independently of `BRANCH`,
    as the two promotions of `PL-B8MK` did (`PL-1X2C`). The file is written
    whole, since `_flight_repo`'s branch leaves it holding no item at all and
    `show` reads the store from whichever branch is checked out.
    """
    dated = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-22T12:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-22T12:00:00+00:00",
    }

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=dated)

    git("checkout", "-q", *(("-b", name, "main") if new else (name,)))
    item = root / "items" / "PL-0001-on-main.md"
    item.write_text(READY.replace("PL-B1B1", "PL-0001") + "\nPromoted here too.\n")
    git("commit", "-qam", "PL-0001 Promote it")


def test_the_carrier_line_names_the_other_branch_not_the_readers_own(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-1X2C: run on the second of two branches editing one item file, `show` named its own.

    The reader knows what its own branch wrote; the branch it will collide with
    is the one it cannot see, and that was the one left out.
    """
    root = _flight_repo(tmp_path, "PL-0001 Capture a note", wrote="items/PL-0001-on-main.md")
    _carry(root, OWN)

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"Its file is already edited on {BRANCH} (last commit 3 days ago)." in out
    assert f"edited on {OWN}" not in out
    assert "PL-0001 is startable" in out


def test_the_carrier_line_names_every_other_branch_that_edited_the_item(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every other carrier is a collision, so naming the first alone hid the rest (`PL-1X2C`)."""
    root = _flight_repo(tmp_path, "PL-0001 Capture a note", wrote="items/PL-0001-on-main.md")
    _carry(root, "claude/third-promotion-m4r8wt")
    _carry(root, OWN)

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"Its file is already edited on {BRANCH} (last commit 3 days ago)." in out
    assert "Its file is already edited on claude/third-promotion-m4r8wt (" in out
    assert f"edited on {OWN}" not in out
    assert out.count("Not work in flight") == 1


def test_the_carrier_line_is_silent_where_the_only_carrier_is_the_readers_own(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The only branch that edited the file is the reader's, with nothing to tell it (`PL-1X2C`)."""
    root = _flight_repo(tmp_path, "PL-0001 Capture a note", wrote="items/PL-0001-on-main.md")
    _carry(root, BRANCH, new=False)

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert out.splitlines()[0].startswith("PL-0001"), "the premise: show read the item"
    assert "already edited" not in out
    assert "collides at merge" not in out


def test_show_names_a_round_that_retitled_the_item_file_as_editing_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Against real git: a design round that retitles its item still marks the file edited.

    A title edit renames the file, and git reads a light one as a rename. Asked
    with `--no-renames`, as every read of which paths a change touched is, git
    lists both names, sorted, so where the new title sorts first the path the
    walk keeps for the item is the one the branch deleted. Handed that path,
    `_superseded` sees removals only - an edit the base already holds - and the
    mark vanishes with nothing to say so; `_editing` finds the tip's copy by id
    instead. A new title sorting after the old passes either way, so the order
    is the point of the case (`PL-J16N`).
    """
    root = tmp_path / "repo"
    old, new = "items/PL-0001-on-main.md", "items/PL-0001-a-narrower-title.md"
    deciding = READY.replace("PL-B1B1", "PL-0001").replace(
        "status: ready", "status: needs-decision"
    )
    (root / "items").mkdir(parents=True)
    (root / old).write_text(deciding + "**Decision needed.** Which of two?\n", encoding="utf-8")
    dated = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-20T12:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-20T12:00:00+00:00",
    }

    def git(*args: str) -> str:
        done = subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True, env=dated
        )
        return done.stdout

    git("-c", "init.defaultBranch=main", "init", "-q")
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "base")
    git("checkout", "-qb", BRANCH)
    git("mv", old, new)
    retitled = (root / new).read_text(encoding="utf-8")
    (root / new).write_text(
        retitled.replace("title: A ready item", "title: A narrower title")
        + "**Recommendation:** the first.\n",
        encoding="utf-8",
    )
    git("add", "-A")
    git("commit", "-qm", "PL-0001: narrow the question and recommend an answer")
    git("checkout", "-q", "main")
    # The premise, read from git rather than assumed. A heavier edit is a
    # rewrite, listed as a deletion and an addition whatever is asked, and the
    # case would then pass without ever meeting a rename.
    assert git("diff", "--name-status", "-M", f"main...{BRANCH}").startswith("R")
    assert git("diff", "--name-only", "--no-renames", f"main...{BRANCH}").split() == [new, old]

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"Its file is already edited on {BRANCH} (last commit 3 days ago)." in out
    assert "IN FLIGHT" not in out


def test_show_prefers_the_in_flight_mark_to_the_file_edit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One item, one answer. A closure writes the item and the code together.

    Closing the item in the branch's own copy releases the branch's claim, and
    the status it moved is then what holds the item: a disposition, which is
    the mark printed (`PL-N162`).
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing")
    dated = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-21T12:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-21T12:00:00+00:00",
    }
    subprocess.run(["git", "checkout", "-q", BRANCH], cwd=root, check=True, capture_output=True)
    (root / "items" / "PL-0001-on-main.md").write_text(
        READY.replace("PL-B1B1", "PL-0001").replace("status: ready", "status: done"),
        encoding="utf-8",
    )
    for args in (["add", "-A"], ["commit", "-qm", "PL-0001 Close it out"]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=dated)
    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True, capture_output=True)

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"STATUS HELD on {BRANCH}" in out
    assert "live status disposition, moved to `done` 2026-08-21 12:00 UTC" in out
    assert "Its file is already edited" not in out


def test_next_still_offers_an_item_whose_file_a_branch_has_only_edited(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-X3WZ intact, which is the half this change must not break.

    Capturing a finding before a session ends is mandatory, so an item whose
    file a live branch has touched is the ordinary case rather than the rare
    one. Ranking on that would withhold startable items from every session, for
    as long as the branch went unmerged - which for a branch nobody merges is
    forever.
    """
    root = _flight_repo(tmp_path, "PL-0001 Capture a note", wrote="items/PL-0001-on-main.md")

    assert main(["--items", str(root / "items"), "next"]) == 0

    assert "PL-0001" in capsys.readouterr().out


def test_next_withholds_a_recurrence_cluster_on_an_item_already_in_flight(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The offer is to promote, and an item on a branch has no position left to move.

    `plan.recurring` holds the rule; this holds the wiring, which is the half a
    unit test cannot reach. Both call sites - here and the session-start digest -
    have to hand the flight ids over, and one left unwired ships the defect with
    every plan-level test still green (`PL-CJ5R`).

    Asserted inside the block rather than over the whole output, because `next`
    names an in-flight id on its own line by design: "excluded, already in
    flight" is the ranking working, and only this block's copy is the offer
    nobody can take.
    """
    root = _flight_repo(
        tmp_path,
        "PL-0002 Fix the thing three sessions have filed",
        when="2026-09-20T12:00:00+00:00",
    )
    filings = "recurrences: 2026-09-18 PL-8888, 2026-09-19 PL-BBBB, 2026-09-20 PL-CCCC"
    for identifier in ("PL-0002", "PL-0003"):
        body = READY.replace("PL-B1B1", identifier).replace("added:", f"{filings}\nadded:")
        (root / "items" / f"{identifier}-clustered.md").write_text(body, encoding="utf-8")

    assert main(["--items", str(root / "items"), "--today", "2026-09-21", "next"]) == 0

    out = capsys.readouterr().out
    offered = out.split("Filed more than once, and never promoted for it:")[1]
    offered = offered.split("Not ranked above")[0]
    assert "PL-0003" in offered
    assert "PL-0002" not in offered


def test_show_leaves_an_item_no_branch_carries_out_of_flight(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The mark is a claim about this id, not about the branch existing."""
    root = _flight_repo(tmp_path, "PL-K7QX Do the thing")
    ran = ["--items", str(root / "items"), "--today", "2026-08-23"]

    # Inside the lease, so the other branch is live: read at the wall clock it
    # lapsed, nothing was in flight, and the absence below proved nothing.
    assert main([*ran, "flight"]) == 0
    assert "PL-K7QX" in capsys.readouterr().out
    assert main([*ran, "show", "PL-0001"]) == 0

    assert "IN FLIGHT" not in capsys.readouterr().out


def _commit_on(root: Path, branch: str, files: dict[str, str], subject: str, when: str) -> None:
    """One dated commit writing `files` on `branch`, which is made from `main` where it is new.

    The checkout is left on `main`, where the `show`s below read from unless
    they check out the holding branch first.
    """
    dated = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    if subprocess.run(["git", "checkout", "-q", branch], cwd=root, capture_output=True).returncode:
        subprocess.run(
            ["git", "checkout", "-qb", branch, "main"], cwd=root, check=True, capture_output=True
        )
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    for args in (["add", "-A"], ["commit", "-qm", subject], ["checkout", "-q", "main"]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=dated)


def test_show_names_a_branch_holding_an_item_only_by_moving_its_status(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-N162`'s review: a triage pass readying an item holds it, and `show` said nothing.

    The refuter's repro: one queue-only commit takes the item from `untriaged`
    to `ready`. `next` stops offering it, as a status disposition, and `show`
    printed no mark at all, since the old precedence read had no carrier for
    it and the file-edit line skips held items. It is named now, with its kind
    and state, and worded as a decision about the item rather than as work.
    """
    root = _flight_repo(tmp_path, "Tidy up")
    _commit_on(
        root,
        "main",
        {"items/PL-V1V1-untriaged.md": UNTRIAGED},
        "PL-V1V1: capture",
        "2026-08-20T12:00:00+00:00",
    )
    triage = "claude/triage-pass-q2w3e4"
    _commit_on(
        root,
        triage,
        {"items/PL-V1V1-untriaged.md": UNTRIAGED.replace("status: untriaged", "status: ready")},
        "PL-V1V1: triage",
        "2026-08-21T09:00:00+00:00",
    )
    ran = ["--items", str(root / "items"), "--today", "2026-08-23"]

    assert main([*ran, "show", "PL-V1V1"]) == 0

    out = capsys.readouterr().out
    assert f"STATUS HELD on {triage}" in out
    assert "live status disposition, moved to `ready` 2026-08-21 09:00 UTC" in out
    assert "a triage or grooming pass, or a close-out" in out
    assert "which is a decision about the item, not somebody working it" in out
    assert "IN FLIGHT" not in out
    assert "Its file is already edited" not in out


def test_show_names_a_branch_holding_an_item_only_by_its_name(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-TZ3R`'s hold, which nothing claims: named as the branch's name, and live."""
    root = _flight_repo(tmp_path, "Tidy up")
    named = "claude/pl-0001-named"
    _commit_on(root, named, {"src/named.txt": "x\n"}, "tidy", "2026-08-21T09:00:00+00:00")

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"IN FLIGHT on {named}, by its name" in out
    assert "live branch name, first commit 2026-08-21 09:00 UTC; last commit 2 days ago" in out
    assert "records no claim" in out


def test_show_names_the_branch_holding_an_item_absent_here(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A capture claimed on another branch is absent here, and `show` says where it is.

    `next` and `flight` named such an item as a live claim while `show` printed
    only "no item matching": a dead end at the moment a session asks about work
    another session holds (`PL-140X`).
    """
    when = "2026-08-20T12:00:00+00:00"
    root = _flight_repo(tmp_path, "Tidy up", when=when)
    held = "claude/capture-k7qx"
    captured = "items/PL-K7QX-captured-there.md"
    _commit_on(root, held, {captured: READY.replace("PL-B1B1", "PL-K7QX")}, "capture", when)
    dated = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    for args in (
        ["checkout", "-q", held],
        ["commit", "-q", "--allow-empty", "-m", f"PL-K7QX: start\n\nClaim: PL-K7QX {held}"],
        ["checkout", "-q", "main"],
    ):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=dated)
    _own_settings(root)
    ran = ["--items", str(root / "items"), "--today", "2026-08-23", "show"]

    assert main([*ran, "PL-K7QX"]) == 1

    out = capsys.readouterr().out
    assert out.startswith("no item matching 'PL-K7QX'\n")
    assert f"IN FLIGHT on {held}" in out
    assert f"  read it: git show {held}:{captured}\n" in out

    # An id nothing holds is the ordinary typo, and gets the one line it always did.
    assert main([*ran, "PL-Q9Q9"]) == 1
    assert capsys.readouterr().out == "no item matching 'PL-Q9Q9'\n"


def test_show_names_the_branch_of_a_stranded_id_no_hold_names(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-PV6H: an id only on a branch nothing holds printed only "no item matching".

    `PL-140X` pointed at the branch only where a hold names the id, so a
    capture the digest lists as stranded stayed a dead end. The miss now pays
    the stranded read and prints the branch and the recover line `stranded`
    gives, and a typo still gets the one line it always did.
    """
    when = "2026-08-20T12:00:00+00:00"
    root = _flight_repo(tmp_path, "Tidy up", when=when)
    branch = "claude/notes-elsewhere"
    captured = "items/PL-K7QX-captured-there.md"
    _commit_on(root, branch, {captured: READY.replace("PL-B1B1", "PL-K7QX")}, "capture", when)
    _own_settings(root)
    ran = ["--items", str(root / "items"), "--today", "2026-08-23", "show"]

    assert main([*ran, "PL-K7QX"]) == 1

    out = capsys.readouterr().out
    assert out.startswith("no item matching 'PL-K7QX'\n")
    assert "held on a branch" not in out
    assert "IN FLIGHT" not in out
    assert f"  only on: {branch}\n" in out
    assert f"  recover: git checkout {branch} -- {captured}\n" in out

    assert main([*ran, "PL-Q9Q9"]) == 1
    assert capsys.readouterr().out == "no item matching 'PL-Q9Q9'\n"


def _own_capture_repo(tmp_path: Path) -> Path:
    """`PL-LFNK`'s scratch clone: `HEAD` on a branch holding its own claimed capture.

    `PL-ZZZZ` is captured and claimed on the checked-out branch, so the base
    lacks it and this checkout holds it; `PL-DRRG` is captured and claimed on
    another branch, so neither does. Each is a capture commit and then an empty
    claim commit, as `docket new` and `docket claim` write them.
    """
    when = "2026-08-20T12:00:00+00:00"
    root = _flight_repo(tmp_path, "Tidy up", when=when)
    dated = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
    for key, branch in (("PL-ZZZZ", BRANCH), ("PL-DRRG", "claude/elsewhere-q2w3e4")):
        captured = {f"items/{key}-captured.md": READY.replace("PL-B1B1", key)}
        _commit_on(root, branch, captured, f"{key}: capture", when)
        for args in (
            ["checkout", "-q", branch],
            ["commit", "-q", "--allow-empty", "-m", f"{key}: start\n\nClaim: {key} {branch}"],
            ["checkout", "-q", "main"],
        ):
            subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=dated)
    subprocess.run(["git", "checkout", "-q", BRANCH], cwd=root, check=True, capture_output=True)
    return root


def test_digest_counts_this_branch_as_here(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-LFNK: a session's own claimed capture was told it had no copy here.

    The digest's `Filed on a branch` line asked only whether the default
    branch lacked the item, and `stranded` whether this checkout lacked it as
    well, so the branch `HEAD` is on read `no copy here to start from` about
    its own claimed capture while `show` said `IN FLIGHT on this branch`. Both
    now ask `vcs.only_on_a_branch`: this branch's capture is named as this
    branch's, and the one another branch alone holds is sent to `stranded` -
    once, where it was named on two consecutive lines.
    """
    root = _own_capture_repo(tmp_path)
    ran = ["--items", str(root / "items"), "--today", "2026-08-23"]

    assert main([*ran, "digest"]) == 0

    lines = capsys.readouterr().out.splitlines()
    carried = next(line for line in lines if "In flight on a branch" in line)
    assert "PL-ZZZZ 3 days (live claim, this branch)" in carried
    filed = next(line for line in lines if "no copy here to start from" in line)
    assert "PL-DRRG" in filed
    assert "PL-ZZZZ" not in filed
    assert sum("PL-DRRG" in line for line in lines) == 1

    # The two commands the digest sends a reader to give the same answer.
    assert main([*ran, "show", "PL-ZZZZ"]) == 0
    assert f"IN FLIGHT on this branch ({BRANCH})" in capsys.readouterr().out
    assert main([*ran, "stranded"]) == 0
    stranded = capsys.readouterr().out
    assert "PL-DRRG" in stranded
    assert "PL-ZZZZ" not in stranded


def test_flight_marks_filed_there_only_what_this_checkout_lacks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-LFNK's other reader: `filed there` said this branch's capture was in no queue here."""
    root = _own_capture_repo(tmp_path)

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "flight"]) == 0

    lines = capsys.readouterr().out.splitlines()
    assert "filed there" in next(line for line in lines if line.startswith("PL-DRRG"))
    assert "filed there" not in next(line for line in lines if line.startswith("PL-ZZZZ"))


def test_show_says_a_lapsed_claim_on_an_open_item_holds_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A claim past its lease holds nothing, so it is no mark, and the item is free to claim.

    Not gated on `get_session` or the owner's word, which is `claim`'s refusal
    to get past a *live* claim (`PL-N162`'s review): `claim` passes a lapsed
    one, and `--over` is offered for the record it adds. The file-edit mark is
    not silenced by it, since nothing is held.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing")
    _commit_on(
        root,
        "claude/capture-z9x8c7",
        {"items/PL-0001-on-main.md": READY.replace("PL-B1B1", "PL-0001") + "A note.\n"},
        "PL-0001: note",
        "2026-08-30T09:00:00+00:00",
    )

    assert main(["--items", str(root / "items"), "--today", "2026-09-02", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"LAPSED on {BRANCH}" in out
    assert (
        "lapsed claim, made 2026-08-20 12:00 UTC; lapsed 2026-08-27 12:00 UTC,"
        " 7 days after the last commit that renewed it"
    ) in out
    assert "That claim holds nothing, so `bin/docket claim PL-0001` takes the item." in out
    assert f'bin/docket claim PL-0001 --over {BRANCH} --reason "..."' in out
    assert "get_session" not in out
    assert "IN FLIGHT" not in out
    assert "Its file is already edited on claude/capture-z9x8c7" in out


def test_show_offers_no_takeover_of_a_lapsed_claim_where_another_claim_is_live(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-N162`'s review: a lapsed claim is not what stands in the way once another is live.

    The next session claims plainly over a lapsed claim, which stays unspent
    until its branch goes. `show` went on printing its takeover beside the live
    claim - "do not start this" and "take it over" on one screen, the second
    refused by `claim` - and printed it to the live holder too.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing")
    second = "claude/second-abc"
    _commit_on(
        root,
        second,
        {"src/second.txt": "x\n"},
        f"PL-0001 Carry on\n\nClaim: PL-0001 {second}",
        "2026-08-30T09:00:00+00:00",
    )
    ran = ["--items", str(root / "items"), "--today", "2026-09-01", "show", "PL-0001"]

    assert main(ran) == 0
    out = capsys.readouterr().out
    assert f"IN FLIGHT on {second}" in out

    subprocess.run(["git", "checkout", "-q", second], cwd=root, check=True, capture_output=True)
    assert main(ran) == 0
    held = capsys.readouterr().out
    assert f"IN FLIGHT on this branch ({second})" in held

    for said in (out, held):
        assert "LAPSED" not in said
        assert "--over" not in said


def test_show_words_a_hold_on_this_branch_as_this_branch_s_own(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A disposition, a name and a lapsed claim, each read from the branch holding it.

    `PL-N162`'s review: the other-branch wording is what a session must never
    be shown about its own branch - told to read its own copy first, or
    offered `--over` to take over its own claim - and every other `show` test
    here reads from `main`.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing")
    triage = "claude/triage-pass-q2w3e4"
    _commit_on(
        root,
        triage,
        {
            "items/PL-0001-on-main.md": READY.replace("PL-B1B1", "PL-0001").replace(
                "status: ready", "status: blocked"
            )
        },
        "Triage",
        "2026-08-31T09:00:00+00:00",
    )
    named = "claude/pl-0002-named"
    _commit_on(
        root,
        named,
        {"items/PL-0002-other.md": READY.replace("PL-B1B1", "PL-0002"), "src/n.txt": "x\n"},
        "tidy",
        "2026-08-31T09:00:00+00:00",
    )
    _commit_on(
        root,
        "main",
        {"items/PL-0002-other.md": READY.replace("PL-B1B1", "PL-0002")},
        "file it",
        "2026-08-31T08:00:00+00:00",
    )
    ran = ["--items", str(root / "items"), "--today", "2026-09-02", "show"]

    def show(branch: str, item: str) -> str:
        subprocess.run(["git", "checkout", "-q", branch], cwd=root, check=True, capture_output=True)
        assert main([*ran, item]) == 0
        return capsys.readouterr().out

    status = show(triage, "PL-0001")
    assert f"STATUS HELD on this branch ({triage}) - its copy moves PL-0001 to `blocked`." in status
    assert "Read that copy before starting" not in status.replace("\n  ", " ")

    name = show(named, "PL-0002")
    assert f"IN FLIGHT on this branch ({named}), by its name - PL-0002 is this session's" in name
    assert "`bin/docket claim PL-0002` does." in name

    lapsed = show(BRANCH, "PL-0001")
    assert f"LAPSED on this branch ({BRANCH}) - its claim on PL-0001 no longer holds it." in lapsed
    assert "`bin/docket claim PL-0001` claims it again, from now." in lapsed
    assert "--over" not in lapsed


def test_show_marks_a_named_branch_that_closed_its_claimed_item_by_the_status_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-N162`'s review: blocking its own item left the name holding it as work in flight.

    The branch claimed its item, then blocked it, which releases the claim.
    Its name went on holding the item beside the disposition, worded as work
    that "records no claim" - and, to the session itself, as an instruction
    to claim again what it had just stopped. A branch that recorded a claim
    holds by that record, so the status it moved is the one mark.
    """
    root = _flight_repo(tmp_path, "Tidy up")
    work = "claude/pl-0001-work"
    _commit_on(
        root, work, {"src/w.txt": "x\n"}, "PL-0001 Start the work", "2026-08-21T09:00:00+00:00"
    )
    _commit_on(
        root,
        work,
        {
            "items/PL-0001-on-main.md": READY.replace("PL-B1B1", "PL-0001").replace(
                "status: ready", "status: blocked"
            )
        },
        "PL-0001 Block it",
        "2026-08-21T10:00:00+00:00",
    )
    ran = ["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]

    assert main(ran) == 0
    out = capsys.readouterr().out
    subprocess.run(["git", "checkout", "-q", work], cwd=root, check=True, capture_output=True)
    assert main(ran) == 0
    own = capsys.readouterr().out

    assert f"STATUS HELD on {work}" in out
    assert f"STATUS HELD on this branch ({work})" in own
    for said in (out, own):
        assert said.count("STATUS HELD") == 1
        assert "IN FLIGHT" not in said
        assert "records no claim" not in said
        assert "bin/docket claim" not in said


def test_show_marks_a_named_branch_that_moved_its_unclaimed_item_s_status_once(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A name and a disposition on one branch are one mark, the disposition, as `flight` prefers."""
    root = _flight_repo(tmp_path, "Tidy up")
    named = "claude/pl-0001-groom"
    _commit_on(
        root,
        named,
        {
            "items/PL-0001-on-main.md": READY.replace("PL-B1B1", "PL-0001").replace(
                "status: ready", "status: blocked"
            )
        },
        "groom",
        "2026-08-21T09:00:00+00:00",
    )

    assert main(["--items", str(root / "items"), "--today", "2026-08-23", "show", "PL-0001"]) == 0

    out = capsys.readouterr().out
    assert f"STATUS HELD on {named}" in out
    assert "by its name" not in out


def test_flight_does_not_read_a_mentioned_id_as_work_in_progress(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A false positive here makes `docket next` skip an item that is startable."""
    root = _flight_repo(tmp_path, "Capture PL-K7QX, found while doing something else")

    assert main(["--items", str(root / "items"), "flight"]) == 0

    assert "No branch carries an item id" in capsys.readouterr().out


def _squash_merge(root: Path, branch: str, subject: str) -> None:
    """Land a branch the way GitHub's squash button does, keeping the ref.

    One new commit on the default branch holding the branch's content and none
    of its commits - which is why `--merged` never names the branch again, and
    why a checkout that has not pruned goes on holding a ref for finished work.
    """
    for args in (["merge", "--squash", "-q", branch], ["commit", "-qm", subject]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def test_flight_does_not_report_a_squash_merged_branch_whose_ref_survives(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Real git, because the containment test this replaces was spelled right too.

    The ref is what a session's own container never holds - GitHub deletes the
    head branch on merge - and what a long-lived local checkout holds until
    somebody prunes.
    """
    root = _flight_repo(tmp_path, "PL-K7QX Do the thing")
    _squash_merge(root, BRANCH, "PL-K7QX Do the thing (#71)")

    assert main(["--items", str(root / "items"), "flight"]) == 0

    assert "No branch carries an item id" in capsys.readouterr().out


def test_flight_keeps_a_squash_merged_branch_out_after_the_base_moves_on(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The default branch editing the same file again does not un-land the work.

    This is the case a comparison against the default branch's *tip* gets
    wrong, and it is the ordinary one here: the triage pass that follows a
    capture rewrites the very file the capturing branch added.
    """
    root = _flight_repo(tmp_path, "PL-K7QX Do the thing")
    _squash_merge(root, BRANCH, "PL-K7QX Do the thing (#71)")
    (root / "items" / "scratch.txt").write_text("triaged since\n")
    for args in (["add", "-A"], ["commit", "-qm", "PL-K7QX Close it out"]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    assert main(["--items", str(root / "items"), "flight"]) == 0

    assert "No branch carries an item id" in capsys.readouterr().out


def test_flight_names_a_ref_it_could_not_read_rather_than_ignoring_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The container an agent session runs in is a truncated clone.

    History it simply lacks answers the same way genuinely unrelated history
    does - no merge-base - and both must be named rather than contributing
    silent nothing to a report that then reads as complete.
    """
    root = _flight_repo(tmp_path, "PL-K7QX Do the thing")
    for args in (["checkout", "-q", "--orphan", "unrelated"], ["commit", "-qm", "PL-9Y42 Other"]):
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True, capture_output=True)

    assert main(["--items", str(root / "items"), "flight"]) == 0

    out = capsys.readouterr().out
    assert "1 ref cannot be compared with main" in out
    assert "  unrelated" in out
    assert "PL-9Y42" not in out


def _diverged_repo(tmp_path: Path) -> Path:
    """A branch carrying its own commit while the default branch moved under it.

    The shape the session-start check exists for, and the one it could not see:
    the branch was current when the session opened and is not by the time the
    discussion becomes implementation. No remote, so `default_base` falls back
    to the local `main` - which is also the fallback this exercises.
    """
    root = tmp_path / "diverged"
    (root / "items").mkdir(parents=True)
    (root / "items" / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))
    dated = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-20T12:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-20T12:00:00+00:00",
    }

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=dated)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "base")
    git("checkout", "-qb", "claude/pl-k7qx-live")
    (root / "items" / "scratch.txt").write_text("work in progress\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX Do the thing")
    git("checkout", "-q", "main")
    (root / "items" / "PL-9Y42-landed.md").write_text(READY.replace("PL-B1B1", "PL-9Y42"))
    git("add", "-A")
    git("commit", "-qm", "PL-9Y42 Validate wash-in (#131)")
    git("checkout", "-q", "claude/pl-k7qx-live")
    return root


def test_branch_state_is_spelled_in_a_way_real_git_answers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The plumbing half: `rev-list --left-right --count` and the fork-point walk.

    `--no-fetch` because a test must not reach the network, and because it is
    the flag a checkout without one uses - so the caveat it prints is asserted
    here too.
    """
    root = _diverged_repo(tmp_path)

    assert main(["--items", str(root / "items"), "branch", "--no-fetch"]) == 0

    out = capsys.readouterr().out
    assert "Branch: claude/pl-k7qx-live is 1 behind main and 1 ahead." in out
    assert "git merge main" in out
    assert "Landed on main since this branch forked: PL-9Y42." in out
    # No caveat: this checkout's base is a local branch, which no fetch refreshes.
    assert "last fetch" not in out


def _rewritten_repo(tmp_path: Path) -> Path:
    """A branch left on a history the default branch has since been rebuilt from.

    The shape of `PL-YGF3`'s incident, built with plumbing every git ships:
    the same two subjects at the same author dates, committed twice over
    different content, which is what a purge of a file out of history leaves.
    Rebuilding every commit shares no root with the original, so there is no
    merge base at all - measured against a real `filter-branch` rewrite on
    2026-09-06, and the reason the fork-point guard could not be left in front
    of this.
    """
    root = tmp_path / "rewritten"
    (root / "items").mkdir(parents=True)
    (root / "items" / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))
    history = (
        ("PL-0001 First", "2026-08-01T12:00:00+00:00"),
        ("PL-0002 Second", "2026-08-02T12:00:00+00:00"),
    )

    def git(*args: str, when: str = "2026-08-05T12:00:00+00:00") -> None:
        env = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=env)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    for index, (subject, when) in enumerate(history):
        (root / f"f{index}.txt").write_text("before the rewrite\n")
        git("add", "-A")
        git("commit", "-qm", subject, when=when)

    git("checkout", "-qb", "claude/pl-k7qx-live")
    (root / "items" / "PL-9Y42-captured.md").write_text(READY.replace("PL-B1B1", "PL-9Y42"))
    git("add", "-A")
    git("commit", "-qm", "PL-9Y42 Capture what only this branch holds", when=history[-1][1])

    git("checkout", "-q", "main")
    git("checkout", "-q", "--orphan", "rewritten")
    for index, (subject, when) in enumerate(history):
        (root / f"f{index}.txt").write_text("after the rewrite\n")
        git("add", "-A")
        git("commit", "-qm", subject, when=when)
    git("branch", "-qM", "main")
    (root / "items" / "PL-0003-after.md").write_text(READY.replace("PL-B1B1", "PL-0003"))
    git("add", "-A")
    git("commit", "-qm", "PL-0003 Landed after the rewrite")
    git("checkout", "-q", "claude/pl-k7qx-live")
    return root


def test_a_rewritten_base_is_spelled_in_a_way_real_git_answers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The plumbing half of the rewrite rule: `git log --left-right` over the divergence.

    What the digest said before this existed was "3 behind and 3 ahead" with
    `git merge main` under it - which replays the base's own history against
    itself - or nothing at all, because a rewrite usually leaves no merge base
    and the fork-point guard declined. Either way the branch's one unique
    commit went unnamed, and `PL-YGF3` is what that cost.
    """
    root = _rewritten_repo(tmp_path)

    assert main(["--items", str(root / "items"), "branch", "--no-fetch"]) == 0

    out = capsys.readouterr().out
    assert "Branch: claude/pl-k7qx-live is 3 behind main and 3 ahead." in out
    assert "rewritten history, not divergence: 2 of this branch's 3 commits" in out
    assert "PL-9Y42 Capture what only this branch holds" in out
    assert "git checkout -B claude/pl-k7qx-live-rewritten main" in out
    # Both of the answers that lose the commit above, and the decline that
    # printed neither, are gone.
    assert "git merge main" not in out
    assert "--deepen" not in out


def test_branch_state_says_nothing_to_the_digest_with_nothing_to_compare(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The hook's silence, kept: the default branch with no remote copy of it.

    Comparing a ref with itself answers nothing, and the digest is resent on
    every turn of the session - so `--brief`, which is what the hook passes,
    prints no line at all. A person who ran the command is told why.
    """
    root = _diverged_repo(tmp_path)
    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True, capture_output=True)
    store = str(root / "items")

    assert main(["--items", store, "branch", "--no-fetch", "--brief"]) == 0
    assert capsys.readouterr().out == ""

    assert main(["--items", store, "branch", "--no-fetch"]) == 0
    assert "no remote copy to compare with" in capsys.readouterr().out


def test_branch_names_what_is_stranded(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """`branch` prints `stranded`'s answer in one line, and the hook's forms do not (`PL-CM40`).

    Rule 14 asks for a refreshed picture before a reply's closing block. With
    this line, `bin/docket branch` gives the whole of it, so the rule names one
    command where it named three.
    """
    root = _diverged_repo(tmp_path)
    store = str(root / "items")

    assert main(["--items", store, "branch", "--no-fetch"]) == 0
    assert "No item is only on a branch, across the" in capsys.readouterr().out
    for flags in (["--brief"], ["--brief", "--if-stale"]):
        assert main(["--items", store, "branch", "--no-fetch", *flags]) == 0
        assert "only on a branch" not in capsys.readouterr().out

    state = vcs.BranchState(branch="claude/pl-k7qx-x", base="origin/main")
    item = vcs.StrandedItem("PL-K7QX", "A title", "docs/items/x.md", ("origin/claude/y",))
    found = render.format_branch_state(state, stranded=vcs.StrandedReport(items=(item,)))
    assert "Only on a branch, not in this checkout: PL-K7QX (A title)." in found
    unread = render.format_branch_state(state, stranded=vcs.StrandedReport(declined="no git"))
    assert "Which items are only on a branch could not be read: no git." in unread


def test_the_branch_guard_flag_speaks_only_when_the_branch_is_stale(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--if-stale` is for the caller that speaks unasked, so silence is the default.

    The first-edit hook prints into a session that did not ask for it, and "your
    base has not moved" is not worth interrupting an edit for.
    """
    root = _diverged_repo(tmp_path)
    store = str(root / "items")
    flags = ["branch", "--no-fetch", "--brief", "--if-stale"]

    assert main(["--items", store, *flags]) == 0
    assert "1 behind main and 1 ahead" in capsys.readouterr().out

    subprocess.run(
        ["git", "checkout", "-q", "-b", "claude/pl-9y42-fresh", "main"],
        cwd=root,
        check=True,
        capture_output=True,
    )

    assert main(["--items", store, *flags]) == 0
    assert capsys.readouterr().out == ""


def _shallow_pair(tmp_path: Path) -> Path:
    """A clone deep enough to resolve a merge-base and too shallow to walk past it.

    An agent session's container in miniature, built the only way that proves
    anything: real git, real depths, real grafts. The default branch is fetched
    to a depth that leaves its own history ending at a grafted commit, and the
    branch is fetched deep enough to reach round that graft - which the merge
    of the default branch that resolving a conflict leaves behind is enough to
    do. Both fetches are ordinary. Together they make `git merge-base` resolve
    while `^origin/main` still fails to exclude the default branch's own
    commits, which is the intermediate depth the incident of 2026-08-31 hit and
    a `--depth 1` clone does not reach: there the merge-base declines instead.

    The commit the branch forks from carries a claim naming the branch, which
    is what the guard keeps out of the answer. `main` holds it as it would where
    the branch's earlier round landed by a merge rather than a squash, so a
    complete walk excludes it with the rest of `main`, and one run off the graft
    reads it as the branch's own (`PL-CY8B`).
    """
    origin = tmp_path / "origin"
    (origin / "items").mkdir(parents=True)
    for identifier in ("PL-0001", "PL-M1BC"):
        document = READY.replace("PL-B1B1", identifier)
        (origin / "items" / _filename(document)).write_text(document)
    dated = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-20T12:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-20T12:00:00+00:00",
        "GIT_AUTHOR_NAME": "T",
        "GIT_COMMITTER_NAME": "T",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }

    def git(*args: str, cwd: Path = origin) -> None:
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=dated)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(origin)],
        check=True,
        capture_output=True,
    )

    # Spelled to the id grammar, so the id the test asserts absent is one a
    # reader could credit.
    ids = ("PL-M1BC", "PL-M2DF", "PL-M3GH", "PL-M4JK", "PL-M5LM")
    ids += ("PL-M6NP", "PL-M7QR", "PL-M8ST", "PL-M9VW", "PL-MXYZ")

    def commit(number: int) -> None:
        (origin / f"f{number}").write_text(f"main {number}\n")
        git("add", "-A")
        claim = f"\n\nClaim: {ids[0]} {BRANCH}" if number == 1 else ""
        git("commit", "-qm", f"{ids[number - 1]} Main work {number}{claim}")

    for number in range(1, 7):
        commit(number)
    git("checkout", "-qb", BRANCH, "main~5")
    (origin / "items" / "scratch.txt").write_text("work in progress\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX Do the thing")
    git("merge", "-q", "--no-edit", "-m", "Merge main into the branch", "main")
    git("checkout", "-q", "main")
    for number in range(7, 11):
        commit(number)

    work = tmp_path / "work"
    # Depths chosen for the topology above: five leaves `origin/main` ending at
    # a graft, and three carries the branch past it to the commit it forked
    # from, which the default branch can then no longer account for.
    subprocess.run(
        ["git", "clone", "-q", "--depth=5", "--branch", "main", origin.as_uri(), str(work)],
        check=True,
        capture_output=True,
        env=dated,
    )
    git("fetch", "-q", "--depth=3", "origin", f"{BRANCH}:refs/remotes/origin/{BRANCH}", cwd=work)
    return work


def _unevenly_truncated_pair(tmp_path: Path) -> Path:
    """A clone whose default branch is grafted on one path and complete on another.

    `_shallow_pair`'s default branch is linear, so a walk that descends below its
    horizon must end on a grafted commit - which is the signature `PL-MGNC`'s
    guard catches. This is the same container with one difference that removes
    that signature: `main` reaches the root down a **second, shorter path**, so a
    single `--depth` truncates the long path while leaving the short one whole.

    Depth is counted per path from the tip, which is what makes the truncation
    uneven from one ordinary number. A branch forked from a commit on the long
    path below the graft then descends through commits `^main` cannot exclude and
    terminates against the fork point the *short* path still reaches - a clean
    stop, with every commit carrying a parent (`PL-W1LN`).
    """
    origin = tmp_path / "origin"
    (origin / "items").mkdir(parents=True)
    (origin / "items" / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))
    dated = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-20T12:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-20T12:00:00+00:00",
        "GIT_AUTHOR_NAME": "T",
        "GIT_COMMITTER_NAME": "T",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_EMAIL": "t@example.com",
    }

    def git(*args: str, cwd: Path = origin) -> None:
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=dated)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(origin)],
        check=True,
        capture_output=True,
    )

    def commit(name: str, subject: str) -> None:
        (origin / name).write_text(f"{name}\n")
        git("add", "-A")
        git("commit", "-qm", subject)

    commit("root", "PL-R00T Lay the first commit")
    commit("shared", "PL-SH4R Where both paths meet")
    # The long path. Its ids are spelled to the id grammar - four consonant-safe
    # characters - because `PL-M01` is not an id `ID_PATTERN` matches and a
    # subject carrying one is credited to nobody, which would make this fixture
    # prove nothing. `PL-M3NW` is the commit the live branch forks from, and the
    # one the report will wrongly carry.
    for name, subject in (
        ("a1", "PL-M1QJ Main work 1"),
        ("a2", "PL-M2KT Main work 2"),
        ("a3", "PL-M3NW Main work 3"),
        ("a4", "PL-M4RB Main work 4"),
        ("a5", "PL-M5VC Main work 5"),
        ("a6", "PL-M6WD Main work 6"),
    ):
        commit(name, subject)
    # The short path, merged back in: this is what leaves `main` reaching the
    # root at a depth that still grafts the long one.
    git("checkout", "-qb", "side", "main~6")
    commit("side", "PL-S1D3 The short path")
    git("checkout", "-q", "main")
    git("merge", "-q", "--no-edit", "-m", "Merge the short path", "side")
    commit("tip", "PL-T1PP The tip")
    # The live branch, forked from a commit of `main`'s own long path *below* the
    # graft the depth leaves: `main~5` is `PL-M3NW`, and `--depth=5` reaches only
    # as far as `PL-M4RB` down this path.
    git("checkout", "-qb", BRANCH, "main~5")
    commit("branch-work", f"PL-K7QX Do the thing\n\nClaim: PL-K7QX {BRANCH}")
    git("checkout", "-q", "main")

    work = tmp_path / "work"
    # Five leaves `main` grafted partway down the long path while the short path
    # reaches the root inside the same depth, which is the uneven horizon. The
    # branch is then fetched whole, so its own descent carries full parentage.
    subprocess.run(
        ["git", "clone", "-q", "--depth=5", "--no-single-branch", "--branch", "main"]
        + [origin.as_uri(), str(work)],
        check=True,
        capture_output=True,
        env=dated,
    )
    git("fetch", "-q", "origin", f"{BRANCH}:refs/remotes/origin/{BRANCH}", cwd=work)
    return work


def test_flight_still_reports_a_branch_pushed_to_after_its_pull_request_squashed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The shape every long-lived branch here ends up in, against real git.

    A session runs a design round on an item, that pull request squash-merges,
    and the session goes on to push the implementation to the same branch. The
    merge carries the item file to `main` and its subject leads with the id, so
    both facts `_taken_on_base` judged a claim by were true of the branch from
    the moment it merged - and they said nothing about the commit that came
    after. Measured 2026-09-20 on `origin/claude/lucid-dijkstra-i1qy6x`, where
    `PL-3K9B`'s whole implementation went unreported and a second session was
    told three times to start it (`PL-8JQQ`).

    Real git rather than an injected runner, for the reason `_branched_repo`
    uses it: the walk that dates the base's take is a `git log --format` this
    fixture is the only thing proving git accepts.
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    item = root / "items" / "PL-K7QX-the-item.md"
    item.write_text(READY.replace("PL-B1B1", "PL-K7QX"))
    (root / "a.py").write_text("first\n")
    clock = {"now": "2026-09-20T10:00:00+00:00"}

    def git(*args: str) -> None:
        env = os.environ | {"GIT_AUTHOR_DATE": clock["now"], "GIT_COMMITTER_DATE": clock["now"]}
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=env)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: capture the item")

    # The design round: a queue-only commit, which is what the pull request took.
    git("checkout", "-qb", "work")
    clock["now"] = "2026-09-20T15:00:00+00:00"
    item.write_text(item.read_text() + "\nThe decision.\n")
    git("commit", "-qam", "PL-K7QX: ratify the rule and seat the implementation")
    git("checkout", "-q", "main")
    git("merge", "-q", "--squash", "work")
    clock["now"] = "2026-09-20T15:30:00+00:00"
    git("commit", "-qm", "PL-K7QX: ratify the rule and seat the implementation (#801)")

    # And the work itself, pushed to the same branch afterwards. It leaves the
    # item file alone, because the round that merged is what wrote it.
    git("checkout", "-q", "work")
    clock["now"] = "2026-09-20T16:00:00+00:00"
    (root / "a.py").write_text("fixed\n")
    (root / "test_a.py").write_text("def test_a() -> None:\n    pass\n")
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: the whole implementation\n\nClaim: PL-K7QX work")
    git("checkout", "-q", "main")

    assert main(["--items", str(root / "items"), "flight"]) == 0

    out = capsys.readouterr().out
    assert "PL-K7QX" in out
    assert "work" in out


def test_flight_reads_below_an_uneven_horizon_by_the_landed_prefix(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The limit `PL-MGNC`'s guard cannot reach, which the claim record's landed prefix does.

    **This test asserted a known-wrong answer on purpose until `PL-N162`**, on
    `PL-W1LN`'s decision: the shape is real and reproducible, and no *sound* fix
    to the walk is available inside a truncated checkout. Whether an emitted
    commit is one the base reaches in the **full** history is a question about
    exactly the commits the clone does not hold, and naming a ref unread whenever
    the base is truncated would silence `flight` in every agent container
    (project owner, 2026-09-13).

    `flight` now answers from `claims.holdings`, and that read asks a different
    question the clone *can* answer: whether the branch's work up to a commit,
    measured against that commit's own fork, is content the base wrote since
    that fork (`claims._landed_through`, since `PL-927J`). The default
    branch's own commits, reached below the graft, carry no `Claim:` trailer,
    and since `PL-CH3Z` their leading ids claim nothing, while the branch's own
    claim after them is still read. The walk guard is unchanged and stays
    silent,
    since every emitted commit still has a parent; what changed is that the
    wrong ids no longer survive past it. `vcs._unmerged_commits` kept the limit
    until `PL-FX5Q` deleted it.
    """
    work = _unevenly_truncated_pair(tmp_path)
    walk = (
        subprocess.run(
            ["git", "log", "--format=%H %p %s", "^origin/main", f"origin/{BRANCH}", "--"],
            cwd=work,
            check=True,
            capture_output=True,
            text=True,
        )
        .stdout.strip()
        .splitlines()
    )

    # The precondition that makes this the uncaught shape rather than the caught
    # one: the walk reaches past the horizon and every commit it emits has a
    # parent, so there is no parentless commit for the guard to key on.
    assert len(walk) > 1, "the walk must descend past the branch's own commit"
    for line in walk:
        assert len(line.split()) >= 3, f"every emitted commit must carry a parent: {line!r}"

    assert main(["--items", str(work / "items"), "--today", "2026-08-23", "flight"]) == 0
    out = capsys.readouterr().out

    # The branch's own work, correctly reported.
    assert "PL-K7QX" in out
    # A commit of `main`'s own, which claims nothing and is not reported.
    assert "PL-M3NW" not in out
    # And the guard stayed silent: the walk was not refused, its wrong ids were
    # answered after it.
    assert "cannot be compared with origin/main" not in out


def test_flight_does_not_answer_from_a_walk_the_clone_truncated(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The defect: a readable merge-base does not make the walk complete.

    Without the guard the walk reads the claim on `PL-M1BC` - carried by a
    commit of the default branch's own, below the horizon `^origin/main` can
    exclude - as this branch's, and `flight` reports that item live on it, so
    `docket next` stops offering an item nobody is working.
    """
    work = _shallow_pair(tmp_path)
    assert subprocess.run(
        ["git", "merge-base", "origin/main", f"origin/{BRANCH}"],
        cwd=work,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip(), "the merge-base must resolve, or this tests the case already covered"

    # Dated inside the claim's lease, so what the report says of that claim is
    # the fixture's answer and not the calendar's.
    assert main(["--items", str(work / "items"), "--today", "2026-08-23", "flight"]) == 0

    out = capsys.readouterr().out
    # The consequence the guard prevents, so it leads: removed, `main`'s claim
    # is reported, live here and lapsed on any date past the lease.
    assert "PL-M1BC" not in out
    assert "No branch carries an item id" in out
    assert "1 ref cannot be compared with origin/main" in out
    assert f"  origin/{BRANCH}" in out


def test_the_queue_commands_say_when_a_ref_went_unread(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-S1P1: the gap reached `docket flight` and stopped there.

    Every other command read the ids alone, so the same checkout that tells
    `flight` it could not read a ref told `next` that the queue was fully
    known - and `next` is the one a session actually asks. The refs here are
    real and so is the truncation: `_shallow_pair` is the container in
    miniature, and it is the ordinary state of one.
    """
    work = _shallow_pair(tmp_path)
    store = str(work / "items")

    commands: tuple[tuple[str, ...], ...] = (
        ("next",),
        ("list",),
        ("status",),
        ("digest",),
        ("delegable",),
        ("concurrent",),
        # `show` marks against the in-flight ids too (PL-5KR2), so it owes the
        # same sentence: a mark drawn from refs that went unread is a partial
        # reading, and silence would present it as a complete one.
        ("show", "PL-0001"),
        # `check` was the seventh reader and the one this test's own list left
        # out (PL-3576): its grooming advisories name whichever item the
        # ranking put first, and the ranking excludes what is in flight. It
        # says so in the section it already keeps for checks that could not
        # run, so the sentence arrives with a prefix the others have no use for.
        ("check",),
    )
    for command in commands:
        assert main(["--items", store, *command]) == 0
        out = capsys.readouterr().out
        assert "1 ref could not be compared with origin/main" in out, command
        assert "bin/docket flight" in out, command


def _merge_deleting_an_item(tmp_path: Path) -> Path:
    """A repository whose merge resolution removed an item nothing else deleted.

    Real git, because the whole finding is about what git's *diff* walk does
    not show: `git log --diff-filter=D` over the store returns nothing here,
    and only a real merge commit reproduces that. An injected runner would be
    asserting the reproduction rather than the behaviour.
    """
    root = tmp_path / "merged"
    (root / "items").mkdir(parents=True)
    (root / "items" / "PL-0001-on-main.md").write_text(READY.replace("PL-B1B1", "PL-0001"))
    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        subprocess.run(["git", "config", name, value], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True, capture_output=True)

    subprocess.run(["git", "checkout", "-qb", "feature"], cwd=root, check=True, capture_output=True)
    (root / "items" / "PL-K7QX-captured-here.md").write_text(READY.replace("PL-B1B1", "PL-K7QX"))
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", "PL-K7QX: capture"], cwd=root, check=True, capture_output=True
    )

    subprocess.run(["git", "checkout", "-q", "main"], cwd=root, check=True, capture_output=True)
    (root / "items" / "PL-0001-on-main.md").write_text(
        READY.replace("PL-B1B1", "PL-0001").replace("A ready item", "A ready item, edited")
    )
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", "main moves"], cwd=root, check=True, capture_output=True
    )

    subprocess.run(["git", "checkout", "-q", "feature"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "merge", "-q", "main", "-m", "merge main into feature"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    # The resolution: the merge's own tree loses the item. Amending folds it
    # into the merge commit, which is what a conflict resolution produces.
    subprocess.run(
        ["git", "rm", "-q", "items/PL-K7QX-captured-here.md"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    subprocess.run(
        ["git", "commit", "-q", "--amend", "--no-edit"], cwd=root, check=True, capture_output=True
    )
    return root


def test_a_merge_resolution_deleting_an_item_is_invisible_to_the_diff_walk(tmp_path: Path) -> None:
    """The premise of `PL-P0QT`, asserted rather than assumed.

    If this ever starts failing, the object walk `lost` pays for is no longer
    needed and the cheaper `--diff-filter=D` read would do.
    """
    root = _merge_deleting_an_item(tmp_path)

    deletions = subprocess.run(
        ["git", "log", "--diff-filter=D", "--name-only", "--format=", "--", "items/"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout

    assert "PL-K7QX" not in deletions


def test_lost_finds_the_item_a_merge_resolution_removed(tmp_path: Path) -> None:
    root = _merge_deleting_an_item(tmp_path)

    report = lost(root, items_dir="items")

    assert report.known
    assert [item.identifier for item in report.items] == ["PL-K7QX"]
    assert report.items[0].path == "items/PL-K7QX-captured-here.md"
    recovered = subprocess.run(
        ["git", "cat-file", "-p", report.items[0].blob],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    assert "PL-K7QX" in recovered


def test_lost_reports_nothing_when_the_merge_kept_every_item(tmp_path: Path) -> None:
    """The same repository without the deletion, so a clean answer is proved clean."""
    root = _merge_deleting_an_item(tmp_path)
    subprocess.run(
        ["git", "revert", "-q", "--no-edit", "-m", "1", "HEAD"],
        cwd=root,
        check=False,
        capture_output=True,
    )
    subprocess.run(
        ["git", "checkout", "-q", "HEAD~1", "--", "items/"],
        cwd=root,
        check=True,
        capture_output=True,
    )
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "restore"], cwd=root, check=True, capture_output=True)

    assert lost(root, items_dir="items").items == ()


RECORD_ITEM = """---
id: {id}
title: A closed item
priority: P2
effort: S
status: {status}
classes: infra
touches: a.py
added: 2026-08-01
{extra}---

**Problem.** x
"""


def _record_repo(
    tmp_path: Path, *, closes: bool = True, extra: str = "", name: str = "PL-K7QX-a-closed-item.md"
) -> Path:
    """A checkout whose tip commit closes `PL-K7QX`, built with real git.

    `record` compares a commit's tree against its parent's, and only a real
    checkout proves those commands are spelled in a way git accepts.

    `name` is the file the item lives in. It defaults to the one its title
    generates; pass a stale one to stand for a file whose slug has drifted.
    """
    root = tmp_path / "repo"
    items = root / "items"
    items.mkdir(parents=True)
    (items / name).write_text(
        RECORD_ITEM.format(id="PL-K7QX", status="ready", extra=""), encoding="utf-8"
    )
    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        subprocess.run(["git", "config", key, value], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "capture"], cwd=root, check=True, capture_output=True)
    # A second commit either way, so the tip always has a parent to be compared
    # against: a root commit declines, which is a different case with its own
    # test. Where it does not close, it captures - the shape of a triage merge.
    if closes:
        (items / name).write_text(
            RECORD_ITEM.format(id="PL-K7QX", status="done", extra=extra), encoding="utf-8"
        )
        subject = "PL-K7QX: do the thing"
    else:
        (items / "PL-B1C2-another-idea.md").write_text(
            RECORD_ITEM.format(id="PL-B1C2", status="ready", extra=""), encoding="utf-8"
        )
        subject = "PL-B1C2: capture another idea"
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", subject], cwd=root, check=True, capture_output=True)
    return root


def _pr_field(root: Path) -> str:
    text = (root / "items" / "PL-K7QX-a-closed-item.md").read_text(encoding="utf-8")
    return next((line for line in text.splitlines() if line.startswith("pr:")), "")


def test_record_writes_the_number_onto_what_the_merge_closed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The write half of the advisory `check` used to hand to a session."""
    root = _record_repo(tmp_path)

    assert main(["record", "257", "--merge", "HEAD", "--items", str(root / "items")]) == 0

    assert _pr_field(root) == "pr: 257"
    assert "PL-K7QX: recorded `pr: 257`" in capsys.readouterr().out


def test_record_leaves_the_rest_of_the_item_alone(tmp_path: Path) -> None:
    """A round trip that reordered or dropped a field would put noise in every diff."""
    root = _record_repo(tmp_path)
    before = (root / "items" / "PL-K7QX-a-closed-item.md").read_text(encoding="utf-8")

    main(["record", "257", "--merge", "HEAD", "--items", str(root / "items")])

    after = (root / "items" / "PL-K7QX-a-closed-item.md").read_text(encoding="utf-8")
    assert after == before.replace("added: 2026-08-01\n", "added: 2026-08-01\npr: 257\n")


def test_record_leaves_a_hand_written_block_alone(tmp_path: Path) -> None:
    """`PL-7K8Y`: the test above passes on a file the tool itself wrote.

    On a hand-typed one it did not. `record` rendered from the parsed item, so
    keys in any other order came back canonical and a value continued over an
    indented line came back on one - removals, in a diff about the close-out's
    own work. `verify.sanctioned_queue_edit` granted the backfill its exemption
    only where the diff removed nothing, so the close-out that ran the command
    exactly as the skill instructs was reported as editing a file outside its
    commission, and the per-commit reading meant a later fixup commit could
    not clear it. Both shapes are here because both were live: 118 of the
    store's item files carried a non-canonical order on 2026-09-20 and 12
    carried a multi-line value.
    """
    scrambled = (
        "verify: true\nreason: two problems, and the second one\n  is PL-B1C2\nclosed: 2026-09-01\n"
    )
    root = _record_repo(tmp_path, extra=scrambled)
    before = (root / "items" / "PL-K7QX-a-closed-item.md").read_text(encoding="utf-8")

    assert main(["record", "257", "--merge", "HEAD", "--items", str(root / "items")]) == 0

    after = (root / "items" / "PL-K7QX-a-closed-item.md").read_text(encoding="utf-8")
    assert after == before.replace("closed: 2026-09-01\n", "closed: 2026-09-01\npr: 257\n")
    assert set(before.splitlines()) <= set(after.splitlines()), "a line was removed"


def test_record_keeps_a_drifted_filename(tmp_path: Path) -> None:
    """A field write must not rename, however stale the slug it finds.

    The store names a file from its title, so re-rendering a drifted one
    through `write_item` writes a second file under the same id, which `check`
    reports as one id used by two files. While `write_item` also removed the
    old name, the same write turned the single added line two sessions are
    told git will merge into a delete-plus-add, which took a modify/delete
    conflict against whoever else held the file (`PL-LBR6`) - and backing it
    out with `git checkout --` restored the tracked deletion while leaving the
    untracked new name, the same two files (`PL-5QLP`).
    """
    root = _record_repo(tmp_path, name="PL-K7QX-an-older-title.md")
    items = root / "items"

    assert main(["record", "257", "--merge", "HEAD", "--items", str(items)]) == 0

    assert sorted(path.name for path in items.glob("*.md")) == ["PL-K7QX-an-older-title.md"]
    assert "pr: 257" in (items / "PL-K7QX-an-older-title.md").read_text(encoding="utf-8")


def test_record_is_idempotent(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The job that runs it can be re-run, and a session can run it without checking first."""
    root = _record_repo(tmp_path, extra="pr: 257\n")

    assert main(["record", "257", "--merge", "HEAD", "--items", str(root / "items")]) == 0

    assert "already records `pr: 257`" in capsys.readouterr().out
    assert _pr_field(root) == "pr: 257"


def test_record_refuses_to_overwrite_a_different_number(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two numbers for one closure means one is wrong, and this cannot know which."""
    root = _record_repo(tmp_path, extra="pr: 99\n")

    assert main(["record", "257", "--merge", "HEAD", "--items", str(root / "items")]) == 1

    assert "records `pr: 99`" in capsys.readouterr().out
    assert _pr_field(root) == "pr: 99"


def test_record_dry_run_writes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    root = _record_repo(tmp_path)

    assert (
        main(["record", "257", "--merge", "HEAD", "--dry-run", "--items", str(root / "items")]) == 0
    )

    assert "would record `pr: 257`" in capsys.readouterr().out
    assert _pr_field(root) == ""


def test_record_writes_nothing_where_the_commit_closed_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A capture-only merge owes no number, and must not stamp one on the store."""
    root = _record_repo(tmp_path, closes=False)

    assert main(["record", "257", "--merge", "HEAD", "--items", str(root / "items")]) == 0

    assert "closed no item" in capsys.readouterr().out
    assert _pr_field(root) == ""


def test_record_refuses_a_number_that_is_not_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _record_repo(tmp_path)

    assert main(["record", "0", "--merge", "HEAD", "--items", str(root / "items")]) == 2

    assert "not a pull request number" in capsys.readouterr().out
    assert _pr_field(root) == ""


def test_record_declines_where_the_parent_is_out_of_reach(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Loudly, and writing nothing.

    The job that runs this uses `fetch-depth: 0` for exactly this reason. A
    truncated checkout that answered anyway would read every done item as
    closed by this commit and stamp one number across the store.
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    (root / "items" / "PL-K7QX-a-closed-item.md").write_text(
        RECORD_ITEM.format(id="PL-K7QX", status="done", extra=""), encoding="utf-8"
    )
    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)],
        check=True,
        capture_output=True,
    )
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        subprocess.run(["git", "config", key, value], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "root"], cwd=root, check=True, capture_output=True)

    assert main(["record", "257", "--merge", "HEAD", "--items", str(root / "items")]) == 2

    assert "declined" in capsys.readouterr().out
    assert _pr_field(root) == ""


def _owed_clone(
    tmp_path: Path, *, subject: str = "PL-K7QX: close it (#148)", version: str = ""
) -> Path:
    """A checkout whose `origin/main` holds a closure recording no `pr`.

    The state every merge leaves behind, built with real git and a real remote
    because `closures_on_base` resolves the default base through one. `subject`
    is what the squash merge wrote, which is where the number comes from.

    `version` puts a version file on the base as well, which is what the
    release guards read to answer whether a number has already shipped. Off by
    default: a checkout that only has to answer `record` needs no version, and
    the guards decline on a base they cannot read rather than guessing.
    """
    origin = tmp_path / "origin"
    items = origin / "items"
    items.mkdir(parents=True)
    name = "PL-K7QX-a-closed-item.md"

    def git(*args: str, cwd: Path = origin) -> None:
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(origin)],
        check=True,
        capture_output=True,
    )
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", key, value)
    (items / name).write_text(
        RECORD_ITEM.format(id="PL-K7QX", status="ready", extra=""), encoding="utf-8"
    )
    if version:
        (origin / "pyproject.toml").write_text(
            f'[project]\nversion = "{version}"\n', encoding="utf-8"
        )
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: capture it")
    (items / name).write_text(
        RECORD_ITEM.format(id="PL-K7QX", status="done", extra=""), encoding="utf-8"
    )
    git("add", "-A")
    git("commit", "-qm", subject)

    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    return work


def _work_pr(work: Path) -> str:
    text = (work / "items" / "PL-K7QX-a-closed-item.md").read_text(encoding="utf-8")
    return next((line for line in text.splitlines() if line.startswith("pr:")), "")


# --- the number reaching the notes, not only the item ------------------------
#
# `PL-W7WL`, filed four times from four separate cuts: the cut rendered the
# notes and `docket record` wrote `pr` afterwards, so an item that merged
# between two cuts shipped a bullet naming no pull request, and `release`
# answers `Nothing to release` once the version is cut, correctly. Since
# `PL-HMZZ` the number is on the closure before it merges, so the shape recurs
# only through a closure that reached the base past its check - and the
# explicit `record N --merge SHA`, which writes that number, restates the
# bullet with it.


def _releasable_owed_clone(tmp_path: Path, *, subject: str = "PL-K7QX: close it (#148)") -> Path:
    """An `_owed_clone` that a release can also be cut from.

    The two halves of the observed case in one checkout: the base names the
    number, and the item about to ship does not record it yet.
    """
    work = _owed_clone(tmp_path, subject=subject, version="0.2.5")
    subprocess.run(["git", "tag", "v0.2.5"], cwd=work, check=True, capture_output=True)
    _hold_the_train(work)
    return work


def _shipped_notes(work: Path, version: str = "0.2.6") -> str:
    return (work / "docs" / "releases" / f"v{version}.md").read_text(encoding="utf-8")


def test_a_cut_ships_the_bullet_as_it_stands_for_a_closure_recording_no_number(
    tmp_path: Path,
) -> None:
    """Never a refusal, and the cut reads nothing from history to fill the gap.

    A closure that reached the base without its number is `docket check`'s
    error and `record N --merge SHA`'s repair; the cut ships the bullet as it
    stands rather than holding a release for it.
    """
    work = _releasable_owed_clone(tmp_path, subject="PL-K7QX: close it")

    assert main(["release", "0.2.6", "--no-fetch", "--items", str(work / "items")]) == 0

    assert "- PL-K7QX A closed item\n" in _shipped_notes(work)


def test_record_restates_a_released_bullet_that_shipped_without_a_number(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The repair half: the only supported route to a bullet already shipped.

    Re-cutting the version would regenerate it and is refused, correctly
    (`PL-1MKQ`), so without this the line can only be corrected by hand - which
    is what happened to `v0.4.32` and did not happen to the other twenty-one.
    """
    work = _releasable_owed_clone(tmp_path)
    releases = work / "docs" / "releases"
    releases.mkdir(parents=True)
    (releases / "v0.2.5.md").write_text(
        "## v0.2.5 - 2026-08-20\n\n### infra\n\n- PL-K7QX A closed item\n", encoding="utf-8"
    )

    assert main(["record", "148", "--merge", "origin/main", "--items", str(work / "items")]) == 0

    assert "- PL-K7QX A closed item — #148" in (releases / "v0.2.5.md").read_text(encoding="utf-8")
    assert "restated 1 bullet(s)" in capsys.readouterr().out


def test_record_leaves_a_notes_file_whose_bullets_all_cite_their_merge(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No diff on a healthy tree: the append is the only edit it ever makes."""
    work = _releasable_owed_clone(tmp_path)
    releases = work / "docs" / "releases"
    releases.mkdir(parents=True)
    healthy = "## v0.2.5 - 2026-08-20\n\n### infra\n\n- PL-K7QX A closed item — #148\n"
    (releases / "v0.2.5.md").write_text(healthy, encoding="utf-8")

    assert main(["record", "148", "--merge", "origin/main", "--items", str(work / "items")]) == 0

    assert (releases / "v0.2.5.md").read_text(encoding="utf-8") == healthy
    assert "restated" not in capsys.readouterr().out


def test_a_dry_run_record_says_what_it_would_restate_without_writing_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    work = _releasable_owed_clone(tmp_path)
    releases = work / "docs" / "releases"
    releases.mkdir(parents=True)
    shipped = "- PL-K7QX A closed item\n"
    (releases / "v0.2.5.md").write_text(shipped, encoding="utf-8")

    assert (
        main(
            ["record", "148", "--merge", "origin/main", "--dry-run", "--items", str(work / "items")]
        )
        == 0
    )

    assert (releases / "v0.2.5.md").read_text(encoding="utf-8") == shipped
    assert "would restate 1 bullet(s)" in capsys.readouterr().out


def test_record_merge_names_a_notes_bullet_it_declined_to_restate(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bullet carried on from the margin is left alone and named (`PL-K23D`).

    The report was the whole of what the repair said, so a decline it dropped
    read as notes fully repaired while one bullet still had no route back.
    """
    work = _releasable_owed_clone(tmp_path)
    releases = work / "docs" / "releases"
    releases.mkdir(parents=True)
    lazy = "- PL-B1C2 a title wrapped\ncarried on from the margin\n"
    (releases / "v0.2.5.md").write_text(
        f"## v0.2.5 - 2026-08-20\n\n### infra\n\n{lazy}- PL-K7QX A closed item\n", encoding="utf-8"
    )
    command = ["record", "148", "--merge", "origin/main", "--items", str(work / "items")]

    assert main([*command, "--dry-run"]) == 0
    dry = capsys.readouterr().out
    assert main(command) == 0
    out = capsys.readouterr().out

    for report in (dry, out):
        assert "docs/releases/v0.2.5.md line 6: " in report
        assert "may still have no route back to its change" in report
    assert "would restate 1 bullet(s)" in dry
    assert "restated 1 bullet(s)" in out
    shipped = (releases / "v0.2.5.md").read_text(encoding="utf-8")
    assert lazy in shipped
    assert "- PL-K7QX A closed item — #148" in shipped


# --- the branch form: the number written before the merge ---------------------
#
# `PL-HMZZ`. The branch that closes an item writes its own open pull request's
# number onto the closure, and the pull request's required check refuses a
# closure without it; nothing infers the number from history afterwards.


def _closing_branch(tmp_path: Path, *, commit: bool = True, extra: str = "") -> Path:
    """A clone on a branch that closes `PL-K7QX`, which `origin/main` holds open.

    The state `record N` is written for: the closure is this checkout's own,
    committed on the branch or, with `commit=False`, still in the working tree -
    the moment the close-out runs it. `PL-L4ND` is a closure the base already
    holds, with its own number. `origin/main` is a real remote, because
    `closures_on_base` resolves the default base through one.
    """
    origin = tmp_path / "origin"
    items = origin / "items"
    items.mkdir(parents=True)
    name = "PL-K7QX-a-closed-item.md"

    def git(*args: str, cwd: Path = origin) -> None:
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(origin)],
        check=True,
        capture_output=True,
    )
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", key, value)
    (items / name).write_text(
        RECORD_ITEM.format(id="PL-K7QX", status="ready", extra=""), encoding="utf-8"
    )
    (items / "PL-L4ND-a-closed-item.md").write_text(
        RECORD_ITEM.format(id="PL-L4ND", status="done", extra="pr: 140\n"), encoding="utf-8"
    )
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: capture it")

    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", key, value, cwd=work)
    git("checkout", "-q", "-b", "claude/pl-k7qx-work", cwd=work)
    (work / "items" / name).write_text(
        RECORD_ITEM.format(id="PL-K7QX", status="done", extra=extra), encoding="utf-8"
    )
    if commit:
        git("add", "-A", cwd=work)
        git("commit", "-qm", "PL-K7QX: do the thing", cwd=work)
    return work


def test_a_closure_on_this_branch_is_written_the_pull_request_number(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The normal form: the number rides the closure, and the merge finds it there."""
    work = _closing_branch(tmp_path)

    assert main(["record", "1050", "--items", str(work / "items")]) == 0

    assert _work_pr(work) == "pr: 1050"
    assert "PL-K7QX: recorded `pr: 1050`" in capsys.readouterr().out


def test_a_closure_still_in_the_working_tree_is_written_too(tmp_path: Path) -> None:
    # The moment the close-out runs it: `set --status done`, then `record N`,
    # then one commit carrying the work, the closure and the number.
    work = _closing_branch(tmp_path, commit=False)

    assert main(["record", "1050", "--items", str(work / "items")]) == 0

    assert _work_pr(work) == "pr: 1050"


def test_a_closure_the_base_already_holds_is_not_written(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A landed closure's number is its own merge's, whatever this branch did to its file."""
    work = _closing_branch(tmp_path)
    landed = work / "items" / "PL-L4ND-a-closed-item.md"
    landed.write_text(
        landed.read_text(encoding="utf-8") + "\nA line the branch added.\n", encoding="utf-8"
    )

    assert main(["record", "1050", "--items", str(work / "items")]) == 0

    assert "pr: 140" in landed.read_text(encoding="utf-8")
    assert "PL-L4ND" not in capsys.readouterr().out


def test_a_reopened_pull_request_s_number_replaces_the_one_that_never_merged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # The one way a closure legitimately changes number: its pull request was
    # closed unmerged and reopened. Only on a closure the base does not hold.
    work = _closing_branch(tmp_path, extra="pr: 1049\n")

    assert main(["record", "1050", "--items", str(work / "items")]) == 0

    assert _work_pr(work) == "pr: 1050"
    assert "in place of `pr: 1049`" in capsys.readouterr().out


def test_the_branch_form_is_idempotent(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    work = _closing_branch(tmp_path, extra="pr: 1050\n")

    assert main(["record", "1050", "--items", str(work / "items")]) == 0

    assert "already records `pr: 1050`" in capsys.readouterr().out
    assert _work_pr(work) == "pr: 1050"


def test_a_branch_closing_nothing_is_owed_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    work = _closing_branch(tmp_path)
    (work / "items" / "PL-K7QX-a-closed-item.md").write_text(
        RECORD_ITEM.format(id="PL-K7QX", status="ready", extra=""), encoding="utf-8"
    )
    subprocess.run(
        ["git", "commit", "-qam", "PL-K7QX: reopen it"], cwd=work, check=True, capture_output=True
    )

    assert main(["record", "1050", "--items", str(work / "items")]) == 0

    assert "owed to nothing" in capsys.readouterr().out
    assert _work_pr(work) == ""


def test_the_branch_form_dry_run_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    work = _closing_branch(tmp_path)

    assert main(["record", "1050", "--dry-run", "--items", str(work / "items")]) == 0

    assert "would record `pr: 1050`" in capsys.readouterr().out
    assert _work_pr(work) == ""


def test_record_needs_a_number(tmp_path: Path) -> None:
    # The bare form that once wrote every number the base could supply is gone
    # with the reading behind it; a number is the one thing this cannot infer.
    root = _record_repo(tmp_path)

    with pytest.raises(SystemExit):
        main(["record", "--items", str(root / "items")])

    assert _pr_field(root) == ""


def _owed_project(tmp_path: Path, *, store: str = "docs/items") -> Path:
    """A clone whose `origin/main` holds a shipped closure recording no `pr`, plus work.

    And an open item whose `touches` names a file the second commit removes,
    which is what gives the grooming counts below an advisory, and one that a
    git read stands behind. The missing `pr` was one
    when this was written and is the error `check` raises on a landed closure
    since `PL-HMZZ`. A drifted file name was the advisory after that, and is an
    error since `PL-3GKR`. It stays in
    the fixture because it is the one finding about a closure that a git read
    stands behind - the read that `PL-T441` had taking its path from the wrong
    place.

    `store` is where the queue sits, and the default is the default setting
    rather than a constraint. It was a constraint when this was written: the
    git reads behind the closure advisory took their path from
    `config.items_dir`, so a store anywhere else was invisible to them and
    every count under test agreed at zero for the wrong reason. Those reads go
    through the invocation's `tracked` since `PL-T441`, which is what lets this take the
    location as an argument at all.

    The open item is what gives `next` a pick, which is the only state in
    which it prints a count at all.
    """
    origin = tmp_path / "origin"
    items = origin / store
    items.mkdir(parents=True)
    closed = _filename(RECORD_ITEM.format(id="PL-K7QX", status="ready", extra=""))

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=origin, check=True, capture_output=True)

    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(origin)],
        check=True,
        capture_output=True,
    )
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", key, value)
    (items / _filename(READY)).write_text(READY, encoding="utf-8")
    (origin / "a.py").write_text("z = 1\n", encoding="utf-8")
    (items / closed).write_text(
        RECORD_ITEM.format(id="PL-K7QX", status="ready", extra=""), encoding="utf-8"
    )
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: capture it")
    git("rm", "-q", "a.py")
    (items / closed).write_text(
        RECORD_ITEM.format(
            id="PL-K7QX", status="done", extra="closed: 2026-08-10\nmilestone: v0.1.0\n"
        ),
        encoding="utf-8",
    )
    git("add", "-A")
    git("commit", "-qm", "PL-K7QX: close it (#148)")

    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    return work / store


def _grooming_counts(store: Path, capsys: pytest.CaptureFixture[str]) -> dict[str, int]:
    """What each command that prints a grooming count printed, on one store."""

    def count(pattern: str, text: str) -> int:
        # regex: each caller passes a pattern for one count in a command's
        # printed text, which has no reader of its own.
        found = re.search(pattern, text)
        return int(found.group(1)) if found else 0

    main(["check", "--items", str(store), "--today", "2026-08-24"])
    check = capsys.readouterr().out
    main(["digest", "--items", str(store), "--today", "2026-08-24"])
    digest = capsys.readouterr().out
    main(["next", "--items", str(store), "--today", "2026-08-24"])
    following = capsys.readouterr().out
    return {
        "check": count(r"(\d+) advisor(?:y|ies)", check),
        "digest": count(r"Grooming due: (\d+) advisor", digest),
        "next": count(r"(\d+) grooming advisor", following),
    }


def test_the_digest_and_next_count_the_grooming_debt_check_counts(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One store, one commit, three commands that print a count of it.

    The digest reported 10 advisories where `check` reported 19, because
    `cmd_digest` never passed `closures` and `checks.py` reads a caller that
    did not ask as a caller with nothing to report - so the `pr`-backfill
    advisories were structurally invisible to the one line a session reads
    before anything else (`PL-VKGJ`). `next` under-reported for a second
    reason, having omitted `milestones` as well.

    Pinned as an equality rather than as a number so it keeps holding when the
    advisories themselves change: what must not come back is one command
    printing a total another command would contradict.
    """
    counts = _grooming_counts(_owed_project(tmp_path), capsys)

    assert counts["check"] >= 1, counts
    assert counts["digest"] == counts["check"]
    assert counts["next"] == counts["check"]


def test_every_command_that_prints_a_count_asks_the_same_questions(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """The equality above, held one level up from the store it was measured on.

    A count is only as complete as the inputs behind it, and `analyze` skips
    the check behind any input it was not handed. So the test that survives a
    new input being added is not "these totals match on this fixture" but
    "these commands asked the same questions" - which fails the moment one
    call site gains an input the others do not, whether or not the fixture
    happens to exercise it.

    The name is what is compared, not the answer: a roadmap this checkout
    cannot read makes `milestones` `None` for all three alike, which is the
    question asked and declined rather than the question skipped.
    """
    asked: dict[str, set[str]] = {}
    real = cli.analyze

    def spy(*args: object, **kwargs: object) -> object:
        asked[current] = set(kwargs)
        return real(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(cli, "analyze", spy)
    store = _owed_project(tmp_path)
    for current in ("check", "digest", "next"):
        main([current, "--items", str(store), "--today", "2026-08-24"])
        capsys.readouterr()

    assert {
        "closures",
        "history",
        "lost",
        "milestones",
        "notes",
        "offered",
        "records",
        "version",
        "window",
    } <= asked["check"]
    assert asked["digest"] == asked["check"]
    assert asked["next"] == asked["check"]


def test_counts_resolve_the_store_from_the_tracked_directory(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One project, two queue locations, and the same answer from both.

    `--items` is the documented way to point at a store, and the settings are
    read from beside the store rather than from the working directory - so a
    store the loaded config does not name is the ordinary case rather than an
    exotic one. The git reads behind the printed counts took their path from
    `config.items_dir` all the same, so every `git show` missed, nothing read
    as landed, no `pr` was owed, and all three commands reported a clean
    provenance record for a store they never read (`PL-T441`). Exit zero, a
    plausible count, and nothing on the line saying the question went unasked.

    Pinned as an equality between the two layouts rather than as a number, so
    it keeps holding when the advisories themselves change: what must not come
    back is where the queue sits changing the answer. The error naming the
    closure is asserted too, because that is the finding that went missing and
    a total can agree for other reasons.
    """
    default = _grooming_counts(_owed_project(tmp_path / "default"), capsys)
    elsewhere = _owed_project(tmp_path / "elsewhere", store="queue")

    main(["check", "--items", str(elsewhere), "--today", "2026-08-24"])
    out = capsys.readouterr().out

    assert "PL-K7QX" in out and "records no `pr`" in out
    assert default["check"] >= 1
    assert _grooming_counts(elsewhere, capsys) == default


def test_no_git_read_in_the_cli_takes_the_store_from_the_settings() -> None:
    """`items_dir=` is never handed what the settings call the store.

    The test above holds on the fixture it runs; this holds one level up from
    it, over every reader in the module - including one added later whose
    advisory that fixture does not happen to raise. Worth stating because the
    same surface has now been reached three ways: the root resolved from the
    store's parent (`PL-P757`), the settings read from `docs/` (`PL-K5PW`),
    and the reads behind a count resolved from the settings (`PL-T441`).

    The rule is exact, which is what keeps it out of the
    advisory-nobody-reads category rather than a matter of taste: a keyword
    `items_dir=` naming the settings' copy is the repository-root path of
    whatever store the *config* describes, which is the right answer only by
    coincidence, and `_tracked` is the one spelling that answers for the store
    the caller was actually pointed at.
    """
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    from_settings = sorted(
        keyword.value.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        for keyword in node.keywords
        if keyword.arg == "items_dir"
        and isinstance(keyword.value, ast.Attribute)
        and keyword.value.attr == "items_dir"
    )

    assert not from_settings, (
        f"cli.py line(s) {from_settings} hand a git read the store the settings name, "
        f"not the one `--items` pointed at; `_tracked` is what resolves it"
    )


def test_the_ref_set_block_names_distinct_item_files(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two refs editing one item file are two edits and one file, and the block says both.

    The `ref set` block summed each ref's item files, so an item file edited
    on ten refs counted ten, and it printed the sum as though it counted
    files. On a clone of long-lived branches editing one store the sum ran
    2.6x the files, and a rate divided by it over-predicted by as much
    (`PL-3BYK`). So the sum is named for what it is, beside the distinct count.
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    item = root / "items" / "PL-0001-on-main.md"
    item.write_text(READY.replace("PL-B1B1", "PL-0001"), encoding="utf-8")

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    git("-c", "init.defaultBranch=main", "init", "-q")
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    git("add", "-A")
    git("commit", "-qm", "base")
    for branch in ("first-edit", "second-edit"):
        git("checkout", "-qb", branch, "main")
        item.write_text(item.read_text(encoding="utf-8") + f"A note from {branch}.\n")
        git("commit", "-qam", f"PL-0001: {branch}")
    git("checkout", "-q", "main")

    argv = ["--items", str(root / "items"), "--today", "2026-08-23", "digest", "--profile"]
    assert main(argv) == 0

    out = capsys.readouterr().out
    assert "2 unmerged, carrying 2 commits and 2 item-file edits summed per ref" in out
    assert "summed per ref, 1 distinct item file" in out


def test_every_git_read_in_the_cli_takes_the_invocations_runner() -> None:
    """Every read `cli.py` asks of `vcs` is handed the one runner the command holds.

    The runner facet of `PL-NGBM`'s generator. Every function in `vcs` takes a
    `runner` and builds a plain one where none is passed, so an omission
    raises nothing, prints nothing and answers correctly - and costs the
    command its memo and its `cat-file` batch, which is how `cmd_flight` came
    to re-ask git what the rest of the invocation already knew (`PL-M6FY`).
    Twenty-three call sites had drifted that way when this was written.

    The census is the module's own imports from `vcs` and `claims` rather than
    a list - `claims.holdings` is the in-flight walk since `PL-N162` - so a read
    added later is held without anybody remembering to add it here, and a runner is
    anything that is not a call: a site constructing one of its own is the
    same omission spelled out. `ref_walk` is the one deliberate exception, and
    it is held to passing its plain runner explicitly - measuring must never
    land in what it measures, and a bare call would read as the drift this
    test exists to catch.
    """
    tree = ast.parse(Path(cli.__file__).read_text(encoding="utf-8"))
    modules = {"vcs": vcs, "claims": claims}
    imported = {
        alias.asname or alias.name: getattr(modules[node.module], alias.name)
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module in modules
        for alias in node.names
    }
    reads = {
        name
        for name, value in imported.items()
        if inspect.isfunction(value) and "runner" in inspect.signature(value).parameters
    }
    drifted: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        if isinstance(node.func, ast.Name):
            name = node.func.id
        elif (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id in modules
        ):
            name = node.func.attr
        else:
            continue
        if name not in reads:
            continue
        given = next((keyword.value for keyword in node.keywords if keyword.arg == "runner"), None)
        if given is None or (isinstance(given, ast.Constant) and given.value is None):
            drifted.append(f"{name} (line {node.lineno}) builds a runner of its own")
        elif name != "ref_walk" and isinstance(given, ast.Call):
            drifted.append(f"{name} (line {node.lineno}) is handed a new runner")

    assert {"holdings", "settled_branches"} <= reads, "the census missed the reads it is holding"
    assert not drifted, (
        "cli.py asks git through a runner other than the invocation's: " + "; ".join(drifted)
    )


def test_a_store_at_the_repository_root_is_the_empty_prefix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The root itself and a store outside the checkout are one case, and take one value.

    `PL-3T2Q`. Resolving the root against itself answers `.`, not the empty
    string, so a store at the root took the prefix no path git prints can
    begin with while the docstring promised the empty prefix - which a
    membership test reads as the opposite answer. Both are now the empty
    prefix, and the readers that cannot ask git about one skip or refuse on it
    in the same words for both.
    """
    root = tmp_path / "repo"
    (root / "docs" / "items").mkdir(parents=True)
    (tmp_path / "elsewhere").mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)

    def tracked(*argv: str) -> str:
        args = merge_shared(build_parser().parse_args(["list", *argv]))
        return cli._invocation(args).tracked

    assert tracked("--items", str(root)) == ""
    assert tracked("--items", str(root / "docs" / "items")) == "docs/items"
    (root / "docket.toml").write_text('[docket]\nitems_dir = "../elsewhere"\n', encoding="utf-8")
    monkeypatch.chdir(root)
    assert tracked() == ""


def test_flight_shares_the_invocations_git_runner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`flight`'s three reads are handed one runner, and it is the invocation's (`PL-M6FY`).

    `cmd_flight` called `branches_in_flight` with no runner, so the library
    built one of its own and the memo every other branch-walking command
    shares was never reached by the command whose whole job is the walk. The
    reads are wrapped rather than replaced, so each still answers and the
    command runs to the end. The walk is `claims.holdings` since `PL-N162`.
    """
    seen: dict[str, object] = {}
    for name in ("holdings", "settled_branches", "open_pull_requests"):
        real = getattr(cli, name)

        def spy(*args: Any, _name: str = name, _real: Any = real, **kwargs: Any) -> Any:
            seen[_name] = kwargs.get("runner")
            return _real(*args, **kwargs)

        monkeypatch.setattr(cli, name, spy)

    assert main(["--items", str(_store(tmp_path, READY)), "--today", "2026-08-24", "flight"]) == 0

    assert set(seen) == {"holdings", "settled_branches", "open_pull_requests"}
    runners = list(seen.values())
    assert isinstance(runners[0], vcs.GitRunner)
    assert all(runner is runners[0] for runner in runners)


#: Every command, spelled to reach the reads it has: the profile, each command
#: that refreshes before it reads, and `record`. The writers come last
#: because they change the store the readers above them read.
NO_GIT_ARGV: tuple[tuple[str, ...], ...] = (
    ("check",),
    ("list",),
    ("digest",),
    ("digest", "--profile"),
    ("flight",),
    ("branch",),
    ("branch", "--brief"),
    ("branch", "--if-stale"),
    ("stranded",),
    ("record", "7", "--dry-run"),
    ("triage",),
    ("next",),
    ("next", "--oldest"),
    ("next", "workflow"),
    ("picks",),
    ("gate",),
    ("feature",),
    ("generators",),
    ("show", "PL-B1B1"),
    ("concurrent",),
    ("concurrent", "PL-B1B1"),
    ("release", "0.2.6", "--dry-run"),
    ("delegable",),
    ("verify", "PL-B1B1"),
    ("status",),
    ("wave",),
    ("trend",),
    ("inflow",),
    ("withdraw", "PL-B1B1", "PL-D4D4", "--because", "PL-D1D1"),
    ("set", "PL-B1B1", "--payoff", "a payoff"),
    ("new", "An idea captured under the flag"),
    ("claim", "PL-B1B1"),
    ("yield", "PL-B1B1"),
    ("arm",),
    ("ci-scope", "--base", "main"),
)


def test_no_git_stops_every_git_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--no-git` asks git nothing, in every command, whichever read it would have made.

    The flag facet of `PL-NGBM`'s generator. Each command decided for itself
    whether the flag applied, so it held for branch detection and not for the
    five reads behind a printed count, `digest --profile`, `flight`, `branch`,
    `verify`, `record`, and the fetch `stranded` made before looking.

    A real repository, holding a branch with work on it, so that every read
    the flag failed to stop would succeed and be seen rather than fail early
    and hide the reads after it. `Popen` is where to watch, because
    `subprocess.run` constructs one: `vcs._run_git`, the `cat-file` batch and
    `verify._run` all arrive there. A shell command is the project's own
    check and not docket's read, so it is left out.

    Every command in the parser is run, and the table is held to the parser,
    so a command added later cannot pass by not being listed.
    """
    root = tmp_path / "repo"
    store = root / "docs" / "items"
    store.mkdir(parents=True)
    (root / "docket.toml").write_text('[docket]\nworkflow_paths = ["tools"]\n', encoding="utf-8")
    (root / "pyproject.toml").write_text('[project]\nversion = "0.2.5"\n', encoding="utf-8")
    for name, document in (
        ("PL-B1B1-ready.md", READY),
        ("PL-D1D1-done.md", DONE),
        ("PL-D4D4-captured.md", CAPTURED),
    ):
        (store / name).write_text(document, encoding="utf-8")

    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)

    git("-c", "init.defaultBranch=main", "init", "-q")
    for setting, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", setting, value)
    git("add", "-A")
    git("commit", "-qm", "base")
    git("checkout", "-qb", "claude/pl-b1b1-work")
    (root / "a.py").write_text("work = True\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "PL-B1B1: the work")

    subcommands = next(
        action
        for action in build_parser()._actions
        if isinstance(action, argparse._SubParsersAction)
    )
    assert {argv[0] for argv in NO_GIT_ARGV} == set(subcommands.choices)

    running = [""]
    spawned: dict[str, list[str]] = {}
    real = subprocess.Popen

    def watched(argv: Any, *rest: Any, **kwargs: Any) -> Any:
        words = [argv] if isinstance(argv, str) else [str(word) for word in argv]
        if not kwargs.get("shell") and words and Path(words[0]).name == "git":
            spawned.setdefault(running[0], []).append(" ".join(words[1:3]))
        return real(argv, *rest, **kwargs)

    monkeypatch.setattr(subprocess, "Popen", watched)
    for argv in NO_GIT_ARGV:
        running[0] = " ".join(argv)
        main([*argv, "--items", str(store), "--no-git", "--today", "2026-09-23"])
    capsys.readouterr()

    assert not spawned, "`--no-git` still asked git: " + "; ".join(
        f"`{command}` ran {', '.join(sorted(set(calls)))}" for command, calls in spawned.items()
    )


def _laned_store(tmp_path: Path) -> Path:
    """A store split across the boundary, with one item on each side of it."""
    items = tmp_path / "docs" / "items"
    items.mkdir(parents=True)
    (items.parent / "docket.toml").write_text(
        '[docket]\nworkflow_paths = ["tools", ".claude"]\n', encoding="utf-8"
    )
    brief = "**Problem.** P\n**Why it matters.** W\n**Done when.** D\n"
    for ident, touches in (
        ("PL-PR0D", "src/core/blood.py"),
        ("PL-W0RK", "tools/doc_check.py"),
        ("PL-B0TH", "tools/doc_check.py, src/core/blood.py"),
    ):
        (items / f"{ident}-x.md").write_text(
            f"---\nid: {ident}\ntitle: Item {ident}\npriority: P2\neffort: S\n"
            f"status: ready\nclasses: perf\ntouches: {touches}\nadded: 2026-08-01\n"
            f"---\n\n{brief}",
            encoding="utf-8",
        )
    return items


def _raise_to_p1(item: Path) -> None:
    """Put one laned item at the top of the ranking, whatever its neighbours are."""
    item.write_text(item.read_text(encoding="utf-8").replace("P2", "P1"), encoding="utf-8")


def test_next_takes_a_lane_so_two_sessions_never_rank_onto_one_item(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = str(_laned_store(tmp_path))

    assert _run("next", "product", "--items", store) == 0
    product = capsys.readouterr().out
    assert _run("next", "workflow", "--items", store) == 0
    workflow = capsys.readouterr().out

    assert "PL-PR0D" in product and "PL-W0RK" not in product
    assert "PL-W0RK" in workflow and "PL-PR0D" not in workflow
    assert "in the product lane" in product
    assert "in the workflow lane" in workflow


def test_next_without_a_lane_still_answers_for_the_whole_queue(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The split adds a way to ask; it does not change the default answer.

    The ranking is what must not change. This once also asserted the word
    "lane" was absent from the output, and `PL-0D4X` is what that cost: a
    session prompted for one lane read an answer from the other and had
    nothing in front of it saying so. The line below is the fix, and it says
    nothing about which items are offered or in what order.
    """
    assert _run("next", "--items", str(_laned_store(tmp_path))) == 0
    out = capsys.readouterr().out

    assert "PL-PR0D" in out and "PL-W0RK" in out and "PL-B0TH" in out
    assert "Set aside" not in out


def test_next_without_a_lane_names_the_lane_of_its_answer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The mismatch a lane-named prompt has to see, in the output it is reading.

    `PL-0D4X`: a session opened with "Next workflow item" ran the bare command
    and started the product-lane pick it was handed. The digest had named both
    lanes, but it is read once and scrolls away, so the fact has to be beside
    the answer rather than upstream of it.
    """
    store = _laned_store(tmp_path)
    _raise_to_p1(store / "PL-PR0D-x.md")

    assert _run("next", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert "Lane of this answer: PL-PR0D is product work (P1)." in out
    assert "The workflow lane's own pick is PL-W0RK (P2): Item PL-W0RK" in out
    assert "`docket next workflow`" in out
    # `PL-Z27P`: the band rides along even with no roadmap to read, because it
    # is the half of "why this one" that needs no plan. A bare id and title
    # here could not tell a `P1` on the gate from a `P3` placed nowhere, and
    # this line is one of the two places the project owner meets the other
    # lane at all.
    assert "PL-W0RK)" not in out


def test_the_lane_line_names_both_lanes_when_the_answer_is_in_neither(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Crossing work has no "other lane", so both are named rather than one.

    The sentence also says *why* it is unplaced, because the two reasons are
    recovered differently: a crossing item wants a session that can hold the
    whole change, an unplaced one wants somebody to write its `touches`.
    """
    assert _run("next", "--items", str(_laned_store(tmp_path))) == 0
    out = capsys.readouterr().out

    assert "PL-B0TH reaches both halves, so no lane places it." in out
    assert "product: PL-PR0D (P2): Item PL-PR0D" in out
    assert "workflow: PL-W0RK (P2): Item PL-W0RK" in out


def test_the_lane_line_is_silent_when_no_boundary_is_declared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fail closed, exactly as `Item.lane` does: no boundary, no lane."""
    assert _run("next", "--items", str(_store(tmp_path, READY))) == 0
    out = capsys.readouterr().out

    assert "PL-B1B1" in out
    assert "Lane of this answer" not in out


def test_a_lane_names_the_work_it_set_aside_rather_than_dropping_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A filter that silently drops part of a queue is how work goes missing."""
    assert _run("next", "workflow", "--items", str(_laned_store(tmp_path))) == 0
    out = capsys.readouterr().out

    assert "Set aside, reaching both halves (1): PL-B0TH" in out
    assert "`docket next all` offers these" in out


def test_a_lane_is_refused_when_no_boundary_is_declared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fail closed. A lane that quietly answers from the whole queue is the bug."""
    store = str(_store(tmp_path, READY))

    assert _run("next", "workflow", "--items", store) == 1
    out = capsys.readouterr().out
    assert "no `workflow_paths` are declared" in out
    assert "PL-B1B1" not in out


def test_an_unknown_lane_is_rejected_by_the_parser(tmp_path: Path) -> None:
    """Only the two sides are selectable; `crossing` is an outcome, not a request."""
    with pytest.raises(SystemExit):
        _run("next", "crossing", "--items", str(_laned_store(tmp_path)))


# `READY`'s id, band and capture date changed, for the `--oldest` tests below.
OLDER_P3 = (
    READY.replace("PL-B1B1", "PL-C2C2")
    .replace("priority: P1", "priority: P3")
    .replace("added: 2026-08-01", "added: 2026-07-01")
)
FEATURE = READY.replace("PL-B1B1", "PL-F3F3").replace("classes: perf", "classes: feature")


def test_next_oldest_hands_out_the_longest_waiting_and_names_the_plans_pick_last(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """End to end: age orders the answer, and the plan's own pick is named last.

    The older item is `P3` and the newer `P1`, so the two orders disagree -
    the case the footer exists for, since a session handed work by age must
    see what the plan would have handed it instead (`PL-Q89J`).
    """
    _own_settings(tmp_path)
    assert _run("next", "--oldest", "--items", str(_store(tmp_path, READY, OLDER_P3))) == 0
    out = capsys.readouterr().out

    assert out.index("1. P3 PL-C2C2") < out.index("2. P1 PL-B1B1")
    assert "Added 2026-07-01, 54 days waiting." in out
    assert (
        out.rstrip().splitlines()[-1] == "The plan's own pick is PL-B1B1 (P1): `docket next all`."
    )


def test_next_oldest_composes_with_a_lane_and_an_effort(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The lane filters first, as it does for the plan's ranking, and the footer
    names the plan's pick for the same lane and effort."""
    assert (
        _run("next", "product", "--oldest", "--effort", "S", "--items", str(_laned_store(tmp_path)))
        == 0
    )
    answer, footer = capsys.readouterr().out.split("The plan's own pick")

    assert "1. P2 PL-PR0D" in answer and "PL-W0RK" not in answer
    assert footer.startswith(
        " in the product lane is PL-PR0D (P2): `docket next product --effort S`."
    )


def test_next_oldest_lists_decisions_on_a_line_of_their_own(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unanswered decision is named, never ranked, however long it has waited."""
    decision = OLDER_P3.replace("status: ready", "status: needs-decision")
    assert _run("next", "--oldest", "--items", str(_store(tmp_path, READY, decision))) == 0
    out = capsys.readouterr().out

    assert "  1. P1 PL-B1B1" in out and "  2. " not in out
    assert (
        "Waiting on a decision, oldest first (1): PL-C2C2 (added 2026-07-01, 54 days waiting)."
        in out
    )


# A `P1` at `needs-decision`, older than `OLDER_P3`: ranked, it would have been pick 1.
DECISION = (
    READY.replace("PL-B1B1", "PL-D3C1")
    .replace("status: ready", "status: needs-decision")
    .replace("added: 2026-08-01", "added: 2026-06-30")
)


def test_next_names_decisions_beneath_the_picks_and_ranks_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Bare `next` offers only work a session can start, and names the rest (`PL-JW39`)."""
    assert _run("next", "--items", str(_store(tmp_path, DECISION, OLDER_P3))) == 0
    out = capsys.readouterr().out

    assert "  1. P3 PL-C2C2" in out and "  2. " not in out
    assert (
        "Waiting on a decision, oldest first (1): PL-D3C1 (added 2026-06-30, 55 days waiting)."
        in out
    )
    assert "a session handed one as a pick could only read it and stop" in out


def test_next_cuts_the_decisions_line_to_the_limit_and_counts_the_rest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Forty open decisions print one line, not forty."""
    later = [
        DECISION.replace("PL-D3C1", identifier).replace("2026-06-30", added)
        for identifier, added in (("PL-D3C2", "2026-07-02"), ("PL-D3C3", "2026-07-03"))
    ]
    store = str(_store(tmp_path, OLDER_P3, DECISION, *later))

    assert _run("next", "--limit", "1", "--items", store) == 0
    out = capsys.readouterr().out

    assert (
        "Waiting on a decision, oldest first (3): PL-D3C1 (added 2026-06-30, 55 days waiting), "
        "and 2 more (`--limit` shows them)." in out
    )


def test_next_names_the_decisions_when_nothing_else_is_ready(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A queue of decisions alone does not answer "nothing is ready" and stop there."""
    assert _run("next", "--items", str(_store(tmp_path, DECISION))) == 0
    out = capsys.readouterr().out

    assert "Nothing is ready to start." in out
    assert "Waiting on a decision, oldest first (1): PL-D3C1" in out


def test_the_digest_never_opens_on_a_decision(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The digest's `Top:` is `recommend`'s first pick, so it follows `next` unchanged."""
    assert _run("digest", "--items", str(_store(tmp_path, DECISION, OLDER_P3))) == 0
    out = capsys.readouterr().out

    assert "Top: PL-C2C2" in out
    assert "Top: PL-D3C1" not in out


def test_next_without_oldest_still_ranks_new_work(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The flag filters only under itself: a bare `next` is the plan's ranking,
    new work included, with none of `--oldest`'s lines."""
    store = str(_store(tmp_path, READY, FEATURE))

    assert _run("next", "--items", store) == 0
    plain = capsys.readouterr().out
    assert _run("next", "--oldest", "--items", store) == 0
    oldest = capsys.readouterr().out

    assert "PL-F3F3" in plain
    assert "longest-waiting" not in plain and "The plan's own pick" not in plain
    assert "PL-F3F3" not in oldest.split("The plan's own pick")[0]
    assert "Left out as new work, classed feature or planning: 1 item(s)" in oldest


@pytest.mark.parametrize("oldest", [(), ("--oldest",)], ids=["plan", "oldest"])
@pytest.mark.parametrize("limit", ["0", "-2"])
def test_next_refuses_a_limit_below_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], oldest: tuple[str, ...], limit: str
) -> None:
    """A limit that cannot be honoured is refused, never sliced into a false answer.

    Zero said "Nothing is ready to start" over a queue holding work, and a
    negative value sliced the ranking from its end (`PL-RMN8`).
    """
    store = str(_store(tmp_path, READY))

    with pytest.raises(SystemExit) as stop:
        _run("next", *oldest, "--limit", limit, "--items", store)

    assert stop.value.code != 0
    captured = capsys.readouterr()
    assert f"argument --limit: must be 1 or more, got {limit}" in captured.err
    assert "Nothing is ready to start" not in captured.out
    assert "No owed work is ready to start" not in captured.out
    assert _run("next", *oldest, "--limit", "1", "--items", store) == 0
    assert "PL-B1B1" in capsys.readouterr().out


@pytest.mark.parametrize("limit", ["0", "-1"])
def test_concurrent_refuses_a_limit_below_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], limit: str
) -> None:
    """PL-HY56: a zero or negative count used to be answered with a batch of one.

    It goes through `_at_least_one`, as `next`'s does, so it is refused when
    the arguments are parsed.
    """
    store = str(_store(tmp_path, READY))

    with pytest.raises(SystemExit) as stop:
        _run("concurrent", "--limit", limit, "--items", store)

    assert stop.value.code != 0
    captured = capsys.readouterr()
    assert f"argument --limit: must be 1 or more, got {limit}" in captured.err
    assert "A batch that can be worked at once" not in captured.out
    assert _run("concurrent", "--limit", "1", "--items", store) == 0
    assert "A batch that can be worked at once (1 items, best-first)" in capsys.readouterr().out


def _offer_store(tmp_path: Path) -> str:
    """`PL-4ZK8`'s store: each kind of item `next` keeps out of its picks, and two it offers.

    Real git, so `PL-0001` is in flight on a live claim (`_flight_repo`). Each
    item declares a file no other declares, and the blocker is not in the
    store, so contention cannot be what keeps any of them out of the batch.
    """
    root = _flight_repo(tmp_path, "PL-0001 Do the thing")
    kinds = {
        "PL-B1B1": ("P1", "ready", "b.py"),
        "PL-D3C1": ("P1", "needs-decision", "c.py"),
        "PL-K5K5": ("P1", "blocked\nblocked-by: PL-Z9Z9", "d.py"),
        "PL-F0F0": ("P0", "needs-decision", "e.py"),
    }
    for identifier, (priority, status, path) in kinds.items():
        document = (
            READY.replace("PL-B1B1", identifier)
            .replace("priority: P1", f"priority: {priority}")
            .replace("status: ready", f"status: {status}")
            .replace("touches: a.py", f"touches: {path}")
        )
        (root / "items" / f"{identifier}.md").write_text(document, encoding="utf-8")
    return str(root / "items")


def test_concurrent_batch_offers_only_startable_work(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The bare batch is `next`'s population, so a fan-out can paste it as it stands (`PL-4ZK8`).

    The decision, the blocked item and the one in flight each held a row, and
    a session handed any of them could not start it. The `P0` decision stays,
    as it does under `next`.
    """
    store = _offer_store(tmp_path)

    assert main(["--items", store, "--today", "2026-08-23", "concurrent"]) == 0
    batch = capsys.readouterr().out.split("\n\n")[0]

    assert batch.splitlines() == [
        "A batch that can be worked at once (2 items, best-first):",
        "  P0 PL-F0F0 A ready item",
        "  P1 PL-B1B1 A ready item",
    ]


def test_concurrent_names_the_decisions_and_in_flight_work_beneath_the_batch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """What the batch leaves out is named one line lower, on `next`'s own two lines.

    Dropped silently, a decision the owner could answer in the sitting would
    vanish from the command a fan-out reads. The `<id>` form is unchanged: a
    free item somebody is already working stays in its answer, flagged.
    """
    store = _offer_store(tmp_path)

    assert main(["--items", store, "--today", "2026-08-23", "concurrent"]) == 0
    beneath = capsys.readouterr().out.split("\n\n", 1)[1]
    assert main(["--items", store, "--today", "2026-08-23", "concurrent", "PL-B1B1"]) == 0
    against_one = capsys.readouterr().out

    assert (
        "Waiting on a decision, oldest first (1): PL-D3C1 (added 2026-08-01, 22 days waiting)."
        in beneath
    )
    assert "a session handed one as a pick could only read it and stop" in beneath
    assert "Excluded, already in flight: PL-0001 (live claim)" in beneath
    assert "    PL-0001 A ready item [IN FLIGHT]" in against_one


def test_concurrent_can_draw_the_batch_from_the_current_step_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--in-scope` hands a fan-out clearing the gate its startable entries alone (`PL-7B3G`).

    The gate entry is `P3` and the two the step does not include are `P1`, each
    on a file of its own, so neither the band nor a shared file is what keeps
    them out: one no section places, and one the gate's own milestone scopes,
    which clearing the gate comes before. `--limit` cannot reach past the
    narrowed population, and the bare batch still offers all three.
    """
    store = str(
        _wave_project(
            tmp_path,
            READY.replace("priority: P1", "priority: P3"),
            READY.replace("PL-B1B1", "PL-C2C2").replace("touches: a.py", "touches: c.py"),
            READY.replace("PL-B1B1", "PL-D4D4").replace("touches: a.py", "touches: d.py"),
        )
    )
    scoped_roadmap = WAVE_ROADMAP.replace(
        "A displayed clinical unit.", "1. **A displayed clinical unit** (queue item `PL-D4D4`)."
    )
    (tmp_path / "ROADMAP.md").write_text(scoped_roadmap, encoding="utf-8")

    assert _run("concurrent", "--in-scope", "--limit", "3", "--items", store) == 0
    scoped = capsys.readouterr().out.split("\n\n")[0]
    assert _run("concurrent", "--items", store) == 0
    whole = capsys.readouterr().out.split("\n\n")[0]

    assert scoped.splitlines() == [
        "A batch that can be worked at once (1 items, best-first), drawn only from work "
        "on the debt gate recorded under v0.4.0 — the teachable case:",
        "  P3 PL-B1B1 A ready item",
    ]
    assert [line.split()[1] for line in whole.splitlines()[1:]] == ["PL-C2C2", "PL-D4D4", "PL-B1B1"]


@pytest.mark.parametrize(
    ("version", "named", "said"),
    [
        (None, (), "no ROADMAP.md to read: there is no step for `--in-scope` to draw from"),
        ("0.4.0", (), "the plan names no milestone for the step the project is on"),
        ("0.2.5", ("PL-B1B1",), "`--in-scope` narrows the bare batch only"),
    ],
    ids=["no roadmap", "no milestone for the step", "an item named"],
)
def test_concurrent_in_scope_offers_nothing_it_cannot_scope(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    version: str | None,
    named: tuple[str, ...],
    said: str,
) -> None:
    """Never the whole queue, and never one item's collisions narrowed (`PL-7B3G`).

    A batch drawn from everything under a flag that asked for the step's scope
    would hand a fan-out work the step does not include with nothing saying so,
    and a collision with work outside the step is still a collision. Version
    0.4.0 is past this roadmap's last row, so the beat is to scope a milestone
    nobody has written, and no section is the step's.
    """
    if version is None:
        store = _store(tmp_path, READY)
    else:
        store = _wave_project(tmp_path, READY)
        (tmp_path / "pyproject.toml").write_text(f'version = "{version}"\n', encoding="utf-8")

    assert _run("concurrent", *named, "--in-scope", "--items", str(store)) == 1

    out = capsys.readouterr().out
    assert said in out
    assert "A batch" not in out
    assert "A ready item" not in out


def test_concurrent_in_scope_names_a_plan_list_it_could_not_read_whole(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A gate entry carried on from the margin is declined, so the scope may be short (`PL-MFVV`).

    The batch is still given from what was read, and the command names the
    entry and exits non-zero beneath it, as `wave` and `picks` do (`PL-GMR6`).
    """
    store = _wave_project(tmp_path, READY)
    (tmp_path / "ROADMAP.md").write_text(
        WAVE_ROADMAP.replace("The one entry on this gate", "The one entry\non this gate"),
        encoding="utf-8",
    )

    assert _run("concurrent", "--in-scope", "--items", str(store)) == 1

    out = capsys.readouterr().out
    assert "  P1 PL-B1B1 A ready item" in out
    assert "A list the plan is read from was not read whole, so a count above may be short:" in out


#: A second ready item, whose id `CARRIED_ID_ROADMAP` carries on from the
#: margin of the gate's one entry.
CARRIED = READY.replace("PL-B1B1", "PL-Z9Z9").replace("A ready item", "Another ready item")
#: `WAVE_ROADMAP` with that entry carried on from the margin, which the list
#: walker declines by name, so the id on the carried line drops out of the plan.
CARRIED_ID_ROADMAP = WAVE_ROADMAP.replace(
    "- PL-B1B1 (S) The one entry on this gate",
    "- PL-B1B1 and\nPL-Z9Z9 (S) The one entry on this gate",
)


@pytest.mark.parametrize(
    "command", [("status",), ("show", "PL-Z9Z9"), ("next",), ("next", "--oldest")]
)
def test_status_show_and_next_name_a_plan_list_they_could_not_read_whole(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], command: tuple[str, ...]
) -> None:
    """An id the walker declined is no id the plan placed nowhere (`PL-L4X3`).

    Each of these answered from `Scope`, which carries no `Wave.unread`, so the
    carried-on `PL-Z9Z9` was unmarked, placed by no section, or ranked on its
    band alone at exit 0, where `wave` names the line and exits 1. Each still
    answers from what was read, names the entry as `wave` does, and exits 1.
    """
    store = _wave_project(tmp_path, READY, CARRIED)
    (tmp_path / "ROADMAP.md").write_text(CARRIED_ID_ROADMAP, encoding="utf-8")

    assert _run(*command, "--items", str(store)) == 1

    out = capsys.readouterr().out
    assert "PL-Z9Z9" in out
    assert (
        "A list the plan is read from was not read whole, so a placement above may be missing:"
        in out
    )
    assert "  line 23, in the v0.4.0 section: this line carries on the entry above it" in out


def test_next_oldest_reads_what_counts_as_new_work_from_the_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A setting the loader dropped would look applied and not be, so it is read
    end to end: declared empty, nothing is left out."""
    store = str(_store(tmp_path, FEATURE))
    (tmp_path / "docket.toml").write_text("[docket]\nnew_work_classes = []\n", encoding="utf-8")

    assert _run("next", "--oldest", "--items", store) == 0
    out = capsys.readouterr().out

    assert "  1. P1 PL-F3F3" in out
    assert "Left out as new work" not in out


def test_the_digest_names_each_lane_s_pick_for_a_parallel_session(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The digest is read before a session would think to ask for a lane."""
    assert _run("digest", "--items", str(_laned_store(tmp_path))) == 0
    out = capsys.readouterr().out

    assert "By lane, for a second session: product PL-PR0D (P2), workflow PL-W0RK (P2)" in out
    assert "1 in neither lane" in out


def test_the_digest_lane_line_says_what_each_pick_buys(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The offer the project owner has no other way to judge (`PL-WYKF`).

    A simulator item's title describes something they already have an opinion
    about; an apparatus item's does not, and the lane line is the one place the
    digest names the workflow pick. So it carries the payoff below it, on its
    own line, where a pick has one.
    """
    store = _laned_store(tmp_path)
    work = store / "PL-W0RK-x.md"
    work.write_text(
        work.read_text(encoding="utf-8").replace(
            "added: 2026-08-01\n", "added: 2026-08-01\npayoff: the doc check stops lying\n"
        ),
        encoding="utf-8",
    )

    assert _run("digest", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert "PL-W0RK payoff: the doc check stops lying" in out
    assert "PL-PR0D payoff" not in out


def test_the_digest_says_nothing_about_lanes_when_no_boundary_is_declared(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A line costing every session's context needs a project that asked for it."""
    assert _run("digest", "--items", str(_store(tmp_path, READY))) == 0
    out = capsys.readouterr().out

    assert "Top: PL-B1B1" in out
    assert "By lane" not in out


def test_the_digest_lane_line_names_an_empty_lane_rather_than_omitting_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Silence about one lane reads as 'no lanes here' to the session in it."""
    items = tmp_path / "docs" / "items"
    items.mkdir(parents=True)
    (items.parent / "docket.toml").write_text(
        '[docket]\nworkflow_paths = ["tools"]\n', encoding="utf-8"
    )
    (items / "only-product.md").write_text(
        "---\nid: PL-PR0D\ntitle: Item PL-PR0D\npriority: P2\neffort: S\nstatus: ready\n"
        "classes: perf\ntouches: src/core/blood.py\nadded: 2026-08-01\n---\n\n"
        "**Problem.** P\n**Why it matters.** W\n**Done when.** D\n",
        encoding="utf-8",
    )

    assert _run("digest", "--items", str(items)) == 0
    out = capsys.readouterr().out

    assert "product PL-PR0D (P2), workflow none" in out
    assert "in neither lane" not in out


def _focus(items: Path, lane: str) -> None:
    """Declare a focus beside the boundary `_laned_store` draws."""
    config = items.parent / "docket.toml"
    config.write_text(config.read_text(encoding="utf-8") + f'focus = "{lane}"\n', encoding="utf-8")


def test_the_digest_leads_with_the_product_pick_under_product_focus(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-2CPD`. Under product focus the unlaned top was a workflow item.

    The `Top:` line is the first pick a session reads at launch, before any
    skill has loaded, so it names the focus lane's pick and says that it does.
    The lane line below it is unchanged.
    """
    store = _laned_store(tmp_path)
    _raise_to_p1(store / "PL-W0RK-x.md")
    _focus(store, "product")

    assert _run("digest", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert "  Top, product focus: PL-PR0D Item PL-PR0D" in out
    assert "Top: " not in out
    assert "By lane, for a second session: product PL-PR0D (P2), workflow PL-W0RK (P1)" in out


def test_the_digest_top_line_ranks_every_lane_without_a_focus(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The control for the test above: the same store, with no focus declared."""
    store = _laned_store(tmp_path)
    _raise_to_p1(store / "PL-W0RK-x.md")

    assert _run("digest", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert "  Top: PL-W0RK Item PL-W0RK" in out
    assert "focus" not in out


def test_the_digest_says_when_the_focus_lane_has_nothing_to_start(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An empty focus lane is said, not filled with the other lane's pick."""
    store = _laned_store(tmp_path)
    (store / "PL-PR0D-x.md").unlink()
    _focus(store, "product")

    assert _run("digest", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert "  Top, product focus: nothing in the product lane can start" in out
    assert "Top, product focus: PL-W0RK" not in out


def test_next_with_no_lane_ranks_the_lane_the_focus_declares(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-2X23`. The focus is in the file, so a session need not remember it.

    The workflow item outranks the product one, so a run that ignored the focus
    would lead with it.
    """
    store = _laned_store(tmp_path)
    _raise_to_p1(store / "PL-W0RK-x.md")
    _focus(store, "product")

    assert _run("next", "--items", str(store)) == 0
    out = capsys.readouterr().out

    first = out.splitlines()[0]
    assert "in the product lane" in first
    assert "`docket next all`" in first
    assert "1. P2 PL-PR0D" in out
    assert "PL-W0RK" not in out


def test_next_all_ranks_the_whole_queue_whatever_the_focus(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """With `all`, a focus changes nothing, and with no focus a bare `next` is the same as `all`."""
    store = _laned_store(tmp_path)
    _raise_to_p1(store / "PL-W0RK-x.md")

    assert _run("next", "--items", str(store)) == 0
    unfocused = capsys.readouterr().out
    _focus(store, "product")
    assert _run("next", "all", "--items", str(store)) == 0

    assert capsys.readouterr().out == unfocused
    assert "1. P1 PL-W0RK" in unfocused


def test_a_named_lane_outranks_the_focus(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _laned_store(tmp_path)
    _focus(store, "product")

    assert _run("next", "workflow", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert "1. P2 PL-W0RK" in out
    assert "`focus`" not in out


def test_next_says_when_the_focus_lane_has_nothing_to_start(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _laned_store(tmp_path)
    (store / "PL-PR0D-x.md").unlink()
    _focus(store, "product")

    assert _run("next", "--items", str(store)) == 0
    first = capsys.readouterr().out.splitlines()[0]

    assert first.startswith("Nothing is ready to start in the product lane")
    assert "`docket next all`" in first


def test_next_oldest_reads_the_whole_queue_whatever_the_focus(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """What a focus leaves out is part of what has been forgotten."""
    store = _laned_store(tmp_path)
    _focus(store, "product")

    assert _run("next", "--oldest", "--items", str(store)) == 0
    out = capsys.readouterr().out

    assert "PL-W0RK" in out
    assert "PL-PR0D" in out
    assert "`docket next all`" in out


def test_a_focus_with_no_boundary_declared_is_refused_rather_than_ignored(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _laned_store(tmp_path)
    (store.parent / "docket.toml").write_text('[docket]\nfocus = "product"\n', encoding="utf-8")

    assert _run("next", "--items", str(store)) == 1
    assert "`docket next all`" in capsys.readouterr().out


# --- reading a closed item's recorded `verify:` from real git ----------------
#
# `test_vcs.py` injects git and asserts the narrowing; this asserts the command
# spellings, which a stub cannot. Three of them are new here - a `...` diff, a
# working-tree diff, and an `ls-tree` of the items directory - and a
# misspelling in any of them fails silently, because `_run_git` answers a
# failed command with empty output and an empty answer is "nothing rewritten".

RECORDED_ITEM = """---
id: PL-K7QX
title: Do the thing
priority: P2
effort: S
status: done
classes: perf
touches: a.py
added: 2026-08-01
closed: 2026-08-02
pr: 148
verify: pytest recorded
---

**Problem.** x

**Why it matters.** y

**Done when.** z
"""


def _verify_record_repo(tmp_path: Path) -> Path:
    """A checkout whose default branch holds one closed item, with a branch off it."""
    root = tmp_path / "repo"
    (root / "docs" / "items").mkdir(parents=True)
    (root / "docs" / "items" / "PL-K7QX-a.md").write_text(RECORDED_ITEM, encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        subprocess.run(["git", "config", name, value], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "checkout", "-qb", "work"], cwd=root, check=True, capture_output=True)
    return root


def _rewrite_verify(root: Path, command: str) -> None:
    path = root / "docs" / "items" / "PL-K7QX-a.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace("verify: pytest recorded", f"verify: {command}"),
        encoding="utf-8",
    )


def test_an_untouched_closed_item_is_not_read_from_a_real_checkout(tmp_path: Path) -> None:
    root = _verify_record_repo(tmp_path)

    assert records_on_base(root, {"PL-K7QX": "PL-K7QX-a.md"}).records == ()


def test_an_uncommitted_rewrite_is_read_from_a_real_checkout(tmp_path: Path) -> None:
    # `make check` runs before the commit, which is when restoring the recorded
    # command costs nothing.
    root = _verify_record_repo(tmp_path)
    _rewrite_verify(root, "pytest rewritten")

    assert records_on_base(root, {"PL-K7QX": "PL-K7QX-a.md"}).commands == {
        "PL-K7QX": "pytest recorded"
    }


def test_a_committed_rewrite_is_read_from_a_real_checkout(tmp_path: Path) -> None:
    # And CI runs after it, on a pull request, where the edit is committed and
    # the working-tree diff is empty.
    root = _verify_record_repo(tmp_path)
    _rewrite_verify(root, "pytest rewritten")
    subprocess.run(["git", "commit", "-qam", "rewrite"], cwd=root, check=True, capture_output=True)

    assert records_on_base(root, {"PL-K7QX": "PL-K7QX-a.md"}).commands == {
        "PL-K7QX": "pytest recorded"
    }


def test_a_retitled_item_is_still_found_in_a_real_checkout(tmp_path: Path) -> None:
    # Retitling renames the file, so the base does not hold the tree's path.
    root = _verify_record_repo(tmp_path)
    _rewrite_verify(root, "pytest rewritten")
    subprocess.run(
        ["git", "mv", "docs/items/PL-K7QX-a.md", "docs/items/PL-K7QX-b.md"],
        cwd=root,
        check=True,
        capture_output=True,
    )

    assert records_on_base(root, {"PL-K7QX": "PL-K7QX-b.md"}).commands == {
        "PL-K7QX": "pytest recorded"
    }


# --- which open items' commands a branch wrote (`PL-1P5V`) --------------------
#
# The capture date says when an item arrived, never when its command was
# written, so a rule dated by capture misses every command written afterwards
# for an older item. The branch that changes the command is where it was
# written, and these read that from a real checkout.

LEGACY_COMMAND = "uv run pytest tests/unit/test_a.py"
OPEN_ITEM = (
    RECORDED_ITEM.replace("status: done", "status: ready")
    .replace("closed: 2026-08-02\npr: 148\n", "")
    .replace("verify: pytest recorded", f"verify: {LEGACY_COMMAND}")
)


def _trend_store(tmp_path: Path, *, lanes: bool = True) -> Path:
    """A store with closures on both sides of the boundary, a week apart."""
    items = tmp_path / "docs" / "items"
    items.mkdir(parents=True)
    declared = 'workflow_paths = ["tools"]\n' if lanes else ""
    (items.parent / "docket.toml").write_text(f"[docket]\n{declared}", encoding="utf-8")
    brief = "**Problem.** P\n**Why it matters.** W\n**Done when.** D\n"
    for ident, touches, closed, effort in (
        ("PL-4401", "src/core.py", "2026-08-25", "M"),
        ("PL-4402", "tools/x.py", "2026-08-25", "S"),
        ("PL-4403", "tools/y.py", "2026-09-02", "S"),
        ("PL-4404", "tools/x.py, src/core.py", "2026-09-02", "S"),
    ):
        (items / f"{ident}-x.md").write_text(
            f"---\nid: {ident}\ntitle: Item {ident}\npriority: P2\neffort: {effort}\n"
            f"status: done\nclasses: perf\ntouches: {touches}\nadded: 2026-08-01\n"
            f"closed: {closed}\n---\n\n{brief}",
            encoding="utf-8",
        )
    return items


def test_trend_reports_each_measure_and_names_the_work_no_lane_could_place(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Three columns, and the crossing item visible rather than folded into a side."""
    store = str(_trend_store(tmp_path))

    assert main(["trend", "--items", store, "--no-git", "--today", "2026-09-05"]) == 0
    out = capsys.readouterr().out

    assert "closed items" in out and "weighted" in out
    rows = {line.split()[0]: line.split()[1:] for line in out.splitlines() if line[:2] == "20"}
    # Week one: one product `M` against one workflow `S`. Half the items and a
    # quarter of the weight - the correction the second column exists to make.
    assert rows["2026-08-25..08-31"] == ["1/1", "0", "0", "50%", "1/3", "25%"]
    # Week two: the crossing item counted in its own column, and left out of
    # the share rather than folded into either side.
    assert rows["2026-09-01..09-05"] == ["1/0", "1", "0", "100%", "1/0", "100%"]


def test_trend_omits_the_churn_columns_under_no_git(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Absent rather than zero: a zero would read as a week nobody wrote code in.

    Named for the cause it runs. `--no-git` asks git nothing, which the key
    words differently from a git that could not be read (`PL-PWH6`).
    """
    store = str(_trend_store(tmp_path))

    assert main(["trend", "--items", store, "--no-git", "--today", "2026-09-05"]) == 0
    out = capsys.readouterr().out

    assert "churn" in out  # the legend still explains why it is missing
    assert "appar./product" not in out


def test_trend_refuses_a_project_that_has_not_drawn_the_boundary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Fails closed like the lane arguments: with no boundary there are no halves."""
    store = str(_trend_store(tmp_path, lanes=False))

    assert main(["trend", "--items", store, "--no-git", "--today", "2026-09-05"]) == 1
    out = capsys.readouterr().out

    assert "no `workflow_paths` are declared" in out
    assert "closed items" not in out


def test_trend_takes_a_day_at_a_time_when_asked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = str(_trend_store(tmp_path))

    assert (
        main(["trend", "--items", store, "--no-git", "--by", "day", "--today", "2026-09-05"]) == 0
    )
    out = capsys.readouterr().out

    labels = [line.split()[0] for line in out.splitlines() if line[:2] == "20"]
    assert labels == ["2026-08-25", "2026-09-02"]


def test_trend_rejects_a_window_it_does_not_have(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        main(["trend", "--items", str(_trend_store(tmp_path)), "--by", "fortnight"])


UNTRIAGED_CAPTURE = """---
id: PL-C2C2
title: An untriaged capture
status: untriaged
added: 2026-08-02
---

**Problem.** something was noticed
"""


def test_next_reports_the_same_open_count_as_status(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """One store, one number labelled "open" - whichever command prints it.

    `PL-ZWBK`: `cmd_next` computed its own count from `report.open_items`,
    which is the set that is a candidate for *work* and so leaves untriaged
    captures out. `status`, `list` and the digest all go through
    `render.open_count`, which adds them back. So the two disagreed by exactly
    the untriaged count, and disagreed most after a capture-heavy session,
    which is when the backlog most needs stating at full size.

    Asserting the two agree rather than asserting a literal, because the bug
    was a divergence rather than a wrong constant.
    """
    items = _store(tmp_path, READY, UNTRIAGED_CAPTURE)
    assert _run("next", "--items", str(items)) == 0
    next_out = capsys.readouterr().out
    assert _run("list", "--items", str(items)) == 0
    list_out = capsys.readouterr().out

    # regex: the count inside a sentence each command prints, which has no
    # reader of its own.
    from_next = re.search(r"(\d+) open\. Suggested next", next_out)
    # regex: the count in the list's heading, for the same reason.
    from_list = re.search(r"Docket: (\d+) open", list_out)
    assert from_next and from_list, (next_out, list_out)
    assert from_next.group(1) == from_list.group(1) == "2", (next_out, list_out)


# `PL-7QKY`: `show` is where a notes thread becomes reachable. It is the
# command a session runs having been handed an item, which is the path
# `docket next` never sees, and the file's own "read this if your task touches
# an open thread" cannot be evaluated without reading the file.

NOTES_ITEM = """---
id: PL-B1B1
title: A ready item
priority: P1
effort: S
status: ready
classes: perf
touches: a.py
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""


def _notes_project(tmp_path: Path, notes_file: str = "NOTES.md") -> Path:
    store = _store(tmp_path, NOTES_ITEM)
    (tmp_path / "docket.toml").write_text(
        f'[docket]\nnotes_file = "{notes_file}"\n', encoding="utf-8"
    )
    (tmp_path / "NOTES.md").write_text(
        "# Notes\n\n## Open thread: the chart - PL-B1B1\n\nBody.\n\n"
        "## Another thread\n\nMentions PL-B1B1 in passing.\n",
        encoding="utf-8",
    )
    return store


def test_show_names_the_notes_threads_that_concern_the_item(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The pointer, with the line to jump to and which kind of mention it is."""
    store = _notes_project(tmp_path)

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert "notes: 2 thread(s) in NOTES.md name PL-B1B1" in out
    assert "NOTES.md:3 (about) Open thread: the chart - PL-B1B1" in out
    assert "NOTES.md:7 (mentions) Another thread" in out
    assert "Whether a thread is still true is not something this can tell you." in out


def _payoff_store(tmp_path: Path) -> Path:
    """A ready item carrying one line of what closing it buys."""
    return _store(
        tmp_path,
        READY.replace(
            "added: 2026-08-01\n",
            "added: 2026-08-01\npayoff: the induction plot stops implying a measurement\n",
        ),
    )


def test_show_names_what_the_item_buys_under_its_band(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`show` is the path a named item arrives on, and it skips `next` entirely.

    So without this the surface the project owner reaches most carries the
    band, the effort and the gate relation - every decidable fact - and nothing
    saying what the work is for (`PL-WYKF`).
    """
    assert _run("show", "PL-B1B1", "--items", str(_payoff_store(tmp_path))) == 0
    lines = capsys.readouterr().out.splitlines()

    assert "  payoff: the induction plot stops implying a measurement" in lines
    assert lines.index("  payoff: the induction plot stops implying a measurement") == 2


def test_show_says_nothing_where_the_item_carries_no_payoff(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run("show", "PL-B1B1", "--items", str(_store(tmp_path, READY))) == 0

    assert "payoff" not in capsys.readouterr().out


def test_show_says_what_changed_since_an_item_was_filed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An old item describes the tree it was filed against, so `show` says how that tree moved.

    Real git, dated commits on both sides of `added:`, because the date
    boundary and the deletion are what git has to be asked correctly for: a
    change made before filing is not a change since, and a deleted path is
    reported as gone rather than as unchanged (`PL-TQN2`).
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    (root / "items" / "PL-B1B1-ready.md").write_text(
        READY.replace(
            "touches: a.py", "touches: kept.py, changed.py, gone.py, planned.py, é.py"
        ).replace("added: 2026-08-01", "added: 2026-08-05")
    )

    def commit(when: str, message: str) -> None:
        dated = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
        for args in (["add", "-A"], ["commit", "-qm", message]):
            subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, env=dated)

    subprocess.run(["git", "-c", "init.defaultBranch=main", "init", "-q", str(root)], check=True)
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        subprocess.run(["git", "config", name, value], cwd=root, check=True)
    for name in ("kept.py", "changed.py", "gone.py", "é.py"):
        (root / name).write_text("one\n")
    commit("2026-08-01T12:00:00+00:00", "base")
    (root / "changed.py").write_text("two\n")
    commit("2026-08-02T12:00:00+00:00", "a change before the item was filed")
    (root / "changed.py").write_text("three\n")
    (root / "é.py").write_text("two\n")
    commit("2026-08-15T12:00:00+00:00", "a change after it")
    (root / "gone.py").unlink()
    commit("2026-08-16T12:00:00+00:00", "delete a path the item names")

    assert _run_with_git("show", "PL-B1B1", "--items", str(root / "items")) == 0

    lines = capsys.readouterr().out.splitlines()
    assert (
        "  filed 2026-08-05, 19 days ago - since then,"
        " counting commits on or after that date (UTC):" in lines
    )
    assert "    kept.py - unchanged" in lines
    assert "    changed.py - changed by 1 commit" in lines
    # git quotes this name unless asked for its bytes, and a quoted name matches nothing.
    assert "    é.py - changed by 1 commit" in lines
    assert "    gone.py - gone - a commit since then deleted it" in lines
    assert (
        "    planned.py - not in the tree, and untouched since -"
        " a file the work creates, or one gone before" in lines
    )
    assert any(
        line.startswith("  RE-CONFIRM before starting: filed more than 14 days ago")
        for line in lines
    )


def test_check_advises_on_a_stale_touches_path_in_a_real_repository(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Real git, because the read's spelling and its wiring into `check` are what this proves.

    A deleted file and a deleted directory are named with the commit that
    removed them, a file never committed - one the work will create - is not,
    and the run still passes (`PL-8JY7`).
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    (root / "items" / _filename(READY)).write_text(
        READY.replace("touches: a.py", "touches: a.py, gone.py, old/, planned.py")
    )

    def git(*args: str) -> str:
        done = subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)
        return done.stdout.strip()

    git("-c", "init.defaultBranch=main", "init", "-q")
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git("config", name, value)
    (root / "old").mkdir()
    for name in ("a.py", "gone.py", "old/x.py"):
        (root / name).write_text("one\n")
    git("add", "-A")
    git("commit", "-qm", "base")
    git("rm", "-rq", "gone.py", "old")
    git("commit", "-qm", "delete paths the open item names")
    removed = git("rev-parse", "--short", "HEAD")

    assert _run_with_git("check", "--items", str(root / "items")) == 0

    assert (
        "1 open item declares a `touches` path this tree lacks and its history held: "
        f"PL-B1B1 gone.py (last changed by {removed}), old/ (last changed by {removed})."
    ) in capsys.readouterr().out


def test_show_asks_for_re_confirmation_only_past_the_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Day 14 is inside the line and day 15 past it, and the setting moves it."""
    store = _store(tmp_path, READY.replace("added: 2026-08-01", "added: 2026-08-10"))

    for today, fires in (("2026-08-24", False), ("2026-08-25", True)):
        assert main(["show", "PL-B1B1", "--items", str(store), "--no-git", "--today", today]) == 0
        assert ("RE-CONFIRM before starting" in capsys.readouterr().out) is fires

    (tmp_path / "docket.toml").write_text("[docket]\nrecheck_after_days = 30\n", encoding="utf-8")
    assert (
        main(["show", "PL-B1B1", "--items", str(store), "--no-git", "--today", "2026-08-25"]) == 0
    )
    assert "RE-CONFIRM" not in capsys.readouterr().out


def test_show_says_the_commits_were_not_read_rather_than_that_nothing_changed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Under `--no-git` the tree still answers whether a path is there; the history answers nothing.

    "Unchanged" there would be a claim about a read that was never made, and
    it is the one reading that tells a session the old brief is still safe.
    """
    store = _store(tmp_path, READY.replace("touches: a.py", "touches: a.py, b.py"))
    (tmp_path / "a.py").write_text("here\n")

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    lines = capsys.readouterr().out.splitlines()
    assert (
        "  filed 2026-08-01, 23 days ago - commits since then not read: `--no-git` asks git nothing"
        in lines
    )
    assert "    a.py - in the tree" in lines
    assert "    b.py - not in the tree" in lines
    assert not any("unchanged" in line or "0 commits" in line for line in lines)


def test_show_says_an_undated_item_has_no_known_age_and_a_closed_one_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No re-confirm line has to mean "young", so an undated item says its age is unknown."""
    store = _store(tmp_path, READY.replace("added: 2026-08-01\n", ""))
    assert _run("show", "PL-B1B1", "--items", str(store)) == 0
    assert "filed: no `added:` date, so its age is not known" in capsys.readouterr().out

    (tmp_path / "closed").mkdir()
    closed = _store(tmp_path / "closed", DONE)
    assert _run("show", "PL-D1D1", "--items", str(closed)) == 0
    assert "filed" not in capsys.readouterr().out


def test_set_writes_a_payoff(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """The field is written by command, like every other field triage answers."""
    store = _store(tmp_path, READY, positional=True)
    line = "a renamed CI job stops blocking merges forever"

    assert _run("set", "PL-B1B1", "--payoff", line, "--items", str(store)) == 0

    assert f"payoff: {line}\n" in _item_text(store)
    assert f"PL-B1B1: payoff: {line}" in capsys.readouterr().out


def test_set_writes_a_deferral_and_refuses_one_with_no_reason(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The one command a gate's disposition error prints (`PL-WD5Z`).

    A value naming no reason is refused at the write, in `docket check`'s own
    words, because that half of the rule needs no roadmap to decide.
    """
    store = _store(tmp_path, READY, positional=True)

    assert _run("set", "PL-B1B1", "--deferred-from", "v0.6.0", "--items", str(store)) == 1
    assert "gives no reason" in capsys.readouterr().out
    assert _item_text(store) == READY

    value = "v0.6.0 - captured after the freeze"
    assert _run("set", "PL-B1B1", "--deferred-from", value, "--items", str(store)) == 0
    assert f"touches: a.py\ndeferred-from: {value}\nadded:" in _item_text(store)


def test_show_says_nothing_when_no_thread_names_the_item(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Silence is the common case, and a line reporting it would print on nearly
    every `show` while changing no decision."""
    store = _store(tmp_path, NOTES_ITEM)
    (tmp_path / "docket.toml").write_text('[docket]\nnotes_file = "NOTES.md"\n', encoding="utf-8")
    (tmp_path / "NOTES.md").write_text("# Notes\n\n## A thread about nothing\n\nx\n", "utf-8")

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    assert "notes:" not in capsys.readouterr().out


def test_show_says_nothing_when_the_project_configures_no_notes_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The setting is empty by default, so most projects must see no change."""
    store = _store(tmp_path, NOTES_ITEM)

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    assert "notes:" not in capsys.readouterr().out


def test_show_survives_a_notes_file_the_checkout_does_not_have(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A configured path that is absent must not fail a sound item.

    The file may have been deleted or moved, or the checkout truncated. Failing
    `show` on any of those would break the one command a session runs before
    starting work.
    """
    store = _store(tmp_path, NOTES_ITEM)
    (tmp_path / "docket.toml").write_text('[docket]\nnotes_file = "gone.md"\n', encoding="utf-8")

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert "notes:" not in out
    assert "PL-B1B1 A ready item" in out


def _clustered(identifier: str, title: str, *, names: str = "", **extra: str) -> str:
    """One item of a root-cause cluster, carrying `root-cause-of:` only where asked."""
    fields = {
        "id": identifier,
        "title": title,
        "priority": "P2",
        "effort": "S",
        "status": "ready",
        "classes": "defect",
        "touches": "a.py",
        "added": "2026-08-01",
        **extra,
    }
    if names:
        fields["root-cause-of"] = names
    front = "".join(f"{key}: {value}\n" for key, value in fields.items())
    return f"---\n{front}---\n\n**Problem.** x\n**Why it matters.** y\n**Done when.** z\n"


def _cluster(tmp_path: Path, **head_fields: str) -> Path:
    """A three-item cluster under one head, which is what a sound claim needs."""
    return _store(
        tmp_path,
        _clustered("PL-4040", "The shared refresh nobody owns", **head_fields),
        _clustered("PL-B1B1", "A member of the cluster"),
        _clustered("PL-C2C2", "Another member"),
        _clustered("PL-D3D3", "A third member"),
    )


def test_show_names_the_generator_that_explains_a_member(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The head, its status and the size of its cluster, on the member's own `show`.

    `root-cause-of:` is recorded on the head alone, so a member's file says
    nothing about it and this command printed nothing - while `CLAUDE.md`
    pulls a root cause rather than queueing it, which means the decision above
    can re-scope or drop the item a session is about to start (`PL-C97K`).
    """
    store = _cluster(tmp_path, names="PL-B1B1, PL-C2C2, PL-D3D3", status="needs-decision")

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert "Explained by a generator - a root cause is fixed at its head, not here:" in out
    assert "PL-4040 (needs-decision) root cause of 3 items - The shared refresh nobody owns" in out
    assert "Read it before starting: its decision can re-scope or drop this item." in out


def test_show_says_nothing_about_a_generator_where_no_head_names_the_item(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Almost every item is explained by nothing, and a line that prints on
    almost every `show` while changing no decision is a defect in the line
    rather than thoroughness (`PL-7QKY`)."""
    store = _store(tmp_path, READY)

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    assert "Explained by" not in capsys.readouterr().out


def test_show_withholds_a_root_cause_claim_the_checker_refuses(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two ids are not a generator, and the three readers of the field must agree.

    `plan.recommend` refuses to rank a claim naming fewer than three items and
    `docket check` reports it as an error, so announcing it here would leave
    `show` asserting what the other two refuse to - on the one field whose
    purpose is to lift an item above every band but `P0`.
    """
    store = _cluster(tmp_path, names="PL-B1B1, PL-C2C2")

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert "Explained by" not in out
    assert "PL-4040" not in out


def test_show_counts_a_generators_items_as_the_checker_counts_them(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Distinct ids, because three entries spelling one id name one item.

    `root_cause_faults` counts the claim that way, so a count taken over the
    written entries would print a number the checker holds the same claim to
    disagree with - a wrong answer from the surface a session reads before
    starting work.
    """
    store = _cluster(tmp_path, names="PL-B1B1, PL-B1B1, PL-C2C2, PL-D3D3")

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    assert "root cause of 3 items" in capsys.readouterr().out


def test_show_still_names_a_generator_that_has_since_closed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A root cause still explains a member after the head closes.

    `plan.recommend` re-decides soundness against every id including the closed
    ones, so that a claim does not decay as its cluster is worked; the reverse
    edge is read from the same set for the same reason. The printed status is
    what separates the two readings - an open head is a decision pending, a
    closed one asks whether this member still reproduces at all.
    """
    store = _cluster(
        tmp_path, names="PL-B1B1, PL-C2C2, PL-D3D3", status="done", closed="2026-08-20"
    )

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    assert "PL-4040 (done) root cause of 3 items" in capsys.readouterr().out


def test_triage_marks_an_item_whose_filing_commit_also_changed_code(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """#635's shape, against a real checkout: the commit files the item and lands the work.

    Against git rather than an injected runner, because `test_vcs.py` asserts
    the filtering and this asserts that the commands are spelled in a way git
    accepts - the split that file's own docstring draws (`PL-SWP3`).
    """
    root = tmp_path / "repo"
    (root / "items").mkdir(parents=True)
    (root / "README.md").write_text("nothing here yet\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)
    for name, value in (("user.email", "t@example.com"), ("user.name", "T")):
        subprocess.run(["git", "config", name, value], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=root, check=True, capture_output=True)

    items = root / "items"
    (items / "PL-0J9K-batch-the-blob-reads.md").write_text(
        "---\nid: PL-0J9K\ntitle: Batch the blob reads\nstatus: untriaged\nadded: 2026-09-16\n"
        "---\n\n**Problem.** Batch the blob reads\n",
        encoding="utf-8",
    )
    (items / "PL-QQQQ-a-finding-captured-in-passing.md").write_text(
        "---\nid: PL-QQQQ\ntitle: A finding captured in passing\nstatus: untriaged\n"
        "added: 2026-09-16\n---\n\n**Problem.** A finding captured in passing\n",
        encoding="utf-8",
    )
    (root / "vcs.py").write_text("def batch():\n    return 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, capture_output=True)
    subprocess.run(
        ["git", "commit", "-qm", "PL-0J9K: batch the blob reads (#635)"],
        cwd=root,
        check=True,
        capture_output=True,
    )

    assert main(["--items", str(items), "triage"]) == 0
    out = capsys.readouterr().out

    assert "Filed by" in out and "(#635)" in out and "vcs.py" in out
    # The commit filed both and named only one. The other is the ordinary
    # capture-in-passing that made the unconditional key match 78% of the store.
    assert out.index("PL-0J9K") < out.index("Filed by") < out.index("PL-QQQQ")
    assert out.count("Filed by") == 1


# --- set: triage's answers, written by the tool rather than typed ---------

SCRAMBLED = """---
id: PL-C3C3
verify: true
title: A hand-written item
status: ready
added: 2026-08-01
classes: infra
touches: a.py
effort: S
priority: P3
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""

CAPTURED = """---
id: PL-D4D4
title: A captured idea
status: untriaged
added: 2026-08-20
---

**Problem.** A captured idea
**Why it matters.** y
**Done when.** z
"""


def _item_text(store: Path) -> str:
    """The text of the first item `_store` wrote into `store`, whatever its name."""
    return _FIRST_WRITTEN.get(store, store / "item-0.md").read_text(encoding="utf-8")


def test_set_writes_fields_in_canonical_order(tmp_path: Path) -> None:
    """A hand-typed block comes out in the order every tool-written one has.

    The body is untouched and the file keeps its name: a field write that
    reordered prose or renamed the file would put a change nobody asked for
    into a diff about something else (`PL-LBR6`).
    """
    store = _store(tmp_path, SCRAMBLED, positional=True)

    assert _run("set", "PL-C3C3", "--feature", "tidy", "--items", str(store)) == 0

    front, body = _item_text(store).split("---\n")[1:]
    assert front == (
        "id: PL-C3C3\ntitle: A hand-written item\npriority: P3\neffort: S\n"
        "status: ready\nclasses: infra\nfeature: tidy\ntouches: a.py\n"
        "added: 2026-08-01\nverify: true\n"
    )
    assert body == "\n**Problem.** x\n**Why it matters.** y\n**Done when.** z\n"
    assert [p.name for p in store.glob("*.md")] == ["item-0.md"]


def test_set_refuses_an_unknown_field(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A misspelled field is silently ignored by every reader, so it is never written.

    `--pr` is refused the same way rather than read as `--priority`: the field
    exists, `docket record` is its writer, and an abbreviation that lands on a
    different field is the silent acceptance this refusal exists to stop.
    """
    store = _store(tmp_path, READY, positional=True)
    for flag in ("--priorty", "--pr"):
        with pytest.raises(SystemExit) as stop:
            _run("set", "PL-B1B1", flag, "2", "--items", str(store))
        assert stop.value.code == 2
        assert f"unrecognized arguments: {flag}" in capsys.readouterr().err
    assert _item_text(store) == READY


def test_every_set_flag_is_a_field_set_writes() -> None:
    """A flag the parser accepts and the table does not name is written nowhere, silently."""
    args = merge_shared(build_parser().parse_args(["set", "PL-0000"]))

    flags = set(vars(args)) - {
        "command",
        "item",
        "overwrite",
        "func",
        "items",
        "today",
        "now",
        "no_git",
        "no_fetch",
    }
    assert flags == {attribute for _key, attribute in cli.SET_FIELDS}


def test_set_refuses_to_replace_a_recorded_value_unless_told_to(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Replacing a value nobody looked at is the duplicate-key hazard through the front door."""
    store = _store(tmp_path, READY, positional=True)

    assert _run("set", "PL-B1B1", "--priority", "P2", "--items", str(store)) == 1

    out = capsys.readouterr().out
    assert "`priority` already records `P1`" in out
    assert "--overwrite" in out
    assert _item_text(store) == READY

    assert _run("set", "PL-B1B1", "--priority", "P2", "--overwrite", "--items", str(store)) == 0
    assert "priority: P2\n" in _item_text(store)


def test_set_moves_a_status_without_being_told_to_overwrite(tmp_path: Path) -> None:
    """A status is a position in a lifecycle, and moving it is what triage does."""
    store = _store(tmp_path, CAPTURED, positional=True)

    assert (
        _run(
            "set",
            "PL-D4D4",
            "--status",
            "ready",
            "--priority",
            "P2",
            "--effort",
            "S",
            "--classes",
            "infra",
            "--items",
            str(store),
        )
        == 0
    )

    assert "status: ready\n" in _item_text(store)
    assert "untriaged" not in _item_text(store)


def test_set_refuses_a_write_the_checker_would_fail_and_says_why(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The rules arrive from `checks.py` in its own words, at the moment of writing.

    `ready` owes a priority and an effort; a safety class owes the top band.
    Neither rule is restated by `set`, and either refuses the write whole.
    """
    store = _store(tmp_path, CAPTURED, positional=True)

    assert _run("set", "PL-D4D4", "--status", "ready", "--items", str(store)) == 1
    out = capsys.readouterr().out
    assert "nothing was written" in out
    assert "no priority" in out
    assert "no effort" in out
    assert _item_text(store) == CAPTURED

    fields = ("--status", "ready", "--priority", "P3", "--effort", "S", "--classes", "safety")
    assert _run("set", "PL-D4D4", *fields, "--items", str(store)) == 1
    assert "safety-critical work starts at P0 or P1" in capsys.readouterr().out
    assert _item_text(store) == CAPTURED


# The least a roadmap needs to record a current gate: a baseline row, and the
# next milestone's frozen list, which names an id other than the capture's.
GATE_ROADMAP = """# Plan

## Versioning decision

| Version | Status | Milestone |
| --- | --- | --- |
| v0.4.0 | Completed / current baseline | The teachable case |

## The plan

### The timeline

| # | Step | Notes | Effort |
| --- | --- | --- | --- |
| 1 | **v0.5.0 — the case you can branch** | scoped below | - |

## v0.5.0 - the case you can branch

### Goal

Make the comparison possible.

### Debt gate: the frozen list

- PL-B1B1 (S) On the list

### Required scope

Both branches.

### Definition of done

Both branches read.

### Explicitly out of scope for v0.5.0

Three branches.
"""


def test_set_refuses_a_debt_capture_with_no_gate_disposition(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A rule that needs the roadmap refuses the write too, as `check` would.

    `set` validated without the milestones, so a capture classed as debt was
    written at a triaged status and failed the next `check` for having no gate
    disposition (`PL-BB5W`).
    """
    store = _store(tmp_path, CAPTURED)
    (tmp_path / "ROADMAP.md").write_text(GATE_ROADMAP, encoding="utf-8")
    fields = ("--status", "ready", "--priority", "P3", "--effort", "S", "--classes", "defect")

    assert _run("set", "PL-D4D4", *fields, "--items", str(store)) == 1

    out = capsys.readouterr().out
    assert "nothing was written" in out
    assert "open debt (classed defect) that v0.5.0's gate neither places nor defers" in out
    assert 'bin/docket set PL-D4D4 --deferred-from "v0.5.0 - <why>"' in out
    assert _item_text(store) == CAPTURED

    deferral = ("--deferred-from", "v0.5.0 - captured after the freeze")
    assert _run("set", "PL-D4D4", *fields, *deferral, "--items", str(store)) == 0
    assert "deferred-from: v0.5.0 - captured after the freeze" in _item_text(store)
    assert _run("check", "--items", str(store)) == 0


def test_set_refuses_a_search_that_is_true_before_the_work(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An open item's search says what its work will change (`PL-CBDX`, `PL-FTDB`).

    A search of the item's own file finds the words on its own `verify:` line.
    A search for words the document already holds, here across a line break,
    is true whatever the work does. Both are refused when they are written.
    """
    store = _store(tmp_path, OPEN_ITEM, positional=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "MODEL.md").write_text("It feeds two rates and\none volume.\n")
    write = ("set", "PL-K7QX", "--overwrite", "--items", str(store), "--verify")

    for command, reason in (
        ("grep -qF 'self-match-probe' items/item-0.md", "reads the item's own file"),
        ("grep -qF 'two rates and one volume' docs/MODEL.md", "is already true on this tree"),
        ("! grep -qF 'three rates' docs/MODEL.md", "is already true on this tree"),
    ):
        assert _run(*write, command) == 1
        out = capsys.readouterr().out
        assert "nothing was written" in out
        assert reason in out
        assert _item_text(store) == OPEN_ITEM

    for command in (
        "grep -qF 'three rates' docs/MODEL.md",
        "! grep -qF 'two rates and one volume' docs/MODEL.md",
    ):
        assert _run(*write, command) == 0
        assert f"verify: {command}\n" in _item_text(store)


def test_set_refuses_a_command_that_is_not_one_search(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Nothing runs a command, so `set` writes only the one form that is read."""
    store = _store(tmp_path, OPEN_ITEM, positional=True)
    write = ("set", "PL-K7QX", "--overwrite", "--items", str(store), "--verify")

    assert _run(*write, "bin/docket check") == 1
    out = capsys.readouterr().out
    assert "nothing was written" in out
    assert "runs `bin/docket check`, where a closing item keeps one" in out
    assert _item_text(store) == OPEN_ITEM


def test_set_refuses_a_file_it_could_not_rewrite_faithfully(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A doubled key would be collapsed to the parser's pick; an unknown one would be dropped.

    So would a line no field reads, and with it the tail of the value it
    wraps (`PL-JD4L`). All are what `check` reports, and a writer repairing
    one on its way past would be choosing a value on nobody's behalf
    (`PL-BR4G`).
    """
    doubled = READY.replace("effort: S\n", "effort: S\neffort: M\n")
    unknown = READY.replace("touches: a.py\n", "touches: a.py\ncolour: red\n")
    unread = READY.replace("touches: a.py\n", "touches: a.py\nb.py\n")
    # A block-scalar value arrives empty, so a re-render would drop its lines (`PL-LNDJ`).
    scalar = READY.replace("touches: a.py\n", "touches: a.py\npayoff: >-\n  buys a thing\n")
    for name, document in (("a", doubled), ("b", unknown), ("c", unread), ("d", scalar)):
        (tmp_path / name).mkdir()
        store = _store(tmp_path / name, document, positional=True)

        assert _run("set", "PL-B1B1", "--feature", "x", "--items", str(store)) == 1

        assert "nothing was written" in capsys.readouterr().out
        assert _item_text(store) == document


def test_new_and_set_refuse_a_value_holding_a_newline(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-0779`: both wrote the value at exit 0, for the next `check` to refuse.

    The `status: done` line is the case that cost something: written under
    `payoff`, it was a second status that took an open item out of `list` and
    `next` until somebody ran `check`. Each refusal names the field, and the
    store is as it was - for `new` with two titles, the clean one included,
    since a refusal after the first write would leave half a capture.
    """
    store = _store(tmp_path, READY, positional=True)

    assert _run("new", "first line\nsecond line", "--items", str(store)) == 1
    out = capsys.readouterr().out
    assert "nothing was written" in out
    assert "`title`" in out
    assert "line break" in out
    assert _run("new", "A clean title", "x\nstatus: done", "--items", str(store)) == 1
    assert "`title`" in capsys.readouterr().out
    assert [path.name for path in store.glob("*.md")] == ["item-0.md"]

    for flag, value in (("--payoff", "first half\nsecond half"), ("--payoff", "x\nstatus: done")):
        assert _run("set", "PL-B1B1", flag, value, "--items", str(store)) == 1
        out = capsys.readouterr().out
        assert "PL-B1B1: nothing was written" in out
        assert "`payoff`" in out
        assert _item_text(store) == READY


def test_new_strips_the_space_around_a_title_rather_than_refusing_it(tmp_path: Path) -> None:
    """The reader trims it, so it was never part of the value; capture must not refuse over it."""
    store = _store(tmp_path)

    assert _run("new", "  Padded title \n", "--items", str(store)) == 0

    (written,) = store.glob("*.md")
    assert parse_item(written.read_text(encoding="utf-8")).title == "Padded title"
    assert "title: Padded title\n" in written.read_text(encoding="utf-8")


def test_set_empties_what_records_the_close_when_it_reopens_an_item(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-XHLZ`: a reopened item kept its first closing date and pull request.

    Closed a second time, it kept the first date beside the second number.
    """
    closed = READY.replace("status: ready", "status: done").replace(
        "added:", "tests: tests/test_a.py::test_a\nclosed: 2026-08-02\npr: 41\nadded:"
    )
    store = _store(tmp_path, closed, positional=True)
    ran = ("--no-git", "--items", str(store))

    assert _run("set", "PL-B1B1", "--status", "ready", *ran) == 0

    out = capsys.readouterr().out
    assert "PL-B1B1: closed: (removed, was 2026-08-02)" in out
    assert "PL-B1B1: pr: (removed, was 41)" in out
    assert _item_text(store) == READY

    assert _run("set", "PL-B1B1", "--status", "dropped", "--reason", "gone", *ran) == 1
    again = ("--status", "dropped", "--reason", "gone", "--closed", "2026-08-20")
    assert _run("set", "PL-B1B1", *again, *ran) == 0
    text = _item_text(store)
    assert "closed: 2026-08-20\n" in text
    assert "2026-08-02" not in text
    assert "pr:" not in text


def test_set_removes_a_field_given_an_empty_value(tmp_path: Path) -> None:
    """The renderer omits what is empty, so an empty value is how a field is unset."""
    withheld = READY.replace("added:", "not-delegable: wants the strongest model\nadded:")
    store = _store(tmp_path, withheld, positional=True)

    assert _run("set", "PL-B1B1", "--not-delegable", "", "--overwrite", "--items", str(store)) == 0

    assert "not-delegable" not in _item_text(store)


BLOCKER = """---
id: PL-C1C1
title: The blocker
priority: P2
effort: S
status: ready
classes: perf
touches: a.py
added: 2026-08-01
payoff: unblocks the two items waiting on it
verify: grep -q x a.py
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""

HELD = """---
id: PL-D2D2
title: Held by the blocker alone
priority: P2
effort: S
status: blocked
classes: perf
touches: b.py
blocked-by: PL-C1C1
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""

HELD_TWICE = """---
id: PL-G3G3
title: Held by the blocker and by something still open
priority: P2
effort: S
status: blocked
classes: perf
touches: c.py
blocked-by: PL-C1C1, PL-B1B1
added: 2026-08-01
---

**Problem.** x
**Why it matters.** y
**Done when.** z
"""


def test_closing_an_item_names_what_it_just_unblocked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The reverse of `blocked-by` is derived and printed where the blocker closes.

    `PL-PQC7`. `docket check` has reported the same set all along and
    `cli._say_promotable` names it to a session choosing work, but neither
    fires at the moment a blocker closes - so the reading reached only a
    session running a deliberate grooming pass, and two of those ran over the
    same four items on one day.
    """
    store = _store(tmp_path, READY, BLOCKER, HELD, HELD_TWICE)

    assert (
        _run("set", "PL-C1C1", "--status", "done", "--closed", "2026-08-24", "--items", str(store))
        == 0
    )

    out = capsys.readouterr().out
    assert "Closing PL-C1C1 clears the last recorded blocker on 1 item(s):" in out
    assert "PL-D2D2" in out
    # Still held by PL-B1B1, which is open, so closing this one released nothing.
    assert "PL-G3G3" not in out
    assert "Not promoted for you" in out


def test_a_closure_is_not_refused_for_what_it_releases(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-2349`: `check` refuses a released item left `blocked`, and `set`
    must not refuse the closure for it - the blocker could never close, and
    the released item could not honestly move first. The print says the move
    is this pull request's, and the store then reports the one error."""
    store = _store(tmp_path, READY, BLOCKER, HELD)

    assert (
        _run("set", "PL-C1C1", "--status", "done", "--closed", "2026-08-24", "--items", str(store))
        == 0
    )

    assert "Move each in this pull request" in capsys.readouterr().out
    assert _run("check", "--items", str(store)) == 1
    assert "sits at `blocked` though every blocker has closed (PL-C1C1)" in (
        capsys.readouterr().out
    )


def test_a_write_that_makes_its_own_status_false_is_refused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The exemption reaches only the items a closure released, never the
    item being written: pointing `blocked-by` at closed work is the falsehood
    itself, and nothing else would stop it reaching the store."""
    store = _store(tmp_path, READY, BLOCKER, HELD_TWICE)
    assert (
        _run("set", "PL-C1C1", "--status", "done", "--closed", "2026-08-24", "--items", str(store))
        == 0
    )
    capsys.readouterr()

    assert (
        _run("set", "PL-G3G3", "--blocked-by", "PL-C1C1", "--overwrite", "--items", str(store)) == 1
    )

    out = capsys.readouterr().out
    assert "PL-G3G3: nothing was written" in out
    assert "every blocker has closed (PL-C1C1)" in out


def test_closing_an_item_that_unblocks_nothing_says_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An advisory that fires on every close would be read on none of them."""
    store = _store(tmp_path, READY, BLOCKER, HELD_TWICE)

    assert (
        _run("set", "PL-C1C1", "--status", "done", "--closed", "2026-08-24", "--items", str(store))
        == 0
    )

    assert "clears the last recorded blocker" not in capsys.readouterr().out


def test_a_write_that_is_not_a_closure_names_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The trigger is a status reaching `CLOSED_STATUSES`, not any write.

    A `blocked-by` edit can make an item promotable the instant it lands. That
    is a different event with a different reader, and reporting it here would
    put the standing backlog in front of somebody who did not cause it.
    """
    store = _store(tmp_path, READY, BLOCKER, HELD)

    assert _run("set", "PL-C1C1", "--payoff", "y", "--overwrite", "--items", str(store)) == 0

    assert "clears the last recorded blocker" not in capsys.readouterr().out


def test_dropping_a_blocker_releases_what_it_held(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`dropped` closes an item as `done` does, and `promotable` resolves both."""
    store = _store(tmp_path, READY, BLOCKER, HELD)

    assert (
        _run(
            "set",
            "PL-C1C1",
            "--status",
            "dropped",
            "--reason",
            "overtaken by the tree",
            "--closed",
            "2026-08-24",
            "--items",
            str(store),
        )
        == 0
    )

    assert (
        "Closing PL-C1C1 clears the last recorded blocker on 1 item(s):" in capsys.readouterr().out
    )


WAITING_IN_PROSE = """---
id: PL-H4H4
title: Waits on the blocker, and says so
priority: P2
effort: S
status: blocked
classes: perf
touches: d.py
blocked-by: PL-C1C1
added: 2026-08-01
---

**Problem.** x

**Blocked on `PL-C1C1`** for the unit.

**Why it matters.** y
**Done when.** z
"""

DECIDING = """---
id: PL-F5F5
title: Waits on a question, and says so
priority: P2
effort: S
status: needs-decision
classes: perf
touches: e.py
added: 2026-08-01
payoff: settles the question
verify: grep -q x e.py
---

**Problem.** x
**Why it matters.** y
**Done when.** z

Left at `needs-decision` until the owner answers.

**Decision needed.** Which? **Recommendation:** the first.
"""


def test_closing_an_item_names_the_briefs_still_waiting_on_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-8YXJ`: closing a blocker never showed the brief saying it still waits.

    The session closing it is the one that knows it closed, so the passage is
    named to it, with the marker dated for the closure, rather than left for
    whoever runs `check` next.
    """
    store = _store(tmp_path, READY, BLOCKER, WAITING_IN_PROSE)

    assert (
        _run("set", "PL-C1C1", "--status", "done", "--closed", "2026-08-24", "--items", str(store))
        == 0
    )

    out = capsys.readouterr().out
    assert "1 passage(s) now say what this write changed" in out
    assert "names PL-C1C1 as work it waits on or lands with" in out
    assert "[superseded 2026-08-24]" in out


def test_moving_a_status_names_the_passage_narrating_the_old_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`docket set --status ready` is a one-line diff that never shows the
    paragraph saying "Left at `needs-decision`" - `PL-SYG4`'s, which stood
    unreported until `PL-X4RX` found it by reading."""
    store = _store(tmp_path, DECIDING)

    assert _run("set", "PL-F5F5", "--status", "ready", "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert "its brief says it is at `needs-decision` and its front matter says `ready`" in out


def test_a_write_that_moves_no_state_names_no_passage(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The trigger is a `status` or `blocked-by` write. The passage above
    already contradicts nothing, and a payoff edit could not make it."""
    store = _store(tmp_path, DECIDING)

    assert _run("set", "PL-F5F5", "--payoff", "y", "--overwrite", "--items", str(store)) == 0

    assert "passage(s) now say" not in capsys.readouterr().out


def _drained_cluster(tmp_path: Path, *members: str, **head_fields: str) -> Path:
    """A cluster whose head is closed over members at the statuses given.

    `_cluster` above builds the shape a *claim* needs - three open members
    under one head. This builds the shape a *drain* report needs, which is the
    one every generator this project has recorded actually has: the head
    closed, and most of what it named still open.
    """
    fields = {"status": "done", "closed": "2026-08-20", "names": "PL-B1B1, PL-C2C2, PL-D3D3"}
    return _store(
        tmp_path,
        _clustered("PL-4040", "The shared refresh nobody owns", **{**fields, **head_fields}),
        *members,
    )


def test_a_generator_head_reports_how_much_of_its_cluster_is_open(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A head at `done` must not read as a cluster that is finished.

    Every `root-cause-of:` head this project carries is closed and most of what
    each one names is not, so a reader taking the head's own status for the
    cluster's state sees the generator work as finished while 58 of 99 members
    are open. Nothing counted them, and the question was answered twice in two
    days by a throwaway script over the whole store instead (`PL-XF5V`).
    """
    store = _drained_cluster(
        tmp_path,
        _clustered("PL-B1B1", "A member that closed", status="done", closed="2026-08-22"),
        _clustered("PL-C2C2", "A member still open"),
        _clustered("PL-D3D3", "A third member, open"),
    )

    assert _run("generators", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "1 generator, 0 drained - 3 distinct members, 2 still open" in output
    assert "PL-4040 3 members, 2 open - 1 closed since the head closed 2026-08-20" in output


def test_generators_does_not_count_a_same_date_closure_as_drain(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`closed:` is a date, so a member closed on the head's date did not drain after it.

    The trend is measured against the head's own close date, and 32 of this
    store's 99 member closures share it. Counting those as drain would report
    movement the dates cannot support, in the one place the answer exists to be
    trusted - which is what `.claude/rules/apparatus-standard.md`'s floor
    refuses. Naming the bucket beside the drain is what the dates do support.
    """
    store = _drained_cluster(
        tmp_path,
        _clustered("PL-B1B1", "Closed with the head", status="done", closed="2026-08-20"),
        _clustered("PL-C2C2", "A member still open"),
        _clustered("PL-D3D3", "A third member, open"),
    )

    assert _run("generators", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "2 open - none closed since the head closed 2026-08-20 (1 closed on that date)" in output


def test_generators_reports_a_drained_cluster_as_finished(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Half of "are the generators dealt with" is the ones that are.

    Four of this project's eleven clusters are drained and no surface said so,
    which is the same missing count wearing its other face. The date is the
    last member's rather than the head's: the head closing is the cause being
    fixed, and the cluster drains after it.
    """
    store = _drained_cluster(
        tmp_path,
        _clustered("PL-B1B1", "Closed after the head", status="done", closed="2026-08-21"),
        _clustered("PL-C2C2", "Closed later still", status="done", closed="2026-08-23"),
        _clustered(
            "PL-D3D3", "Dropped", status="dropped", closed="2026-08-22", reason="not reproducible"
        ),
    )

    assert _run("generators", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "1 generator, 1 drained - 3 distinct members, 0 still open" in output
    assert "PL-4040 3 members, drained 2026-08-23" in output


def test_generators_names_an_unsound_claim_it_could_not_count(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A claim `is_generator` refuses is reported as uncounted, never dropped in silence.

    `docket check` is a separate command, so a store is routinely read before
    it is validated. An unsound `root-cause-of:` is ranked by nothing and
    counted by nothing, so omitting it without a word would hand a reader a
    partial reading as a complete one - the one property
    `.claude/rules/apparatus-standard.md` makes this package refuse.
    """
    store = _drained_cluster(
        tmp_path,
        _clustered("PL-B1B1", "A member still open"),
        _clustered("PL-C2C2", "Another member"),
        _clustered("PL-D3D3", "A third member"),
        _clustered("PL-G4G4", "A head naming an id nothing carries", names="PL-B1B1, PL-N0P3"),
    )

    assert _run("generators", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "1 generator, 0 drained" in output
    assert "1 item carries a `root-cause-of:` that is not a sound claim" in output
    assert "PL-G4G4" in output


def test_generators_resolves_a_member_id_to_the_cluster_above_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A session holds a member's id, because that is what `next` hands it.

    Requiring the head's id would leave the command answerable only by a
    session that had already found the thing it exists to find.
    """
    store = _drained_cluster(
        tmp_path,
        _clustered("PL-B1B1", "A member that closed", status="done", closed="2026-08-22"),
        _clustered("PL-C2C2", "A member still open"),
        _clustered("PL-D3D3", "A third member, open"),
    )

    assert _run("generators", "PL-C2C2", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "PL-4040 (done) root cause of 3 items: 1/3 done (2 left)" in output
    # Every member is a line, so counting the marks reproduces both figures
    # above them - `progress_mark`'s reconciliation, kept here too (`PL-VFVW`).
    assert "[x] PL-B1B1" in output
    assert "[ ] PL-C2C2" in output
    assert "[ ] PL-D3D3" in output


_MEMBERS = "PL-B1B1, PL-C2C2, PL-D3D3"
_LIVE = "live - two more captures matched onto this path after the cluster was recorded"
_SPENT = "spent - the parse every member stood on was deleted, so no new one can arrive"


def test_show_on_a_live_head_says_it_is_on_the_tier(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The promotion is invisible from the item file alone.

    A `P2` that outranks every `P1` in the queue has nothing on its own face
    saying so, and `show` is the path a named item arrives on - the one `next`
    never sees, and the one the project owner starts work from.
    """
    store = _cluster(tmp_path, names=_MEMBERS, generator=_LIVE)

    assert _run("show", "PL-4040", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert f"generator: {_LIVE}" in output
    assert "ranked on the generator tier - above every band but P0" in output


def test_show_on_a_spent_head_says_it_ranks_on_its_own_band(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The distinction the drain line above it cannot carry.

    Drain is how much of the damage is repaired; the verdict is whether more
    is still arriving, and a cluster can be fully drained with its mechanism
    running or wholly open with it spent. Only the second decides the rank, so
    a reader shown the first alone would take a recorded generator for a
    ranked one.
    """
    store = _cluster(tmp_path, names=_MEMBERS, generator=_SPENT)

    assert _run("show", "PL-4040", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert f"generator: {_SPENT}" in output
    assert "spent: recorded for the audit, ranked on its own band" in output
    assert "above every band" not in output


def test_show_on_a_head_with_no_verdict_says_the_field_is_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Recorded and unranked, which is the state a session cannot otherwise see.

    Nothing is mis-ranked - the ranking refuses what does not claim `live` -
    so what this catches is the session that recorded a live generator and
    believes the mechanism is now above every safety item in the queue.
    """
    store = _cluster(tmp_path, names=_MEMBERS)

    assert _run("show", "PL-4040", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "generator: is absent" in output
    assert "ranked on the generator tier" not in output


def test_show_on_a_closed_head_says_it_ranks_on_no_tier(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A dropped head whose own verdict says `live` is ranked by nothing.

    `show` asked the rank predicates, which tested no status, and told the
    reader five closed heads were on the tier - so a mechanism its own verdict
    calls live read as handled, when only an open item's claim can rank it
    (`PL-BBT8`). The plan line made the same claim from the same answer.
    """
    store = _cluster(
        tmp_path, names=_MEMBERS, generator=_LIVE, status="dropped", closed="2026-08-20"
    )
    (tmp_path / "pyproject.toml").write_text('version = "0.2.5"\n', encoding="utf-8")
    (tmp_path / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")

    assert _run("show", "PL-4040", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert f"generator: {_LIVE}" in output
    assert "closed, so on no tier whatever the verdict says" in output
    assert "it is closed, so it ranks nowhere" in output
    assert "ranked on the generator tier" not in output
    assert "above every band" not in output


def _machinery_defect(tmp_path: Path, status: str) -> Path:
    """One `impairs-generators:` item whose claim is sound, at the status given."""
    (tmp_path / "docket.toml").write_text(
        '[docket]\ngenerator_paths = ["a.py"]\n', encoding="utf-8"
    )
    extra = {"closed": "2026-08-20"} if status in ("done", "dropped") else {}
    return _store(
        tmp_path,
        _clustered(
            "PL-5050",
            "The ranking never reads the claim",
            status=status,
            **{"impairs-generators": "recommend never calls the soundness test"},
            **extra,
        ),
    )


@pytest.mark.parametrize(
    ("status", "said"),
    [
        ("ready", "ranked on the generator tier - above every band but P0"),
        ("done", "closed, so on no tier - only an open item's claim ranks there"),
        ("blocked", "blocked, and ranked by nothing: it names no blocker"),
        ("untriaged", "untriaged, so ranked nowhere until triage seats it"),
    ],
)
def test_show_says_a_machinery_defect_ranks_only_while_open(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], status: str, said: str
) -> None:
    """The tier's other entrance, which `show` answered from the claim alone (`PL-BBT8`)."""
    store = _machinery_defect(tmp_path, status)

    assert _run("show", "PL-5050", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert said in output
    assert "UNSOUND" not in output


def _blocked_live_head(tmp_path: Path) -> Path:
    """A live head blocked on one build item, the shape `PL-QFWF` was filed on."""
    return _store(
        tmp_path,
        _clustered(
            "PL-4040",
            "The shared refresh nobody owns",
            names=_MEMBERS,
            generator=_LIVE,
            status="blocked",
            **{"blocked-by": "PL-F5F5"},
        ),
        _clustered("PL-B1B1", "A member of the cluster"),
        _clustered("PL-C2C2", "Another member"),
        _clustered("PL-D3D3", "A third member"),
        _clustered("PL-F5F5", "The build item the head waits on"),
    )


def test_show_on_a_blocker_of_a_blocked_live_head_names_the_head(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The rank is the head's and `blocked-by` is on the head alone, so this is the carrier.

    Without it the plan line told the build item it ranks on its band alone
    while `next` ranked it above every band (`PL-QFWF`).
    """
    store = _blocked_live_head(tmp_path)
    (tmp_path / "pyproject.toml").write_text('version = "0.2.5"\n', encoding="utf-8")
    (tmp_path / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")

    assert _run("show", "PL-F5F5", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "unblocks generator PL-4040: blocked on this item" in output
    assert "it ranks above every band but P0" in output
    assert "ranks on its band alone" not in output


def test_the_digest_says_why_a_blocker_of_a_blocked_head_leads_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A bare `P2` leading the digest reads as a bug in the ranking."""
    assert _run("digest", "--items", str(_blocked_live_head(tmp_path))) == 0

    out = capsys.readouterr().out
    assert "Top: PL-F5F5" in out
    assert "unblocks generator PL-4040 - ranked above every band but P0" in out


def test_show_on_a_blocked_live_head_says_it_is_blocked_and_names_its_blockers(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The head is startable by nothing, so the rank is its blockers' (`PL-4RK2`).

    `show` said "ranked on the generator tier" of the head itself, and its
    plan line that it ranks above every band, while `next` ranked the build
    item and not the head.
    """
    store = _blocked_live_head(tmp_path)
    (tmp_path / "pyproject.toml").write_text('version = "0.2.5"\n', encoding="utf-8")
    (tmp_path / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")

    assert _run("show", "PL-4040", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert (
        "blocked, so not ranked itself - its rank, above every band but P0, passes to"
        " the open items it waits on: PL-F5F5"
    ) in output
    assert "it is blocked, so it ranks nowhere until it can start" in output
    assert "ranked on the generator tier" not in output
    assert "- it ranks above every band but P0" not in output


def _unranked_live_head(tmp_path: Path) -> Path:
    """A live head behind a chain: its one blocker waits on startable work."""
    return _store(
        tmp_path,
        _clustered(
            "PL-4040",
            "The shared refresh nobody owns",
            names=_MEMBERS,
            generator=_LIVE,
            status="blocked",
            **{"blocked-by": "PL-F5F5, v0.7.0"},
        ),
        _clustered("PL-B1B1", "A member of the cluster"),
        _clustered("PL-C2C2", "Another member"),
        _clustered("PL-D3D3", "A third member"),
        _clustered("PL-F5F5", "The design round", status="blocked", **{"blocked-by": "PL-H1H1"}),
        _clustered("PL-H1H1", "The startable work behind it"),
    )


def test_show_on_a_blocked_live_head_nothing_carries_says_it_is_ranked_by_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Naming the blockers is not enough where none of them can start."""
    assert _run("show", "PL-4040", "--items", str(_unranked_live_head(tmp_path))) == 0

    output = capsys.readouterr().out
    assert (
        "blocked, and ranked by nothing: it waits on PL-F5F5 (blocked), v0.7.0 (a milestone;"
        " the roadmap was not read to say if scoped); startable or in flight behind them:"
        " PL-H1H1."
    ) in output
    assert "write that work into the head's `blocked-by`" in output


def test_next_names_a_live_generator_that_nothing_ranks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The tier's silent failure, said where a session choosing work looks (`PL-4RK2`)."""
    assert _run("next", "--items", str(_unranked_live_head(tmp_path))) == 0

    out = capsys.readouterr().out
    assert (
        "A live generator that nothing ranks - blocked, and no item it waits on can start:" in out
    )
    assert "  PL-4040 (root cause of 3 items) waits on PL-F5F5 (blocked)" in out
    assert "startable or in flight behind them: PL-H1H1" in out
    assert "Not ranked above - a blocked head's rank passes one edge down" in out


def test_next_is_silent_about_a_blocked_live_head_its_blockers_carry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The recorded shape `PL-QFWF` fixed: the build item ranks, so nothing is lost."""
    assert _run("next", "--items", str(_blocked_live_head(tmp_path))) == 0

    assert "that nothing ranks" not in capsys.readouterr().out


def _head_blocked_on(tmp_path: Path, blocked_by: str) -> Path:
    """A live head whose `blocked-by` is exactly what is given, and its three members."""
    return _store(
        tmp_path,
        _clustered(
            "PL-4040",
            "The shared refresh nobody owns",
            names=_MEMBERS,
            generator=_LIVE,
            status="blocked",
            **{"blocked-by": blocked_by},
        ),
        _clustered("PL-B1B1", "A member of the cluster"),
        _clustered("PL-C2C2", "Another member"),
        _clustered("PL-D3D3", "A third member"),
    )


def test_next_says_a_scoped_milestone_no_longer_holds_an_unranked_head(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Read from the roadmap, as `docket check` reads it, not assumed unscoped."""
    store = _head_blocked_on(tmp_path, "v0.4.0")
    (tmp_path / "pyproject.toml").write_text('version = "0.2.5"\n', encoding="utf-8")
    (tmp_path / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")

    assert _run("next", "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert (
        "PL-4040 (root cause of 3 items) waits on nothing still open: every blocker its"
        " `blocked-by` names has closed or been scoped"
    ) in out
    assert "not yet scoped" not in out


def test_next_does_not_say_the_blockers_closed_of_a_head_naming_only_itself(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`docket check` refuses the shape; until it is repaired, `next` must not misdescribe it."""
    assert _run("next", "--items", str(_head_blocked_on(tmp_path, "PL-4040"))) == 0

    out = capsys.readouterr().out
    assert "names no blocker in its `blocked-by` but itself" in out
    assert "has closed" not in out


def test_generators_says_a_blocked_live_head_is_not_on_the_tier_itself(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same claim `show` stopped making, on the cluster summary (`PL-4RK2`)."""
    assert _run("generators", "--items", str(_blocked_live_head(tmp_path))) == 0

    out = capsys.readouterr().out
    assert "still generating, but blocked, so not on the tier itself" in out
    assert "still generating, so on the tier" not in out


def test_generators_does_not_say_a_closed_machinery_defect_ranks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Still named, as a drained cluster is, and no longer called ranked.

    The line said every sound claim "ranks on the generator tier" and printed
    `(done)` beside one of them (`PL-BBT8`).
    """
    store = _machinery_defect(tmp_path, "done")

    assert _run("generators", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "1 closed item carries a sound `impairs-generators:` and ranks on no tier" in output
    assert "PL-5050 (done)" in output
    assert "rank on the generator tier" not in output
    assert "ranks on the generator tier" not in output


def _blocked_machinery_defect(tmp_path: Path) -> Path:
    """A machinery defect blocked on one startable item, the shape `PL-Q4DF` was filed on."""
    (tmp_path / "docket.toml").write_text(
        '[docket]\ngenerator_paths = ["a.py"]\n', encoding="utf-8"
    )
    return _store(
        tmp_path,
        _clustered(
            "PL-5050",
            "The ranking never reads the claim",
            status="blocked",
            **{"impairs-generators": "recommend never calls the soundness test"},
            **{"blocked-by": "PL-F5F5"},
        ),
        _clustered("PL-F5F5", "The build item the defect waits on", priority="P3"),
    )


def test_a_blocked_machinery_defect_hands_its_rank_to_what_it_waits_on(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`next` ranks the blocker on the tier, and `show` and `generators` say where it went.

    Before `PL-Q4DF` the rank reached nothing, `show` said "ranked nowhere" and
    `generators` said the blocked defect ranked on the generator tier.
    """
    store = str(_blocked_machinery_defect(tmp_path))

    assert _run("next", "--items", store) == 0
    out = capsys.readouterr().out
    assert "PL-5050, a defect in the generator machinery that is blocked on it" in out

    assert _run("show", "PL-5050", "--items", store) == 0
    out = capsys.readouterr().out
    assert "passes to the open items it waits on: PL-F5F5" in out

    assert _run("show", "PL-F5F5", "--items", store) == 0
    out = capsys.readouterr().out
    assert "unblocks machinery defect PL-5050: blocked on this item" in out
    assert "unblocks generator" not in out

    assert _run("generators", "--items", store) == 0
    out = capsys.readouterr().out
    assert "ranks nowhere itself, being blocked or untriaged" in out
    assert "PL-5050 (blocked)" in out
    assert "on the generator tier by `impairs-generators:`" not in out


def test_generators_does_not_list_a_head_as_naming_no_members(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An `impairs-generators:` item that is also a head is a cluster above (`PL-Q4DF`)."""
    (tmp_path / "docket.toml").write_text(
        '[docket]\ngenerator_paths = ["a.py"]\n', encoding="utf-8"
    )
    store = _store(
        tmp_path,
        _clustered(
            "PL-4040",
            "The shared refresh nobody owns",
            names=_MEMBERS,
            generator=_LIVE,
            **{"impairs-generators": "recommend never calls the soundness test"},
        ),
        _clustered("PL-B1B1", "A member of the cluster"),
        _clustered("PL-C2C2", "Another member"),
        _clustered("PL-D3D3", "A third member"),
    )

    assert _run("generators", "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert "PL-4040 3 members" in out
    assert "name no members" not in out and "names no members" not in out


def test_an_untriaged_generator_tier_item_is_not_called_ranked(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`next` offers an untriaged head nowhere, so the table must not call it on the tier."""
    store = _store(
        tmp_path,
        _clustered(
            "PL-4040",
            "The shared refresh nobody owns",
            names=_MEMBERS,
            generator=_LIVE,
            status="untriaged",
        ),
        _clustered("PL-B1B1", "A member of the cluster"),
        _clustered("PL-C2C2", "Another member"),
        _clustered("PL-D3D3", "A third member"),
    )

    assert _run("generators", "--items", str(store)) == 0
    out = capsys.readouterr().out
    assert "still generating, but untriaged, so ranked nowhere until triage seats it" in out
    assert "still generating, so on the tier" not in out

    assert _run("show", "PL-4040", "--items", str(store)) == 0
    out = capsys.readouterr().out
    assert "untriaged, so ranked nowhere until triage seats it" in out
    assert "ranked on the generator tier - above every band but P0" not in out


def test_generators_marks_an_open_head_that_no_longer_ranks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The audit table is where a recorded generator is counted, so it says which.

    `format_clusters` already names the two sets its count does not reach, so
    the total is honest; from `PL-T7QR` being recorded and ranking are two
    different facts and this is the table where the first is read.
    """
    store = _cluster(tmp_path, names=_MEMBERS, generator=_SPENT)

    assert _run("generators", "--items", str(store)) == 0

    assert "spent, so it ranks on its band" in capsys.readouterr().out


def test_generators_says_nothing_about_a_closed_heads_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A closed head is startable by nothing, so the clause would decide nothing.

    `CLAUDE.md` retires a check that fires every run without changing a
    decision, and a distinction printed beside every head in a table where all
    eleven are closed is that defect in a report line.
    """
    store = _cluster(tmp_path, names=_MEMBERS, generator=_SPENT, status="done", closed="2026-08-20")

    assert _run("generators", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "PL-4040" in output
    assert "spent" not in output


def test_generators_marks_a_head_closed_early_or_on_no_mechanism(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A head closed by a check reads differently from one closed on a sweep (`PL-D8L0`).

    The first head closed with a member still open and a verdict in prose, so
    it carries both marks. The second names its check and has no member open,
    so it carries neither.
    """
    (tmp_path / "early").mkdir()
    (tmp_path / "checked").mkdir()
    early = _store(
        tmp_path / "early",
        _clustered(
            "PL-4040",
            "The shared refresh nobody owns",
            names=_MEMBERS,
            generator=_SPENT,
            status="done",
            closed="2026-08-20",
        ),
        _clustered("PL-B1B1", "A member of the cluster"),
        _clustered("PL-C2C2", "Another member", status="done", closed="2026-08-21"),
        _clustered("PL-D3D3", "A third member", status="done", closed="2026-08-21"),
    )
    checked = _store(
        tmp_path / "checked",
        _clustered(
            "PL-4040",
            "The shared refresh nobody owns",
            names=_MEMBERS,
            generator="spent - check: tools/refresh_check.py refuses a second refresh",
            status="done",
            closed="2026-08-20",
        ),
        *(
            _clustered(identifier, "A member", status="done", closed="2026-08-21")
            for identifier in ("PL-B1B1", "PL-C2C2", "PL-D3D3")
        ),
    )

    assert _run("generators", "--items", str(early)) == 0
    row = next(line for line in capsys.readouterr().out.splitlines() if "PL-4040" in line)
    assert row.endswith("[closed with members open] [no mechanism named]")

    assert _run("generators", "--items", str(checked)) == 0
    out = capsys.readouterr().out
    assert "[closed with members open]" not in out
    assert "[no mechanism named]" not in out


def test_show_on_a_head_says_how_much_of_its_cluster_is_open(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`show` has named a member's head since `PL-C97K` and said nothing on the head.

    So the surface a session reaches by naming a generator - the way the
    project owner starts one - was the surface that could not say whether the
    repairs underneath it were still owed.
    """
    store = _drained_cluster(
        tmp_path,
        _clustered("PL-B1B1", "A member that closed", status="done", closed="2026-08-22"),
        _clustered("PL-C2C2", "A member still open"),
        _clustered("PL-D3D3", "A third member, open"),
    )

    assert _run("show", "PL-4040", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert "root cause of 3 items, 2 open - 1 closed since the head closed 2026-08-20" in output
    assert "`docket generators PL-4040` lists them" in output


# --- misread: the fact a head's members misread (`PL-5MYR`) -----------------
#
# Heads were compared with nothing, so one record read by several readers got a
# head per reader. These pin the surfaces that make the comparison one screen:
# the line under each head, the pairs whose clusters overlap, the sorted list,
# and the two `show` paths and the `set` write.

_MISREAD = "Who holds an item now, and whether that holder is still live"


def _overlapping_heads(tmp_path: Path, **third: str) -> Path:
    """Two heads sharing `PL-D3D3` - one stating its misread, one not - and a third apart."""
    return _store(
        tmp_path,
        _clustered(
            "PL-4040",
            "The shared refresh nobody owns",
            names=_MEMBERS,
            generator=_LIVE,
            misread=_MISREAD,
        ),
        _clustered(
            "PL-5050",
            "Another reader of one record",
            names="PL-D3D3, PL-F5F5, PL-G6G6",
            generator=_LIVE,
        ),
        _clustered(
            "PL-6060",
            "A head apart from both",
            names="PL-H7H7, PL-J8J8, PL-K9K9",
            status="done",
            closed="2026-08-20",
            **third,
        ),
        *(
            _clustered(member, f"Member {member}")
            for member in (
                "PL-B1B1",
                "PL-C2C2",
                "PL-D3D3",
                "PL-F5F5",
                "PL-G6G6",
                "PL-H7H7",
                "PL-J8J8",
                "PL-K9K9",
            )
        ),
    )


def test_generators_prints_each_heads_misread_and_the_heads_that_overlap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The line names the record, the title the reader; the overlap is a hint, not a verdict."""
    store = _overlapping_heads(tmp_path)

    assert _run("generators", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert f"\n      {_MISREAD}\n" in output
    assert "\n      [no misread:] Another reader of one record\n" in output
    assert "The shared refresh nobody owns" not in output
    assert (
        "\n\n  1 pair of heads overlaps - a fact about the two lists, not a verdict that they "
        "share a record; read both `misread:` lines:\n"
        "    PL-4040 and PL-5050 share PL-D3D3\n"
    ) in output
    assert "PL-6060 and" not in output and "and PL-6060" not in output


def test_generators_prints_no_overlap_block_where_no_heads_overlap(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _cluster(tmp_path, names=_MEMBERS, generator=_LIVE, misread=_MISREAD)

    assert _run("generators", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert _MISREAD in output
    assert "overlap" not in output


def test_generators_misread_sorts_by_the_fact_and_puts_missing_lines_last(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Case-insensitively, so a lower-case fact is not sorted after every capital.

    A plain sort would put `Who ...` ahead of `the ...`; the order is for a
    reader's eye, so two heads naming one record sit together whatever case
    each was typed in. A head stating none is listed last, never left out.
    """
    store = _overlapping_heads(tmp_path)
    (store / "PL-5050-another-reader-of-one-record.md").write_text(
        _clustered(
            "PL-5050",
            "Another reader of one record",
            names="PL-D3D3, PL-F5F5, PL-G6G6",
            generator=_LIVE,
            misread="the tree fact a document sentence restates",
        ),
        encoding="utf-8",
    )

    assert _run("generators", "--misread", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert output.startswith(
        "What the members of each of 3 heads misread, sorted by the fact so heads stating "
        "one fact sit together:\n\n"
        "  PL-5050 (ready)  the tree fact a document sentence restates\n"
        f"  PL-4040 (ready)  {_MISREAD}\n"
        "  PL-6060 (done)   [no misread:] - docket check names it\n"
    )
    assert "    PL-4040 and PL-5050 share PL-D3D3" in output


def test_generators_misread_counts_the_heads_of_one_fact_and_dates_the_first(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-YSV3`: a fact with several heads says how many, in the order they were filed.

    Each head was one line among ninety, so a fact on its third root-cause
    item read as three causes. A fact with one head gets no count.
    """
    store = _overlapping_heads(tmp_path, misread="A fact one head states")
    for identifier, added in (("PL-3030", "2026-08-09"), ("PL-7070", "2026-08-05")):
        (store / f"{identifier}-a-later-head-of-one-fact.md").write_text(
            _clustered(
                identifier,
                "A later head of one fact",
                names=_MEMBERS,
                generator=_LIVE,
                misread=_MISREAD.lower(),
                added=added,
            ),
            encoding="utf-8",
        )

    assert _run("generators", "--misread", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert (
        "  PL-6060 (done)   A fact one head states\n"
        f"  PL-4040 (ready)  {_MISREAD}\n"
        f"  PL-7070 (ready)  {_MISREAD.lower()}\n"
        f"  PL-3030 (ready)  {_MISREAD.lower()}\n"
        "                   3 heads have stated this fact, the first filed 2026-08-01\n"
    ) in output
    assert output.count("heads have stated this fact") == 1


def test_generators_on_a_head_prints_its_misread(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _overlapping_heads(tmp_path)

    assert _run("generators", "PL-4040", "--items", str(store)) == 0

    assert f"\n  misread: {_MISREAD}\n" in capsys.readouterr().out


def test_generators_given_an_id_and_misread_does_not_ignore_the_flag(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The pair printed the cluster view at exit 0, as though the flag were honoured.

    Refused instead, naming both commands that answer (`PL-SL4L`).
    """
    store = _overlapping_heads(tmp_path)

    assert _run("generators", "PL-4040", "--misread", "--items", str(store)) == 1

    output = capsys.readouterr().out
    assert "`--misread` lists every head and takes no id" in output
    assert "`bin/docket generators --misread`" in output
    assert "`bin/docket generators PL-4040`" in output
    assert "root cause of" not in output
    assert f"misread: {_MISREAD}" not in output


def test_show_on_a_head_prints_its_misread_beside_the_verdict(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _cluster(tmp_path, names=_MEMBERS, generator=_LIVE, misread=_MISREAD)

    assert _run("show", "PL-4040", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert f"  generator: {_LIVE}\n" in output
    assert f"  misread: {_MISREAD}\n" in output
    assert "UNSOUND" not in output


def test_show_on_a_closed_head_with_no_misread_says_the_field_is_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Closed heads owe it too: a closed head's fact is what a capture is compared against."""
    store = _cluster(tmp_path, names=_MEMBERS, status="done", closed="2026-08-20")

    assert _run("show", "PL-4040", "--items", str(store)) == 0

    assert "  misread: is absent, so this head cannot be compared" in capsys.readouterr().out


def test_show_on_a_member_prints_the_misread_of_the_head_explaining_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _cluster(tmp_path, names=_MEMBERS, generator=_LIVE, misread=_MISREAD)

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert (
        "    PL-4040 (ready) root cause of 3 items - The shared refresh nobody owns\n"
        f"      misread: {_MISREAD}\n"
    ) in output


def test_set_writes_a_misread_directly_after_the_verdict(tmp_path: Path) -> None:
    store = _cluster(tmp_path, names=_MEMBERS, generator=_LIVE)

    assert _run("set", "PL-4040", "--misread", _MISREAD, "--items", str(store)) == 0

    assert (
        f"root-cause-of: {_MEMBERS}\ngenerator: {_LIVE}\nmisread: {_MISREAD}\n---\n"
        in _item_text(store)
    )


def test_set_refuses_a_misread_over_the_limit(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Validated at write time the way `generator:` is: by what `check` would then add."""
    store = _cluster(tmp_path, names=_MEMBERS, generator=_LIVE)
    before = _item_text(store)

    assert _run("set", "PL-4040", "--misread", "x" * 101, "--items", str(store)) == 1

    assert "runs to 101 characters" in capsys.readouterr().out
    assert _item_text(store) == before


def test_set_refuses_a_blank_misread_rather_than_writing_an_empty_line(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Read as absent, a blank value added no new error and was written as a success."""
    store = _cluster(tmp_path, names=_MEMBERS, generator=_LIVE)
    before = _item_text(store)

    assert _run("set", "PL-4040", "--misread", "   ", "--items", str(store)) == 1

    assert "is blank" in capsys.readouterr().out
    assert _item_text(store) == before


def test_set_raises_an_item_it_puts_on_the_generator_tier_to_p1(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Recording `generator: live` needs no second command (`PL-06JJ`).

    `check` pins the band at P0 or P1, so without the raise the verdict would
    be refused for a band the session never named. It takes no `--overwrite`,
    since the value is the rule's, and the line it prints says so.
    """
    store = _cluster(tmp_path, names=_MEMBERS, misread=_MISREAD)

    assert _run("set", "PL-4040", "--generator", _LIVE, "--items", str(store)) == 0

    out = capsys.readouterr().out
    assert f"PL-4040: generator: {_LIVE}" in out
    assert "PL-4040: priority: P1, raised from P2 - an item on the generator tier" in out
    assert "\npriority: P1\n" in _item_text(store)
    assert _run("check", "--items", str(store)) == 0


def test_set_refuses_a_band_below_p1_asked_for_on_the_generator_tier(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A band somebody asked for is refused by the pin in its own words, never replaced."""
    store = _cluster(tmp_path, names=_MEMBERS, generator=_LIVE, misread=_MISREAD, priority="P1")
    before = _item_text(store)

    assert _run("set", "PL-4040", "--priority", "P2", "--overwrite", "--items", str(store)) == 1

    out = capsys.readouterr().out
    assert "nothing was written" in out
    assert "sits at P2 on the generator tier" in out
    assert "raised from" not in out
    assert _item_text(store) == before


def test_set_names_the_blocker_a_raise_would_leave_a_head_above(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`set` writes one item, so the blocker the raised head would outrank is named, not raised.

    No exemption from the blocker rule: its edge is the one `next` passes the
    tier's rank down, so the blocker belongs at P1 too.
    """
    blocked = {"status": "blocked", "blocked-by": "PL-B1B1"}
    store = _cluster(tmp_path, names=_MEMBERS, misread=_MISREAD, **blocked)
    before = _item_text(store)

    assert _run("set", "PL-4040", "--generator", _LIVE, "--items", str(store)) == 1

    out = capsys.readouterr().out
    assert "report, with its priority raised from P2 to P1 as the generator tier pins it:" in out
    assert "is P1 but waits on PL-B1B1 at P2" in out
    assert _item_text(store) == before


def test_show_on_a_head_prints_what_is_wrong_with_its_misread_under_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _cluster(tmp_path, names=_MEMBERS, generator=_LIVE, misread="x" * 101)

    assert _run("show", "PL-4040", "--items", str(store)) == 0

    assert (
        f"  misread: {'x' * 101}\n    UNSOUND - runs to 101 characters" in capsys.readouterr().out
    )


def test_generators_says_which_head_names_which_where_heads_nest(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The pair is ordered by id, so the clause has to carry which head holds the other.

    `PL-4040` names `PL-5050` (the lower id nesting the higher), and
    `PL-6060` names `PL-5050` (the higher nesting the lower), which also
    makes `PL-4040` and `PL-6060` share `PL-5050`. Printed the other way
    round, a nesting line states the containment backwards.
    """
    store = _store(
        tmp_path,
        _clustered("PL-4040", "Outer", names="PL-5050, PL-B1B1, PL-C2C2", misread=_MISREAD),
        _clustered("PL-5050", "Inner", names="PL-D3D3, PL-F5F5, PL-G6G6", misread=_MISREAD),
        _clustered("PL-6060", "Also outer", names="PL-5050, PL-H7H7, PL-J8J8", misread=_MISREAD),
        *(
            _clustered(member, f"Member {member}")
            for member in ("PL-B1B1", "PL-C2C2", "PL-D3D3", "PL-F5F5", "PL-G6G6")
            + ("PL-H7H7", "PL-J8J8")
        ),
    )

    assert _run("generators", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert (
        "\n    PL-4040 names PL-5050\n"
        "    PL-4040 and PL-6060 share PL-5050\n"
        "    PL-6060 names PL-5050\n"
    ) in output


def test_generators_names_both_directions_where_two_heads_name_each_other(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _store(
        tmp_path,
        _clustered("PL-4040", "One", names="PL-5050, PL-B1B1, PL-C2C2", misread=_MISREAD),
        _clustered("PL-5050", "Other", names="PL-4040, PL-D3D3, PL-F5F5", misread=_MISREAD),
        *(
            _clustered(member, f"Member {member}")
            for member in ("PL-B1B1", "PL-C2C2", "PL-D3D3", "PL-F5F5")
        ),
    )

    assert _run("generators", "--items", str(store)) == 0

    assert "\n    PL-4040 names PL-5050; PL-5050 names PL-4040\n" in capsys.readouterr().out


def test_generators_misread_names_an_unsound_claim_it_could_not_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An unsound claim is on no head's line, so leaving it off would pass a part as the whole."""
    store = _store(
        tmp_path,
        _clustered("PL-4040", "A sound head", names=_MEMBERS, generator=_LIVE, misread=_MISREAD),
        _clustered("PL-G4G4", "A head naming an id nothing carries", names="PL-B1B1, PL-N0P3"),
        *(_clustered(member, f"Member {member}") for member in ("PL-B1B1", "PL-C2C2", "PL-D3D3")),
    )

    assert _run("generators", "--misread", "--items", str(store)) == 0

    output = capsys.readouterr().out
    assert f"  PL-4040 (ready)  {_MISREAD}\n" in output
    assert (
        "1 item carries a `root-cause-of:` that is not a sound claim, so it is ranked and "
        "counted as an ordinary item: PL-G4G4"
    ) in output


class TestAskingTheForgeWhichBranchesAreOpen:
    """`flight`'s forge half, and the one way it must never fail.

    A command that could not look and one that looked and found nothing open
    are opposite answers, and the plumbing here is where they would be
    flattened into each other. `None` makes `flight` say "every item closed"
    alone; a list makes it add "and no pull request is open". So the exit
    status is what these assert, rather than the text of the report.
    """

    def _args(self, no_remote: bool = False) -> argparse.Namespace:
        return argparse.Namespace(no_remote=no_remote)

    def test_the_configured_command_supplies_the_branch_names(self, tmp_path: Path) -> None:
        config = with_fields(
            Config(), open_pull_requests_command="printf 'claude/one\nclaude/two\n'"
        )
        ask = cli._open_pull_requests(self._args(), tmp_path, config)
        assert ask is not None
        assert list(ask()) == ["claude/one", "claude/two"]

    def test_a_number_after_the_name_is_read_as_its_pull_request(self, tmp_path: Path) -> None:
        """The number is optional, so a project's own command owes only the name."""
        config = with_fields(
            Config(), open_pull_requests_command="printf 'claude/one 841\nclaude/two\n'"
        )
        ask = cli._open_pull_requests(self._args(), tmp_path, config)
        assert ask is not None
        assert ask() == {"claude/one": 841, "claude/two": None}

    def test_an_armed_failing_line_is_read_as_branch_number_and_checks(
        self, tmp_path: Path
    ) -> None:
        """`PL-0T8L`: the rest of the line names the checks, spaces and all."""
        config = with_fields(
            Config(),
            armed_failing_command="printf 'claude/one 1845 checks, pr-title\nclaude/two\n'",
        )
        ask = cli._armed_failing(self._args(), tmp_path, config)
        assert ask is not None
        assert ask() == {"claude/one": (1845, "checks, pr-title"), "claude/two": (None, "")}

    def test_an_armed_failing_command_that_could_not_look_answers_none(
        self, tmp_path: Path
    ) -> None:
        config = with_fields(Config(), armed_failing_command="false")
        ask = cli._armed_failing(self._args(), tmp_path, config)
        assert ask is not None
        assert ask() is None
        assert cli._armed_failing(self._args(no_remote=True), tmp_path, config) is None

    def test_a_command_that_could_not_look_answers_none(self, tmp_path: Path) -> None:
        """Exit non-zero is the contract `tools/open_pull_requests.py` holds to."""
        config = with_fields(Config(), open_pull_requests_command="false")
        ask = cli._open_pull_requests(self._args(), tmp_path, config)
        assert ask is not None
        assert ask() is None

    def test_a_command_that_is_not_there_answers_none(self, tmp_path: Path) -> None:
        config = with_fields(Config(), open_pull_requests_command="no-such-command-anywhere")
        ask = cli._open_pull_requests(self._args(), tmp_path, config)
        assert ask is not None
        assert ask() is None

    def test_a_project_configuring_nothing_has_no_way_to_ask(self, tmp_path: Path) -> None:
        assert cli._open_pull_requests(self._args(), tmp_path, Config()) is None

    def test_no_remote_declines_to_ask_however_it_is_configured(self, tmp_path: Path) -> None:
        config = with_fields(Config(), open_pull_requests_command="printf 'claude/one\n'")
        assert cli._open_pull_requests(self._args(no_remote=True), tmp_path, config) is None


# --- arm: whether a pull request may be armed (`PL-DDYD`) ---------------------

#: The branch every `arm` test asks about, and when its claims are made. The
#: base sits a month earlier, and every read is given `--now` a minute after
#: `ARM_T0`, so no lease is judged against the clock.
ARM_BRANCH = "claude/arm-work-q7x2m4"
#: What a hold for the owner's read with no recorded ask opens with, before the
#: branch, so that its first line alone says to send the owner nothing (`PL-TLPH`).
ARM_NO_ASK = (
    "send the owner nothing about this pull request yet, because no Owner-ask record says "
    "what to ask. "
)
ARM_T0 = "2026-09-01T12:00:00+00:00"
ARM_NOW = "2026-09-01T12:01:00+00:00"


def _item_document(identifier: str, status: str = "ready") -> str:
    return f"---\nid: {identifier}\ntitle: {identifier}\nstatus: {status}\n---\n\n**Problem.** x\n"


def _arm_repo(tmp_path: Path) -> tuple[Path, Callable[..., str]]:
    """A clone of a bare `origin` whose `main` holds two items, checked out on `ARM_BRANCH`.

    The returned `git` dates every commit it makes at `when`, a month before
    `ARM_T0` by default.
    """
    remote = tmp_path / "origin.git"
    root = tmp_path / "work"
    for target in (["--bare", str(remote)], [str(root)]):
        subprocess.run(
            ["git", "-c", "init.defaultBranch=main", "init", "-q", *target],
            check=True,
            capture_output=True,
        )

    def git(*args: str, when: str = "2026-08-01T12:00:00+00:00") -> str:
        dated = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}
        done = subprocess.run(
            ["git", *args], cwd=root, check=True, capture_output=True, text=True, env=dated
        )
        return done.stdout

    git("config", "user.email", "t@example.com")
    git("config", "user.name", "T")
    files = {
        "docs/items/PL-B1B1-held.md": _item_document("PL-B1B1"),
        "docs/items/PL-C2C2-other.md": _item_document("PL-C2C2"),
        "docs/PL-D3D3-drafted.md": _item_document("PL-D3D3"),
    }
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "base")
    git("remote", "add", "origin", str(remote))
    git("push", "-q", "-u", "origin", "main")
    git("checkout", "-qb", ARM_BRANCH)
    return root, git


def _arm(root: Path, *extra: str) -> int:
    return main(["arm", "--items", str(root / "docs" / "items"), "--now", ARM_NOW, *extra])


def _commit_file(git: Callable[..., str], root: Path, path: str, text: str, when: str) -> None:
    (root / path).write_text(text, encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", f"edit {path}", when=when)


def _claim_by_hand(git: Callable[..., str], key: str, branch: str, when: str) -> None:
    """A claim commit written the way `bin/docket claim` writes one."""
    git("commit", "-q", "--allow-empty", "-m", f"{key}: start\n\nClaim: {key} {branch}", when=when)


def test_arm_arms_a_branch_carrying_only_item_files_whatever_another_branch_claims(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A capture arms, and a live claim bound to another branch holds nothing here.

    The other branch's claim is on the very item this branch edits, so a
    reader that forgot the claim is bound to its own branch would hold this
    one.
    """
    root, git = _arm_repo(tmp_path)
    git("checkout", "-qb", "claude/rival-k2m9p4", "main")
    _claim_by_hand(git, "PL-B1B1", "claude/rival-k2m9p4", ARM_T0)
    git("push", "-q", "origin", "claude/rival-k2m9p4")
    git("checkout", "-q", ARM_BRANCH)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    _commit_file(
        git, root, "docs/items/PL-B1B1-held.md", _item_document("PL-B1B1", "needs-decision"), ARM_T0
    )

    assert _arm(root) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"arm - {ARM_BRANCH} waits on no read from the owner")


@pytest.mark.parametrize(
    "release", ["done", "blocked", "yield"], ids=["closing-the-item", "blocking-it", "yielding-it"]
)
def test_arm_holds_while_a_claim_on_the_branch_is_open_and_arms_once_it_is_released(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], release: str
) -> None:
    """The claim holds whichever push carried it, until one of the routes that end it.

    A queue-only branch - the claim and an item edit - is the shape `PL-QP9Z`
    and `PL-1MCK` each armed while its work went on.
    """
    root, git = _arm_repo(tmp_path)
    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, ARM_T0)
    held = _item_document("PL-B1B1", "needs-decision")
    _commit_file(git, root, "docs/items/PL-B1B1-held.md", held, "2026-09-01T12:00:30+00:00")

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(f"hold - {ARM_BRANCH}: a merge would erase its open claim on PL-B1B1")
    assert "keep the pull request a draft" in out

    if release == "yield":
        git("commit", "-q", "--allow-empty", "-m", f"PL-B1B1: yield\n\nYield: PL-B1B1 {ARM_BRANCH}")
    else:
        closed = _item_document("PL-B1B1", release)
        _commit_file(git, root, "docs/items/PL-B1B1-held.md", closed, "2026-09-01T12:00:40+00:00")

    assert _arm(root) == 0
    assert capsys.readouterr().out.startswith(f"arm - {ARM_BRANCH}")


def test_arm_holds_a_lapsed_claim_and_says_how_to_end_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Out of lease is not released: nobody finished the work or handed it back."""
    root, git = _arm_repo(tmp_path)
    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, "2026-08-20T12:00:00+00:00")

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert "lapsed with no commit since 2026-08-20" in out
    assert "`bin/docket yield PL-B1B1` ends it" in out


def test_arm_names_a_path_outside_the_store_beside_an_arm_and_a_move_in_is_still_a_deletion(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A path outside the store arms under the owner's rule, named so the report carries it.

    Read with rename detection, the file moved in from `docs/` prints as one
    path under the store, and the branch would arm with nothing said about a
    file gone from outside it.
    """
    root, git = _arm_repo(tmp_path)
    git("mv", "docs/PL-D3D3-drafted.md", "docs/items/PL-D3D3-drafted.md")
    git("commit", "-qm", "PL-D3D3: file the drafted item", when=ARM_T0)

    assert _arm(root) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"arm - {ARM_BRANCH} waits on no read from the owner")
    assert (
        "\n  It changes 1 path outside docs/items, subprojects/docket and docs/pr-bodies, which "
        "arm on green unless the change needs the owner's read - this session's judgment, "
        "recorded as `Owner-read: needed - <why>`, not this answer's - so name it in the "
        "report:\n  docs/PL-D3D3-drafted.md\n"
    ) in out
    assert "keep the pull request a draft" not in out


def test_arm_says_behind_when_the_base_has_moved_past_the_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`main` merges only an up-to-date branch, and auto-merge never brings the base in.

    The base moves on the remote after this checkout last looked, so only the
    fetch `arm` makes first can see it.
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    other = tmp_path / "other"
    subprocess.run(
        ["git", "clone", "-q", str(tmp_path / "origin.git"), str(other)],
        check=True,
        capture_output=True,
    )
    for args in (
        ["-c", "user.email=t@example.com", "-c", "user.name=T", "commit", "-q", "--allow-empty"],
        ["push", "-q", "origin", "main"],
    ):
        extra = ["-m", "elsewhere"] if "commit" in args else []
        subprocess.run(["git", *args, *extra], cwd=other, check=True, capture_output=True)

    assert _arm(root, "--no-fetch") == 0
    capsys.readouterr()

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith("behind 1 - origin/main has 1 commit")
    assert "`git fetch`, `git merge origin/main`, `git push`" in out


def test_arm_answers_unknown_rather_than_arm_from_a_read_it_could_not_complete(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A fetch that failed leaves `behind` unknown, but not a hold that is reason enough alone."""
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    git("remote", "set-url", "origin", str(tmp_path / "gone.git"))

    assert _arm(root) == 2
    assert capsys.readouterr().out.startswith("unknown - `git fetch origin` failed")
    assert _arm(root, "--no-fetch") == 0
    capsys.readouterr()

    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, ARM_T0)
    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(f"hold - {ARM_BRANCH}: a merge would erase its open claim on PL-B1B1")
    assert "note: `git fetch origin` failed" in out

    git("checkout", "-q", "--detach")
    assert _arm(root, "--no-fetch") == 2
    assert capsys.readouterr().out.startswith("unknown - HEAD is on no branch")


def _other_writer(tmp_path: Path) -> Callable[..., None]:
    """A second clone of the `_arm_repo` remote, whose commits are dated as `_arm_repo`'s are.

    It stands for whoever else writes to the pull request's branch: GitHub's
    *Update branch*, or another session pushing to it.
    """
    other = tmp_path / "other"
    subprocess.run(
        ["git", "clone", "-q", str(tmp_path / "origin.git"), str(other)],
        check=True,
        capture_output=True,
    )
    dated = os.environ | {
        "GIT_AUTHOR_DATE": "2026-08-01T12:00:00+00:00",
        "GIT_COMMITTER_DATE": "2026-08-01T12:00:00+00:00",
    }

    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-c", "user.email=t@example.com", "-c", "user.name=T", *args],
            cwd=other,
            check=True,
            capture_output=True,
            env=dated,
        )

    return git


@pytest.mark.parametrize("pushed", ["update-branch", "second-writer", "diverged"])
def test_arm_reads_the_pull_requests_branch_on_the_remote_not_head(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], pushed: str
) -> None:
    """Another writer moved the branch on the remote, so HEAD is not what its pull request lands.

    `update-branch` is `PL-21KN`'s shape: *Update branch* merged the moved base
    into the pull request, and `arm`, reading HEAD, said `behind 1` of a pull
    request already level with it and advised two remedies that both misfire.
    `second-writer` is the case its brief inferred: a commit outside the store
    pushed onto the branch elsewhere, which read from HEAD armed a pull request
    landing it. `diverged` is the first with a commit of HEAD's own the remote
    lacks, which a fast-forward cannot bring in. Each is read from the remote's
    listing, and under `--no-fetch` from the tracking ref the fetch refreshed.
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    git("push", "-q", "-u", "origin", ARM_BRANCH)
    elsewhere = _other_writer(tmp_path)
    if pushed == "second-writer":
        elsewhere("checkout", "-q", ARM_BRANCH)
        (tmp_path / "other" / "src").mkdir()
        (tmp_path / "other" / "src" / "x.py").write_text("X = 1\n", encoding="utf-8")
        elsewhere("add", "-A")
        elsewhere("commit", "-qm", "outside the store")
    else:
        elsewhere("commit", "-q", "--allow-empty", "-m", "main moves on")
        elsewhere("push", "-q", "origin", "main")
        elsewhere("checkout", "-q", ARM_BRANCH)
        elsewhere("merge", "-q", "--no-edit", "main")
    elsewhere("push", "-q", "origin", ARM_BRANCH)
    lacks = "1 commit" if pushed == "second-writer" else "2 commits"
    pull = f"`git pull --ff-only origin {ARM_BRANCH}`"
    if pushed == "diverged":
        _put(git, root, "docs/items/PL-G5G5-local.md")
        pull = f"`git pull --no-rebase origin {ARM_BRANCH}`"

    assert _arm(root) == 2
    out = capsys.readouterr().out
    assert out.startswith(f"unknown - origin's copy of {ARM_BRANCH} has {lacks} {ARM_BRANCH} lacks")
    assert pull in out
    assert (f"and {ARM_BRANCH} has 1 commit that copy lacks" in out) == (pushed == "diverged")
    assert "git merge" not in out

    assert _arm(root, "--no-fetch") == 2
    out = capsys.readouterr().out
    assert out.startswith(f"unknown - the tracking ref origin/{ARM_BRANCH} has {lacks}")
    assert pull in out

    git("pull", "-q", "--no-rebase", "--no-edit", "origin", ARM_BRANCH)
    if pushed == "second-writer":
        assert _arm(root) == 1
        assert capsys.readouterr().out.startswith(
            f"hold - {ARM_BRANCH}: it changes 1 simulator path"
        )
    else:
        assert _arm(root) == 0
        assert capsys.readouterr().out.startswith(f"arm - {ARM_BRANCH}")


def test_arm_answers_unknown_where_the_remote_names_a_tip_this_clone_has_not_fetched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """git cannot say whether HEAD carries a commit it does not have, which is not "no".

    A clone fetching `main` alone - the refspec a single-branch clone writes -
    lists the branch's new tip and never fetches it, and `merge-base
    --is-ancestor` then exits 128. Read as "HEAD carries it", that is the
    answer from HEAD this item removed, so it is said as unread (`PL-C3MN`).
    The branch is pushed with no upstream, since a fetch also brings the
    current branch's upstream into `FETCH_HEAD`, whatever the refspec says.
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    git("push", "-q", "origin", ARM_BRANCH)
    git("config", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main")
    elsewhere = _other_writer(tmp_path)
    elsewhere("checkout", "-q", ARM_BRANCH)
    elsewhere("commit", "-q", "--allow-empty", "-m", "pushed elsewhere")
    elsewhere("push", "-q", "origin", ARM_BRANCH)

    assert _arm(root) == 2
    out = capsys.readouterr().out
    assert out.startswith(f"unknown - origin's copy of {ARM_BRANCH} is at ")
    assert "a commit git could not compare with HEAD" in out
    assert f"`git pull --no-rebase origin {ARM_BRANCH}`" in out


def test_arm_takes_no_copy_of_its_branch_from_a_tracking_ref_the_remote_deleted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A branch restarted from the base after its old copy was deleted owes that copy nothing.

    No fetch here prunes, so the tracking ref still names the deleted branch's
    tip and the claim on it, and HEAD lacks both. Read as the remote's copy,
    it would send the session to pull a finished pull request's commits back
    in and hold on a claim no clone can fetch (`PL-MT3R`); the listing says
    the remote has no such branch.
    """
    root, git = _arm_repo(tmp_path)
    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, ARM_T0)
    git("push", "-q", "-u", "origin", ARM_BRANCH)
    subprocess.run(
        ["git", "--git-dir", str(tmp_path / "origin.git"), "branch", "-q", "-D", ARM_BRANCH],
        check=True,
        capture_output=True,
    )
    git("reset", "-q", "--hard", "main")
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)

    assert _arm(root) == 0
    assert capsys.readouterr().out.startswith(f"arm - {ARM_BRANCH}")


def _newest_forge(root: Path, command: str) -> None:
    """Point `newest_pull_request_command` at `command` (`PL-8BR0`).

    In a `docket.toml` at the checkout's root, which is where `_invocation`
    reads the settings, and excluded from git, so that `_commit_file`'s
    `add -A` leaves it out of the branch whose position is under test.
    """
    (root / "docket.toml").write_text(
        f"[docket]\nnewest_pull_request_command = '{command}'\n", encoding="utf-8"
    )
    (root / ".git" / "info").mkdir(exist_ok=True)
    with (root / ".git" / "info" / "exclude").open("a", encoding="utf-8") as exclude:
        exclude.write("/docket.toml\n")


def _forge_says(root: Path, answer: str) -> None:
    """A forge printing `answer` whatever it is asked, which it records beside the checkout.

    The package appends the branch and the base, which `sh -c` takes as `$0`
    and `$1`.
    """
    _newest_forge(root, f'sh -c "echo $0 $1 > {root.parent / "asked"}; echo {answer}"')


def test_a_squash_merged_captures_only_pull_request_is_landed_to_branch_and_arm(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Scenario f, end to end: the forge's word is the merge evidence (`PL-8BR0`).

    The item's reproduction, step by step. A capture is armed, then squash-
    merged from another clone; `branch` told its session to merge the base in
    and `arm` said `behind 1`. Merged in and captured again, `arm` said `arm`
    for a pull request that had already merged, and the capture landed nowhere.
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    head = git("rev-parse", "HEAD").strip()
    git("push", "-q", "-u", "origin", ARM_BRANCH)
    _forge_says(root, f"12 open {head}")

    assert _arm(root) == 0
    assert capsys.readouterr().out.startswith(f"arm - {ARM_BRANCH}")
    assert (tmp_path / "asked").read_text(encoding="utf-8") == f"{ARM_BRANCH} main\n"

    elsewhere = _other_writer(tmp_path)
    elsewhere("merge", "--squash", "-q", f"origin/{ARM_BRANCH}")
    elsewhere("commit", "-qm", "PL-F4F4: file the new item (#12)")
    elsewhere("push", "-q", "origin", "main")
    _forge_says(root, f"12 merged {head}")
    branch = ["branch", "--items", str(root / "docs" / "items")]

    assert main(branch) == 0
    out = capsys.readouterr().out
    assert f"Its pull request #12 merged at {head[:9]}" in out
    assert "do NOT merge and push" in out
    assert f"git checkout -B {ARM_BRANCH} origin/main" in out
    assert "git merge" not in out
    assert _arm(root) == 1
    assert capsys.readouterr().out.startswith(f"landed - #12 merged {ARM_BRANCH} at {head[:12]}")

    # What the session did on the old advice: merged the base in, and captured
    # again, which the counts alone read as current.
    git("merge", "-q", "--no-edit", "origin/main")
    _commit_file(git, root, "docs/items/PL-G5G5-next.md", _item_document("PL-G5G5"), ARM_T0)
    second = git("rev-parse", "HEAD").strip()

    assert main([*branch, "--brief", "--if-stale"]) == 0
    out = capsys.readouterr().out
    assert f"    {second[:9]} edit docs/items/PL-G5G5-next.md" in out
    assert f"git cherry-pick {second[:9]}" in out
    assert "git merge" not in out
    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(f"landed - #12 merged {ARM_BRANCH}")
    assert f"{second[:9]} edit docs/items/PL-G5G5-next.md" in out


@pytest.mark.parametrize("another_writer", [False, True], ids=["carried", "another-writer"])
def test_the_landed_recipe_run_as_printed_forces_nothing_onto_the_old_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], another_writer: bool
) -> None:
    """`PL-K3W5`'s reproduction, with the recipe run exactly as `branch` prints it.

    A branch pushed, squash-merged and deleted, then one more commit pushed to
    it, so the remote holds the old branch again. The printed restart and
    cherry-pick are run, and the printed push is refused as non-fast-forward,
    leaving the remote as it was.

    Until 2026-11-11 the recipe then printed a forced push, which replaced the
    old branch. GitHub refuses a forced push on every branch now, so the recipe
    prints none (`PL-39Y1`). The project owner archives and deletes the old
    branch, with the push `tools/branch_sweep.py` runs, and the printed push
    then lands the merged base and the carried commit alone. A commit that
    another writer pushed, which this checkout never had, is kept under the
    archive ref and is never overwritten.
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    head = git("rev-parse", "HEAD").strip()
    git("push", "-q", "-u", "origin", ARM_BRANCH)
    elsewhere = _other_writer(tmp_path)
    elsewhere("merge", "--squash", "-q", f"origin/{ARM_BRANCH}")
    elsewhere("commit", "-qm", "PL-F4F4: file the new item (#12)")
    elsewhere("push", "-q", "origin", "main")
    elsewhere("push", "-q", "origin", "--delete", ARM_BRANCH)
    _forge_says(root, f"12 merged {head}")
    _commit_file(git, root, "docs/items/PL-G5G5-next.md", _item_document("PL-G5G5"), ARM_T0)
    git("push", "-q", "origin", ARM_BRANCH)
    if another_writer:
        elsewhere("fetch", "-q", "origin")
        elsewhere("checkout", "-q", "-b", "theirs", f"origin/{ARM_BRANCH}")
        elsewhere("commit", "-q", "--allow-empty", "-m", "a commit this checkout never had")
        elsewhere("push", "-q", "origin", f"theirs:{ARM_BRANCH}")
        git("fetch", "-q", "origin")
    else:
        assert _arm(root) == 1
        said = capsys.readouterr().out
        assert "then push, never `git pull` and never a forced push" in said
    remote_tip = git("rev-parse", f"origin/{ARM_BRANCH}").strip()

    assert main(["branch", "--items", str(root / "docs" / "items")]) == 0
    printed = [line.strip() for line in capsys.readouterr().out.splitlines()]
    assert "refused as non-fast-forward" in " ".join(printed)
    assert "--force" not in " ".join(printed)
    restart, pick, push = (
        next(line for line in printed if line.startswith(start))
        for start in ("git fetch origin main && git checkout -B", "git cherry-pick", "git push")
    )
    for command in (restart, pick):
        subprocess.run(command, shell=True, cwd=root, check=True, capture_output=True)

    def on_remote(ref: str) -> str:
        return git("ls-remote", "origin", ref).split()[0]

    refused = subprocess.run(push, shell=True, cwd=root, capture_output=True, text=True)
    assert refused.returncode != 0
    assert "non-fast-forward" in refused.stderr
    assert on_remote(f"refs/heads/{ARM_BRANCH}") == remote_tip

    # The owner's part: the tip copied to an archive ref and the branch
    # deleted, as one transaction.
    archive = f"refs/archive/{ARM_BRANCH}/{remote_tip}"
    elsewhere("fetch", "-q", "origin")
    elsewhere(
        "push",
        "-q",
        "--atomic",
        f"--force-with-lease=refs/heads/{ARM_BRANCH}:{remote_tip}",
        "origin",
        f"{remote_tip}:{archive}",
        f":refs/heads/{ARM_BRANCH}",
    )

    pushed = subprocess.run(push, shell=True, cwd=root, capture_output=True, text=True)
    assert pushed.returncode == 0, pushed.stderr
    tip = on_remote(f"refs/heads/{ARM_BRANCH}")
    assert tip == git("rev-parse", "HEAD").strip()
    assert on_remote(archive) == remote_tip
    assert git("rev-list", "--count", f"origin/main..{tip}").strip() == "1"
    assert git("diff", "--name-only", "origin/main", tip).split() == ["docs/items/PL-G5G5-next.md"]


def test_a_forge_that_could_not_be_asked_is_unknown_to_arm_and_said_by_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Arming a pull request that may have merged is what `arm` exists to stop.

    So a forge that did not answer leaves it `unknown`, while `branch` still
    answers from the content and says that its answer rests there.
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    elsewhere = _other_writer(tmp_path)
    elsewhere("commit", "-q", "--allow-empty", "-m", "main moves on")
    elsewhere("push", "-q", "origin", "main")
    _newest_forge(root, "false")

    assert _arm(root) == 2
    assert capsys.readouterr().out.startswith(
        f"unknown - whether {ARM_BRANCH}'s pull request has already merged could not be asked"
        " - `false` exited 1"
    )
    assert main(["branch", "--items", str(root / "docs" / "items")]) == 0
    out = capsys.readouterr().out
    assert "git merge origin/main" in out
    assert "already merged could not be asked (`false` exited 1)" in out


#: The module deciding `arm`'s answer, as the brief names it (`PL-K6B2`).
ARM_GATE = "subprojects/docket/src/docket/arming.py"


def _put(
    git: Callable[..., str], root: Path, path: str, when: str = ARM_T0, *, text: str = "X = 1\n"
) -> None:
    """Commit a new file at `path` on the checked-out branch, making its directory."""
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    _commit_file(git, root, path, text, when)


#: A test of the simulator, as its imports say: the import `arm` reads under
#: `tests/` to tell one from a test of the tooling (`PL-552M`).
SIMULATOR_TEST = "from anesthesia_sim.core.uptake import AgentUptakeSystem\n"

#: A test of the tooling: it imports the `tools/` script it tests, and names
#: the simulator's package in fixture text alone, which imports nothing.
TOOLING_TEST = (
    "import doc_check\n\n"
    "def test_reads_the_tree() -> None:\n"
    "    assert doc_check.ROOT / 'src' / 'anesthesia_sim'\n"
)


def _on_base(git: Callable[..., str], root: Path, files: dict[str, str]) -> None:
    """Commit `files` on `main`, publish it, and start `ARM_BRANCH` again from its tip."""
    git("checkout", "-q", "main")
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "the base's tests")
    git("push", "-q", "origin", "main")
    git("checkout", "-qB", ARM_BRANCH)


def test_arm_arms_a_docket_only_pull_request_on_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The queue's own tooling arms beside the store, so the hold is left for what needs a read.

    The hold fired on every docket change and was clicked through (`PL-SQTR`).
    The branch is the usual shape of docket work: a module, its test, the
    package's README and the item it closes.
    """
    root, git = _arm_repo(tmp_path)
    for path in (
        "subprojects/docket/src/docket/render.py",
        "subprojects/docket/tests/test_render.py",
        "subprojects/docket/README.md",
    ):
        _put(git, root, path)
    closed = _item_document("PL-B1B1", "done")
    _commit_file(git, root, "docs/items/PL-B1B1-held.md", closed, ARM_T0)

    assert _arm(root) == 0
    out = capsys.readouterr().out
    assert out.startswith(
        f"arm - {ARM_BRANCH} waits on no read from the owner, holds no open claim"
    )
    assert "outside docs/items" not in out


def test_arm_arms_a_pull_request_body_record_on_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A body record is a copy of its pull request's body, never a change to read (`PL-979D`).

    Every pull request writes one before its merge, so a record that held would
    hold every capture with it.
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    _put(git, root, "docs/pr-bodies/1059.md")

    assert _arm(root) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"arm - {ARM_BRANCH} waits on no read from the owner")
    assert "outside docs/items" not in out


@pytest.mark.parametrize(
    "path",
    [
        "src/anesthesia_sim/core/uptake.py",
        "src/anesthesia_sim/data/agents/sevoflurane.json",
        "tests/unit/test_uptake.py",
        "docs/MODEL.md",
        "docs/INTERFACE.md",
        "README.md",
    ],
)
def test_arm_holds_for_a_read_a_path_on_the_owners_read_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], path: str
) -> None:
    """The owner's read list waits on a read: the simulator, its data, tests, model and README.

    The branch also changes a docket module and `CLAUDE.md`, which arm alone,
    so the hold is the listed path's own and the answer names it alone. Each
    listed file imports the simulator, so the one under `tests/` is a test of
    it rather than of the tooling (`PL-552M`).
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "subprojects/docket/src/docket/render.py")
    _put(git, root, "CLAUDE.md")
    _put(git, root, path, text=SIMULATOR_TEST)

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(
        f"hold - {ARM_BRANCH}: it changes 1 simulator path and no Owner-read record on a "
        "commit since its newest change there says whether the owner must read it\n"
    )
    assert f"\n  {path}\n" in out
    assert "subprojects/docket/src/docket/render.py" not in out
    assert "CLAUDE.md" not in out
    assert "keep the pull request a draft" not in out


@pytest.mark.parametrize(
    "path",
    [
        ".github/workflows/update-armed.yml",
        ".claude/hooks/direct-merge-guard.sh",
        "subprojects/docket/src/docket/shell.py",
    ],
)
def test_arm_arms_a_workflow_path_the_owner_released_on_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], path: str
) -> None:
    """The workflows, the hooks and docket's lexer arm on green, and hold no product path's read.

    They waited on the owner's read from 2026-10-03 and 2026-10-10 until his
    rule of 2026-10-12, "don't need to ask me for merge confirmation for
    workflow items" (`PL-KPM2`). A change crossing both lanes still holds by
    its product path, and the answer names that path alone.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, path)

    assert _arm(root) == 0
    first, *rest = capsys.readouterr().out.splitlines()
    assert first.startswith(f"arm - {ARM_BRANCH} waits on no read from the owner")
    if path.startswith("subprojects/docket/"):
        assert rest == []
    else:
        assert rest[1] == f"  {path}"

    _put(git, root, "src/anesthesia_sim/core/uptake.py")

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(
        f"hold - {ARM_BRANCH}: it changes 1 simulator path and no Owner-read record on a "
        "commit since its newest change there says whether the owner must read it\n"
    )
    assert "\n  src/anesthesia_sim/core/uptake.py\n" in out
    assert path not in out


@pytest.mark.parametrize(
    "path",
    [
        "CLAUDE.md",
        "ROADMAP.md",
        "docs/WORKING_NOTES.md",
        ".claude/rules/instruction-writing.md",
        ".claude/settings.json",
        ".github/CODEOWNERS",
        "tools/doc_check.py",
        "subprojects/docketeer/tool.py",
        "subprojects/docket/tests/test_render.py",
        "docs/items-archive.md",
    ],
)
def test_a_change_outside_the_owners_read_list_arms_on_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], path: str
) -> None:
    """Everything off the owner's read list arms on green, named so the report carries the reason.

    The owner's rule of 2026-10-03 narrowed the read to the simulator paths
    and the gate, and until `PL-KKHD` only the Projects trial's instructions
    carried it: `arm` held every path outside the store for a read, so a
    session outside the Project asked for reads the owner had said they did
    not want, and a Project thread read two rules. `ROADMAP.md` and
    `docs/WORKING_NOTES.md` are the paths `PL-0JGZ` had kept held, and
    `subprojects/docketeer/` shares the tooling's letters and not its
    directory, so it is named as outside the store while arming all the same.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "subprojects/docket/src/docket/render.py")
    _put(git, root, path)

    assert _arm(root) == 0
    first, *rest = capsys.readouterr().out.splitlines()
    assert first.startswith(f"arm - {ARM_BRANCH} waits on no read from the owner")
    if path.startswith("subprojects/docket/"):
        assert rest == []
    else:
        assert rest[0].startswith(
            "  It changes 1 path outside docs/items, subprojects/docket and docs/pr-bodies, "
            "which arm on green unless the change needs the owner's read"
        )
        assert rest[1] == f"  {path}"
        assert "subprojects/docket/src/docket/render.py" not in rest[1]


def test_the_owners_read_list_is_spelt_as_the_owner_spelt_it() -> None:
    """The list holds the owner's simulator paths and the gate.

    `docs/INTERFACE.md` joined on 2026-11-11, when `PL-CTXZ` moved the interface
    sections out of `docs/MODEL.md` (project owner, 2026-11-11, ratified,
    `PL-P3GZ`). The text was on the list before the move, as part of that file.
    `docs/VERIFICATION.md` and `docs/PARAMETERS.md` joined on 2026-11-22 the
    same way, when `PL-6PPZ` and `PL-FWR6` moved the verification sections and
    the parameter provenance out.

    `tests/` outside `subprojects/` was the owner's wording: the docket
    package's own tests arm with the tooling. The workflows, the hooks and
    docket's lexer joined on 2026-10-03 and 2026-10-10 and left on the owner's
    rule of 2026-10-12 that workflow items need no merge confirmation
    (`PL-KPM2`), so a file under each arms beside the rest of the workflow lane.
    """
    assert arming.READ_PATHS == (
        "src/",
        "tests/",
        "docs/MODEL.md",
        "docs/INTERFACE.md",
        "docs/VERIFICATION.md",
        "docs/PARAMETERS.md",
        "src/anesthesia_sim/data/",
        "README.md",
    )
    for path in (
        "src/anesthesia_sim/app/main.py",
        "src/anesthesia_sim/data/reference_adult.json",
        "tests/unit/test_uptake.py",
        "tests/conftest.py",
        "docs/MODEL.md",
        "docs/INTERFACE.md",
        "docs/VERIFICATION.md",
        "docs/PARAMETERS.md",
        "README.md",
    ):
        assert arming.waits_on_read(path), path
        assert not arming.arms_on_green(path), path
    for path in (
        ARM_GATE,
        "subprojects/docket/tests/test_cli.py",
        "subprojects/docket/src/docket/shell.py",
        "docs/MODEL.md.bak",
        "docs/README.md",
        "srcs/x.py",
        "tests.md",
        ".github/workflows/update-armed.yml",
        ".github/CODEOWNERS",
        ".claude/hooks/direct-merge-guard.sh",
        ".claude/settings.json",
        ".claude/rules/core-domain.md",
    ):
        assert not arming.waits_on_read(path), path
        assert arming.arms_on_green(path), path


def test_arm_arms_a_test_of_the_tooling_under_tests_on_green(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A test importing no `anesthesia_sim` arms, added, edited or deleted (`PL-552M`).

    The owner chose it on 2026-10-05, when 16 of the 51 merges held for a read
    since 2026-10-03 had been held by such tests alone. Each lies outside the
    store, so it is named beside the answer, as every path off the list is.
    """
    root, git = _arm_repo(tmp_path)
    _on_base(
        git,
        root,
        {
            "tests/unit/test_doc_check.py": TOOLING_TEST,
            "tests/unit/test_gone_check.py": TOOLING_TEST,
        },
    )
    _commit_file(git, root, "tests/unit/test_doc_check.py", TOOLING_TEST + "\nX = 2\n", ARM_T0)
    git("rm", "-q", "tests/unit/test_gone_check.py")
    git("commit", "-qm", "drop a check's test", when=ARM_T0)
    _put(git, root, "tests/unit/test_new_check.py", text=TOOLING_TEST)

    assert _arm(root) == 0
    first, *rest = capsys.readouterr().out.splitlines()
    assert first.startswith(f"arm - {ARM_BRANCH} waits on no read from the owner")
    assert rest[0].startswith("  It changes 3 paths outside docs/items")
    assert rest[1:] == [
        "  tests/unit/test_doc_check.py, tests/unit/test_gone_check.py, "
        "tests/unit/test_new_check.py"
    ]


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (SIMULATOR_TEST, TOOLING_TEST),
        (SIMULATOR_TEST, None),
        (None, "def test_lazily() -> None:\n    import anesthesia_sim.core.uptake\n"),
    ],
    ids=["import-dropped", "deleted", "imported-inside-a-test"],
)
def test_arm_holds_a_test_that_imports_the_simulator_on_either_side_of_the_change(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], before: str | None, after: str | None
) -> None:
    """A simulator test waits on a read whether the branch keeps its import, drops it or the test.

    Read at HEAD alone, a branch stripping a test's simulator import, or
    deleting the test, would arm as a test of the tooling while it removed a
    check on the simulator, which is what the owner's read is for. An import
    inside a test function is an import all the same.
    """
    root, git = _arm_repo(tmp_path)
    path = "tests/unit/test_uptake.py"
    if before is not None:
        _on_base(git, root, {path: before})
    if after is None:
        git("rm", "-q", path)
        git("commit", "-qm", "drop the test", when=ARM_T0)
    else:
        _put(git, root, path, text=after)

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(
        f"hold - {ARM_BRANCH}: it changes 1 simulator path and no Owner-read record on a "
        f"commit since its newest change there says whether the owner must read it\n  {path}\n"
    )
    assert "note:" not in out


@pytest.mark.parametrize("path", ["tests/conftest.py", "tests/unit/helpers.py", "tests/ref.json"])
def test_arm_holds_a_file_under_tests_that_pytest_does_not_collect_whatever_it_imports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], path: str
) -> None:
    """A support module serves the simulator's tests, so its imports say nothing (`PL-12P8`)."""
    root, git = _arm_repo(tmp_path)
    _put(git, root, path)

    assert _arm(root) == 1
    assert f"\n  {path}\n" in capsys.readouterr().out


def test_arm_holds_a_test_it_could_not_parse_and_says_why(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A test this python3 cannot parse waits, and the hold says so rather than look complete.

    `bin/docket` runs on the bare `python3`, which can be older than the
    project's interpreter, so a test written in newer grammar is the likely
    case. The interpreter's version and its message vary, so neither is pinned.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "tests/unit/test_newer.py", text="def test_newer(:\n")

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert "\n  tests/unit/test_newer.py\n" in out
    (note,) = (line for line in out.splitlines() if line.startswith("  note: "))
    assert note.startswith("  note: tests/unit/test_newer.py would not parse under this python3 (")
    assert note.endswith(
        ", so whether it imports anesthesia_sim was not read, and it waits on the read"
    )


def test_a_test_git_would_not_hand_over_waits_on_the_read_and_says_why(tmp_path: Path) -> None:
    """A side git did not answer is never a side holding no file, which would import nothing.

    A silence read as an empty file would arm a simulator test whose base
    copy git failed to show. Without a merge base neither side can be named.
    """
    test = "tests/unit/test_doc_check.py"

    def silent_on_show(args: list[str], where: Path) -> str:
        return "f" * 40 + "\n" if args[0] == "merge-base" else vcs.SILENT

    assert arming._tests_of_the_tooling([test], "origin/main", tmp_path, silent_on_show) == (
        frozenset(),
        (
            f"git would not hand over {test} on both sides of the change, so whether it imports "
            "anesthesia_sim was not read, and it waits on the read",
        ),
    )

    def no_merge_base(args: list[str], where: Path) -> str:
        return ""

    tests = [test, "tests/conftest.py", "tests/unit/test_uptake.py"]
    assert arming._tests_of_the_tooling(tests, "origin/main", tmp_path, no_merge_base) == (
        frozenset(),
        (
            "git gave no merge base of origin/main and HEAD, so what the 2 tests it changes "
            "under tests/ import was not read, and each waits on the read",
        ),
    )


def test_a_test_of_the_tooling_is_a_collected_test_importing_no_simulator_on_either_side() -> None:
    """The rule `arm` reads a test by, and what reading one as the tooling's clears.

    `waits_on_read` cannot read a name as the tooling's, so a test under
    `tests/` nobody read still waits, and naming a path outside `tests/` in
    `tooling` clears nothing.
    """
    test = "tests/unit/test_doc_check.py"
    tooling = "import doc_check\n"
    for sides in ([tooling, tooling], ["", tooling], [tooling, ""]):
        assert arming.tests_the_tooling(test, sides), sides
    assert arming.tests_the_tooling("tests/unit/doc_check_test.py", ["", tooling])
    assert not arming.tests_the_tooling(test, [SIMULATOR_TEST, tooling])
    assert not arming.tests_the_tooling(test, ["", "import anesthesia_sim\n"])
    for path in ("tests/conftest.py", "tests/test_ref.json", "src/anesthesia_sim/test_x.py"):
        assert not arming.tests_the_tooling(path, ["", tooling]), path
    with pytest.raises(SyntaxError):
        arming.tests_the_tooling(test, ["", "def test_newer(:\n"])

    assert arming.waits_on_read(test)
    assert not arming.waits_on_read(test, {test})
    assert arming.arms_on_green(test, {test})
    for path in ("src/anesthesia_sim/core/uptake.py",):
        assert arming.waits_on_read(path, {path}), path


def _arm_gate_on_base(git: Callable[..., str], root: Path) -> None:
    """Put the gate on `main`, publish it, and bring it into `ARM_BRANCH`, as the tree holds it."""
    git("checkout", "-q", "main")
    _put(git, root, ARM_GATE, "2026-08-01T12:00:00+00:00")
    git("push", "-q", "origin", "main")
    git("checkout", "-q", ARM_BRANCH)
    git("merge", "-q", "--ff-only", "main")


def test_arm_holds_the_gate_brought_in_at_a_path_the_base_does_not_hold(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A gate moved to another depth would read a pinned-test file that does not exist.

    `PINS` is found from where the module is, so a move that also edits a
    pinned test would find no pin and arm. In a fixture the running module
    never moves, so the gate brought in new on the branch stands for it.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, ARM_GATE, ARM_T0)

    assert _arm(root) == arming.NO_ASK
    out = capsys.readouterr().out
    assert out.startswith(
        f"hold - {ARM_NO_ASK}{ARM_BRANCH}: it brings in {ARM_GATE}, the gate itself, "
        "at a path the base does not hold it at"
    )
    assert out.splitlines()[0].endswith("so its pull request waits on the owner's read")


@pytest.mark.parametrize("change", ["edit", "move"])
def test_arm_arms_a_change_to_arming_py_that_edits_no_pinned_test_and_names_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: str
) -> None:
    """A change to the gate that leaves its pinned answers alone arms, and is named (`PL-9JHM`).

    Until 2026-10-19 every change to it held for the owner's read. The module
    is on the base, so a move reads as its deletion beside the new file, and
    the deletion is what names it.
    """
    root, git = _arm_repo(tmp_path)
    _arm_gate_on_base(git, root)
    if change == "edit":
        _commit_file(git, root, ARM_GATE, "X = 2\n", ARM_T0)
    else:
        git("mv", ARM_GATE, "subprojects/docket/src/docket/gating.py")
        git("commit", "-qm", "move the gate", when=ARM_T0)

    assert _arm(root) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"arm - {ARM_BRANCH} waits on no read from the owner")
    assert f"  It changes {ARM_GATE}, the gate itself, and changes or deletes no test" in out
    assert "simulator path" not in out


def test_arm_holds_a_gate_change_beside_a_simulator_path_for_the_simulator_path_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The simulator path holds the branch, and the gate beside it adds no reason of its own."""
    root, git = _arm_repo(tmp_path)
    _arm_gate_on_base(git, root)
    _commit_file(git, root, ARM_GATE, "X = 2\n", ARM_T0)
    _put(git, root, "src/anesthesia_sim/core/uptake.py")

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(
        f"hold - {ARM_BRANCH}: it changes 1 simulator path and no Owner-read record on a "
        "commit since its newest change there says whether the owner must read it\n"
        "  src/anesthesia_sim/core/uptake.py\n"
    )


def _record_read(git: Callable[..., str], value: str, when: str) -> None:
    """A commit carrying the session's `Owner-read` record, beside its attribution line."""
    git(
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        f"PL-B1B1: judge the read\n\nOwner-read: {value}\n"
        "Co-authored-by: Claude <noreply@anthropic.com>",
        when=when,
    )


def test_arm_holds_a_simulator_change_until_an_owner_read_record_covers_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A simulator change waits for the session's judgment, and the judgment decides who reads.

    The owner's rule of 2026-10-17 sends them a pull request only for a real
    decision or a high-risk change, and lets housekeeping merge on green
    (`PL-DKBG`). A session that never judges holds rather than arms, and a
    judgment made before a later simulator change does not cover it.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "src/anesthesia_sim/core/uptake.py", "2026-09-01T12:00:00+00:00")

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(
        f"hold - {ARM_BRANCH}: it changes 1 simulator path and no Owner-read record on a "
        "commit since its newest change there says whether the owner must read it\n"
    )
    assert "`Owner-read: needed - <why>` or `Owner-read: not needed - <why>`" in out
    assert "the owner's read\n" not in out
    assert "closing block" not in out

    _record_read(
        git, "not needed - a refactor with its outputs pinned", "2026-09-01T12:01:00+00:00"
    )

    assert _arm(root) == 0
    first, *rest = capsys.readouterr().out.splitlines()
    assert first.startswith(f"arm - {ARM_BRANCH} waits on no read from the owner")
    assert rest[0].startswith("  It changes 1 simulator path, which the Owner-read record on ")
    assert rest[0].endswith(
        "judges need no read: a refactor with its outputs pinned. Say so in the pull request "
        "body, with the paths:"
    )
    assert rest[1] == "  src/anesthesia_sim/core/uptake.py"

    _commit_file(
        git, root, "src/anesthesia_sim/core/uptake.py", "X = 2\n", "2026-09-01T12:02:00+00:00"
    )

    assert _arm(root) == 1
    assert "no Owner-read record on a commit since its newest change" in capsys.readouterr().out

    _record_read(git, "needed - it changes the uptake equation", "2026-09-01T12:03:00+00:00")

    assert _arm(root) == arming.NO_ASK
    first, *rest = capsys.readouterr().out.splitlines()
    assert first.startswith(f"hold - {ARM_NO_ASK}{ARM_BRANCH}: the Owner-read record on ")
    assert first.endswith(
        "asks for the owner's read: it changes the uptake equation, so its pull request "
        "waits on the owner's read"
    )
    assert any(line == arming.READ_ASK for line in rest)
    assert not any(line == arming.JUDGE_ASK for line in rest)


def test_an_owner_read_record_saying_needed_holds_any_change_and_the_newest_decides(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A session can ask for the owner's eyes on a workflow change, and change its mind."""
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:01:00+00:00")

    assert _arm(root) == arming.NO_ASK
    out = capsys.readouterr().out
    assert "asks for the owner's read: a rule sessions run under" in out
    assert "simulator path" not in out

    _record_read(git, "not needed - the owner asked for it", "2026-09-01T12:02:00+00:00")

    assert _arm(root) == 0
    assert capsys.readouterr().out.startswith(f"arm - {ARM_BRANCH} waits on no read")


def test_an_owner_read_record_in_neither_form_is_said_and_covers_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A record `arm` cannot read never arms: a simulator change holds, anything else is unknown."""
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "probably fine", "2026-09-01T12:01:00+00:00")

    assert _arm(root) == 2
    out = capsys.readouterr().out
    assert out.startswith("unknown - the Owner-read record on ")
    assert "so it was not read: probably fine" in out

    _put(git, root, "src/anesthesia_sim/core/uptake.py", "2026-09-01T12:02:00+00:00")
    _record_read(git, "not needed", "2026-09-01T12:03:00+00:00")

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert "no Owner-read record on a commit since its newest change" in out
    assert "so it was not read: not needed" in out


# --- the owner's go-ahead, and the same rule asked for a merge (`PL-39Y1`) ----
#
# A session could arm a pull request that `arm` held, because only the session
# read `arm`'s answer. `arm --merge-hold` gives the same answer for a branch's
# copy on the remote, from a checkout of `main`, so that a required check on
# GitHub can refuse the merge. A check that binds the owner too needs a record
# of their answer, or a pull request held for them could never merge.

GO_AHEAD = 'given - 2026-09-01, "looks right, merge it"'


def _merge_hold(root: Path, branch: str = ARM_BRANCH) -> int:
    return main(
        ["arm", "--merge-hold", branch, "--items", str(root / "docs" / "items"), "--now", ARM_NOW]
    )


@pytest.mark.parametrize(
    ("value", "words"),
    [
        (GO_AHEAD, '2026-09-01, "looks right, merge it"'),
        ('Given - 2026-09-01, "ok"', '2026-09-01, "ok"'),
        ('given - "merge it"', None),
        ("given - 2026-09-01", None),
        ('given - 2026-09-01, ""', None),
        ('given - yesterday, "merge it"', None),
        ("given - 2026-09-01, merge it", None),
        ("needed - a clinical value changes", None),
    ],
)
def test_a_go_ahead_carries_its_date_and_the_owners_words(value: str, words: str | None) -> None:
    assert arming.parse_owner_given(value) == words


def test_the_owners_go_ahead_releases_a_hold_for_their_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A record of the owner's answer arms what a record saying needed held."""
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:01:00+00:00")

    assert _arm(root) == arming.NO_ASK
    assert "record their go-ahead" in capsys.readouterr().out

    _record_read(git, GO_AHEAD, "2026-09-01T12:02:00+00:00")

    assert _arm(root) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"arm - {ARM_BRANCH} waits on no read")
    assert "The owner's go-ahead is recorded on" in out
    assert '"looks right, merge it"' in out


def test_a_go_ahead_does_not_cover_a_change_made_after_it(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The owner answered for the change they read, so a later change holds again."""
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:01:00+00:00")
    _record_read(git, GO_AHEAD, "2026-09-01T12:02:00+00:00")
    _commit_file(git, root, "CLAUDE.md", "X = 2\n", "2026-09-01T12:03:00+00:00")

    assert _arm(root) == arming.NO_ASK
    out = capsys.readouterr().out
    assert "came before the branch's newest change" in out


def test_a_go_ahead_in_no_readable_form_releases_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:01:00+00:00")
    _record_read(git, "given - the owner said yes", "2026-09-01T12:02:00+00:00")

    assert _arm(root) == 2
    assert "so it was not read: given - the owner said yes" in capsys.readouterr().out


def test_merge_hold_refuses_the_merge_of_a_pull_request_arm_holds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The escape replayed: a held pull request, armed anyway, met nothing on GitHub's side.

    Asked from a checkout of `main`, as the required check asks it, the held
    branch fails, and it passes once the owner's go-ahead is on the remote.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:01:00+00:00")
    git("push", "-q", "-u", "origin", ARM_BRANCH)
    git("checkout", "-q", "main")

    assert _merge_hold(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(f"hold - {ARM_NO_ASK}{ARM_BRANCH}: the Owner-read record on ")

    git("checkout", "-q", ARM_BRANCH)
    _record_read(git, GO_AHEAD, "2026-09-01T12:02:00+00:00")
    git("push", "-q", "origin", ARM_BRANCH)
    git("checkout", "-q", "main")

    assert _merge_hold(root) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"pass - nothing `bin/docket arm` reads from {ARM_BRANCH}'s commits")
    assert "blind review passes" in out


def test_merge_hold_refuses_a_branch_with_an_open_claim_and_an_unjudged_simulator_change(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, git = _arm_repo(tmp_path)
    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, ARM_T0)
    git("push", "-q", "-u", "origin", ARM_BRANCH)
    git("checkout", "-q", "main")

    assert _merge_hold(root) == 1
    assert "a merge would erase its open claim on PL-B1B1" in capsys.readouterr().out

    git("checkout", "-qb", "claude/unjudged-w3k8", "main")
    _put(git, root, "src/anesthesia_sim/core/uptake.py", "2026-09-01T12:00:00+00:00")
    git("push", "-q", "-u", "origin", "claude/unjudged-w3k8")
    git("checkout", "-q", "main")

    assert _merge_hold(root, "claude/unjudged-w3k8") == 1
    assert "no Owner-read record on a commit since its newest change" in capsys.readouterr().out


def test_merge_hold_passes_a_branch_that_is_only_behind_and_cannot_answer_for_one_it_lacks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """GitHub's own up-to-date rule covers a branch behind `main`, so that is no hold here."""
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    git("push", "-q", "-u", "origin", ARM_BRANCH)
    elsewhere = _other_writer(tmp_path)
    elsewhere("commit", "-q", "--allow-empty", "-m", "main moves on")
    elsewhere("push", "-q", "origin", "main")
    git("fetch", "-q", "origin")
    git("checkout", "-q", "main")

    assert _merge_hold(root) == 0
    assert capsys.readouterr().out.startswith("pass - ")

    assert _merge_hold(root, "claude/never-pushed") == 2
    out = capsys.readouterr().out
    assert out.startswith("unknown - ")
    assert "claude/never-pushed could not be read" in out


def test_a_change_to_the_gate_waits_on_the_owner_only_as_any_change_does(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A change to `arming.py` arms, and a record saying needed still holds it (`PL-9JHM`)."""
    root, git = _arm_repo(tmp_path)
    _arm_gate_on_base(git, root)
    _commit_file(git, root, ARM_GATE, "X = 2\n", "2026-09-01T12:00:00+00:00")
    _record_read(git, "not needed - housekeeping", "2026-09-01T12:01:00+00:00")

    assert _arm(root) == 0
    assert "the gate itself" in capsys.readouterr().out

    _record_read(git, "needed - it changes what arms", "2026-09-01T12:02:00+00:00")

    assert _arm(root) == arming.NO_ASK
    out = capsys.readouterr().out
    assert out.startswith(f"hold - {ARM_NO_ASK}{ARM_BRANCH}: the Owner-read record on ")
    assert arming.READ_ASK in out.splitlines()


@pytest.mark.parametrize(
    ("value", "parsed"),
    [
        ("needed - a clinical value changes", (True, "a clinical value changes")),
        ("Not needed - a tightened test", (False, "a tightened test")),
        ("not needed", None),
        ("needed -  ", None),
        ("maybe - unsure", None),
    ],
)
def test_parse_owner_read_takes_two_forms_and_requires_the_reason(
    value: str, parsed: tuple[bool, str] | None
) -> None:
    assert arming.parse_owner_read(value) == parsed


def test_a_read_hold_asks_once_no_claim_holds_the_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """While a claim holds the branch its pull request is a draft, which nobody is asked to read.

    So the ask waits for the read to be the only hold (`PL-8XQS`).
    """
    root, git = _arm_repo(tmp_path)
    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, ARM_T0)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:20+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:00:30+00:00")

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert "keep the pull request a draft" in out
    assert arming.READ_ASK not in out

    closed = _item_document("PL-B1B1", "done")
    _commit_file(git, root, "docs/items/PL-B1B1-held.md", closed, "2026-09-01T12:00:40+00:00")

    assert _arm(root) == arming.NO_ASK
    first, *rest = capsys.readouterr().out.splitlines()
    assert first.endswith("so its pull request waits on the owner's read")
    assert arming.READ_ASK in rest


def test_a_read_hold_puts_a_decision_or_a_case_in_the_closing_block_line() -> None:
    """With no recorded ask, the hold sends the owner nothing and says how to record one.

    Worded as what the ask opens with, it was followed to the letter: three
    sessions closed on a bare "read #N" (`PL-9KHK`). On `#1516` a measured
    figure and an option the model's run length ruled out were put as points
    to judge, and the owner asked what the trade-off was (`PL-DKBG`). Prose
    alone did not stop a bare read, so the ask is a record now, and a hold
    with nothing in it is judged `not needed` rather than asked (`PL-9JHM`).
    """
    parts = (
        "Send the owner nothing about this pull request yet",
        "only with something to decide",
        "A question whose answer is obvious is wrong",
        "#1516",
        "what it changes for the owner or a user",
        "recommend <option> - <why its gain is worth its cost>",
        "context - <what changed, or what the choice is about>",
        "why - <why the choice is the owner's rather than the session's>",
        "Give at least two options",
        "the options are the change and what it was chosen over",
        "nothing needs the owner",
        "Owner-read: not needed - <why>",
        "merges on green",
    )
    places = [arming.READ_ASK.index(part) for part in parts]

    assert places == sorted(places)
    assert "never as 'read #N'" in arming.ASK_LINE
    assert "every later reply that still waits on it" in arming.ASK_LINE


def test_arm_ask_quotes_the_text_to_judge_rather_than_pointing_at_a_file() -> None:
    """A read ask shows the owner the text, before and after, in the reply itself (`PL-77QB`).

    On 2026-11-02 a risk ask rendered as "Please look at: the hazard table's 21
    rows", and the owner had to open the file to find them. The line `arm`
    prints before the ask says to quote the text, and so does the review
    form's description.
    """
    assert "quote the text the owner is to judge in the reply itself" in arming.ASK_LINE
    assert "before and after" in arming.ASK_LINE
    assert "Never send the owner into a file" in arming.ASK_LINE
    assert "enough of its surroundings, such as the whole paragraph" in arming.ASK_LINE
    assert "Please look at" not in arming.READ_ASK
    assert "the reply quotes the text to judge, before and after" in arming.READ_ASK


def test_arm_ask_is_written_in_plain_words_for_the_owner() -> None:
    """A question to the owner is written in plain words, and asks what they can decide.

    On `#1946` and `#1947` the owner could not tell what a "Risk to review ...
    Checked ... Please look at" ask wanted from them. The old form is refused
    rather than rendered, the fields are asked for in plain words, and the
    question is one the owner can decide, never a re-check of what the tests
    and reviews covered (`PL-BGN1`).
    """
    line, why = arming.parse_owner_ask(
        "Should the table keep the 1 MAC figure? | Keep: users still see 1 MAC; cost: the "
        "row is longer | Drop: the row shows only the age-adjusted value; cost: users lose "
        "the figure they are taught first | recommend Keep - it is the value "
        "users are taught first | context - the hazard table is reworded. | why - the "
        "figure is a clinical value | checked - every figure still matches its source."
    )
    assert why == ""
    assert line == (
        "**Should the table keep the 1 MAC figure?**\n"
        '- **I recommend "Keep":** it is the value users are taught first.\n'
        "- **Context:** the hazard table is reworded.\n"
        '- **Option "Keep":** users still see 1 MAC. **Costs and risks:** the row is longer.\n'
        '- **Option "Drop":** the row shows only the age-adjusted value. '
        "**Costs and risks:** users lose the "
        "figure they are taught first.\n"
        "- **Why it is yours:** the figure is a clinical value.\n"
        "- **Already checked:** every figure still matches its source."
    )
    old, why = arming.parse_owner_ask("risk - r | checked - c | look - l")
    assert old == ""
    assert "it is in a review form" in why
    assert "Write every field in plain words for a clinician" in arming.READ_ASK
    assert "never name a test, check, file or tool by its internal name" in arming.READ_ASK
    assert "can decide as the owner or as a clinician" in arming.READ_ASK
    assert "in one clause" in arming.READ_ASK
    assert "why the choice is the owner's rather than the session's" in arming.READ_ASK
    assert "Never ask the owner to re-check what the tests or reviews already checked" in (
        arming.READ_ASK
    )


def test_arm_read_ask_asks_in_user_terms_with_screenshots() -> None:
    """The ask text asks for what the owner judges in plain terms, and for screenshots.

    On `#1650` the owner had to ask twice what they were judging: the ask named
    the change in the code's terms and showed nothing (`PL-KYTY`). The parts
    follow the form they describe, and come before how the lines are printed.
    """
    parts = (
        "recommend <option> - <why its gain is worth its cost>",
        "why the choice is the owner's",
        "clinical terms, as a user would put it",
        "what they are judging",
        "what a user sees",
        "one annotated screenshot per option",
        ".claude/skills/run-the-app/SKILL.md",
        "the question first and the recommendation second",
    )
    places = [arming.READ_ASK.index(part) for part in parts]

    assert places == sorted(places)


def _record_ask(git: Callable[..., str], value: str, when: str) -> None:
    """A commit carrying the session's `Owner-ask` record, beside its attribution line."""
    git(
        "commit",
        "-q",
        "--allow-empty",
        "-m",
        f"PL-B1B1: say what to ask\n\nOwner-ask: {value}\n"
        "Co-authored-by: Claude <noreply@anthropic.com>",
        when=when,
    )


ARM_DECISION = (
    "Which view opens first? | Chooser: the user picks a view each run; cost: one more "
    "click before every case | Last used: it opens where they left off; cost: it hides the "
    "views a user has not opened | recommend Chooser - it names every view | "
    "context - the simulator now has three views | why - it decides what a user sees first"
)


def test_arm_holds_for_the_owner_only_with_a_recorded_ask(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A hold for the owner's read prints the recorded ask, and with none sends nothing.

    The owner was sent a bare read again on 2026-10-18, after two prose fixes
    (`PL-9KHK`, `PL-DKBG`), so the ask is a record `arm` parses (`PL-9JHM`).
    An ask made before a later change to the work does not cover it, and the
    closure that follows the work does not disturb it.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:00:10+00:00")

    assert _arm(root) == arming.NO_ASK
    out = capsys.readouterr().out
    assert arming.READ_ASK in out.splitlines()
    assert arming.ASK_LINE not in out

    _record_ask(git, ARM_DECISION, "2026-09-01T12:00:20+00:00")

    assert _arm(root) == 1
    lines = capsys.readouterr().out.splitlines()
    assert arming.READ_ASK not in lines
    at = lines.index(arming.ASK_LINE)
    assert lines[at + 1 : at + 7] == [
        "  **Which view opens first?**",
        '  - **I recommend "Chooser":** it names every view.',
        "  - **Context:** the simulator now has three views.",
        '  - **Option "Chooser":** the user picks a view each run. '
        "**Costs and risks:** one more "
        "click before every case.",
        '  - **Option "Last used":** it opens where they left off. '
        "**Costs and risks:** it hides the "
        "views a user has not opened.",
        "  - **Why it is yours:** it decides what a user sees first.",
    ]

    closed = _item_document("PL-B1B1", "done")
    _commit_file(git, root, "docs/items/PL-B1B1-held.md", closed, "2026-09-01T12:00:30+00:00")

    assert _arm(root) == 1
    assert arming.ASK_LINE in capsys.readouterr().out.splitlines()

    _commit_file(git, root, "CLAUDE.md", "X = 2\n", "2026-09-01T12:00:40+00:00")

    assert _arm(root) == arming.NO_ASK
    lines = capsys.readouterr().out.splitlines()
    assert arming.READ_ASK in lines
    assert arming.ASK_LINE not in lines

    _record_ask(git, "none - held by rule", "2026-09-01T12:00:50+00:00")

    assert _arm(root) == arming.NO_ASK
    lines = capsys.readouterr().out.splitlines()
    assert arming.READ_ASK in lines
    assert any(
        line.startswith("  The Owner-ask record on ")
        and line.endswith(
            " was not read: its first field is not a question ending in '?', and '|' "
            "with a space either side separates its fields."
        )
        for line in lines
    )


def test_arm_keeps_a_recorded_ask_through_a_merge_of_the_base(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Bringing the base in changes no work, so the ask the owner already has still stands.

    A merge in which both sides changed one file differs from both parents
    there, so `git log` names it as that file's newest change.
    """
    root, git = _arm_repo(tmp_path)
    shared = "docs/PL-D3D3-drafted.md"
    text = (root / shared).read_text(encoding="utf-8")
    _commit_file(git, root, shared, text + "branch\n", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:00:10+00:00")
    _record_ask(git, ARM_DECISION, "2026-09-01T12:00:20+00:00")
    git("checkout", "-q", "main")
    _commit_file(git, root, shared, "main\n" + text, "2026-09-01T12:00:30+00:00")
    git("push", "-q", "origin", "main")
    git("checkout", "-q", ARM_BRANCH)
    git("merge", "-q", "--no-edit", "main", when="2026-09-01T12:00:40+00:00")

    assert _arm(root) == 1
    lines = capsys.readouterr().out.splitlines()
    assert arming.ASK_LINE in lines
    assert arming.READ_ASK not in lines


ARM_SIMULATOR = "src/anesthesia_sim/core/uptake.py"


def _simulator_branch_judged_not_needed(tmp_path: Path) -> tuple[Path, Callable[..., str]]:
    """A branch whose one simulator change has a `not needed` record, with `main` moved on.

    `main` holds a three-line `ARM_SIMULATOR`. The branch rewrites its first
    line and records its judgment. `main` then rewrites its last line, so a
    merge differs from both parents in that file and `git log` names it
    among the file's changes.
    """
    root, git = _arm_repo(tmp_path)
    git("checkout", "-q", "main")
    _put(git, root, ARM_SIMULATOR, "2026-08-02T12:00:00+00:00", text="A = 1\nB = 1\nC = 1\n")
    git("push", "-q", "origin", "main")
    git("checkout", "-q", ARM_BRANCH)
    git("merge", "-q", "--ff-only", "main")
    _commit_file(git, root, ARM_SIMULATOR, "A = 2\nB = 1\nC = 1\n", ARM_T0)
    _record_read(git, "not needed - a rename with its outputs pinned", "2026-09-01T12:00:10+00:00")
    git("checkout", "-q", "main")
    text = "A = 1\nB = 1\nC = 2\n"
    _commit_file(git, root, ARM_SIMULATOR, text, "2026-09-01T12:00:20+00:00")
    git("push", "-q", "origin", "main")
    git("checkout", "-q", ARM_BRANCH)
    return root, git


def test_arm_keeps_an_owner_read_record_through_a_merge_of_the_base(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A merge of the base leaves the read record standing, as it leaves the ask (`PL-F7ZW`).

    `_owner_read` counted the merge as a change while `_owner_ask` did not, so
    after `git merge origin/main` an armed housekeeping pull request answered
    hold and its session was told to disarm it.
    """
    root, git = _simulator_branch_judged_not_needed(tmp_path)
    git("merge", "-q", "--no-edit", "main", when="2026-09-01T12:00:30+00:00")

    assert _arm(root) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"arm - {ARM_BRANCH} waits on no read from the owner")
    assert "judges need no read: a rename with its outputs pinned." in out


def test_arm_drops_an_owner_read_record_when_a_merge_resolves_a_conflict_in_new_lines(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A conflict resolved by writing new lines is the branch's own work, which nobody judged."""
    root, git = _simulator_branch_judged_not_needed(tmp_path)
    git("checkout", "-q", "main")
    text = "A = 3\nB = 1\nC = 2\n"
    _commit_file(git, root, ARM_SIMULATOR, text, "2026-09-01T12:00:25+00:00")
    git("push", "-q", "origin", "main")
    git("checkout", "-q", ARM_BRANCH)
    subprocess.run(["git", "merge", "-q", "main"], cwd=root, capture_output=True, check=False)
    (root / ARM_SIMULATOR).write_text("A = 4\nB = 1\nC = 2\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "--no-edit", when="2026-09-01T12:00:30+00:00")

    assert _arm(root) == 1
    assert "no Owner-read record on a commit since its newest change" in capsys.readouterr().out


def test_arm_no_ask_hold_leads_with_send_nothing_and_exits_3(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A hold for the owner's read with no ask says so on line 1 and in its exit status.

    On `#1612` and `#1676` a session read `arm` through `head`, missed the
    line saying to send nothing, and sent the owner a bare read ask
    (`PL-TLPH`). So the first line leads with it, and the status is 3 rather
    than the 1 every other hold gives.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:00:10+00:00")

    assert _arm(root) == arming.NO_ASK == 3
    first = capsys.readouterr().out.splitlines()[0]
    assert first.startswith("hold - send the owner nothing about this pull request yet, ")

    _record_ask(git, ARM_DECISION, "2026-09-01T12:00:20+00:00")

    assert _arm(root) == 1
    first = capsys.readouterr().out.splitlines()[0]
    assert first.startswith(f"hold - {ARM_BRANCH}: ")
    assert "send the owner nothing" not in first


def test_arm_owner_ask_prints_only_what_may_be_sent_to_the_owner(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`--owner-ask` prints the recorded ask and exits 0, and gives each other state its own status.

    It is what `.claude/hooks/owner_ask_guard.py` asks before an ask reaches
    the owner (`PL-TLPH`). A branch that arms and one a claim holds send
    nothing and exit 1. Only a hold for the owner's read with no recorded ask
    exits 3, so the hook refuses any ask from that checkout (`PL-R1HT`).
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")

    assert _arm(root, "--owner-ask") == 1
    assert capsys.readouterr().out == (
        f"not held - {ARM_BRANCH} does not wait on the owner's read, so there is no ask to send "
        "them; `bin/docket arm` says whether it may be armed\n"
    )

    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:00:10+00:00")

    assert _arm(root, "--owner-ask") == arming.NO_ASK
    out = capsys.readouterr().out
    assert out.startswith(f"send the owner nothing: hold - {ARM_NO_ASK}{ARM_BRANCH}: ")
    assert len(out.splitlines()) == 1

    _record_ask(git, ARM_DECISION, "2026-09-01T12:00:20+00:00")

    assert _arm(root, "--owner-ask") == 0
    assert capsys.readouterr().out == (
        "**Which view opens first?**\n"
        '- **I recommend "Chooser":** it names every view.\n'
        "- **Context:** the simulator now has three views.\n"
        '- **Option "Chooser":** the user picks a view each run. **Costs and risks:** one more '
        "click before every case.\n"
        '- **Option "Last used":** it opens where they left off. **Costs and risks:** it hides the '
        "views a user has not opened.\n"
        "- **Why it is yours:** it decides what a user sees first.\n"
    )

    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, "2026-09-01T12:00:30+00:00")

    assert _arm(root, "--owner-ask") == 1
    out = capsys.readouterr().out
    assert out.startswith(f"hold - {ARM_BRANCH}: a merge would erase its open claim")
    assert "send the owner nothing" not in out


def test_arm_owner_ask_tells_a_hold_for_the_owner_s_read_from_a_checkout_it_cannot_answer_for(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A thread held for the owner's read exits 3, and the coordinator's checkout exits 2.

    Until `PL-R1HT` both exited 3, so the hook gave a held thread the form
    check meant for the coordinator, and a hand-written question in the
    recorded form carried an ask past "send the owner nothing".
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:00:10+00:00")

    assert _arm(root, "--owner-ask") == arming.NO_ASK == 3
    assert capsys.readouterr().out.startswith("send the owner nothing: hold - ")

    git("checkout", "-q", "main")

    assert _arm(root, "--owner-ask") == arming.EXIT[arming.UNKNOWN] == 2
    out = capsys.readouterr().out
    assert out.startswith("unknown - HEAD is on main, the default branch")
    assert "send the owner nothing" not in out

    assert _arm(root, "--owner-ask", "--no-git") == 2
    assert capsys.readouterr().out.startswith("unknown - `--no-git` asks git nothing")


def test_arm_owner_ask_reads_no_count_and_asks_the_forge_only_for_a_hold_for_the_read(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The hook's question skips every check that can only add a hold (`PL-3D2F`).

    The blind review and auto-merge commands cost up to 28 s on a large
    branch and cannot change what may be sent, so `arm` runs neither.
    It asks the forge only where the pull request waits on the owner's read,
    since a merge already made is the one fact that changes that answer.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "src/anesthesia_sim/core/model.py", "2026-09-01T12:00:00+00:00")
    head = git("rev-parse", "HEAD").strip()
    asked = tmp_path / "asked"
    never = tmp_path / "never"
    (root / "docket.toml").write_text(
        "[docket]\n"
        f"newest_pull_request_command = 'sh -c \"echo $0 > {asked}; echo 12 open {head}\"'\n"
        f"auto_merge_command = 'sh -c \"echo auto >> {never}; exit 1\"'\n"
        f"blind_count_command = 'sh -c \"echo blind >> {never}; exit 1\"'\n",
        encoding="utf-8",
    )
    (root / ".git" / "info").mkdir(exist_ok=True)
    (root / ".git" / "info" / "exclude").write_text("/docket.toml\n", encoding="utf-8")
    _record_read(git, "not needed - a renamed constant", "2026-09-01T12:00:10+00:00")

    assert _arm(root, "--owner-ask") == 1
    assert capsys.readouterr().out.startswith(f"not held - {ARM_BRANCH}")
    assert not asked.exists()

    _record_read(git, "needed - the dose label changes", "2026-09-01T12:00:20+00:00")

    assert _arm(root, "--owner-ask") == arming.NO_ASK
    assert capsys.readouterr().out.startswith("send the owner nothing: hold - ")
    assert asked.read_text(encoding="utf-8") == f"{ARM_BRANCH}\n"
    assert not never.exists()

    # The full answer runs both, which is what the fast path saves.
    assert _arm(root) == arming.NO_ASK
    capsys.readouterr()
    assert sorted(never.read_text(encoding="utf-8").split()) == ["auto", "blind"]


def test_arm_owner_ask_sends_nothing_for_a_held_pull_request_that_has_merged(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A hold for the read whose pull request merged is `landed`, so nothing is held (`PL-3D2F`).

    The forge is asked after the hold is found, not first as the full answer
    asks it, and the answer is the same.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:00:10+00:00")
    head = git("rev-parse", "HEAD").strip()
    _forge_says(root, f"12 merged {head}")

    assert _arm(root, "--owner-ask") == 1
    assert capsys.readouterr().out.startswith(f"landed - #12 merged {ARM_BRANCH} at {head[:12]}")
    assert _arm(root) == 1
    assert capsys.readouterr().out.startswith(f"landed - #12 merged {ARM_BRANCH} at {head[:12]}")


def test_arm_owner_ask_sends_nothing_once_the_owner_has_answered(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Once the owner's go-ahead is recorded, `--owner-ask` has nothing to send (`PL-JTTD`).

    `.claude/hooks/owner_ask_guard.py` sends the recorded ask with every thread
    message while `--owner-ask` exits 0. On `#2022` it kept sending the ask
    after the owner had said "Merge", until the merge. The `given` record is
    the record of his answer, so after it the answer is `not held`, as for a
    branch that never waited on him.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:00:10+00:00")
    _record_ask(git, ARM_DECISION, "2026-09-01T12:00:20+00:00")

    assert _arm(root, "--owner-ask") == 0
    capsys.readouterr()

    _record_read(git, GO_AHEAD, "2026-09-01T12:00:30+00:00")

    assert _arm(root, "--owner-ask") == 1
    assert capsys.readouterr().out.startswith(
        f"not held - {ARM_BRANCH} does not wait on the owner's read, so there is no ask to send"
    )


#: What a record lacking its named fields, or holding them out of order, is told.
ARM_NAMED = (
    "after its recommendation come context - <what changed, or what the choice is about> and "
    "why - <why the choice is the owner's>, then checked - <what was already checked> if "
    "anything was"
)

#: What a record in any review form is told.
ARM_REVIEW = (
    "it is in a review form, which gave the owner no options and no recommendation; ask "
    "it as a choice between the change and what it was chosen over, each with what it "
    "gains and gives up"
)


@pytest.mark.parametrize(
    ("value", "line", "why"),
    [
        (
            ARM_DECISION,
            "**Which view opens first?**\n"
            '- **I recommend "Chooser":** it names every view.\n'
            "- **Context:** the simulator now has three views.\n"
            '- **Option "Chooser":** the user picks a view each run. '
            "**Costs and risks:** one more "
            "click before every case.\n"
            '- **Option "Last used":** it opens where they left off. '
            "**Costs and risks:** it hides the "
            "views a user has not opened.\n"
            "- **Why it is yours:** it decides what a user sees first.",
            "",
        ),
        (
            "Should the infusion label show the rate per kilogram? | Per kilogram: the label "
            "reads mcg/kg/min; cost: the total rate needs a second look | Total: the label "
            "reads mcg/min; cost: a user divides by weight to compare it with a dosing "
            "table | recommend Per kilogram - it matches the dosing tables users use. | "
            "context - the infusion label now reads mcg/kg/min. | why - a dose unit is a "
            "clinical value. | checked - the label matches the unit stored.",
            "**Should the infusion label show the rate per kilogram?**\n"
            '- **I recommend "Per kilogram":** it matches the dosing tables users use.\n'
            "- **Context:** the infusion label now reads mcg/kg/min.\n"
            '- **Option "Per kilogram":** the label reads mcg/kg/min. '
            "**Costs and risks:** the total rate needs "
            "a second look.\n"
            '- **Option "Total":** the label reads mcg/min. '
            "**Costs and risks:** a user divides by weight to "
            "compare it with a dosing table.\n"
            "- **Why it is yours:** a dose unit is a clinical value.\n"
            "- **Already checked:** the label matches the unit stored.",
            "",
        ),
        ("Q? | A: x; cost: c | B: y; cost: d | recommend A - z", "", ARM_NAMED),
        (
            "Q? | A: x; cost: c | B: y; cost: d | recommend A - z | context - c | why - ",
            "",
            ARM_NAMED,
        ),
        (
            "Q? | A: x; cost: c | B: y; cost: d | recommend A - z | context - c | why - w | "
            "reply - r",
            "",
            ARM_NAMED,
        ),
        ("changed - x | question - y? | why - w | checked - z | reply - v", "", ARM_REVIEW),
        ("Changed - x | question - y? | checked - z | reply - v", "", ARM_REVIEW),
        ("risk - x | checked - y | look - z", "", ARM_REVIEW),
        (
            "Q? | A: x; cost: c | B: y; cost: d | recommend A - z | context - c | "
            "why - w | "
            "checked - verify --self ACCEPTs",
            "",
            "it names '--self', which the owner cannot read in a reply; say in plain words "
            "what it checked or changed",
        ),
        (
            "Q? | A: x; cost: c | B: y; cost: d | recommend A - z | context - c | "
            "why - w | "
            "checked - tools/model_rewrite.py lost",
            "",
            "it names 'tools/model_rewrite.py', which the owner cannot read in a reply; say in "
            "plain words what it checked or changed",
        ),
        (
            "Which panel? | A: doc_check holds | B: y | recommend A - z",
            "",
            "it names 'doc_check', which the owner cannot read in a reply; say in plain words "
            "what it checked or changed",
        ),
        (
            "none - held by rule",
            "",
            "its first field is not a question ending in '?', and '|' with a space either side "
            "separates its fields",
        ),
        ("Merge it?", "", "it has no 'recommend <option> - <why>' field after its options"),
        ("Q? | A: x | recommend A - y", "", "a question needs at least two options"),
        (
            "Q? | A: x; cost: c | B | recommend A - y",
            "",
            "each option needs '<option>: <what it gets>; cost: <what it gives up>', so that "
            "the owner sees what every option costs, the recommended one included",
        ),
        (
            "Q? | A: x | B: y; cost: d | recommend A - y",
            "",
            "each option needs '<option>: <what it gets>; cost: <what it gives up>', so that "
            "the owner sees what every option costs, the recommended one included",
        ),
        ("Q? | A: x; cost: c | a: y; cost: d | recommend A - z", "", "two options share a label"),
        (
            "Q? | A: x; cost: c | B: y; cost: d | recommend C - z",
            "",
            "it recommends 'C', which is not one of its options",
        ),
        (
            "Q? | A: x; cost: c | B: y; cost: d | recommend A",
            "",
            "its recommendation is not 'recommend <option> - <why>'",
        ),
    ],
)
def test_parse_owner_ask_takes_one_form_with_every_part_of_a_question(
    value: str, line: str, why: str
) -> None:
    assert arming.parse_owner_ask(value) == (line, why)


def test_the_gate_arm_holds_for_a_read_is_the_module_that_decides_the_answer() -> None:
    """A move of `arming.py` would leave `GATE` naming a file nothing reads.

    Then neither the line naming a gate change nor the hold on a moved gate
    would fire, and `PINS` would point at a file that may not exist.
    """
    root = Path(__file__).resolve().parents[3]

    assert arming.GATE == ARM_GATE
    assert (root / arming.GATE).resolve() == Path(arming.__file__).resolve()


def test_the_gate_and_the_tooling_are_found_from_where_the_module_sits(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The package spells none of this repository's layout, and outside a checkout nothing is it.

    `TOOLING` and `GATE` were written into the module, so a moved package or
    another repository would have named paths nothing holds (`PL-QFCR`).
    """
    assert arming.TOOLING == "subprojects/docket/"
    assert vcs.path_in_checkout(tmp_path / "arming.py") == ""
    assert arming._tooling("") is None
    assert arming._tooling("src/docket/arming.py") == ""
    assert arming._tooling(ARM_GATE) == "subprojects/docket/"

    monkeypatch.setattr(arming, "TOOLING", None)
    assert arming.outside_the_store("subprojects/docket/src/docket/render.py", "docs/items")
    assert not arming.outside_the_store("docs/items/PL-B1B1-held.md", "docs/items")


#: A test file pinning `arm`'s answers, as the base holds it.
ARM_PINS_BASE = '''
import arming

def _arm(root):
    return 0

def test_arm_holds_a_claim(tmp_path):
    """Says what it pins."""
    assert _arm(tmp_path) == 1

def test_the_read_list_is_spelt(tmp_path):
    assert arming.READ_PATHS

def test_something_else(tmp_path):
    assert True
'''


@pytest.mark.parametrize(
    ("change", "held"),
    [
        ("assert _arm(tmp_path) == 1", ""),
        ("assert _arm(tmp_path) == 0", "test_arm_holds_a_claim"),
        ("    assert arming.READ_PATHS\n", "test_the_read_list_is_spelt"),
        ("def _arm(root):\n    return 0", "_arm"),
        ('"""Says what it pins."""', ""),
        ("assert True", ""),
    ],
    ids=["new-test", "edit", "delete", "edit-helper", "docstring", "unpinned"],
)
def test_arm_holds_a_change_to_an_existing_test_arm_test(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: str, held: str
) -> None:
    """A loosening read through `vcs` or `claims` must edit a pinned answer, and that waits.

    Their modules arm on green, so a change there that reads fewer paths would
    merge unread with its test edited to match (project owner, 2026-10-12,
    ratified, `PL-WW0Q`). A changed or deleted pinned test holds the pull
    request for the owner's read. A new one, a reworded docstring and a test
    that pins nothing do not.
    """
    pins = "subprojects/docket/tests/test_cli.py"
    root, git = _arm_repo(tmp_path)
    _on_base(git, root, {pins: ARM_PINS_BASE})
    if not held:
        replaced = {
            "assert _arm(tmp_path) == 1": ARM_PINS_BASE
            + "\ndef test_arm_holds_more(tmp_path):\n    assert _arm(tmp_path) == 1\n",
            '"""Says what it pins."""': ARM_PINS_BASE.replace(
                '"""Says what it pins."""', '"""Says it plainly."""'
            ),
            "assert True": ARM_PINS_BASE.replace("assert True", "assert 1"),
        }[change]
    elif change.startswith("def _arm"):
        replaced = ARM_PINS_BASE.replace("return 0", "return 1")
    elif change.startswith("    assert arming"):
        replaced = ARM_PINS_BASE.replace(
            "def test_the_read_list_is_spelt(tmp_path):\n" + change, ""
        )
    else:
        replaced = ARM_PINS_BASE.replace("assert _arm(tmp_path) == 1", change)
    _commit_file(git, root, pins, replaced, ARM_T0)

    code = _arm(root)
    out = capsys.readouterr().out
    if not held:
        assert code == 0, out
        assert out.startswith(f"arm - {ARM_BRANCH}")
        return
    count = len(held.split(", "))
    tests = "test" if count == 1 else "tests"
    assert code == arming.NO_ASK
    assert out.startswith(
        f"hold - {ARM_NO_ASK}{ARM_BRANCH}: it changes or deletes {count} {tests} in {pins} "
        f"pinning the gate's answers: {held}, so its pull request waits on the owner's read\n"
    )


@pytest.mark.parametrize(
    ("change", "path"),
    [
        ("rename", "src/anesthesia_sim/core/uptake.py"),
        ("non-ascii", "src/anesthesia_sim/core/café.py"),
        ("delete", "src/anesthesia_sim/core/uptake.py"),
    ],
)
def test_arm_holds_a_simulator_path_whatever_shape_its_change_takes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], change: str, path: str
) -> None:
    """Each shape the read of changed paths once broke on is pinned through real git (`PL-WW0Q`).

    A move into the store printed as the new path alone under rename detection
    (`PL-KR69`), and git quoted a path outside ASCII, so the read named a file
    nothing holds (`PL-8HSX`). Either way the simulator change armed unread.
    """
    root, git = _arm_repo(tmp_path)
    if change == "non-ascii":
        _put(git, root, path)
    else:
        _on_base(git, root, {path: "X = 1\n"})
        if change == "rename":
            git("mv", path, "docs/items/uptake.py")
        else:
            git("rm", "-q", path)
        git("commit", "-qm", f"{change} {path}", when=ARM_T0)

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(
        f"hold - {ARM_BRANCH}: it changes 1 simulator path and no Owner-read record on a "
        f"commit since its newest change there says whether the owner must read it\n  {path}\n"
    )


def _open_pull(root: Path) -> Callable[[str, str], vcs.PullRequestLookup]:
    """A forge naming an open pull request whose head is the branch's tip."""
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.strip()
    return lambda branch, base: vcs.PullRequestLookup(vcs.NewestPullRequest(7, "open", head))


@pytest.mark.parametrize(
    ("switch", "record", "answer"),
    [
        (arming.AutoMerge("off", "2026-09-01T12:00:30Z"), "", arming.HOLD),
        (arming.AutoMerge("off", "2026-09-01T12:00:30Z"), "2026-09-01T12:00:10Z", arming.HOLD),
        (arming.AutoMerge("off", "2026-09-01T12:00:30Z"), "2026-09-01T12:00:30Z", arming.ARM),
        (arming.AutoMerge("off", "2026-09-01T12:00:30Z"), "2026-09-01T12:00:30+00:00", arming.ARM),
        (arming.AutoMerge("off", "2026-09-01T12:00:30Z"), "today", arming.HOLD),
        (arming.AutoMerge("off", "2026-09-01T12:00:30Z"), "no time", arming.HOLD),
        (arming.AutoMerge("on", "2026-09-01T12:00:30Z"), "", arming.ARM),
        (arming.AutoMerge(), "", arming.ARM),
        (arming.AutoMerge(declined="`false` exited 1"), "", arming.UNKNOWN),
    ],
    ids=[
        "owner-off",
        "record-of-an-earlier-switch",
        "record-of-this-switch",
        "record-of-this-switch-with-an-offset",
        "record-whose-time-is-no-time",
        "record-with-no-time",
        "armed",
        "never-armed",
        "could-not-ask",
    ],
)
def test_an_owner_disarm_is_not_rearmed(
    tmp_path: Path, switch: arming.AutoMerge, record: str, answer: str
) -> None:
    """A switch off that no commit since records as the session's is the owner's, and holds.

    GitHub names the owner's account for every switch, a session's included,
    so on 2026-10-17 sessions armed again five pull requests the owner had
    switched off to merge others first (`PL-8TPV`). A record is for the switch
    whose time it carries. Each record here is committed after the switch, so
    one that a session makes late, of its own earlier switch, does not cover the
    owner's (`PL-G65L`).
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    if record:
        said = "off" if record == "no time" else f"off {record}"
        git(
            "commit",
            "-q",
            "--allow-empty",
            "-m",
            f"PL-F4F4: note the switch\n\nAuto-merge: {said} - a claim rides the next push\n"
            "Co-authored-by: Claude <noreply@anthropic.com>",
            when="2026-09-01T12:00:40+00:00",
        )
    asked: list[int] = []

    def auto_merge(number: int) -> arming.AutoMerge:
        asked.append(number)
        return switch

    verdict = arming.arm(
        root,
        items_dir="docs/items",
        now=datetime.fromisoformat(ARM_NOW),
        newest=_open_pull(root),
        auto_merge=auto_merge,
    )

    assert asked == [7]
    assert verdict.answer == answer, verdict.lines
    if answer == arming.HOLD:
        assert verdict.lines[0] == (
            f"hold - {ARM_BRANCH}: auto-merge was switched off at 2026-09-01T12:00:30Z, after "
            "it was armed, and no commit records this session making that switch"
        )
        assert any(
            "put `Auto-merge: off 2026-09-01T12:00:30Z - <why>` in the last paragraph" in line
            for line in verdict.lines
        )
        assert arming.READ_ASK not in verdict.lines
    if answer == arming.UNKNOWN:
        assert "could not be asked - `false` exited 1" in verdict.lines[0]


def test_arm_asks_the_auto_merge_command_docket_toml_names(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`auto_merge_command` is handed the pull request's number, and its line is read.

    The settings file is left untracked, so the change a merge would land is
    the item file alone.
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-F4F4-new.md", _item_document("PL-F4F4"), ARM_T0)
    head = git("rev-parse", "HEAD").strip()
    forge = tmp_path / "forge.py"
    forge.write_text(
        "import sys\n"
        "if sys.argv[1] == 'newest':\n"
        f"    print('7 open {head}')\n"
        "elif sys.argv[2] == '7':\n"
        "    print('off 2026-09-01T12:00:30Z')\n",
        encoding="utf-8",
    )
    (root / "docket.toml").write_text(
        "[docket]\n"
        f'newest_pull_request_command = "python3 {forge} newest"\n'
        f'auto_merge_command = "python3 {forge} auto"\n',
        encoding="utf-8",
    )

    assert _arm(root) == 1
    out = capsys.readouterr().out
    assert out.startswith(f"hold - {ARM_BRANCH}: auto-merge was switched off at 2026-09-01")


def _flight_row(out: str, start: str) -> str:
    return next(line for line in out.splitlines() if line.startswith(start))


def test_flight_prints_each_hold_s_kind_and_state_the_lapsed_claims_and_the_unclaimed_work(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-N162`'s slice 5, against real git under the claim record.

    A live claim prints its state and kind on its row. A claim twelve days
    old on an open item has lapsed, holds nothing, and prints as its own row
    under a heading saying so. A `claude/` branch whose commit reaches outside
    the queue with no claim on it is an `unclaimed:` row, although its subject
    leads with an id - attribution, which claims nothing.

    Three branches owe no row, from the review of this slice. The lapsed
    branch did work outside the queue, and a claim counts in any state
    (project owner, 2026-09-24). A capture writing an item and the roadmap
    wrote only the queue. And a capture claimed past its lease names
    an item the base lacks, which is nobody's to start, so it is no lapsed row.
    """
    root, git = _arm_repo(tmp_path)
    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, ARM_T0)
    _commit_file(git, root, "work.py", "WORK = 1\n", ARM_T0)
    git("checkout", "-qb", "claude/gone-a1b2c3", "main")
    _claim_by_hand(git, "PL-C2C2", "claude/gone-a1b2c3", "2026-08-20T12:00:00+00:00")
    _commit_file(git, root, "gone.py", "GONE = 1\n", "2026-08-20T12:00:00+00:00")
    git("checkout", "-qb", "claude/forgetful-d4e5f6", "main")
    _commit_file(git, root, "forgot.py", "FORGOT = 1\n", ARM_T0)
    git("checkout", "-qb", "claude/capture-g7h8j9", "main")
    (root / "ROADMAP.md").write_text("- PL-F6F6\n", encoding="utf-8")
    _commit_file(git, root, "docs/items/PL-F6F6-later.md", _item_document("PL-F6F6"), ARM_T0)
    git("checkout", "-qb", "claude/capture-k2m9p4", "main")
    _commit_file(
        git,
        root,
        "docs/items/PL-H5H5-new.md",
        _item_document("PL-H5H5"),
        "2026-08-20T12:00:00+00:00",
    )
    _claim_by_hand(git, "PL-H5H5", "claude/capture-k2m9p4", "2026-08-20T12:00:00+00:00")

    argv = ["--items", str(root / "docs" / "items"), "--now", ARM_NOW, "flight", "--no-remote"]
    assert main(argv) == 0
    out = capsys.readouterr().out

    # regex: the printed row pads the branch column to a width that depends on
    # the other rows, so the test allows any run of spaces there.
    assert re.fullmatch(
        rf"PL-B1B1  {ARM_BRANCH}\s+live  claim  last commit 1 minute ago",
        _flight_row(out, "PL-B1B1"),
    )
    assert "1 claim has lapsed on an item the default branch holds open" in out
    # regex: a whole printed row, matched in full so a longer row fails.
    assert re.fullmatch(
        r"PL-C2C2  claude/gone-a1b2c3  lapsed  claim  last commit 12 days ago",
        _flight_row(out, "PL-C2C2"),
    )
    assert "1 work branch claims nothing" in out
    assert [line for line in out.splitlines() if line.startswith("unclaimed:")] == [
        "unclaimed: claude/forgetful-d4e5f6  last commit 1 minute ago"
    ]
    assert "PL-H5H5" not in out


def test_next_and_the_digest_say_what_holds_each_item_they_leave_out(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-N162`'s done-when: the digest and `next` gain each held id's state and kind.

    A status disposition is a decision about an item and a claim is somebody
    working it, and the bare id read the two the same. The claim is on the
    branch checked out, which the digest names as this one (`PL-LFNK`).
    """
    root, git = _arm_repo(tmp_path)
    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, ARM_T0)
    store = str(root / "docs" / "items")

    assert main(["--items", store, "--now", ARM_NOW, "next"]) == 0
    listed = capsys.readouterr().out
    assert main(["--items", store, "--now", ARM_NOW, "digest"]) == 0
    digest = capsys.readouterr().out

    assert "Excluded, already in flight: PL-B1B1 (live claim)" in listed
    # regex: the sentence holds an age that depends on when the test runs, which
    # the pattern allows as any text without a comma or a bracket.
    assert re.search(
        r"In flight on a branch, by time since its last commit: "
        r"PL-B1B1 [^,(]+ \(live claim, this branch\)\.",
        digest,
    )


# --- ci-scope: whether a branch changed item files alone (`PL-DXD4`) ---------


def _ci_scope(root: Path, output: Path, *extra: str) -> int:
    store = str(root / "docs" / "items")
    return main(["ci-scope", "--items", store, "--github-output", str(output), *extra])


def test_ci_scope_answers_items_for_a_branch_that_changed_item_files_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """An edit, a new item and an uncommitted edit, all under the store, answer `items`.

    The claim is an empty commit, so it changes no path and leaves the answer
    alone. The uncommitted edit counts because `verify.changed_paths` reads the
    working tree as well as the commits.
    """
    root, git = _arm_repo(tmp_path)
    _claim_by_hand(git, "PL-B1B1", ARM_BRANCH, ARM_T0)
    _commit_file(git, root, "docs/items/PL-B1B1-held.md", _item_document("PL-B1B1") + "x\n", ARM_T0)
    _commit_file(git, root, "docs/items/PL-H5H5-new.md", _item_document("PL-H5H5"), ARM_T0)
    (root / "docs" / "items" / "PL-C2C2-other.md").write_text("edited\n", encoding="utf-8")
    output = tmp_path / "github-output"

    assert _ci_scope(root, output, "--base", "origin/main") == 0

    assert capsys.readouterr().out == (
        "items - all 3 changed paths against origin/main are under docs/items\n"
    )
    assert output.read_text(encoding="utf-8") == "scope=items\n"


def _committed_outside(root: Path, git: Callable[..., str]) -> None:
    (root / "tools").mkdir()
    _commit_file(git, root, "tools/check.py", "checked = True\n", ARM_T0)


def _uncommitted_outside(root: Path, git: Callable[..., str]) -> None:
    (root / "docs" / "PL-D3D3-drafted.md").write_text("edited\n", encoding="utf-8")


def _untracked_outside(root: Path, git: Callable[..., str]) -> None:
    (root / "notes.md").write_text("new\n", encoding="utf-8")


def _beside_the_store(root: Path, git: Callable[..., str]) -> None:
    _commit_file(git, root, "docs/items-archive.md", "next to the store, not in it\n", ARM_T0)


def _moved_out_of_the_store(root: Path, git: Callable[..., str]) -> None:
    git("mv", "docs/items/PL-C2C2-other.md", "docs/PL-C2C2-other.md")
    git("commit", "-qm", "move an item out", when=ARM_T0)


@pytest.mark.parametrize(
    ("change", "first_outside"),
    [
        (_committed_outside, "tools/check.py"),
        (_uncommitted_outside, "docs/PL-D3D3-drafted.md"),
        (_untracked_outside, "notes.md"),
        (_beside_the_store, "docs/items-archive.md"),
        (_moved_out_of_the_store, "docs/PL-C2C2-other.md"),
    ],
    ids=["committed", "uncommitted", "untracked", "beside-the-store", "moved-out"],
)
def test_ci_scope_answers_full_for_a_diff_reaching_past_the_store(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    change: Callable[[Path, Callable[..., str]], None],
    first_outside: str,
) -> None:
    """One path outside the store, however the branch holds it, answers `full`.

    Each case also edits an item, so the answer cannot come from the item
    edit alone. `docs/items-archive.md` shares the store's spelling up to the
    slash, which a bare string prefix would read as inside it. A move out of
    the store is a deletion inside it and an addition outside it, because
    `changed_paths` reads renames as two paths.
    """
    root, git = _arm_repo(tmp_path)
    _commit_file(git, root, "docs/items/PL-B1B1-held.md", _item_document("PL-B1B1") + "x\n", ARM_T0)
    change(root, git)
    output = tmp_path / "github-output"

    assert _ci_scope(root, output, "--base", "origin/main") == 0

    assert capsys.readouterr().out == (
        f"full - 1 changed path outside docs/items and outside `workflow_paths`, "
        f"the first {first_outside}\n"
    )
    assert output.read_text(encoding="utf-8") == "scope=full\n"


def _declare_workflow_paths(root: Path, git: Callable[..., str], *paths: str) -> None:
    """Commit a `docket.toml` on `main` whose `workflow_paths` are `paths`, and branch again."""
    git("checkout", "-q", "main")
    listed = ", ".join(f'"{path}"' for path in paths)
    _commit_file(git, root, "docket.toml", f"[docket]\nworkflow_paths = [{listed}]\n", ARM_T0)
    git("push", "-q", "origin", "main")
    git("checkout", "-q", "-B", ARM_BRANCH)


def test_ci_scope_answers_apparatus_for_a_branch_inside_workflow_paths(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Apparatus files and item files together, all under `workflow_paths`, answer `apparatus`.

    `quality.yml` then skips the tests that read a costly computation, which no
    apparatus file can change (`PL-STM6`). `tools-extra/run.py` shares the
    declared `tools`'s spelling up to the slash and is not under it, so a bare
    string prefix would answer `apparatus` where `full` is right.
    """
    root, git = _arm_repo(tmp_path)
    _declare_workflow_paths(root, git, "docs/items", "tools")
    _commit_file(git, root, "docs/items/PL-B1B1-held.md", _item_document("PL-B1B1") + "x\n", ARM_T0)
    (root / "tools").mkdir()
    _commit_file(git, root, "tools/check.py", "checked = True\n", ARM_T0)
    output = tmp_path / "github-output"

    assert _ci_scope(root, output, "--base", "origin/main") == 0
    (root / "tools-extra").mkdir()
    _commit_file(git, root, "tools-extra/run.py", "ran = True\n", ARM_T0)
    assert _ci_scope(root, output, "--base", "origin/main") == 0

    assert capsys.readouterr().out.splitlines() == [
        "apparatus - all 2 changed paths against origin/main are under `workflow_paths`, "
        "and 1 of them outside docs/items, the first tools/check.py",
        "full - 1 changed path outside docs/items and outside `workflow_paths`, "
        "the first tools-extra/run.py",
    ]
    assert output.read_text(encoding="utf-8") == "scope=apparatus\nscope=full\n"


def test_ci_scope_answers_items_before_apparatus(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A branch of item files alone answers `items` though the store is in `workflow_paths`.

    `items` skips more than `apparatus` does, so the narrower answer comes first.
    """
    root, git = _arm_repo(tmp_path)
    _declare_workflow_paths(root, git, "docs/items", "tools")
    _commit_file(git, root, "docs/items/PL-B1B1-held.md", _item_document("PL-B1B1") + "x\n", ARM_T0)
    output = tmp_path / "github-output"

    assert _ci_scope(root, output, "--base", "origin/main") == 0

    assert capsys.readouterr().out.startswith("items - ")
    assert output.read_text(encoding="utf-8") == "scope=items\n"


def test_ci_scope_answers_full_where_it_cannot_show_item_files_alone(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No change, a base git cannot resolve, and `--no-git` each answer `full`.

    Each is a reading that cannot show the diff is item files alone, so each
    takes the answer that skips no step. An empty diff is in that set because a
    branch that changed nothing has no item-only diff to shorten the run for.
    """
    root, _ = _arm_repo(tmp_path)
    output = tmp_path / "github-output"

    assert _ci_scope(root, output, "--base", "origin/main") == 0
    assert _ci_scope(root, output, "--base", "origin/no-such-branch") == 0
    assert _ci_scope(root, output, "--base", "origin/main", "--no-git") == 0

    said = capsys.readouterr().out.splitlines()
    assert said[0] == "full - this branch changed nothing against origin/main"
    assert said[1].startswith(
        "full - what this branch changed against origin/no-such-branch could not be read: "
    )
    assert said[-1] == (
        "full - `--no-git` asks git nothing, and only git can say what a branch changed"
    )
    assert output.read_text(encoding="utf-8") == "scope=full\n" * 3


# --- one snapshot per read command (PL-XBV4) --------------------------------

#: The commands that answer from the refs. Each is run by
#: `test_every_read_command_names_what_its_snapshot_rests_on` once per shape
#: of staleness, and the table is held to the parser there, so a read command
#: added later cannot answer from unrefreshed refs in silence.
READ_ARGV: tuple[tuple[str, ...], ...] = (
    ("list",),
    ("digest",),
    ("flight",),
    ("branch",),
    ("stranded",),
    ("next",),
    ("next", "--oldest"),
    ("picks",),
    ("show", "PL-B1B1"),
    ("concurrent",),
    ("status",),
    ("triage",),
    ("delegable",),
)

#: Read commands that read the refs as they are and say nothing about it:
#: `check`, for the reason `cli._snapshot` gives, and `ci-scope`, which diffs
#: against the base its caller names and has already fetched.
NO_FETCH_COMMANDS = frozenset({"check", "ci-scope"})

#: Commands that are not read commands here: they write, and fetch through
#: `claiming`'s own checks (`claim`, `yield`, `arm`, `new --resource`), read
#: nothing from the refs, or - `release` - fetch through the snapshot and are
#: exercised by their own tests.
NOT_READ_COMMANDS = frozenset(
    {
        "record",
        "gate",
        "feature",
        "generators",
        "release",
        "verify",
        "wave",
        "trend",
        "inflow",
        "withdraw",
        "set",
        "new",
        "claim",
        "yield",
        "arm",
    }
)

NOW = "2026-09-26T02:00:00+00:00"
LAST_FETCH = datetime(2026, 9, 26, 1, 30, tzinfo=UTC)


def _snapshot_clone(tmp_path: Path) -> Path:
    """A clone with a remote, a store, and a version, for every read command to answer from.

    Real git and a real remote, because the question is what a command says
    about a fetch it made or did not make, and only a checkout with an
    `origin` has anything to fetch. The clone writes no `FETCH_HEAD`, so the
    refs are undated until a fetch runs.
    """
    origin = tmp_path / "origin"
    store = origin / "docs" / "items"
    store.mkdir(parents=True)
    for name, document in (
        ("PL-B1B1-ready.md", READY),
        ("PL-D1D1-done.md", DONE),
        ("PL-D4D4-captured.md", CAPTURED),
    ):
        (store / name).write_text(document, encoding="utf-8")
    (origin / "pyproject.toml").write_text('[project]\nversion = "0.2.5"\n', encoding="utf-8")
    subprocess.run(
        ["git", "-c", "init.defaultBranch=main", "init", "-q", str(origin)],
        check=True,
        capture_output=True,
    )
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        subprocess.run(["git", "config", key, value], cwd=origin, check=True, capture_output=True)
    subprocess.run(["git", "add", "-A"], cwd=origin, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "base"], cwd=origin, check=True, capture_output=True)
    work = tmp_path / "work"
    subprocess.run(["git", "clone", "-q", str(origin), str(work)], check=True, capture_output=True)
    return work


def _date_last_fetch(work: Path, at: datetime = LAST_FETCH) -> None:
    """Fetch once, for real, and date the record git keeps of it."""
    subprocess.run(["git", "fetch", "-q", "origin"], cwd=work, check=True, capture_output=True)
    fetch_head = work / ".git" / "FETCH_HEAD"
    assert fetch_head.read_text(encoding="utf-8").strip(), "a fetch that answered lists its refs"
    os.utime(fetch_head, (at.timestamp(), at.timestamp()))


def _break_remote(work: Path) -> None:
    subprocess.run(
        ["git", "remote", "set-url", "origin", str(work / "no-such-remote")],
        cwd=work,
        check=True,
        capture_output=True,
    )


def test_every_read_command_names_what_its_snapshot_rests_on(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every read command says which moment its refs are from, when that is not its own fetch.

    `PL-XBV4`'s census. Read commands each assembled their own picture of the
    world - `branch` and `stranded` fetched and said so, `flight`, `next`,
    `show` and the digest never fetched and said nothing, and a fetch that
    failed was discarded everywhere - so each answered from a different moment
    and none said which. Now one `Snapshot` is built per command and every
    read beneath it shares it, and this holds the two shapes of staleness to
    one sentence each, in every command: told not to fetch, and a fetch that
    the remote did not answer. A command that fetched and was answered says
    nothing, because the fresh answer is the default.

    Held to the parser, as `test_no_git_stops_every_git_read` is, so a command
    added later is either here, in `NO_FETCH_COMMANDS` with its reason, or
    named as not a read command - and never silently reading stale refs.
    """
    subcommands = next(
        action
        for action in build_parser()._actions
        if isinstance(action, argparse._SubParsersAction)
    )
    named = {argv[0] for argv in READ_ARGV} | NO_FETCH_COMMANDS | NOT_READ_COMMANDS
    assert named == set(subcommands.choices), "a command is unplaced in the census"

    work = _snapshot_clone(tmp_path)
    store = str(work / "docs" / "items")
    _date_last_fetch(work)

    unsaid: list[str] = []
    for argv in READ_ARGV:
        main([*argv, "--items", store, "--no-fetch", "--now", NOW])
        out = capsys.readouterr().out
        if (
            "Nothing refreshed the refs for this answer (`--no-fetch`): read from the last "
            "fetch, at 01:30 UTC, 30 minutes before it." not in out
        ):
            unsaid.append(" ".join(argv))
    assert not unsaid, "told not to fetch, these said nothing about it: " + ", ".join(unsaid)

    _break_remote(work)
    unsaid = []
    for argv in READ_ARGV:
        main([*argv, "--items", store, "--now", NOW])
        out = capsys.readouterr().out
        if "`git fetch origin` failed, so nothing refreshed the refs for this answer" not in out:
            unsaid.append(" ".join(argv))
    assert not unsaid, "a failed fetch, and these read as fresh: " + ", ".join(unsaid)

    # `check` reads the refs as they are, by design, and says nothing.
    main(["check", "--items", store, "--now", NOW])
    assert "refreshed the refs" not in capsys.readouterr().out


def test_branch_after_a_failed_fetch_says_it_read_the_last_fetch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-8Z1T`: a fetch that failed is said, with the moment the refs are really from.

    `fetch_remote` discarded git's exit status and `branch` passed
    `fetched=not no_fetch`, so after a failed fetch `branch` printed `current
    with origin/main` and `stranded` printed recovery commands with no caveat -
    the session-start digest's first line read fresh when the fetch had
    failed. Against an unreachable origin both now say the fetch failed and
    date the refs from the last fetch that answered, which `fetch_remote`
    reads *before* it tries, since a failed fetch truncates `FETCH_HEAD`.
    """
    work = _snapshot_clone(tmp_path)
    store = str(work / "docs" / "items")
    _date_last_fetch(work)
    _break_remote(work)

    assert main(["branch", "--items", store, "--now", NOW]) == 0
    out = capsys.readouterr().out
    assert "current with origin/main" in out
    assert (
        "`git fetch origin` failed, so nothing refreshed the refs for this answer: read from "
        "the last fetch, at 01:30 UTC, 30 minutes before it." in out
    )
    # The failure truncated the record; the moment above came from reading it first.
    assert (work / ".git" / "FETCH_HEAD").stat().st_size == 0

    assert main(["stranded", "--items", store, "--now", NOW]) == 0
    out = capsys.readouterr().out
    assert "`git fetch origin` failed, so nothing refreshed the refs for this answer" in out
    assert "the clone's, or a fetch's before one that failed" in out


def test_flight_fetches_by_default_and_says_when_told_not_to(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-QSGX`: the command whose whole job is other sessions' branches refreshes them first.

    `flight` read the refs as old as the clone while `stranded` and `branch`
    fetched, so a session deciding whether an item was claimed got a clean
    answer from stale refs. It fetches once now, through the one snapshot,
    takes `--no-fetch` like every command, and says which happened.
    """
    work = _snapshot_clone(tmp_path)
    store = str(work / "docs" / "items")
    fetched: list[Path] = []
    monkeypatch.setattr("docket.cli.fetch_remote", _fetch_stub(fetched))

    assert main(["flight", "--items", store, "--now", NOW]) == 0
    assert fetched == [work]
    assert "refreshed the refs" not in capsys.readouterr().out

    fetched.clear()
    assert main(["flight", "--items", store, "--no-fetch", "--now", NOW]) == 0
    assert fetched == []
    assert "Nothing refreshed the refs for this answer (`--no-fetch`)" in capsys.readouterr().out


def test_next_show_and_digest_do_not_read_unfetched_refs_as_fresh(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-D1P5`: the three commands a session reads first fetch once, or say they did not.

    `next` offered an item another session had claimed since the last fetch,
    `show` said it was ready, and the digest was fresh only by the accident of
    the hook fetching through `docket branch` just before it. Each now fetches
    once through the snapshot - one call per command, however many reads
    beneath it ask - and, told not to, dates the refs it read instead.
    """
    work = _snapshot_clone(tmp_path)
    store = str(work / "docs" / "items")
    _date_last_fetch(work)
    fetched: list[Path] = []
    monkeypatch.setattr("docket.cli.fetch_remote", _fetch_stub(fetched))

    for argv in (("next",), ("show", "PL-B1B1"), ("digest",)):
        fetched.clear()
        main([*argv, "--items", store, "--now", NOW])
        assert fetched == [work], f"{argv[0]} fetched {len(fetched)} times"
        assert "refreshed the refs" not in capsys.readouterr().out

        main([*argv, "--items", store, "--no-fetch", "--now", NOW])
        assert fetched == [work], f"{argv[0]} fetched under --no-fetch"
        assert (
            "Nothing refreshed the refs for this answer (`--no-fetch`): read from the last "
            "fetch, at 01:30 UTC, 30 minutes before it." in capsys.readouterr().out
        ), argv[0]


# --- the remote's branch list, read with the fetch (PL-MT3R) -----------------

#: Another session's branch, claiming PL-B1B1, which the remote deletes.
DELETED = "claude/rival-k2m9p4"


def _claim_on_a_deleted_branch(tmp_path: Path) -> Path:
    """A clone that fetched another session's claim on PL-B1B1 before the remote deleted its branch.

    The rival claims on its own branch and pushes it, this clone fetches it,
    and the remote then deletes the branch, as a merged pull request's is. No
    fetch here prunes, so the tracking ref outlives the branch and is the one
    copy of the claim left anywhere.
    """
    work = _snapshot_clone(tmp_path)
    origin = tmp_path / "origin"
    rival = tmp_path / "rival"
    when = "2026-09-26T01:00:00+00:00"
    dated = os.environ | {"GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}

    def git(cwd: Path, *args: str) -> None:
        subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, env=dated)

    git(tmp_path, "clone", "-q", str(origin), str(rival))
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        git(rival, "config", key, value)
    git(rival, "checkout", "-qb", DELETED)
    git(rival, "commit", "-q", "--allow-empty", "-m", f"PL-B1B1: start\n\nClaim: PL-B1B1 {DELETED}")
    git(rival, "push", "-q", "origin", DELETED)
    git(work, "fetch", "-q", "origin")
    git(origin, "branch", "-q", "-D", DELETED)
    return work


def test_a_fetching_read_reads_no_hold_from_a_branch_the_remote_deleted(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-MT3R`: a claim only a deleted branch's tracking ref carries holds nothing once listed.

    Every read command read each tracking ref as a live holder, and the fetch
    it makes never deletes one, so a claim whose branch the remote had deleted
    went on holding its item in this clone and in no fresh one. The fetch is
    now followed by one listing of the remote's branches, and a tracking ref
    for a branch it lacks is read as nobody's. Told not to fetch, a command
    takes no listing and reads the refs as they are, as its refs line says -
    and the ref itself is left where it is, as `stranded`'s surviving copy.
    """
    work = _claim_on_a_deleted_branch(tmp_path)
    store = str(work / "docs" / "items")

    assert main(["flight", "--items", store, "--now", NOW]) == 0
    out = capsys.readouterr().out
    assert "No branch holds an item." in out and f"origin/{DELETED}" not in out
    assert main(["show", "PL-B1B1", "--items", store, "--now", NOW]) == 0
    assert "IN FLIGHT" not in capsys.readouterr().out

    assert main(["flight", "--items", store, "--no-fetch", "--now", NOW]) == 0
    out = capsys.readouterr().out
    assert f"PL-B1B1  origin/{DELETED}  live  claim" in out
    assert "Nothing refreshed the refs for this answer (`--no-fetch`)" in out
    kept = subprocess.run(
        ["git", "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{DELETED}"],
        cwd=work,
        capture_output=True,
        text=True,
        check=False,
    )
    assert kept.stdout.strip(), "the listing wrote nothing: the tracking ref survives"


def test_a_branch_list_the_remote_did_not_give_reads_the_refs_as_they_are_and_says_so(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-MT3R`: a listing that fails after a fetch that answered drops nothing on a guess.

    The fetch is stubbed as answered and the remote made unreachable after it,
    so the one read left to fail is the listing. Every tracking ref then holds
    as it did before the listing existed, and the refs line - silent after a
    fetch that answered - says why a deleted branch can still read as held.
    """
    work = _claim_on_a_deleted_branch(tmp_path)
    store = str(work / "docs" / "items")
    monkeypatch.setattr("docket.cli.fetch_remote", _fetch_stub([]))
    _break_remote(work)

    assert main(["flight", "--items", store, "--now", NOW]) == 0

    out = capsys.readouterr().out
    assert f"PL-B1B1  origin/{DELETED}  live  claim" in out
    assert (
        "`git ls-remote --heads origin` failed, so the remote's branch list was not read for "
        "this answer: a branch it has deleted can still read as held, from the tracking ref "
        "this clone keeps for it." in out
    )


# --- origin/main's newer copy of an item (PL-Y48N) ---------------------------


def _behind_a_closure(tmp_path: Path) -> Path:
    """A work branch forked before another session's closure of PL-B1B1 reached origin/main.

    `PL-Y48N`'s scenario b: this session branches; another claims PL-B1B1,
    closes it and is squash-merged; this session's commands fetch. The working
    tree holds PL-B1B1 as it stood at the fork, and every read command's own
    fetch brings origin/main's closure into the refs.
    """
    work = _snapshot_clone(tmp_path)
    subprocess.run(
        ["git", "checkout", "-qb", "claude/work-b7xq2n"], cwd=work, check=True, capture_output=True
    )
    origin = tmp_path / "origin"
    closed = READY.replace("status: ready\n", "status: done\n").replace(
        "added: 2026-08-01\n", "added: 2026-08-01\nclosed: 2026-09-25\n"
    )
    (origin / "docs" / "items" / "PL-B1B1-ready.md").write_text(closed, encoding="utf-8")
    subprocess.run(
        ["git", "commit", "-qam", "PL-B1B1: the work (#9)"],
        cwd=origin,
        check=True,
        capture_output=True,
    )
    return work


def test_next_does_not_offer_an_item_origin_main_has_closed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-Y48N`: an item closed on origin/main since the fork is not offered from the fork's copy.

    `next` ranked the working tree's copy while its holds came from refs its
    own fetch had just refreshed, so a session whose working tree was behind
    was offered PL-B1B1 first - closed and merged by another session - and
    `claim` then pushed a claim its own read-back called a defect in docket.
    The ranking now reads origin/main's copy of every item origin/main moved
    since the fork, names each whose status it took from there, and leaves
    the working tree's file alone. Silent once the working tree is current.
    """
    work = _behind_a_closure(tmp_path)
    store = str(work / "docs" / "items")

    assert main(["next", "--items", store, "--now", NOW]) == 0
    out = capsys.readouterr().out

    assert "Nothing is ready to start." in out
    assert (
        "This working tree is 1 commit behind origin/main, where 1 item has changed status "
        "since; its copy was read from there, and it is closed: PL-B1B1 (`done`). "
        "`bin/docket branch` says how to bring it in." in out
    )
    assert "status: ready" in (work / "docs" / "items" / "PL-B1B1-ready.md").read_text()

    subprocess.run(
        ["git", "merge", "-q", "--ff-only", "origin/main"],
        cwd=work,
        check=True,
        capture_output=True,
    )
    assert main(["next", "--items", store, "--now", NOW]) == 0
    assert "newer copy" not in capsys.readouterr().out


def test_show_reads_an_item_from_origin_main_where_its_copy_is_newer(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-Y48N`: `show` answers from the copy `next` ranked, and says where it came from.

    It said `ready` with no note about an item origin/main had closed, which
    is how a session named the item, found it startable and claimed it.
    """
    work = _behind_a_closure(tmp_path)
    store = str(work / "docs" / "items")

    assert main(["show", "PL-B1B1", "--items", store, "--now", NOW]) == 0
    out = capsys.readouterr().out

    assert (
        "  P1 · S · done\n"
        "  read from origin/main, whose copy is newer: this working tree has it `ready` and is "
        "1 commit behind - `bin/docket branch` says how to bring origin/main in\n"
    ) in out
    # Closed, so no invitation to re-confirm the brief before starting it.
    assert "re-confirm" not in out


def test_digest_reads_the_base_s_copy_behind_main(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-KS01`: the digest, `list`, `status` and `concurrent` answer from the copy `next` ranks.

    They read the working tree's copy while `next` read origin/main's newer
    one. Behind a closure, the digest's `Top:` line named PL-B1B1, `list` and
    `status` showed it ready, and `concurrent` put it in the batch, although
    `next` no longer offered it. Each now reads through `cli._load_to_read`
    and says which copy it took. A command that writes the store still writes
    the working tree's copy and never the base's.
    """
    work = _behind_a_closure(tmp_path)
    store = str(work / "docs" / "items")
    said = (
        "This working tree is 1 commit behind origin/main, where 1 item has changed status "
        "since; its copy was read from there, and it is closed: PL-B1B1 (`done`)."
    )
    offered = {
        "digest": "Top: PL-B1B1",
        "list": "PL-B1B1 A ready item",
        "status": "PL-B1B1 A ready item",
        "concurrent": "PL-B1B1 A ready item",
    }
    for command, stale in offered.items():
        assert main([command, "--items", store, "--now", NOW]) == 0
        out = capsys.readouterr().out
        assert stale not in out, f"{command} answered from the working tree's copy"
        assert said in out, f"{command} did not say it read the base's copy"

    item = work / "docs" / "items" / "PL-B1B1-ready.md"
    argv = ["set", "PL-B1B1", "--effort", "M", "--overwrite", "--items", store, "--now", NOW]
    assert main(argv) == 0
    capsys.readouterr()
    written = item.read_text(encoding="utf-8")
    assert "effort: M\n" in written
    assert "status: ready\n" in written, "set wrote the base's copy over the working tree's"


def test_every_other_read_command_reads_the_base_s_copy_behind_main(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-4T32`: the read commands `PL-KS01` left out also answer from origin/main's copy.

    `triage`, `delegable`, `wave`, `feature`, `gate` and `generators` read the
    working tree's copy, so behind a closure `delegable` could offer a worker
    an item origin/main had closed, and `triage` could list an item it had
    already triaged. Each now reads through `cli._load_to_read` and says so.
    """
    work = _behind_a_closure(tmp_path)
    # Untracked, so the branch is still exactly one commit behind; `wave` has a plan to read.
    (work / "ROADMAP.md").write_text(WAVE_ROADMAP, encoding="utf-8")
    store = str(work / "docs" / "items")
    said = (
        "This working tree is 1 commit behind origin/main, where 1 item has changed status "
        "since; its copy was read from there, and it is closed: PL-B1B1 (`done`)."
    )
    for command in ("triage", "delegable", "wave", "feature", "gate", "generators"):
        main([command, "--items", store, "--now", NOW])
        out = capsys.readouterr().out
        assert said in out, f"{command} did not say it read the base's copy"


def test_a_forge_command_is_split_as_bash_splits_it(tmp_path: Path) -> None:
    """`PL-RHPK`: a configured command's words are the ones `docket.shell` reads.

    `shlex.split` handed the forge a comment's `#` and `newest` as words, and
    read `$'.[0]'` as `$.[0]`. A command that only a shell could run is
    refused rather than run without one.
    """
    done = _run_forge_command("echo asked # newest", tmp_path, "branch")
    assert not isinstance(done, str)
    assert done.stdout == "asked branch\n"
    done = _run_forge_command("printf %s $'.[0]'", tmp_path)
    assert not isinstance(done, str)
    assert done.stdout == ".[0]"
    assert "not one simple command" in str(_run_forge_command("echo a | cat", tmp_path))


def test_show_and_next_print_the_matching_model_evidence(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`PL-3R6L`: the review's table, read from beside `docket.toml`, reaches both commands."""
    (tmp_path / "model-evidence.toml").write_text(
        '[[evidence]]\nmatch = { class = "perf" }\nmodel = "claude-sonnet-5-5"\n'
        'effort = "high"\ndate = 2026-10-17\ntrial = "PL-T1T1"\nn = 24\n',
        encoding="utf-8",
    )
    store = _store(tmp_path, READY)
    printed = "evidence: claude-sonnet-5-5 at high effort (trial PL-T1T1, n=24, 2026-10-17)"

    assert _run("show", "PL-B1B1", "--items", str(store)) == 0
    assert f"  model: {printed}" in capsys.readouterr().out
    assert _run("next", "--items", str(store)) == 0
    assert printed in capsys.readouterr().out


def test_an_empty_evidence_table_changes_nothing_show_or_next_print(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    store = _store(tmp_path, READY)
    commands = (["show", "PL-B1B1"], ["next"])
    before = [_run(*command, "--items", str(store)) for command in commands]
    said_before = capsys.readouterr().out
    (tmp_path / "model-evidence.toml").write_text("# no trial has met its bar\n", encoding="utf-8")
    after = [_run(*command, "--items", str(store)) for command in commands]

    assert before == after == [0, 0]
    assert capsys.readouterr().out == said_before
    assert "model:" not in said_before


def _draft_forge(tmp_path: Path, root: Path, opened: str, drafted: str = "77") -> Path:
    """Point `root`'s forge commands at a fake forge, and return where it records a draft.

    `opened` is the listing `open_pull_requests_command` prints. The draft
    command writes the arguments it was given to the returned file and prints
    `drafted`, or exits 1 with a reason on stderr where `drafted` is empty.
    """
    asked = tmp_path / "drafted.json"
    forge = tmp_path / "forge.py"
    forge.write_text(
        "import json, sys\n"
        f"if sys.argv[1] == 'open':\n    print({opened!r}, end='')\n    raise SystemExit(0)\n"
        f"open({str(asked)!r}, 'w').write(json.dumps(sys.argv[2:]))\n"
        f"if not {drafted!r}:\n"
        "    print('GitHub refused (HTTP 403)', file=sys.stderr)\n    raise SystemExit(1)\n"
        f"print({drafted!r})\n",
        encoding="utf-8",
    )
    (root / "docket.toml").write_text(
        "[docket]\n"
        f'open_pull_requests_command = "python3 {forge} open"\n'
        f'open_draft_command = "python3 {forge} draft"\n',
        encoding="utf-8",
    )
    return asked


def _claim(root: Path) -> int:
    return main(["claim", "--items", str(root / "docs" / "items"), "--now", ARM_NOW, "PL-B1B1"])


def test_claim_opens_the_branch_s_pull_request_as_a_draft_once_the_claim_is_pushed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-86DN: the number exists before the item closes, so the closing commit can carry it."""
    root, git = _arm_repo(tmp_path)
    asked = _draft_forge(tmp_path, root, opened="")

    assert _claim(root) == 0

    out = capsys.readouterr().out
    assert f"claim: opened draft pull request #77 on {ARM_BRANCH}" in out
    assert json.loads(asked.read_text()) == [ARM_BRANCH, "main", "PL-B1B1: PL-B1B1"]
    assert git("ls-remote", "--heads", "origin", ARM_BRANCH).strip()


def _held_item_with(
    root: Path, git: Callable[..., str], *, status: str = "ready", added: str = "2026-08-20"
) -> None:
    """Give the held item these fields on `main` and on the branch."""
    path = root / "docs" / "items" / "PL-B1B1-held.md"
    fields = f"status: {status}\nadded: {added}\ntouches: src/shared.py\n"
    text = path.read_text(encoding="utf-8").replace("status: ready\n", fields)
    path.write_text(text, encoding="utf-8")
    git("commit", "-qam", "PL-B1B1: as it stood")
    git("push", "-q", "origin", "HEAD:main")
    git("fetch", "-q", "origin")


def test_claim_says_nothing_more_of_an_item_ready_to_start(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Every line of the brief prints only where it applies (`PL-Z5WB`)."""
    root, git = _arm_repo(tmp_path)
    _held_item_with(root, git)

    assert _claim(root) == 0

    out = capsys.readouterr().out
    assert "before you start" not in out
    assert "not read" not in out


@pytest.mark.parametrize(
    ("status", "said"),
    [("untriaged", "triage it first"), ("needs-decision", "take the design round first")],
)
def test_claim_says_what_the_item_s_status_asks_for_first(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], status: str, said: str
) -> None:
    root, git = _arm_repo(tmp_path)
    _held_item_with(root, git, status=status)

    assert _claim(root) == 0

    out = capsys.readouterr().out
    assert "claim: before you start PL-B1B1:" in out
    assert f"  {status} - {said}" in out


def test_claim_prints_the_re_confirm_reading_of_an_old_item(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, git = _arm_repo(tmp_path)
    _held_item_with(root, git, added="2026-01-01")

    assert _claim(root) == 0

    assert "RE-CONFIRM before starting" in capsys.readouterr().out


def test_claim_names_what_another_live_branch_has_done_to_the_item(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Two facts a session had to run `show` and `concurrent` for.

    One branch moved this item's status. The other works a different item and
    has changed a file that this one declares.
    """
    root, git = _arm_repo(tmp_path)
    _held_item_with(root, git)
    when = "2026-09-01T11:00:00+00:00"
    git("checkout", "-qb", "claude/triage", "origin/main")
    path = root / "docs" / "items" / "PL-B1B1-held.md"
    path.write_text(
        path.read_text(encoding="utf-8").replace("status: ready", "status: blocked"),
        encoding="utf-8",
    )
    git("commit", "-qam", "PL-B1B1: block", when=when)
    git("push", "-q", "-u", "origin", "claude/triage")
    git("checkout", "-qb", "claude/pl-c2c2-other", "origin/main")
    (root / "src").mkdir(exist_ok=True)
    (root / "src" / "shared.py").write_text("x = 1\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "PL-C2C2: work", when=when)
    git("push", "-q", "-u", "origin", "claude/pl-c2c2-other")
    git("checkout", "-q", ARM_BRANCH)

    assert _claim(root) == 0

    out = capsys.readouterr().out
    assert "STATUS HELD on claude/triage" in out
    assert "claude/pl-c2c2-other (PL-C2C2) has changed files this item declares:" in out
    assert "    src/shared.py" in out


def test_claim_opens_no_draft_where_a_pull_request_is_open_on_the_branch(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _ = _arm_repo(tmp_path)
    asked = _draft_forge(tmp_path, root, opened=f"{ARM_BRANCH} 12\n")

    assert _claim(root) == 0

    assert f"claim: pull request #12 is open on {ARM_BRANCH}" in capsys.readouterr().out
    assert not asked.exists()


def test_a_draft_the_forge_refused_is_said_with_the_step_the_session_takes_instead(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The claim is published either way, so it still exits 0, and never reads as opened."""
    root, _ = _arm_repo(tmp_path)
    _draft_forge(tmp_path, root, opened="", drafted="")

    assert _claim(root) == 0

    out = capsys.readouterr().out
    assert "claim: no draft pull request opened: GitHub refused (HTTP 403)" in out
    assert "Open it as a draft with your own GitHub tool now, before any work" in out
    assert "opened draft" not in out


def _close(root: Path) -> int:
    return main(
        [
            "set",
            "--items",
            str(root / "docs" / "items"),
            "PL-B1B1",
            "--status",
            "done",
            "--closed",
            "2026-09-01",
        ]
    )


def test_closing_an_item_writes_its_branch_s_open_pull_request_number(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """PL-86DN: `pr:` lands in the closing commit, so the first `pr-title` run passes.

    Before, the number was written by a separate `record N` after the pull
    request opened, and 116 pull requests took a red run and a second push.
    """
    root, _ = _arm_repo(tmp_path)
    _draft_forge(tmp_path, root, opened=f"claude/other 5\n{ARM_BRANCH} 1832\n")

    assert _close(root) == 0

    out = capsys.readouterr().out
    assert f"PL-B1B1: pr: 1832, the pull request open on {ARM_BRANCH}" in out
    text = (root / "docs" / "items" / "PL-B1B1-held.md").read_text(encoding="utf-8")
    assert "\npr: 1832\n" in text


def test_closing_an_item_with_no_pull_request_open_writes_no_number_and_says_so(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _ = _arm_repo(tmp_path)
    _draft_forge(tmp_path, root, opened="claude/other 5\n")

    assert _close(root) == 0

    out = capsys.readouterr().out
    assert f"`pr:` not written: no pull request is open on {ARM_BRANCH}" in out
    assert "bin/docket record N" in out
    assert "pr:" not in (root / "docs" / "items" / "PL-B1B1-held.md").read_text(encoding="utf-8")


# --- flight: pull requests waiting on the owner with no question (`PL-52SV`) --

#: A second thread's branch in the `flight` tests below, which records its question.
ASKED_BRANCH = "claude/asked-b2c3d4"


def _two_waiting_branches(tmp_path: Path) -> tuple[Path, Callable[..., str]]:
    """Two pushed branches that each wait on the owner's read, only one with its question.

    The checkout is left on `main`, as the coordinator's is, so neither answer
    can come from `HEAD`.
    """
    root, git = _arm_repo(tmp_path)
    _put(git, root, "CLAUDE.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:01:00+00:00")
    git("push", "-q", "-u", "origin", ARM_BRANCH)
    git("checkout", "-qb", ASKED_BRANCH, "main")
    _put(git, root, "AGENTS.md", "2026-09-01T12:00:00+00:00")
    _record_read(git, "needed - a rule sessions run under", "2026-09-01T12:01:00+00:00")
    _record_ask(git, ARM_DECISION, "2026-09-01T12:02:00+00:00")
    git("push", "-q", "-u", "origin", ASKED_BRANCH)
    git("checkout", "-q", "main")
    return root, git


def test_owner_ask_on_answers_for_a_branch_that_is_not_checked_out(tmp_path: Path) -> None:
    """The remote's copy is read, so the coordinator's checkout on `main` gets each answer."""
    root, _ = _two_waiting_branches(tmp_path)
    now = datetime.fromisoformat(ARM_NOW)

    unasked = arming.owner_ask_on(root, ARM_BRANCH, items_dir="docs/items", now=now)
    asked = arming.owner_ask_on(root, ASKED_BRANCH, items_dir="docs/items", now=now)
    base = arming.owner_ask_on(root, "main", items_dir="docs/items", now=now)
    gone = arming.owner_ask_on(root, "claude/never-pushed", items_dir="docs/items", now=now)

    assert unasked.unasked
    assert unasked.code == arming.NO_ASK
    assert not asked.unasked
    assert asked.sendable is not None
    assert asked.sendable.startswith("**Which view opens first?**")
    assert base.answer == arming.NOT_HELD
    assert gone.answer == arming.UNKNOWN
    assert "refs/remotes/origin/claude/never-pushed is not in this checkout" in gone.unread[0]


def test_flight_names_a_pull_request_waiting_on_the_owner_with_no_question(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The coordinator sees the gap before the thread messages the owner (`PL-52SV`).

    Both branches wait on the owner's read, and only the one with no
    `Owner-ask` record is listed. A third open pull request whose branch is not
    in the checkout is said as unread, never as "none waits".
    """
    root, _ = _two_waiting_branches(tmp_path)
    _forge(root, f'printf "{ARM_BRANCH} 41\\n{ASKED_BRANCH} 42\\nclaude/elsewhere-z9y8x7 43\\n"')

    assert main(["--items", str(root / "docs" / "items"), "--now", ARM_NOW, "flight"]) == 0

    lines = capsys.readouterr().out.splitlines()
    at = lines.index("1 pull request waits on the owner's read with no question recorded:")
    assert lines[at + 1] == f"  {ARM_BRANCH}  #41"
    assert lines[at + 2] == render.UNASKED_MEANS
    assert f"  {ASKED_BRANCH}  #42" not in lines
    unread = lines.index("Whether these open pull requests wait on the owner could not be read:")
    assert lines[unread + 1].startswith("  claude/elsewhere-z9y8x7: ")


def test_flight_says_nothing_of_the_owner_when_no_pull_request_waits(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, _ = _two_waiting_branches(tmp_path)
    _forge(root, f'printf "{ASKED_BRANCH} 42\\n"')

    assert main(["--items", str(root / "docs" / "items"), "--now", ARM_NOW, "flight"]) == 0

    out = capsys.readouterr().out
    assert "with no question recorded" not in out
    assert "could not be read:" not in out


# --- what a closing item records, read at the write and on the branch --------


def _closing_repo(root: Path) -> Path:
    """A branch that added `test_new` beside `test_old`, and the store holding `PL-0001`."""
    git = _repo_with_items(root)
    (root / "tests").mkdir()
    (root / "tests" / "test_thing.py").write_text("def test_old():\n    assert 1\n")
    git("add", "-A")
    git("commit", "-qm", "a test on main")
    git("checkout", "-q", "-b", "work")
    (root / "tests" / "test_thing.py").write_text(
        "def test_old():\n    assert 1\n\n\ndef test_new():\n    assert 2\n"
    )
    git("commit", "-qam", "PL-0001 add a test")
    return root / "items"


def _close_recording(store: Path, *recorded: str) -> int:
    closing = ("--status", "done", "--closed", "2026-08-24")
    return _run_with_git("set", "PL-0001", *closing, *recorded, "--items", str(store))


def test_closing_an_item_records_the_test_its_branch_added(tmp_path: Path) -> None:
    store = _closing_repo(tmp_path)

    assert _close_recording(store, "--tests", "tests/test_thing.py::test_new") == 0

    written = (store / "PL-0001-on-main.md").read_text()
    assert "tests: tests/test_thing.py::test_new\n" in written


def test_closing_an_item_on_a_test_its_branch_left_alone_writes_nothing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Refused at the write that names the test, where the session can still name another."""
    store = _closing_repo(tmp_path)
    before = (store / "PL-0001-on-main.md").read_text()

    assert _close_recording(store, "--tests", "tests/test_thing.py::test_old") == 1

    assert "neither added nor changed" in capsys.readouterr().out
    assert (store / "PL-0001-on-main.md").read_text() == before


def test_check_reads_what_an_item_closed_on_this_branch_records(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The same reading, for a closure written by hand or by an earlier commit."""
    store = _closing_repo(tmp_path)
    assert _close_recording(store, "--tests", "tests/test_thing.py::test_new") == 0
    path = store / "PL-0001-on-main.md"
    path.write_text(path.read_text().replace("::test_new", "::test_old"))
    capsys.readouterr()

    _run_with_git("check", "--items", str(store))

    out = capsys.readouterr().out
    assert "closes on this branch, and" in out
    assert "neither added nor changed" in out

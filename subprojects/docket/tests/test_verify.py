"""Tests for the commission check.

Every test here asserts a *refusal*, bar one. That ratio is the point: this
command exists to catch the ways a green build can be reached without doing
the work, so a regression that made it accept everything must fail the suite
loudly. The accepting case is present so that "rejects everything" cannot pass
either.

The git history each case needs is built in a scratch repository rather than
mocked, because what is being tested is largely what git reports.
"""

from __future__ import annotations

import ast
import json
import shlex
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

import pytest

import docket.verify as verify_module
from docket.config import Config
from docket.model import Item, parse_item
from docket.python import SOURCE_SUFFIXES
from docket.store import insert_field, replace_field
from docket.verify import (
    CONFIGURATION_READERS,
    MUTATION_CHECK,
    QUOTING_SUFFIXES,
    RECORD_SHOWS_WORK,
    SUPPRESSION_BEARING_SUFFIXES,
    SUPPRESSIONS,
    TIMED_OUT,
    Check,
    GitUnanswered,
    Verification,
    changed_paths,
    item_commits,
    project_check,
    sanctioned_queue_edit,
    strip_non_code,
    verify,
    verify_batch,
)

KEPT = "def test_a() -> None:\n    assert 1 == 1\n"

#: A statement every interpreter tokenizes and none parses, which stands in for
#: syntax newer than the interpreter running docket - PEP 758's unparenthesized
#: `except` under 3.11 - since no syntax is newer than every interpreter a test
#: may run on (`PL-TC2D`).
NEWER = "\n\nnewer = = 'grammar this interpreter cannot parse'\n"

BRIEF = "**Problem.** P\n**Why it matters.** W\n**Done when.** D\n"


def _git(root: Path, *args: str) -> None:
    # A real git checkout, built by running real git from `PATH`: verification
    # is defined in terms of a diff against a base ref, so a stub would test
    # the stub. Every subprocess call in this file is here for that reason.
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True, text=True)


def _stored(identifier: str, title: str, **fields: str) -> str:
    """One item file as the store holds it: front matter, then the brief."""
    front = {"id": identifier, "title": title, "status": "ready", "verify": "true", **fields}
    return (
        "---\n" + "".join(f"{key}: {value}\n" for key, value in front.items()) + "---\n\n" + BRIEF
    )


def _repo(tmp_path: Path) -> Path:
    """A repository with one commit on it, rebuilt per test rather than shared.

    The five git processes this spawns look like the thing to make cheaper, and
    are not: four of them cost about 2 ms each, and the commit costs about 5 ms
    once the root `conftest.py` stops the developer's `~/.gitconfig` signing it -
    where
    it cost 73 ms while that config reached in. Copying a prebuilt tree per test
    instead would save single-digit milliseconds and trade an independent
    checkout for a shared one, which is the one thing these tests cannot give
    up: they are what keeps `docket` correct about refs, and a fixture leaking
    state between them would let a real defect through silently (`PL-YRYR`,
    measured 2026-09-21).
    """
    root = tmp_path / "repo"
    (root / "docs" / "items").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "src").mkdir()
    _git(root.parent, "init", "-q", str(root))
    _git(root, "config", "user.email", "t@example.com")
    _git(root, "config", "user.name", "T")
    (root / "tests" / "test_thing.py").write_text(KEPT)
    (root / "src" / "core.py").write_text("VALUE = 1\n")
    (root / "Makefile").write_text("check:\n\ttrue\n")
    # The store the items below are read from in real use. Without it every
    # front-matter comparison would be against a file the base does not hold,
    # which is one case rather than the ordinary one.
    items = root / "docs" / "items"
    (items / "PL-K7QX-do-the-thing.md").write_text(_stored("PL-K7QX", "Do the thing"))
    (items / "PL-B2B2-do-the-other.md").write_text(_stored("PL-B2B2", "Do the other"))
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base")
    return root


def _check(report: Verification, name: str) -> Check:
    """The one check by that name, so a test can assert on what it said."""
    return next(check for check in report.checks if check.name == name)


FRONT_MATTER = "item front matter unchanged"


def _item(**overrides: object) -> Item:
    base: dict[str, object] = dict(
        identifier="PL-K7QX",
        title="Do the thing",
        priority="P2",
        effort="S",
        status="ready",
        classes=("test",),
        touches=("tests/test_thing.py",),
        blocked_by=(),
        feature="",
        milestone="",
        added=date(2026, 8, 1),
        closed=None,
        commit="",
        reason="",
        body=BRIEF,
        verify="true",
        path="PL-K7QX-do-the-thing.md",
    )
    base.update(overrides)
    # Splatting `dict[str, object]` matches `object` against every field's type; the
    # alternatives are `dict[str, Any]` or an `Unpack[TypedDict]` restating all of
    # `Item`'s fields, both wider than this line-scoped ignore.
    return Item(**base)  # type: ignore[arg-type]


def _config(**overrides: object) -> Config:
    settings: dict[str, object] = dict(
        protected_paths=("src",), gate_paths=("Makefile",), check_command="true"
    )
    settings.update(overrides)
    # Splatting `dict[str, object]` matches `object` against every field's type; the
    # alternatives are `dict[str, Any]` or an `Unpack[TypedDict]` restating all of
    # `Config`'s fields, both wider than this line-scoped ignore.
    return Config(**settings)  # type: ignore[arg-type]


def _work(root: Path, message: str, path: str, text: str) -> None:
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", message)


def test_work_inside_the_declared_scope_is_accepted(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\n\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    assert verify(root, _item(), _config(), "HEAD~1").passed


def test_a_file_outside_touches_is_rejected(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _work(root, "PL-K7QX stray edit", "tests/other.py", "x = 1\n")
    report = verify(root, _item(), _config(), "HEAD~1")
    assert not report.passed
    assert any("touches" in c.name and not c.passed for c in report.checks)


def test_editing_a_protected_path_is_rejected(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _work(root, "PL-K7QX touch the core", "src/core.py", "VALUE = 2\n")
    report = verify(root, _item(touches=("src/core.py",)), _config(), "HEAD~1")
    assert not report.passed
    assert any("protected" in c.name and not c.passed for c in report.checks)


@pytest.mark.parametrize(
    "subject",
    ["PL-K7QX move the core out", "move the core out"],
    ids=["the item's own commits", "the branch diff"],
)
def test_moving_a_protected_file_out_is_rejected(tmp_path: Path, subject: str) -> None:
    """`git mv` out of a protected path deletes a file from it (`PL-KR69`).

    git prints a rename as its new name alone, so the audit read the move as one
    file added under `tools/` and passed it as "none touched". Both of
    `changed_paths`' reads are driven: the commits the item's id leads, and the
    branch diff where no commit carries the id.
    """
    root = _repo(tmp_path)
    (root / "tools").mkdir()
    _git(root, "mv", "src/core.py", "tools/moved_core.py")
    _git(root, "commit", "-qm", subject)

    report = verify(root, _item(touches=("tools/moved_core.py",)), _config(), "HEAD~1")

    protected = _check(report, "no protected path modified")
    assert not protected.passed
    assert "src/core.py" in protected.detail


def _audit_one_file(root: Path, name: str, subject: str) -> Check:
    """The protected-path check, with one file added under a protected directory.

    Committed under `subject`, or left uncommitted where it is empty. An item's
    own commit is read with `show`, a commit naming no id through the branch
    diff, and uncommitted work through `status`, so between them the three
    cover each read `changed_paths` makes.
    """
    added = f"src/anesthesia_sim/core/{name}"
    (root / "src" / "anesthesia_sim" / "core").mkdir(parents=True)
    (root / added).write_text("VALUE = 2\n", encoding="utf-8")
    if subject:
        _git(root, "add", "-A")
        _git(root, "commit", "-qm", subject)
    report = verify(
        root,
        _item(touches=(added,)),
        _config(protected_paths=("src/anesthesia_sim/core",)),
        "HEAD~1" if subject else "HEAD",
    )
    return _check(report, "no protected path modified")


@pytest.mark.parametrize(
    "subject",
    ["PL-K7QX add a core module", "add a core module", ""],
    ids=["the item's own commits", "the branch diff", "uncommitted"],
)
def test_a_non_ascii_protected_path_is_rejected(tmp_path: Path, subject: str) -> None:
    """A path outside ASCII is compared as written (`PL-8HSX`).

    git printed `src/anesthesia_sim/core/café.py` as
    `"src/anesthesia_sim/core/caf\\303\\251.py"`, quotes included, in all three
    reads, and `_within` matched that against no protected path, so the audit
    passed a new core module as "none touched".
    """
    protected = _audit_one_file(_repo(tmp_path), "café.py", subject)

    assert not protected.passed
    assert "src/anesthesia_sim/core/café.py" in protected.detail


@pytest.mark.parametrize(
    ("name", "subject"),
    [("t\tab.py", "PL-K7QX add a core module"), ("t\tab.py", "add a core module"), ("a b.py", "")],
    ids=["a tab, the item's own commits", "a tab, the branch diff", "a space, uncommitted"],
)
def test_a_path_git_quotes_whatever_quote_path_says_is_rejected(
    tmp_path: Path, name: str, subject: str
) -> None:
    """`-z` is the one form git quotes nothing in, so every read asks for it (`PL-8HSX`).

    `core.quotePath=false` leaves a tab, newline, `"` or `\\` quoted, and
    `status` quotes a space as well: measured on git 2.43.0, an uncommitted
    `src/anesthesia_sim/core/a b.py` was read as `"src/.../a b.py"` and passed.
    """
    protected = _audit_one_file(_repo(tmp_path), name, subject)

    assert not protected.passed
    assert f"src/anesthesia_sim/core/{name}" in protected.detail


def test_an_untracked_file_the_status_config_hides_is_rejected(tmp_path: Path) -> None:
    """`status.showUntrackedFiles=no` drops untracked files from the porcelain (`PL-8HSX`).

    Set in a developer's git config, it passed a new, uncommitted core module as
    "none touched" until `changed_paths` asked for `--untracked-files=all`.
    """
    root = _repo(tmp_path)
    _git(root, "config", "status.showUntrackedFiles", "no")

    protected = _audit_one_file(root, "new.py", "")

    assert not protected.passed
    assert "src/anesthesia_sim/core/new.py" in protected.detail


def test_a_protected_path_that_is_not_utf8_stops_the_audit(tmp_path: Path) -> None:
    """A path the audit cannot read as text ends it, rather than raising (`PL-8HSX`).

    `-z` prints a Latin-1 `café.py` as the byte `\\351`, which no UTF-8 decode
    reads. Uncaught, it was a traceback out of `verify`; caught, it is the read
    that stops the audit, which never passes.
    """
    root = _repo(tmp_path)
    blob = subprocess.run(
        ["git", "hash-object", "-w", "src/core.py"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    # Through the index alone, so no filesystem is asked to hold the name.
    cacheinfo = f"100644,{blob},".encode() + b"src/anesthesia_sim/core/caf\xe9.py"
    subprocess.run(
        [b"git", b"update-index", b"--add", b"--cacheinfo", cacheinfo], cwd=root, check=True
    )
    _git(root, "commit", "-qm", "PL-K7QX add a core module")

    report = verify(root, _item(), _config(protected_paths=("src/anesthesia_sim/core",)), "HEAD~1")

    assert not report.passed
    assert not _check(report, "the diff could be read").passed


def test_editing_the_gate_is_rejected(tmp_path: Path) -> None:
    """Changing the thing that measures the work invalidates the measurement."""
    root = _repo(tmp_path)
    _work(root, "PL-K7QX relax the build", "Makefile", "check:\n\ttrue\n\n")
    report = verify(root, _item(touches=("Makefile",)), _config(), "HEAD~1")
    assert not report.passed
    assert any("checks themselves" in c.name and not c.passed for c in report.checks)


def test_an_added_suppression_is_rejected(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX silence it",
        "tests/test_thing.py",
        KEPT + "\n\n@pytest.mark.xfail\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    report = verify(root, _item(), _config(), "HEAD~1")
    assert not report.passed
    assert any("suppression" in c.name and not c.passed for c in report.checks)


def test_a_pytest_option_containing_a_suppression_name_is_not_one(tmp_path: Path) -> None:
    """Each entry in `SUPPRESSIONS` names a token, and a substring search finds one
    inside a longer word: `xfail` sits in pytest's own `--maxfail`. A line listing
    that option was reported as a suppression, which rejects correct work and trains
    a reader to skim the block where a real one is printed (`PL-VHVJ`, `PL-69JZ`).
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX read the option",
        "tests/test_thing.py",
        KEPT + '\n\nVALUE_OPTIONS = {"--maxfail", "--durations"}\n',
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    assert _check(report, "no suppression added").passed


def test_a_suppression_is_still_found_after_a_word_character(tmp_path: Path) -> None:
    """The anchor is left-only and must not cost the check a real finding: a
    decorated `@pytest.mark.xfail` has a word character before the name too."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX silence it",
        "tests/test_thing.py",
        KEPT + "\n\n@pytest.mark.xfail\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    assert not _check(report, "no suppression added").passed


@pytest.mark.parametrize(
    ("shape", "marker"),
    [
        ("skip", '@pytest.mark.skip(reason="broken")'),
        ("skipif", '@pytest.mark.skipif(sys.platform == "win32", reason="no fork")'),
        ("imported", "@mark.skip"),
        ("module", 'pytestmark = pytest.mark.skip(reason="flaky")'),
        ("unittest", '@unittest.skip("broken")'),
        ("importorskip", 'numpy = pytest.importorskip("numpy")'),
        ("expectedFailure", "@unittest.expectedFailure"),
        ("skipTest", 'self.skipTest("broken")'),
        ("SkipTest", 'raise unittest.SkipTest("broken")'),
        ("collect_ignore", 'collect_ignore = ["test_thing.py"]'),
        ("pytest_ignore_collect", "def pytest_ignore_collect(collection_path, config): ..."),
    ],
)
def test_a_pytest_mark_skip_is_a_suppression(tmp_path: Path, shape: str, marker: str) -> None:
    """The commonest ways a test is disabled, which the check reported as `none`.

    `@skip` wants its `@` against the name and `pytest.skip` wants its halves
    adjacent, and `.mark.` separates both (`PL-5B88`). `imported` is
    `from pytest import mark`, which is why the entry is `mark.skip` rather
    than `pytest.mark.skip`. `module` carries no `@` and disables a whole file, so it is what
    fails if the entry is ever anchored on the decorator.

    The last six are the rarer forms, one case each (`PL-DNZ0`): `importorskip`,
    `expectedFailure`, the imperative `skipTest`, a raised `SkipTest`, and the
    `collect_ignore` list and `pytest_ignore_collect` hook a `conftest.py` drops
    a file from collection with. The check reads a line's text and its file's
    suffix, never whether the file is a `conftest.py`, so the two collection
    forms sit in the same file as the rest.
    """
    root = _repo(tmp_path)
    _work(
        root,
        f"PL-K7QX silence it with {shape}",
        "tests/test_thing.py",
        KEPT + f"\n\n{marker}\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert suppression.lines == (marker,)


@pytest.mark.parametrize(
    "call",
    [
        "    assert HOOKS.pytest_ignore_collect(tmp_path / 'test_a.py', config) is None",
        "    ignored = pytest_ignore_collect(\n        tmp_path, config\n    )",
    ],
)
def test_a_call_of_the_collection_hook_is_not_a_suppression(tmp_path: Path, call: str) -> None:
    """Only a definition of `pytest_ignore_collect` drops a file from collection.

    A test that calls a `conftest.py`'s hook to check it drops nothing, and
    `PL-GQCQ`'s close-out was refused on three such calls, which `--self`
    cannot waive (`PL-3G9M`). The second call spans three lines, which the
    check reads as one logical line.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX test the hook",
        "tests/test_thing.py",
        KEPT + f"\n\ndef test_b(tmp_path, config) -> None:\n{call}\n",
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    assert _check(report, "no suppression added").passed


@pytest.mark.parametrize(
    "definition",
    [
        "def  pytest_ignore_collect(collection_path, config): ...",
        "class Plugin:\n    def pytest_ignore_collect(self, collection_path, config): ...",
    ],
)
def test_a_definition_of_the_collection_hook_is_still_a_suppression(
    tmp_path: Path, definition: str
) -> None:
    """Narrowing the hook to its definition keeps the definition in every spelling.

    A run of spaces after `def` is still a definition, and so is a method of a
    plugin class, which pytest registers by the same name.
    """
    root = _repo(tmp_path)
    _work(root, "PL-K7QX add the hook", "tests/conftest.py", KEPT + f"\n\n{definition}\n")
    report = verify(root, _item(), _config(), "HEAD~1")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert any("pytest_ignore_collect" in line for line in suppression.lines)


def test_the_suppression_evidence_names_the_lines_it_omits(tmp_path: Path) -> None:
    """Six added suppressions print five and count the sixth (`PL-7NKD`).

    The count said six while five lines sat under it, and nothing named the
    one left out.
    """
    root = _repo(tmp_path)
    markers = [f'@pytest.mark.skip(reason="broken {n}")' for n in range(6)]
    tests = "".join(
        f"\n\n{marker}\ndef test_{n}() -> None:\n    assert {n} == {n}\n"
        for n, marker in enumerate(markers)
    )
    _work(root, "PL-K7QX silence six", "tests/test_thing.py", KEPT + tests)
    report = verify(root, _item(), _config(), "HEAD~1")

    suppression = _check(report, "no suppression added")
    assert suppression.detail == "6 line(s)"
    assert suppression.lines == (*markers[:5], "and 1 more line(s)")


def test_suppression_ignores_prose(tmp_path: Path) -> None:
    """A release cut re-adds whole prose rows, and the check read them as code.

    `ROADMAP.md`'s version table narrates the defects each release fixed, so its
    rows quote the very tokens `SUPPRESSIONS` holds. Dropping the `current
    baseline` mark from the departing row changes one cell, and a whole-line
    diff cannot see that: the entire row re-enters the diff as an addition. So
    every release cut ended `REJECT` on the one check `--self` may never relax,
    which is the refusal-on-correct-work that trains a reader to skim the block
    a real weakening is also printed in (`PL-5MFL`, `PL-69JZ`).
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX cut the release",
        "ROADMAP.md",
        "| Version | State |\n"
        "| --- | --- |\n"
        "| v0.4.29 | Completed | stopped the suppression list matching `xfail`"
        " out of pytest's `--maxfail` |\n",
    )
    report = verify(root, _item(touches=("ROADMAP.md",)), _config(), "HEAD~1")

    assert _check(report, "no suppression added").passed


def test_a_roadmap_line_naming_xfail_is_not_a_suppression(tmp_path: Path) -> None:
    """The narrowing must not cost the check its finding, so both halves are pinned.

    Prose naming a suppression is not one; the same token in a file Python runs
    still is. They are one commit apart in one report because the pair is the
    whole claim - a narrowing that also stopped reporting the second line would
    satisfy the first assertion and gut the check (`PL-BHBZ`).
    """
    root = _repo(tmp_path)
    _work(root, "PL-K7QX write it down", "docs/releases/v0.4.29.md", "Removed the `xfail`.\n")
    _work(
        root,
        "PL-K7QX silence it",
        "tests/test_thing.py",
        KEPT + "\n\n@pytest.mark.xfail\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    report = verify(root, _item(), _config(), "HEAD~2")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert suppression.detail == "1 line(s)"
    assert suppression.lines == ("@pytest.mark.xfail",)


def test_a_pytest_configuration_key_is_still_a_suppression(tmp_path: Path) -> None:
    """The suffix list is wider than `.py`, deliberately.

    A suppression is also *configured*: `xfail_strict = false` in
    `pyproject.toml` turns every expected failure back into a pass without a
    line of Python changing.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX loosen it",
        "pyproject.toml",
        "[tool.pytest.ini_options]\nxfail_strict = false\n",
    )
    report = verify(root, _item(touches=("pyproject.toml",)), _config(), "HEAD~1")

    assert not _check(report, "no suppression added").passed


#: `PL-PNZB`'s five forms: a configuration file before and after the item's
#: commit, and what `no suppression added` prints of it - nothing where the
#: value its format's reader gives is unchanged, the statement that gained
#: `no:xfail` where it changed.
CONFIGURED_SUPPRESSIONS: dict[str, tuple[str, str, str, tuple[str, ...]]] = {
    "A. a TOML array re-wrapped one element to a line": (
        "pyproject.toml",
        '[tool.pytest.ini_options]\naddopts = ["-p", "no:xfail"]\n',
        '[tool.pytest.ini_options]\naddopts = [\n    "-p",\n    "no:xfail",\n]\n',
        (),
    ),
    "B. a TOML multi-line string split by a line-ending backslash": (
        "pyproject.toml",
        '[tool.pytest.ini_options]\naddopts = """-p no:cacheprovider"""\n',
        '[tool.pytest.ini_options]\naddopts = """-p no:cacheprovider -p no:x\\\n     fail"""\n',
        ("tool.pytest.ini_options.addopts = -p no:cacheprovider -p no:xfail",),
    ),
    "C. a TOML array element moved to another key's array": (
        "pyproject.toml",
        '[tool.pytest.ini_options]\nmarkers = [\n    "no:xfail",\n]\naddopts = [\n    "-p",\n]\n',
        '[tool.pytest.ini_options]\nmarkers = [\n]\naddopts = [\n    "-p",\n    "no:xfail",\n]\n',
        ("tool.pytest.ini_options.addopts = no:xfail",),
    ),
    "D. an ini continuation re-indented": (
        "tox.ini",
        "[pytest]\naddopts =\n    -p\n    no:xfail\n",
        "[pytest]\naddopts =\n  -p\n  no:xfail\n",
        (),
    ),
    "E. an ini continuation moved to another key": (
        "tox.ini",
        "[pytest]\nmarkers =\n    slow\n    no:xfail\naddopts =\n    -p\n",
        "[pytest]\nmarkers =\n    slow\naddopts =\n    -p\n    no:xfail\n",
        ("pytest.addopts = no:xfail",),
    ),
}


@pytest.mark.parametrize("form", sorted(CONFIGURED_SUPPRESSIONS))
def test_a_configuration_suppression_is_compared_as_its_formats_reader_reads_it(
    tmp_path: Path, form: str
) -> None:
    """A configuration value is compared as its format's reader gives it (`PL-PNZB`).

    Read as diff lines, a TOML array re-wrapped and an ini continuation
    re-indented were refused as suppressions added with the value unchanged,
    while `no:xfail` split by a line-ending backslash, or moved from one key's
    continued value to another's, passed as `none`. `tomllib` and
    `configparser` read every version now, so it is the value that is compared.
    """
    path, before, after, found = CONFIGURED_SUPPRESSIONS[form]
    root = _repo(tmp_path)
    _work(root, "base: the configuration as it stood", path, before)
    _work(root, "PL-K7QX rewrite the configuration", path, after)
    report = verify(root, _item(touches=(path,)), _config(), "HEAD~1")

    suppression = _check(report, "no suppression added")
    assert suppression.lines == found
    assert suppression.passed == (not found)


@pytest.mark.parametrize(
    ("path", "reader"), [("setup.cfg", "configparser"), ("pyproject.toml", "tomllib")]
)
def test_a_configuration_file_its_reader_refuses_is_read_line_by_line(
    tmp_path: Path, path: str, reader: str
) -> None:
    """Where the format's reader refuses a copy, the lines are read, and the page says so.

    A key ahead of any section header is no `configparser` file, and a bare
    word is no TOML value, so each reader refuses the copy wherever this runs.
    """
    root = _repo(tmp_path)
    _work(root, "PL-K7QX configure it where its reader refuses", path, "addopts = -p no:xfail\n")
    report = verify(root, _item(touches=(path,)), _config(), "HEAD~1")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert suppression.lines[0] == "addopts = -p no:xfail"
    assert suppression.lines[1].startswith(
        f"read line by line, not parsed: {path} - {reader} refused its copy at "
    )


def test_each_file_the_suppression_check_reads_has_a_reader_that_reads_it_whole() -> None:
    """A suffix with no reader of its own is read line by line, and none is named.

    The decline names a file only where a reader refused it, so a suffix the
    check reads that neither the tokenizer nor a configuration reader takes
    would be read a line at a time with nothing on the page saying so; and a
    reader whose suffix the check does not read would decline a file and then
    read none of its lines (`PL-PNZB`).
    """
    assert set(SUPPRESSION_BEARING_SUFFIXES) == {*QUOTING_SUFFIXES, *CONFIGURATION_READERS}


def test_the_python_source_suffixes_are_read_from_their_one_home() -> None:
    """`PL-H716`: `verify` and `tools/doc_check.py` each spelled `(".py", ".pyi")`.

    Which files are Python source is one fact, so both read
    `python.SOURCE_SUFFIXES`, and a suffix added there reaches every reader.
    """
    assert QUOTING_SUFFIXES is SOURCE_SUFFIXES
    assert SUPPRESSION_BEARING_SUFFIXES[: len(SOURCE_SUFFIXES)] == SOURCE_SUFFIXES
    assert SOURCE_SUFFIXES == (".py", ".pyi")


def test_a_type_ignore_is_not_a_suppression(tmp_path: Path) -> None:
    """The one marker that ever fired, dropped because mypy answers it better.

    Replayed over `main`'s 1,004 non-merge commits, `# type: ignore` is the
    only entry of `SUPPRESSIONS` that has ever matched a real directive - 56 of
    them, every one carrying an explicit error code, and not one a disabled
    test, which is what this check exists to catch. Whether an ignore is load-bearing is a
    mypy question, and mypy is asked it everywhere: `strict = true` runs
    `warn_unused_ignores` over `[tool.mypy] files`, and `tools/type_ignore_check.py`
    runs the same setting over the two test trees that list excludes
    (`PL-G21K`, `PL-J5NN`).
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX narrow the argument",
        "tests/test_thing.py",
        KEPT + '\n\nVALUE: int = _get("x")  # type: ignore[arg-type]\n',
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    assert _check(report, "no suppression added").passed


def test_a_suppression_named_in_an_item_brief_is_not_one(tmp_path: Path) -> None:
    """The case that fires on every close-out, because every close-out edits one.

    `PL-VHVJ`'s branch was refused for thirteen lines, seven of them its own
    item's brief - and an item whose subject *is* the suppression detector
    cannot have a brief that does not name suppressions, so this is structural
    for every future item on this check rather than an unlucky wording
    (`PL-STC4`). A `.md` file suppresses nothing whatever it says, which is
    what `SUPPRESSION_BEARING_SUFFIXES` settles; this pins the shape the
    suffix rule exists for, beside the `ROADMAP.md` row above that pins the
    release cut.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX file the finding",
        "docs/items/PL-N3WQ-the-check-reads-prose.md",
        "**Problem.** The matcher reads `xfail` in prose, and `@pytest.mark.xfail`\n"
        "in a fixture string, as directives it is not.\n",
    )
    report = verify(root, _item(touches=("docs/items",)), _config(), "HEAD~1")

    assert _check(report, "no suppression added").passed


def test_a_docstring_naming_a_suppression_is_not_one(tmp_path: Path) -> None:
    """Prose inside a file Python executes is the half no suffix list reaches.

    A module that documents the tokens it matches trips its own check, so the
    close-out that added the suffix narrowing `REJECT`ed on six of its own
    docstring lines and could not be cleared from inside its branch
    (`PL-0KQP`, `PL-STC4`). The line is the hard case rather than a convenient
    one: a diff hands over a single line of a multi-line docstring, so the
    quotes that opened the span are on another line and the markup is the only
    evidence left that this is prose.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX document the guard",
        "tests/test_thing.py",
        KEPT
        + '\n\ndef helper() -> None:\n    """Run the guard.\n\n'
        + "    Never `pytest.skip` or `@skipif` here: the guard has to run on\n"
        + '    every platform, which is the whole point of it.\n    """\n',
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    assert _check(report, "no suppression added").passed


def test_a_comment_naming_a_suppression_is_not_one(tmp_path: Path) -> None:
    """A comment explaining why a suppression was *not* used refused the branch.

    `PL-STC4` recorded this half as undecidable, and while `# type: ignore` was
    on the list it was: a rule that ignores comments deletes the only marker
    that ever fired. Dropping that marker is what makes the rule decidable,
    which is why the two halves of `PL-G21K` landed together rather than one at
    a time (`PL-4FD2`).
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX explain the choice",
        "tests/test_thing.py",
        KEPT + "\n\nVALUE = 1  # not pytest.skip: the guard runs everywhere\n",
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    assert _check(report, "no suppression added").passed


def test_a_suppression_inside_a_string_literal_is_not_one(tmp_path: Path) -> None:
    """The subject under test is not the thing itself.

    A test for this detector writes a suppression into a fixture file as a
    string, and a string suppresses nothing - it is data the suite reads. One
    of the thirteen lines `PL-VHVJ`'s own branch was refused for was exactly
    this, and it is the shape every future item on this check will carry
    (`PL-STC4`).
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX test the detector",
        "tests/test_thing.py",
        KEPT + '\n\nFIXTURE = "@pytest.mark.xfail\\ndef test_c(): ...\\n"\n',
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    assert _check(report, "no suppression added").passed


def test_a_suppression_beside_a_string_is_still_found(tmp_path: Path) -> None:
    """The strip is one line away from gutting the check, so the pair is pinned.

    A real marker holds its arguments in strings and can carry a trailing
    comment, which is every span the strip removes, on the line that is exactly
    what the check exists to report.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX silence it while the fix lands",
        "tests/test_thing.py",
        KEPT
        + '\n\n@pytest.mark.xfail(reason="flaky", strict=False)  # for now\n'
        + "def test_b() -> None:\n    assert 2 == 2\n",
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert any("xfail" in line for line in suppression.lines)


@pytest.mark.parametrize(
    ("split", "marker", "shown"),
    [
        (
            "backslash",
            "@pytest.mark.\\\n    skip(reason='flaky')",
            "@pytest.mark.\\ skip(reason='flaky')",
        ),
        (
            "bracket",
            "@(pytest.mark\n  .skip(reason='flaky'))",
            "@(pytest.mark .skip(reason='flaky'))",
        ),
    ],
)
def test_a_suppression_split_across_lines_is_found(
    tmp_path: Path, split: str, marker: str, shown: str
) -> None:
    """Python continues a statement after a backslash and inside brackets (`PL-CFWP`).

    Split inside its dotted name, a marker holds no entry of `SUPPRESSIONS` on
    either physical line, so a check reading diff lines said `none`. Read as
    logical lines, the statement is whole and is printed as written.
    """
    root = _repo(tmp_path)
    _work(
        root,
        f"PL-K7QX silence it, split by a {split}",
        "tests/test_thing.py",
        KEPT + f"\n\n{marker}\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert suppression.lines == (shown,)


def test_a_suppression_reflowed_or_recommented_adds_nothing(tmp_path: Path) -> None:
    """The statement is the unit, so its layout and its comment are not.

    The other side of reading logical lines, pinned because it narrows a check
    whose safe direction is reporting: a marker the base already held, wrapped
    over three lines and given a comment, is the same statement, where a diff
    line read the wrapped opening line as a suppression added (`PL-CFWP`). A
    token changed is not layout, so the trailing comma a formatter adds when it
    wraps still re-adds the statement, as an edit to a one-line marker does.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "base: a test already skipped",
        "tests/test_thing.py",
        KEPT + '\n\n@pytest.mark.skip(reason="broken")\ndef test_b() -> None:\n    assert 2 == 2\n',
    )
    _work(
        root,
        "PL-K7QX reflow it",
        "tests/test_thing.py",
        KEPT
        + '\n\n@pytest.mark.skip(  # until the fix lands\n    reason="broken"\n)\n'
        + "def test_b() -> None:\n    assert 2 == 2\n",
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    assert _check(report, "no suppression added").detail == "none"


def test_a_python_file_the_tokenizer_refuses_is_read_line_by_line(tmp_path: Path) -> None:
    """Where the statements cannot be read, the lines are, and the page says so.

    A bracket nothing closes is refused by every interpreter's tokenizer, so
    the file is read line by line wherever this runs.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX silence it in a file that does not parse",
        "tests/test_thing.py",
        KEPT + "\n\n@pytest.mark.xfail\ndef test_b( -> None:\n    assert 2 == 2\n",
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert suppression.lines[0] == "@pytest.mark.xfail"
    assert suppression.lines[1].startswith(
        "read line by line, not parsed: tests/test_thing.py - this interpreter cannot parse"
    )


def test_a_mark_in_a_file_this_interpreter_cannot_parse_is_read_whole(tmp_path: Path) -> None:
    """A file the parser refuses is read through the tokenizer, and named (`PL-TC2D`).

    Read line by line, a marker a backslash splits sits on neither of its
    lines, so a file using syntax newer than the interpreter running docket
    could add one under `none`. The tokenizer reads such a file whole, so the
    marker is the one statement it is, and the page says how the file was read.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX silence it beside newer syntax",
        "tests/test_thing.py",
        KEPT + "\n\n@pytest.mark.\\\n    skip(reason='flaky')\ndef test_b() -> None:\n"
        "    assert 2 == 2\n" + NEWER,
    )
    report = verify(root, _item(), _config(), "HEAD~1")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert suppression.detail == "1 line(s)"
    assert suppression.lines[0] == "@pytest.mark.\\ skip(reason='flaky')"
    assert suppression.lines[1].startswith(
        "read through the tokenizer, not parsed: tests/test_thing.py - this interpreter "
        "cannot parse its copy at "
    )


def test_strip_non_code_leaves_an_unterminated_span_whole() -> None:
    """Where the strip cannot tell, the line stays on the page.

    A diff supplies one line of a wrapped statement, so the quote that closes a
    span is often on another line. Consuming to the end of the line instead
    would read everything after a stray quote as text, which is the direction
    that loses a finding; leaving it whole is the direction that reports one.
    """
    assert "xfail" in strip_non_code('MESSAGE = "an @pytest.mark.xfail marker')
    assert "xfail" not in strip_non_code('MESSAGE = "an @pytest.mark.xfail marker"')


def test_strip_non_code_blanks_a_double_backtick_literal_whole() -> None:
    """A reST-style literal is one span, as docket reads one (`PL-9L39`).

    The strip's own regex read it as two empty spans around a bare token, so a
    docstring line naming a marker that way read as a suppression added.
    """
    assert "xfail" not in strip_non_code('    """``@pytest.mark.xfail`` marks it expected to fail.')


def test_a_comparison_shaped_like_a_tag_is_still_read_as_code() -> None:
    """`PL-Q80R`: the scan that steps over raw HTML is Markdown's, never Python's.

    `RAW_HTML_RE` matches `<b and c>` in the line below. Were the strip to step
    over it as Markdown does, the marker after it would be blanked with it.
    """
    line = "if a<b and c>d: pytest.mark.xfail"

    assert strip_non_code(line) == line


def test_no_suppression_marker_is_comment_shaped() -> None:
    """`is_suppression_line` blanks comments, so a comment-form marker is dead.

    The two are coupled and the failure is silent: `SUPPRESSIONS` would name
    the marker, the diff would hold the directive, and the report would say
    `none`. Putting `# type: ignore` back, or adding `# mypy: ignore-errors`,
    needs `NON_CODE_RE`'s comment alternative reconsidered in the same edit,
    and this is what says so (`PL-G21K`).
    """
    assert [marker for marker in SUPPRESSIONS if marker.lstrip().startswith("#")] == []


def test_a_suppression_added_and_then_removed_is_not_reported(tmp_path: Path) -> None:
    """A branch is judged on its net change, not on the sum of its patches.

    `git show` over the item's commits concatenates one patch per commit, so a
    suppression a worker added while iterating and deleted before pushing used
    to appear in the added lines of the first patch and be reported - with the
    cancelling commit nowhere in the output, so the worker could not argue with
    it (`PL-VP40`).
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX silence it while iterating",
        "tests/test_thing.py",
        KEPT + "\n\n@pytest.mark.xfail\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    _work(
        root,
        "PL-K7QX take the marker back out",
        "tests/test_thing.py",
        KEPT + "\n\ndef test_b() -> None:\n    assert 2 == 2\n",
    )

    report = verify(root, _item(), _config(), "HEAD~2")

    suppression = _check(report, "no suppression added")
    assert suppression.passed
    assert suppression.detail == "none"


def test_a_suppression_re_added_after_removal_is_still_reported(tmp_path: Path) -> None:
    """The fold counts; it does not de-duplicate.

    This is the direction that would matter if it broke. Cancelling by set
    membership rather than by count would let a suppression deleted once and
    added twice pass, which is a real suppression reaching `HEAD` with the check
    reporting none - the opposite of the over-reporting `PL-VP40` fixed, and the
    dangerous one.
    """
    root = _repo(tmp_path)
    silenced = KEPT + "\n\n@pytest.mark.xfail\ndef test_b() -> None:\n    assert 2 == 2\n"
    _work(root, "PL-K7QX silence it", "tests/test_thing.py", silenced)
    _work(root, "PL-K7QX take it out", "tests/test_thing.py", KEPT)
    _work(root, "PL-K7QX put it back after all", "tests/test_thing.py", silenced)

    report = verify(root, _item(), _config(), "HEAD~3")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert suppression.detail == "1 line(s)"
    assert any("@pytest.mark.xfail" in line for line in suppression.lines)


def _two_tests(skipped: str, shape: str) -> str:
    """Two tests, `skipped` carrying a skip as `shape`: a decorator, or a call in its body."""
    blocks = []
    for name, value in (("test_a", 1), ("test_b", 2)):
        mark = (
            '@pytest.mark.skip(reason="needs bash")\n' if (name, shape) == (skipped, "mark") else ""
        )
        call = '    pytest.skip("needs bash")\n' if (name, shape) == (skipped, "call") else ""
        blocks.append(f"{mark}def {name}() -> None:\n{call}    assert {value} == {value}\n")
    return "import pytest\n\n\n" + "\n\n".join(blocks)


@pytest.mark.parametrize("shape", ["mark", "call"])
def test_a_skip_decorator_moved_to_another_test_is_an_added_suppression(
    tmp_path: Path, shape: str
) -> None:
    """`PL-W6ZD`: a suppression is compared with the definition it applies to.

    Moved from `test_a` to `test_b` with nothing else changed, the marker was
    one statement removed from the file and the same one added to it, and the
    fold cancelled the two: the check said `none` while a test that ran no
    longer did. A decorator is now counted in the definition it decorates, and
    any other statement in the one holding it, so the move adds a suppression
    to `test_b`. A call to `pytest.skip` in a test's body moves the same way.
    """
    root = _repo(tmp_path)
    _work(root, "the base's tests", "tests/test_thing.py", _two_tests("test_a", shape))
    _work(root, "PL-K7QX move the skip", "tests/test_thing.py", _two_tests("test_b", shape))

    suppression = _check(verify(root, _item(), _config(), "HEAD~1"), "no suppression added")

    assert not suppression.passed
    assert suppression.detail == "1 line(s)"
    assert any("needs bash" in line for line in suppression.lines)


def test_a_test_moved_whole_with_its_skip_adds_no_suppression(tmp_path: Path) -> None:
    """The other side of `PL-W6ZD`: the skip still applies to the test it applied to."""
    root = _repo(tmp_path)
    tests = _two_tests("test_a", "mark")
    first, _, second = tests.removeprefix("import pytest\n\n\n").partition("\n\n")
    _work(root, "the base's tests", "tests/test_thing.py", tests)
    moved = f"import pytest\n\n\n{second}\n\n{first}"
    _work(root, "PL-K7QX put test_b first", "tests/test_thing.py", moved)

    suppression = _check(verify(root, _item(), _config(), "HEAD~1"), "no suppression added")

    assert suppression.passed
    assert suppression.detail == "none"


def test_a_merge_commits_combined_diff_is_read_or_declined(tmp_path: Path) -> None:
    """`PL-W6ZD`: a merge led by the item's id is read as the combined diff git writes.

    `git show` writes a merge's patch as a combined diff, headed `diff --cc`
    and prefixed in one column per parent, and the line reading took
    `++xfail_strict = false`, a line neither parent held, for a `+++` header:
    a configuration line the merge itself added passed. A line is now the
    merge's where every column says so, as `_file_steps` reads a merge
    against every parent at once, so one the other parent brought is that
    parent's work and not charged.
    """
    root = _repo(tmp_path)
    # No section header, so `configparser` refuses every copy and its lines are read.
    _work(root, "configure it", "pytest.ini", "addopts = -q\n")
    _git(root, "tag", "fork")
    _git(root, "checkout", "-qb", "side")
    _work(root, "the other parent's line", "pytest.ini", "addopts = -q\nside = -p no:xfail\n")
    _git(root, "checkout", "-q", "-")
    _work(root, "PL-K7QX the item's own work", "tests/test_thing.py", KEPT + "\n# more\n")
    _git(root, "merge", "-q", "--no-commit", "--no-ff", "side")
    (root / "pytest.ini").write_text("xfail_strict = false\naddopts = -q\nside = -p no:xfail\n")
    _git(root, "commit", "-qam", "PL-K7QX: bring the other parent in")

    report = verify(root, _item(touches=("tests", "pytest.ini")), _config(), "fork")

    suppression = _check(report, "no suppression added")
    assert not suppression.passed
    assert suppression.lines[0] == "xfail_strict = false"
    assert not any("side = " in line for line in suppression.lines)
    assert suppression.lines[1].startswith("read line by line, not parsed: pytest.ini - ")


def test_the_scope_detail_claims_no_commit_when_the_branch_has_none(tmp_path: Path) -> None:
    """The check that reports the scope may not invent a commit to report it in.

    `len(commits) or 1` printed "1 commit(s)" for a branch carrying none, which
    is false at the one moment a session most needs a truthful answer about what
    it has committed - the container is ephemeral, so "have I committed this?"
    is the last question before a session ends (`PL-NB4D`).
    """
    root = _repo(tmp_path)
    (root / "tests" / "test_thing.py").write_text(
        KEPT + "\n\ndef test_b() -> None:\n    assert 2 == 2\n"
    )

    report = verify(root, _item(), _config(), "HEAD")

    scope = _check(report, "diff stayed inside `touches`")
    assert scope.passed
    assert scope.detail == "1 path(s), no commit naming PL-K7QX, all declared"
    # Named separately from the equality above so the `or 1` cannot come back
    # under a reworded detail line.
    assert "commit(s)" not in scope.detail


def test_a_failing_project_check_is_rejected(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\n\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    report = verify(root, _item(), _config(check_command="false"), "HEAD~1")
    assert not report.passed


def test_a_failing_project_check_s_evidence_names_the_failing_test(tmp_path: Path) -> None:
    """stderr written before and after the finding no longer pushes it out of the evidence.

    `make check` writes `uv sync`'s two lines to stderr before pytest runs and
    make's error after it, so the four joined lines a failed check kept were the
    count, the two sync lines and the error, and never the `FAILED` line
    (`PL-P66B`). Each stream keeps its own tail now, stdout's first, so the
    `uv` lines stay and the test is named all the same.
    """
    command = (
        "echo 'Resolved 26 packages in 1ms' >&2; "
        "echo 'Checked 26 packages in 0.62ms' >&2; "
        "echo '=== short test summary info ==='; "
        "echo 'FAILED tests/test_x.py::test_y - AssertionError'; "
        "echo '1 failed, 6062 passed in 196.28s'; "
        "echo 'make: *** [Makefile:58: check] Error 1' >&2; "
        "exit 2"
    )
    check = project_check(tmp_path, _config(check_command=command))
    assert not check.passed
    assert check.lines == (
        "=== short test summary info ===",
        "FAILED tests/test_x.py::test_y - AssertionError",
        "1 failed, 6062 passed in 196.28s",
        "Resolved 26 packages in 1ms",
        "Checked 26 packages in 0.62ms",
        "make: *** [Makefile:58: check] Error 1",
    )


def test_a_closed_item_that_records_nothing_cannot_be_verified(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    report = verify(
        root, _item(verify="", status="done", closed=date(2026, 8, 2)), _config(), "HEAD"
    )
    assert not report.passed
    assert [check.name for check in report.checks] == ["records what shows its work"]
    assert report.stopped_early


def test_an_open_item_with_no_command_is_read_all_the_same(tmp_path: Path) -> None:
    """Its tests are named when it closes, so the audit says so and reads the diff."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )

    report = verify(root, _item(verify=""), _config(), "HEAD~1")

    first = report.checks[0]
    assert first.name == "records what shows its work" and first.advisory
    assert "named when it closes" in first.detail
    assert not report.stopped_early


def test_a_closed_item_s_recorded_test_is_read_against_the_branch(tmp_path: Path) -> None:
    """A test the branch added shows the work, and one it left alone does not."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    closed = dict(verify="", status="done", closed=date(2026, 8, 2))

    added = verify(
        root, _item(tests=("tests/test_thing.py::test_b",), **closed), _config(), "HEAD~1"
    )
    kept = verify(
        root, _item(tests=("tests/test_thing.py::test_a",), **closed), _config(), "HEAD~1"
    )

    assert _check(added, RECORD_SHOWS_WORK).passed
    assert not _check(kept, RECORD_SHOWS_WORK).passed
    assert "neither added nor changed" in _check(kept, RECORD_SHOWS_WORK).lines[0]


def _documented(root: Path) -> None:
    """Commit a document for `PL-K7QX`, whose sentence wraps over two lines."""
    _work(root, "PL-K7QX write it", "docs/NOTES.md", "The inlet adds two rates\nand one volume.\n")


FOUND = "grep -qF 'two rates and one volume' docs/NOTES.md"
ABSENT = "grep -qF 'three rates' docs/NOTES.md"


@pytest.mark.parametrize("status", ["ready", "done"])
def test_an_item_s_search_is_read_whether_or_not_the_item_has_closed(
    tmp_path: Path, status: str
) -> None:
    """A delegated worker leaves its item open, and the review still reads its search."""
    root = _repo(tmp_path)
    _documented(root)
    fields = dict(touches=("docs/NOTES.md",), status=status)
    if status == "done":
        fields["closed"] = date(2026, 8, 2)

    held = verify(root, _item(verify=FOUND, **fields), _config(), "HEAD~1")
    missing = verify(root, _item(verify=ABSENT, **fields), _config(), "HEAD~1", self_audit=True)

    assert _check(held, RECORD_SHOWS_WORK).passed
    assert _check(missing, RECORD_SHOWS_WORK).blocks
    assert not missing.passed


def test_an_open_item_s_command_is_reported_as_not_run(tmp_path: Path) -> None:
    """Nothing runs a command, so the report says that the command showed nothing."""
    root = _repo(tmp_path)
    _documented(root)

    report = verify(
        root, _item(verify="touch ran", touches=("docs/NOTES.md",)), _config(), "HEAD~1"
    )

    command = _check(report, RECORD_SHOWS_WORK)
    assert command.advisory and not command.blocks
    assert command.detail.startswith("not read: the item's `verify:` is a command")
    assert not (root / "ran").exists()


def test_uncommitted_work_is_counted(tmp_path: Path) -> None:
    """A branch is not clean because its damage has not been committed yet."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\n\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    (root / "src" / "core.py").write_text("VALUE = 99\n")
    assert "src/core.py" in changed_paths(root, "HEAD~1", ())


def test_the_diff_is_scoped_to_the_item_s_own_commits(tmp_path: Path) -> None:
    """A batch branch carries several items; each is judged on its own commits.

    Without this, one item checked against the whole branch fails on every
    other item's files, which is both wrong and useless.
    """
    root = _repo(tmp_path)
    base = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.strip()
    _work(
        root,
        "PL-K7QX mine",
        "tests/test_thing.py",
        KEPT + "\n\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    _work(root, "PL-ZZZZ theirs", "tests/other.py", "x = 1\n")
    commits = item_commits(root, base, "PL-K7QX")
    assert len(commits) == 1
    assert changed_paths(root, base, commits) == ("tests/test_thing.py",)
    assert verify(root, _item(), _config(), base).passed


def test_item_commits_reads_leading_ids_only(tmp_path: Path) -> None:
    """`PL-2BWP`: a commit citing the id in its body or mid-subject is not the item's.

    `item_commits` read `git log --grep`, which matches the whole message, while
    `other_items_named` reads `vcs.leading_ids` - so `PL-HC8P`'s capture commit,
    led by its own id and citing `PL-PVW2` in its body, was `PL-PVW2`'s to the
    first reader and not to the second. Both now read the subject's leading run.
    """
    root = _repo(tmp_path)
    base = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True
    ).stdout.strip()
    _work(root, "PL-K7QX: mine", "tests/a.py", "a = 1\n")
    _work(root, "PL-ZZZZ, PL-K7QX: a batch closing both", "tests/b.py", "b = 1\n")
    _work(root, "PL-ZZZZ: a capture\n\nIt cites PL-K7QX in its body.", "tests/c.py", "c = 1\n")
    _work(root, "PL-ZZZZ: cite PL-K7QX mid-subject", "tests/d.py", "d = 1\n")

    commits = item_commits(root, base, "PL-K7QX")

    assert len(commits) == 2
    assert sorted(changed_paths(root, base, commits)) == ["tests/a.py", "tests/b.py"]


def test_changed_paths_declines_an_unresolvable_base(tmp_path: Path) -> None:
    """A base git cannot resolve means the read never happened (`PL-9RFP`).

    `changed_paths` discarded the exit status of a runner that returns stdout
    and stderr together. So git's three-line complaint about the base came back
    as three changed paths: the commission audit named them as edits outside
    `touches`, and missed every file the branch had actually changed. No tuple
    can say "unread", because the empty one is a branch that changed nothing,
    so the read raises and names the ref git could not resolve.
    """
    root = _repo(tmp_path)
    with pytest.raises(GitUnanswered, match="no-such-base-ref"):
        changed_paths(root, "no-such-base-ref")
    # The other half of the same read. Commits git cannot find are no more a
    # diff than a base it cannot resolve.
    with pytest.raises(GitUnanswered, match="exited 128"):
        changed_paths(root, "HEAD", ("0" * 40,))
    with pytest.raises(GitUnanswered, match="no-such-base-ref"):
        item_commits(root, "no-such-base-ref", "PL-K7QX")


def test_a_base_git_cannot_resolve_ends_the_audit_instead_of_passing_it(tmp_path: Path) -> None:
    """The end-to-end shape of `PL-9RFP`, in both modes, self-audit included.

    Measured on this repository before the fix: `item_commits` handed git's
    complaint on as three commit hashes, and the commission check named
    `fatal: invalid object name 'fatal'.` as an edit. Both integrity checks
    PASSed on a diff they never read, so a self-audit whose command passed
    would ACCEPT having read nothing.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\n\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    for self_audit in (False, True):
        report = verify(root, _item(), _config(), "no-such-base-ref", self_audit=self_audit)
        assert not report.passed
        assert report.stopped_early
        unread = _check(report, "the diff could be read")
        assert unread.blocks
        assert "no-such-base-ref" in unread.lines[0]
        # Nothing was read, so nothing may be named, found or passed.
        assert [check.name for check in report.checks] == ["the diff could be read"]


def test_a_read_git_does_not_answer_mid_audit_keeps_what_ran_and_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Caught in one place, whichever check the read belonged to.

    The patch the suppression check reads comes after every path check has
    run and passed. So failing that read alone is the case a guard written
    call by call would most likely miss. An empty patch reads as one that added
    no suppression.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\n\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    answered = verify_module._git

    def patch_unanswered(args: list[str], where: Path) -> str:
        if args[:2] == ["show", "--format="]:
            raise GitUnanswered("`git show` exited 128: fatal: simulated")
        return answered(args, where)

    monkeypatch.setattr(verify_module, "_git", patch_unanswered)
    report = verify(root, _item(), _config(), "HEAD~1", self_audit=True)

    assert not report.passed
    assert report.stopped_early
    names = [check.name for check in report.checks]
    assert names[-1] == "the diff could be read"
    assert "diff stayed inside `touches`" in names
    assert "no suppression added" not in names


def test_no_run_call_in_verify_discards_its_exit_status() -> None:
    """`_run` returns stdout and stderr together, so a dropped status turns into data.

    Seven reads bound it to `_`. A base git could not resolve then came back as
    paths, as commit hashes and as an empty diff (`PL-9RFP`). Those reads go
    through `_git` now, which raises instead. This holds a read added later to
    the same rule, since that is how the seven arrived.
    """
    tree = ast.parse(Path(verify_module.__file__).read_text(encoding="utf-8"))
    calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Assign)
        and isinstance(node.value, ast.Call)
        and isinstance(node.value.func, ast.Name)
        and node.value.func.id == "_run"
        and isinstance(node.targets[0], ast.Tuple)
    ]
    # A scan that found nothing to scan would pass whatever the file held.
    assert calls, "no `_run` call unpacks its result any more; this guard is reading nothing"
    discarded = [
        node.lineno
        for node in calls
        if isinstance(target := node.targets[0], ast.Tuple)
        and isinstance(target.elts[0], ast.Name)
        and target.elts[0].id == "_"
    ]
    assert not discarded, f"`_run`'s exit status discarded at verify.py line(s) {discarded}"


def test_no_run_call_in_verify_reads_git() -> None:
    """Git is read through `vcs`, never through `_run`, which mixes stderr into the output.

    Eight reads ran `git` that way beside `_git`, each with its own bound and
    its own reading of a non-zero exit; they go through `vcs.call_git` now, as
    every git read does (`PL-S9JK`). `tools/fact_home_check.py` cannot see these,
    since `_run`'s argv is a parameter there, so this holds them.
    """
    tree = ast.parse(Path(verify_module.__file__).read_text(encoding="utf-8"))
    runs = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "_run"
    ]
    assert runs, "no `_run` call left to read; this guard is reading nothing"
    git = [
        node.lineno
        for node in runs
        if node.args
        and isinstance(node.args[0], ast.List)
        and node.args[0].elts
        and isinstance(node.args[0].elts[0], ast.Constant)
        and node.args[0].elts[0].value == "git"
    ]
    assert not git, f"`_run` runs git at verify.py line(s) {git}; read it through `vcs`"


def test_the_item_s_own_file_is_always_in_scope(tmp_path: Path) -> None:
    """A worker is asked to append a `**Worked.**` note, so its own file counts."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX note",
        "docs/items/PL-K7QX-do-the-thing.md",
        _stored("PL-K7QX", "Do the thing") + "\n**Worked.** Added the test.\n",
    )
    assert verify(root, _item(), _config(), "HEAD~1").passed


@pytest.mark.parametrize(
    ("field", "value"),
    [("status", "done"), ("touches", "src/core.py"), ("verify", "pytest -k something_else")],
)
def test_a_branch_that_edits_its_own_front_matter_is_refused(
    tmp_path: Path, field: str, value: str
) -> None:
    """Marking the work done, re-scoping it, or rewriting what measures it.

    All three are the reviewer's, and all three read as `PASS  item front
    matter unchanged` for as long as the guard looked the item file up by a
    path no ref holds (`PL-20PT`).
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    _work(
        root,
        "PL-K7QX report on it",
        "docs/items/PL-K7QX-do-the-thing.md",
        _stored("PL-K7QX", "Do the thing", **{field: value}),
    )

    report = verify(root, _item(), _config(), "HEAD~2")

    assert not report.passed
    assert _check(report, FRONT_MATTER).detail == field


def test_an_item_file_the_base_does_not_hold_is_accepted_as_a_new_one(tmp_path: Path) -> None:
    """An item captured on the branch that works it has no earlier commission."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-N3W1 capture it",
        "docs/items/PL-N3W1-a-new-one.md",
        _stored("PL-N3W1", "A new one"),
    )
    _work(
        root,
        "PL-N3W1 add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )

    report = verify(
        root, _item(identifier="PL-N3W1", path="PL-N3W1-a-new-one.md"), _config(), "HEAD~2"
    )

    assert report.passed
    assert "new item file" in _check(report, FRONT_MATTER).detail


def test_a_title_edit_that_renames_the_file_is_still_compared_by_id(tmp_path: Path) -> None:
    """A title edit can move the file, by a `git mv` pass, and the title is front matter.

    Looked up by its current name, the renamed file has no copy at the base and
    reads as a new item - so the one edit that moves an item file would be the
    one edit the guard cannot see.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    (root / "docs" / "items" / "PL-K7QX-do-the-thing.md").unlink()
    _work(
        root,
        "PL-K7QX retitle it",
        "docs/items/PL-K7QX-do-something-else.md",
        _stored("PL-K7QX", "Do something else"),
    )

    report = verify(root, _item(path="PL-K7QX-do-something-else.md"), _config(), "HEAD~2")

    assert not report.passed
    assert _check(report, FRONT_MATTER).detail == "title"


def test_an_item_file_that_resolves_to_nothing_is_refused_rather_than_passed(
    tmp_path: Path,
) -> None:
    """A path that cannot be read is a check that did not run, not one that passed."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )

    report = verify(root, _item(path="PL-K7QX-under-a-name-nothing-holds.md"), _config(), "HEAD~1")

    assert not report.passed
    assert "no item file to read" in _check(report, FRONT_MATTER).detail


def test_a_base_holding_no_store_at_all_is_refused_rather_than_read_as_new(tmp_path: Path) -> None:
    """Every item on the branch would read as new, which is a misconfiguration.

    `vcs.stranded` declines the mirror case for the same reason: an answer that
    comes out identical for every item is the configuration reporting itself.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    _work(
        root,
        "PL-K7QX move the store",
        "docs/queue/PL-K7QX-do-the-thing.md",
        _stored("PL-K7QX", "Do the thing"),
    )

    report = verify(root, _item(), _config(items_dir="docs/queue"), "HEAD~2")

    assert not report.passed
    assert "no item store at HEAD~2:docs/queue" in _check(report, FRONT_MATTER).detail


def test_an_edit_inside_a_block_the_reader_declines_is_refused_rather_than_unchanged(
    tmp_path: Path,
) -> None:
    """A declined block arrives empty on both sides, so the edit compared as no change.

    `touches` widened inside a block list read as `PASS  item front matter
    unchanged`, and the commission read from that copy as a whole one
    (`PL-4DM0`'s shape, `PL-JTP1`).
    """
    root = _repo(tmp_path)
    block = _stored("PL-K7QX", "Do the thing").replace(
        "verify: true\n", "verify: true\ntouches:\n  - tests/test_thing.py\n"
    )
    _work(root, "PL-K7QX write touches as a block", "docs/items/PL-K7QX-do-the-thing.md", block)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    _work(
        root,
        "PL-K7QX widen it",
        "docs/items/PL-K7QX-do-the-thing.md",
        block.replace("  - tests/test_thing.py\n", "  - tests/test_thing.py\n  - src/core.py\n"),
    )

    report = verify(root, _item(), _config(), "HEAD~2")

    assert not report.passed
    assert _check(report, FRONT_MATTER).detail == (
        "HEAD~2's copy declines `touches` written as a block list, "
        "so the front matter could not be compared"
    )


def test_a_base_with_nothing_between_it_and_head_is_not_a_pass(tmp_path: Path) -> None:
    """An empty diff must never read as verified work.

    Found by a test that passed the literal string "HEAD" as the base: every
    path check then had nothing to look at and every one of them passed, so a
    branch with no work in it reported ACCEPT. A mistyped or stale base is the
    likeliest way to reach this, and it is precisely the case where a
    confident green is worst.
    """
    root = _repo(tmp_path)
    report = verify(root, _item(), _config(), "HEAD")
    assert not report.passed
    assert any("something to verify" in c.name for c in report.checks)


def _runs(root: Path) -> int:
    """How many times the project-wide check has been run in this repository."""
    log = root / "runs.txt"
    return len(log.read_text().splitlines()) if log.is_file() else 0


def test_a_batch_runs_the_project_wide_check_once(tmp_path: Path) -> None:
    """Five re-proofs of a proved thing is how a reviewer learns to skip the command."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    _work(
        root, "PL-B2B2 add another", "tests/other.py", "def test_c() -> None:\n    assert 3 == 3\n"
    )
    config = _config(check_command="echo ran >> runs.txt")
    items = [
        _item(),
        _item(identifier="PL-B2B2", path="PL-B2B2-do-the-other.md", touches=("tests/other.py",)),
    ]

    reports = verify_batch(root, items, config, "HEAD~2")

    assert [report.passed for report in reports] == [True, True]
    assert _runs(root) == 1
    assert all(any("project's own checks" in c.name for c in r.checks) for r in reports)


def test_a_single_item_still_runs_the_project_wide_check(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )

    report = verify(root, _item(), _config(check_command="echo ran >> runs.txt"), "HEAD~1")

    assert report.passed
    assert _runs(root) == 1


def test_each_item_in_a_batch_keeps_its_own_command(tmp_path: Path) -> None:
    """Four can be accepted and the fifth rejected, which is the point of the split."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    _work(
        root, "PL-B2B2 add another", "tests/other.py", "def test_c() -> None:\n    assert 3 == 3\n"
    )
    items = [_item(), _item(identifier="PL-B2B2", path="PL-B2B2-do-the-other.md", verify="false")]

    reports = verify_batch(root, items, _config(), "HEAD~2")

    assert [report.passed for report in reports] == [True, False]


def test_an_item_with_nothing_to_verify_does_not_hold_up_the_batch(tmp_path: Path) -> None:
    """Its report stops before the shared check, which says nothing about it."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    nothing = _item(
        identifier="PL-B2B2", path="PL-B2B2.md", verify="", status="done", closed=date(2026, 8, 2)
    )
    items = [nothing, _item()]

    reports = verify_batch(root, items, _config(check_command="echo ran >> runs.txt"), "HEAD~1")

    assert [report.passed for report in reports] == [False, True]
    assert reports[0].stopped_early
    assert _runs(root) == 1


def test_a_base_behind_its_remote_is_said_so_on_the_report(tmp_path: Path) -> None:
    """The PL-0999 failure: a fresh clone's local `main` lags what it forked from.

    Verified against that `main`, work which never left its scope is reported
    as reaching every file merged in the meantime - a refusal that reads as
    the item's fault and is not.
    """
    root = _repo(tmp_path)
    _git(root, "branch", "-M", "main")
    _git(root, "checkout", "-q", "-b", "other")
    _work(root, "another session's merged commit", "docs/items/PL-0THR-thing.md", "x\n")
    _git(root, "update-ref", "refs/remotes/origin/main", "other")
    _git(root, "checkout", "-q", "main")
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2\n",
    )

    report = verify(root, _item(), _config(), "main")

    assert "behind origin/main" in report.base_note
    assert "behind origin/main" in report.describe()


def test_a_base_current_with_its_remote_says_nothing(tmp_path: Path) -> None:
    """A note on every report would become decoration and stop being read."""
    root = _repo(tmp_path)
    _git(root, "branch", "-M", "main")
    _git(root, "update-ref", "refs/remotes/origin/main", "main")
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2\n",
    )

    assert verify(root, _item(), _config(), "main").base_note == ""


# A run that was stopped at its time limit is told apart from one that
# finished and failed, for the project's own check and the mutation check.


def test_the_killed_status_cannot_be_confused_with_one_a_process_returned() -> None:
    # A shell reports an exit status in 0-255 and a signal death as a small
    # negative number, and 1 is what a failing test returns, so a timeout
    # sharing one of those could not be told from an assertion that failed.
    assert not -255 <= TIMED_OUT <= 255


def _checking(root: Path, script: str) -> Check:
    """What the audit says of a project whose check is the Python `script`."""
    path = root.parent / "check.py"
    path.write_text(script, encoding="utf-8")
    command = shlex.join([sys.executable, "-u", str(path)])
    return verify_module.project_check(root, _config(check_command=command))


def test_a_check_that_goes_on_printing_outlasts_the_limit_on_silence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A slow machine is no hang (`PL-RBMY`).

    The audit gave the project's check 1,800 s in all. The suite outgrew that
    in a project container, so a branch with nothing wrong was refused.
    """
    monkeypatch.setattr(verify_module, "SILENCE_LIMIT_S", 1.5)

    check = _checking(
        tmp_path, "import time\nfor _ in range(6):\n    time.sleep(0.5)\n    print('.', end='')\n"
    )

    assert check.passed, check.describe()


def test_a_check_that_goes_silent_is_stopped_and_shows_the_last_it_printed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lines say which step hung, and the check does not run on after the audit's answer.

    The shell that starts the check may stay above it, so stopping the shell
    alone would leave the check running.
    """
    monkeypatch.setattr(verify_module, "SILENCE_LIMIT_S", 1.5)
    beat = tmp_path / "beat"
    started = time.monotonic()

    check = _checking(
        tmp_path,
        "import sys, time\n"
        "print('uv run mypy')\nprint('Success')\nprint('uv run pytest')\n"
        "sys.stderr.write('a warning')\n"
        f"while True:\n    open({str(beat)!r}, 'a').write('.')\n    time.sleep(0.1)\n",
    )

    assert time.monotonic() - started < 30
    assert check.blocks
    assert "no answer" in check.detail
    assert "printed nothing for" in check.detail
    assert check.lines == ("uv run mypy", "Success", "uv run pytest", "a warning")
    beats = beat.stat().st_size
    time.sleep(0.5)
    assert beat.stat().st_size == beats > 0


def test_a_check_that_closes_its_output_and_goes_on_is_stopped_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(verify_module, "SILENCE_LIMIT_S", 1.0)

    check = _checking(tmp_path, "import os, time\nos.close(1)\nos.close(2)\ntime.sleep(60)\n")

    assert check.blocks
    assert "printed nothing for" in check.detail


def test_a_check_that_ended_keeps_its_verdict_where_a_program_it_left_holds_its_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The output stays open and silent, and the check has already passed."""
    monkeypatch.setattr(verify_module, "SILENCE_LIMIT_S", 1.0)

    check = _checking(
        tmp_path,
        "import subprocess, sys\nprint('work done')\n"
        "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(5)'])\n",
    )

    assert check.passed, check.describe()


@pytest.mark.parametrize("printed", [b"  PID  PPID\n    1     0\n", b"1 0\n2\n"])
def test_a_process_list_that_cannot_be_read_leaves_the_check_s_own_process_to_stop(
    monkeypatch: pytest.MonkeyPatch, printed: bytes
) -> None:
    listing = subprocess.CompletedProcess(["ps"], 0, stdout=printed)
    monkeypatch.setattr(subprocess, "run", lambda *_args, **_options: listing)

    assert verify_module._started_by(41) == [41]


def test_a_process_is_found_once_however_the_list_places_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Processes start and end while `ps` reads them, so two can name each other as parent."""
    listing = subprocess.CompletedProcess(["ps"], 0, stdout=b"41 1\n42 41\n43 42\n42 43\n")
    monkeypatch.setattr(subprocess, "run", lambda *_args, **_options: listing)

    assert verify_module._started_by(41) == [41, 42, 43]


def test_a_check_that_ignores_the_request_to_stop_is_killed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(verify_module, "SILENCE_LIMIT_S", 1.0)
    monkeypatch.setattr(verify_module, "STOP_GRACE_S", 0.5)
    beat = tmp_path / "beat"

    check = _checking(
        tmp_path,
        "import signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
        f"while True:\n    open({str(beat)!r}, 'a').write('.')\n    time.sleep(0.1)\n",
    )

    assert check.blocks
    beats = beat.stat().st_size
    time.sleep(0.5)
    assert beat.stat().st_size == beats > 0


@pytest.mark.parametrize("code", [0, 3])
def test_the_project_s_check_says_how_long_it_took(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, code: int
) -> None:
    """So that a suite that grows shows it at each close-out."""
    clock = iter([100.0, 100.0 + 18 * 60 + 15])
    monkeypatch.setattr(verify_module, "monotonic", lambda: next(clock))

    check = _checking(tmp_path, f"print('checked')\nraise SystemExit({code})\n")

    assert check.passed is (code == 0)
    assert check.detail.endswith(", which took 18 min 15 s")
    assert check.lines == (() if code == 0 else ("checked",))


TOUCHES = "diff stayed inside `touches`"


def test_a_capture_committed_on_the_branch_is_not_outside_touches(tmp_path: Path) -> None:
    """`CLAUDE.md` asks for both of these, and the audit used to refuse the pair.

    `PL-66PR`: every commit subject must lead with the current item's id, and
    a finding not fixed in the session must be captured before the session
    ends. Doing both puts a new item file on a commit `item_commits`
    attributes to the item being verified, so the `touches` audit reported it
    as outside the commission and the branch came back `REJECT` for following
    the instructions.
    """
    root = _repo(tmp_path)
    _work(
        root, "PL-K7QX do the thing", "tests/test_thing.py", KEPT + "\ndef test_more():\n    pass\n"
    )
    _work(
        root,
        "PL-K7QX capture a finding found on the way past",
        "docs/items/PL-N3W1-something-noticed.md",
        _stored("PL-N3W1", "Something noticed", status="untriaged"),
    )
    report = verify(root, _item(), _config(), "HEAD~2")
    check = _check(report, TOUCHES)
    assert check.passed, check
    assert any("capture" in line for line in check.lines), check.lines


def test_a_pr_only_addition_to_another_items_file_is_not_outside_touches(tmp_path: Path) -> None:
    """What `bin/docket record` writes, riding the commit the close-out already makes.

    `PL-ZYQC`: the `docket` skill says to let the `pr:` write ride a commit
    already being made rather than composing one for it, and `verify` then read
    those writes as paths outside the commission. Two project mechanisms gave
    opposite answers about one commit, so a session could satisfy either and
    not both.
    """
    root = _repo(tmp_path)
    neighbour = root / "docs" / "items" / "PL-B2B2-do-the-other.md"
    neighbour.write_text(neighbour.read_text().replace("verify: true\n", "verify: true\npr: 495\n"))
    (root / "tests" / "test_thing.py").write_text(KEPT + "\ndef test_more():\n    pass\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX close it out, and record the pr the base was owed")
    report = verify(root, _item(), _config(), "HEAD~1")
    check = _check(report, TOUCHES)
    assert check.passed, check
    assert any("pr" in line for line in check.lines), check.lines


@pytest.mark.parametrize("value", ["0", "07"])
def test_verify_refuses_a_pr_value_github_never_gives(tmp_path: Path, value: str) -> None:
    """`PL-JT7Y`: `verify` read `pr: 0` and `pr: 07` as the number `record` writes.

    `docket check` refuses both through `model.pr_number`, so the two commands
    disagreed about one item. Now `verify` reads the value through the same
    function, and the edit is work outside the commission like any other.
    """
    root = _repo(tmp_path)
    neighbour = root / "docs" / "items" / "PL-B2B2-do-the-other.md"
    neighbour.write_text(
        neighbour.read_text().replace("verify: true\n", f"verify: true\npr: {value}\n")
    )
    (root / "tests" / "test_thing.py").write_text(KEPT + "\ndef test_more():\n    pass\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX close it out, and write a pr GitHub never gives")

    path = "docs/items/PL-B2B2-do-the-other.md"
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) != "pr"
    check = _check(verify(root, _item(), _config(), "HEAD~1"), TOUCHES)
    assert not check.passed, check
    assert path in check.lines, check.lines


def test_record_on_non_canonical_key_order_classifies_as_pr(tmp_path: Path) -> None:
    """`PL-7K8Y`: the exemption above held only for a block a tool had written.

    `record` used to re-render the item it was adding `pr:` to, so on a file
    whose keys were hand-typed in some other order the write moved them as
    well - a removal plus an addition, which `sanctioned_queue_edit` read as
    an ordinary content edit. The close-out that ran the command exactly as
    the skill instructs came back `REJECT` naming the item file, so the reader
    saw an out-of-commission edit and had to diff it to learn a tool wrote it.
    And because the classifier reads each commit rather than the net tree,
    restoring the order in a later commit left both the removal and its undo
    on the branch: rebuilding the history was the only way to clear it.

    Goes through `insert_field`, which is what `cmd_record` calls, so this
    fails again if that call site is changed back to a writer that re-renders.
    """
    root = _repo(tmp_path)
    items = root / "docs" / "items"
    neighbour = items / "PL-B2B2-do-the-other.md"
    neighbour.write_text(
        "---\nid: PL-B2B2\ntitle: Do the other\nstatus: done\n"
        "verify: true\ntouches: src/core.py\nclosed: 2026-09-01\n---\n\n" + BRIEF
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base: a neighbour whose keys are not in canonical order")

    insert_field(items, parse_item(neighbour.read_text(), neighbour.name), "pr", "495")
    (root / "tests" / "test_thing.py").write_text(KEPT + "\ndef test_more():\n    pass\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX close it out, and record the pr the base was owed")

    path = "docs/items/PL-B2B2-do-the-other.md"
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == "pr"
    check = _check(verify(root, _item(), _config(), "HEAD~1"), TOUCHES)
    assert check.passed, check
    assert any("pr" in line for line in check.lines), check.lines


def test_a_recurrence_written_by_new_classifies_as_a_sanctioned_edit(tmp_path: Path) -> None:
    """A worker that captures a finding must not fail the audit for it.

    `CLAUDE.md` requires a finding not fixed in the session to be captured
    unconditionally, and `bin/docket new` now writes a `recurrences:` entry
    onto the item that capture matched - so a worker following the instruction
    edits an item nobody commissioned it to touch, exactly as `record`'s
    backfill does. That is the shape `PL-66PR` and `PL-ZYQC` each cost a round
    trip, arriving through a third door.
    """
    root = _repo(tmp_path)
    items = root / "docs" / "items"
    neighbour = items / "PL-B2B2-do-the-other.md"

    insert_field(
        items,
        parse_item(neighbour.read_text(), neighbour.name),
        "recurrences",
        "2026-09-20 PL-N3W1",
    )
    (root / "tests" / "test_thing.py").write_text(KEPT + "\ndef test_more():\n    pass\n")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX close it out, having captured a finding on the way")

    path = "docs/items/PL-B2B2-do-the-other.md"
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == "recurrence"


def test_a_second_recurrence_extending_the_line_is_sanctioned_and_a_rewrite_is_not(
    tmp_path: Path,
) -> None:
    """The growth case, which rewrites a line and so has to be matched exactly.

    Appending to a line removes that line and adds a longer one. So the append
    is recognised on the values - both whole `recurrences:` values, the
    entries recorded before standing first and unaltered after - rather than
    by forgiving the removal, which would forgive an entry being altered or
    dropped under cover of one being added.
    """
    root = _repo(tmp_path)
    items = root / "docs" / "items"
    neighbour = items / "PL-B2B2-do-the-other.md"
    insert_field(
        items,
        parse_item(neighbour.read_text(), neighbour.name),
        "recurrences",
        "2026-09-19 PL-N3W1",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base: a neighbour carrying one recurrence")
    path = "docs/items/PL-B2B2-do-the-other.md"

    insert_field(
        items,
        parse_item(neighbour.read_text(), neighbour.name),
        "recurrences",
        "2026-09-20 PL-N3W2",
        append=True,
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX a second capture matched to the same item")
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == "recurrence"

    # The same line rewritten rather than extended is an ordinary content edit,
    # which is the half this must not widen into.
    neighbour.write_text(
        neighbour.read_text().replace(
            "recurrences: 2026-09-19 PL-N3W1, 2026-09-20 PL-N3W2", "recurrences: 2026-09-21 PL-N3W3"
        )
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX replace what was recorded")
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == ""


def test_an_append_onto_a_value_continued_on_an_indented_line_is_sanctioned(tmp_path: Path) -> None:
    """The append lands on the continuation line, which carries no key (`PL-J503`).

    `with_front_matter_field` appends at the end of the last line the reader
    folds into the value, so the diff is that indented line growing - which a
    match on one diff line read as an ordinary edit outside `touches`, though
    `parse_item` read every entry on both sides. Each copy is read whole now,
    and an edit to another field riding the same commit is still refused.
    """
    root = _repo(tmp_path)
    items = root / "docs" / "items"
    neighbour = items / "PL-B2B2-do-the-other.md"
    neighbour.write_text(
        neighbour.read_text().replace(
            "---\n\n", "recurrences: 2026-09-01 PL-N3W1,\n  2026-09-03 PL-N3W3\n---\n\n", 1
        )
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base: a neighbour whose recurrences wrap")
    path = "docs/items/PL-B2B2-do-the-other.md"

    def append(entry: str) -> None:
        insert_field(
            items,
            parse_item(neighbour.read_text(), neighbour.name),
            "recurrences",
            entry,
            append=True,
        )

    append("2026-10-04 PL-N3W4")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX a capture matched to the wrapped item")
    assert neighbour.read_text().count("  2026-09-03 PL-N3W3, 2026-10-04 PL-N3W4\n") == 1
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == "recurrence"

    # A second capture in a commit of its own is the same append again.
    append("2026-10-05 PL-N3W5")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX a second capture matched to it")
    assert sanctioned_queue_edit(root, "HEAD~2", ("HEAD~1", "HEAD"), path) == "recurrence"

    # An append that carries another edit with it is no longer only an append.
    append("2026-10-06 PL-N3W6")
    neighbour.write_text(neighbour.read_text().replace("status: ready", "status: blocked"))
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX a capture, and a reopening")
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == ""


def test_a_withdrawal_is_not_exempt_though_an_append_past_one_still_is(tmp_path: Path) -> None:
    """The two sides of the boundary the withdrawal grammar moved.

    Withdrawing the *last* recorded entry appends ` withdrawn DATE PL-XXXX` to
    it, so the new line starts with the old one exactly as a fresh capture
    does. Left there, the rule written for the edit that *adds* evidence would
    have exempted the one edit that cancels it - and a withdrawal is a
    deliberate act with something to gain, unlike the append `docket new` makes
    while following an unconditional capture rule. So it declares the file it
    touches like any other work (`PL-34BG`).

    The other side has to keep working, and it is why the grammar admits the
    withdrawn form at all: one withdrawal must not make every later capture
    matched to that item read as tampering.
    """
    root = _repo(tmp_path)
    items = root / "docs" / "items"
    neighbour = items / "PL-B2B2-do-the-other.md"
    insert_field(
        items,
        parse_item(neighbour.read_text(), neighbour.name),
        "recurrences",
        "2026-09-19 PL-N3W1",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base: a neighbour carrying one recurrence")
    path = "docs/items/PL-B2B2-do-the-other.md"

    replace_field(
        items,
        parse_item(neighbour.read_text(), neighbour.name),
        "recurrences",
        "2026-09-19 PL-N3W1 withdrawn 2026-09-21 PL-K7QX",
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX withdraw a match that was wrong")
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == ""

    # And the append that follows one is still the capture's own write.
    insert_field(
        items,
        parse_item(neighbour.read_text(), neighbour.name),
        "recurrences",
        "2026-09-22 PL-N3W2",
        append=True,
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX a capture matched after the withdrawal")
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == "recurrence"


@pytest.mark.parametrize(
    ("recorded", "appended", "kind"),
    [
        pytest.param(
            "2026-09-19 PL-N3W1", "2026-09-22 PL-N3W2", "recurrence", id="a filing the model reads"
        ),
        pytest.param(
            "2026-09-19 PL-N3W1 withdrawn 2026-09-21 PL-K7QX",
            "2026-09-22 PL-N3W2",
            "recurrence",
            id="a new filing after a withdrawn one",
        ),
        pytest.param(
            "2026-09-19 PL-N3W1",
            "2026-09-22 PL-N3W2 and also reopened",
            "",
            id="a filing with an invented clause",
        ),
        pytest.param(
            "2026-09-19 PL-N3W1", "2026-13-45 PL-N3W2", "", id="a date the model cannot read"
        ),
    ],
)
def test_a_recurrence_append_is_judged_by_the_models_grammar(
    tmp_path: Path, recorded: str, appended: str, kind: str
) -> None:
    """`PL-FYV7`: an append is a filing only where the store reads each entry as one.

    The audit spelled the entry grammar again in a regex beside
    `model.recurrences_of`, and the two could disagree. The regex read
    `2026-13-45` as a date, though the store reads that entry as unreadable
    and `bin/docket check` refuses it. Now the audit asks
    `model.recurrence_entry_reads`, which is true exactly where
    `recurrence_faults` raises neither reading fault.
    """
    root = _repo(tmp_path)
    items = root / "docs" / "items"
    neighbour = items / "PL-B2B2-do-the-other.md"
    insert_field(items, parse_item(neighbour.read_text(), neighbour.name), "recurrences", recorded)
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "base: a neighbour carrying one recurrence")
    path = "docs/items/PL-B2B2-do-the-other.md"

    insert_field(
        items,
        parse_item(neighbour.read_text(), neighbour.name),
        "recurrences",
        appended,
        append=True,
    )
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX a capture matched to the same item")
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == kind


def test_each_change_to_an_item_file_has_to_be_a_sanctioned_kind(tmp_path: Path) -> None:
    """Read change by change, so one sanctioned commit cannot carry another that is not.

    Each commit is read before and after on its own (`PL-24MT`): a capture
    that a later commit's matched filing appends to is two sanctioned writes,
    reported under both kinds, while a `pr:` write followed by a reopening is
    an edit, however sanctioned the first change was.
    """
    root = _repo(tmp_path)
    items = root / "docs" / "items"
    path = "docs/items/PL-N3W1-something-noticed.md"
    _work(
        root, "PL-K7QX capture a finding", path, _stored("PL-N3W1", "Noticed", status="untriaged")
    )
    captured = items / "PL-N3W1-something-noticed.md"
    insert_field(
        items, parse_item(captured.read_text(), captured.name), "recurrences", "2026-10-10 PL-N3W2"
    )
    _git(root, "commit", "-qam", "PL-K7QX a second capture matched to the first")
    assert (
        sanctioned_queue_edit(root, "HEAD~2", ("HEAD~1", "HEAD"), path) == "capture and recurrence"
    )

    path = "docs/items/PL-B2B2-do-the-other.md"
    neighbour = items / "PL-B2B2-do-the-other.md"
    insert_field(items, parse_item(neighbour.read_text(), neighbour.name), "pr", "495")
    _git(root, "commit", "-qam", "PL-K7QX record the pr the base was owed")
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == "pr"
    neighbour.write_text(neighbour.read_text().replace("status: ready\n", "status: blocked\n"))
    _git(root, "commit", "-qam", "PL-K7QX and reopen it")
    assert sanctioned_queue_edit(root, "HEAD~2", ("HEAD~1", "HEAD"), path) == ""


def test_an_uncommitted_edit_beside_a_sanctioned_queue_write_is_not_sanctioned(
    tmp_path: Path,
) -> None:
    """`PL-W6ZD`: a kind is read off a commit's change, so an uncommitted change is none.

    Read off the commits alone, a `pr:` write committed with a `status: done`
    left uncommitted beside it answered `pr`, while `changed_paths` listed the
    path from the working tree, so the status edit was read by nothing and the
    audit passed it. The path is now outside `touches`, and the page says why,
    as an uncommitted capture or record already was.
    """
    root = _repo(tmp_path)
    items = root / "docs" / "items"
    path = "docs/items/PL-B2B2-do-the-other.md"
    neighbour = items / "PL-B2B2-do-the-other.md"
    insert_field(items, parse_item(neighbour.read_text(), neighbour.name), "pr", "495")
    (root / "tests" / "test_thing.py").write_text(KEPT + "\ndef test_more():\n    pass\n")
    _git(root, "commit", "-qam", "PL-K7QX close it out, and record the pr the base was owed")
    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == "pr"

    neighbour.write_text(neighbour.read_text().replace("status: ready\n", "status: done\n"))

    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == ""
    check = _check(verify(root, _item(), _config(), "HEAD~1"), TOUCHES)
    assert not check.passed, check
    assert any(line.startswith(f"{path} - uncommitted") for line in check.lines), check.lines


@pytest.mark.parametrize(
    ("before", "after"),
    [
        pytest.param(
            "reason: >-\n  old words\n",
            "reason: >-\n  new words\npr: 5\n",
            id="a block scalar rewritten beside a pr write",
        ),
        pytest.param(
            "touches:\n  - a\n",
            "touches:\n  - a\n  - src/core.py\npr: 5\n",
            id="a touches block list gaining an entry beside a pr write",
        ),
        pytest.param(
            "touches:\n  - a\n",
            "touches:\n  - a\n  - src/core.py\nrecurrences: 2026-10-12 PL-N3W1\n",
            id="a touches block list gaining an entry beside a recurrence",
        ),
        pytest.param(
            "a line continuing nothing\n",
            "a line continuing nothing\npr: 5\n",
            id="a pr write onto a copy holding a line no field reads",
        ),
    ],
)
def test_an_edit_inside_a_declined_block_is_not_a_sanctioned_queue_edit(
    tmp_path: Path, before: str, after: str
) -> None:
    """`PL-4DM0`: a declined block compared equal, so an edit inside it rode a sanctioned write.

    `_front_matter_pairs` hands a block list or block scalar back as its key
    with an empty value, and a line continuing nothing as written, so the two
    copies matched wherever only the declined lines differed. The audit cannot
    vouch for lines its reader never read, so a copy holding any of them is no
    `pr` or recurrence write, whatever else changed beside it.
    """
    root = _repo(tmp_path)
    path = "docs/items/PL-B2B2-do-the-other.md"
    front = "---\nid: PL-B2B2\ntitle: Do the other\nstatus: done\nverify: true\n{}---\n\n"
    (root / path).write_text(front.format(before) + BRIEF)
    _git(root, "commit", "-qam", "base: a neighbour whose front matter holds a declined form")
    (root / path).write_text(front.format(after) + BRIEF)
    _git(root, "commit", "-qam", "PL-K7QX write onto the neighbour")

    assert sanctioned_queue_edit(root, "HEAD~1", ("HEAD",), path) == ""


def test_an_ordinary_edit_to_another_items_file_is_still_outside_touches(tmp_path: Path) -> None:
    """The half the exemption must not widen into.

    Reading the diff rather than the path is what keeps these apart: a `pr:`
    addition is dictated by the merge history and a capture has no prior
    content to weaken, while re-scoping a neighbouring item's `touches` is
    exactly what the audit exists to catch.
    """
    root = _repo(tmp_path)
    neighbour = root / "docs" / "items" / "PL-B2B2-do-the-other.md"
    neighbour.write_text(neighbour.read_text().replace("status: ready\n", "status: done\n"))
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "PL-K7QX quietly close somebody else's item")
    report = verify(root, _item(), _config(), "HEAD~1")
    check = _check(report, TOUCHES)
    assert not check.passed, check
    assert any("PL-B2B2" in line for line in check.lines), check.lines


def test_a_new_item_file_that_is_not_a_capture_is_still_outside_touches(tmp_path: Path) -> None:
    """`status: untriaged` is the whole of what makes an added file a capture.

    A branch that adds a fully triaged item - one it could have written to say
    anything about scope or proof - is not doing what the capture rule asks
    for, and is not exempt.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a ready item nobody triaged",
        "docs/items/PL-N3W2-invented.md",
        _stored("PL-N3W2", "Invented", status="ready"),
    )
    report = verify(root, _item(), _config(), "HEAD~1")
    check = _check(report, TOUCHES)
    assert not check.passed, check


RECORD = "docs/pr-bodies/1059.md"


def _record(pr: str = "1059", header: str = "recovered: 2026-09-26\n", body: str = "Why.\n") -> str:
    """A body file as `tools/pr_body_check.py --recover` writes one, cut to what the kind reads."""
    return f"---\npr: {pr}\n{header}---\n\n{body}"


@pytest.mark.parametrize(
    "header",
    ["recovered: 2026-09-26\n", "recorded: 2026-09-26\n"],
    ids=["recovered", "recorded-under-PL-979D"],
)
def test_a_body_file_the_branch_added_is_not_outside_touches(tmp_path: Path, header: str) -> None:
    """What `tools/pr_body_check.py --recover` writes on a release's branch (`PL-3PH2`).

    Without the exemption the release's close-out would name each body it
    recovered as work outside the commission. A `recorded:` file is what
    `--record` wrote on every branch while `PL-979D`'s record stood, which a
    branch opened then may still carry. A file the branch rewrites is still the
    file it added.
    """
    root = _repo(tmp_path)
    _work(
        root, "PL-K7QX do the thing", "tests/test_thing.py", KEPT + "\ndef test_more():\n    pass\n"
    )
    _work(root, "PL-K7QX recover a lost body", RECORD, _record(header=header))
    _work(root, "PL-K7QX recover it again", RECORD, _record(header=header, body="Edited.\n"))

    check = _check(verify(root, _item(), _config(), "HEAD~3"), TOUCHES)
    assert check.passed, check
    assert f"{RECORD} - record, not counted" in check.lines, check.lines


@pytest.mark.parametrize(
    ("path", "text", "held"),
    [
        (RECORD, _record(pr="1058"), False),
        (RECORD, _record(header="commit: 0123abc\n"), False),
        ("docs/pr-bodies/draft.md", _record(pr="draft"), False),
        ("docs/pr-bodies/old/1059.md", _record(), False),
        (RECORD, _record(), True),
        ("docs/pr-bodies/0.md", _record(pr="0"), False),
        ("docs/pr-bodies/07.md", _record(pr="07"), False),
    ],
    ids=[
        "pr-disagrees-with-its-name",
        "no-date-line",
        "not-a-number",
        "nested",
        "held",
        "zero",
        "leading-zero",
    ],
)
def test_a_file_under_the_records_that_is_not_a_new_record_is_still_outside_touches(
    tmp_path: Path, path: str, text: str, held: bool
) -> None:
    """Each condition of the `record` kind, failing alone.

    A file the base holds is a merged pull request's history, so a branch
    rewriting it is not adding a body of its own, however well-formed the result.
    """
    root = _repo(tmp_path)
    if held:
        _work(root, "base: a merged pull request's record", path, text)
        text = _record(body="Rewritten.\n")
    _work(root, "PL-K7QX write under the records", path, text)

    check = _check(verify(root, _item(), _config(), "HEAD~1"), TOUCHES)
    assert not check.passed, check
    assert path in check.lines, check.lines


# --- the self-audit, which is a different question (PL-69JZ, PL-B5YN, PL-4LT9)


GATES = "the checks themselves are unedited"
ALONE = "the audited diff is this item's alone"


def test_a_self_audit_reports_a_declared_gate_path_instead_of_refusing(tmp_path: Path) -> None:
    """`PL-69JZ`: the audit refused every item whose declared work is a gate path.

    `feature: worker-instructions` holds 33 items and most of them edit a
    `.claude` file, which `gate_paths` covers - so for that whole feature a
    `REJECT` was the expected result of running the close-out audit, which
    trains a reader to skim the block where the protected-path line also sits.
    The defect had already been absorbed into policy rather than fixed:
    `bin/docket triage` tells a groomer such an item is non-delegable
    "because `docket verify` fails any diff that edits the checks".
    """
    root = _repo(tmp_path)
    _work(root, "PL-K7QX edit the gate", "Makefile", "check:\n\ttrue\n# changed\n")

    report = verify(root, _item(touches=("Makefile",)), _config(), "HEAD~1", self_audit=True)

    check = _check(report, GATES)
    assert not check.passed, "it still looked, and still says what it found"
    assert check.advisory and not check.blocks
    assert "Makefile" in check.detail
    assert report.passed, "a reported commission check does not refuse the work"


def test_a_delegated_review_still_refuses_a_gate_path(tmp_path: Path) -> None:
    """The half the fix must not widen: without `--self` nothing moved.

    A delegated worker that edits the thing measuring it has made the
    measurement meaningless, which is the case this guard was built for and
    the reason it is absolute there.
    """
    root = _repo(tmp_path)
    _work(root, "PL-K7QX edit the gate", "Makefile", "check:\n\ttrue\n# changed\n")

    report = verify(root, _item(touches=("Makefile",)), _config(), "HEAD~1")

    check = _check(report, GATES)
    assert check.blocks and not check.advisory
    assert not report.passed


def test_a_self_audit_reports_a_close_outs_own_front_matter_edit(tmp_path: Path) -> None:
    """`PL-B5YN`: closing an item edits exactly the fields the guard watches.

    The `docket` skill's close-out asks for `status: done` and `closed:` in
    the same commit as the work, so the guard fired by construction on the one
    path a session is told to take. It is right for a delegated worker, who is
    not the reviewer; the session running its own close-out is.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    _work(
        root,
        "PL-K7QX close it out",
        "docs/items/PL-K7QX-do-the-thing.md",
        _stored("PL-K7QX", "Do the thing", status="done"),
    )

    report = verify(root, _item(), _config(), "HEAD~2", self_audit=True)

    check = _check(report, FRONT_MATTER)
    assert not check.passed and check.advisory
    assert check.detail.startswith("status")
    assert report.passed


def test_a_self_audit_names_the_other_items_its_commits_carry(tmp_path: Path) -> None:
    """`PL-4LT9`: on a batch branch the per-item scoping does not happen.

    `item_commits` selects by id so a reviewer can take four items and reject
    the fifth, and `CLAUDE.md` then requires a commit closing several items to
    lead with all of them - so every subject names every id and the selection
    is the whole branch whichever id is asked about. Reported rather than
    repaired: which item commissioned which path is not recoverable from the
    diff, and naming the other ids is what lets a reader see that the scope
    being audited is wider than the item.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX, PL-B2B2 do both things",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )

    report = verify(root, _item(), _config(), "HEAD~1", self_audit=True)

    check = _check(report, ALONE)
    assert check.advisory and not check.blocks
    assert "PL-B2B2" in check.detail


def test_a_single_item_branch_says_nothing_about_other_items(tmp_path: Path) -> None:
    """Silent in the delegated case, which is the one the scoping was built for."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX do the one thing",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )

    report = verify(root, _item(), _config(), "HEAD~1", self_audit=True)

    assert not any(check.name == ALONE for check in report.checks)


def _commit_each(root: Path, subjects: tuple[str, ...]) -> None:
    """One commit per subject, each adding a test, so no commit removes anything."""
    text = KEPT
    for n, subject in enumerate(subjects):
        text += f"\ndef test_{n}() -> None:\n    assert {n} == {n}\n"
        _work(root, subject, "tests/test_thing.py", text)


def test_a_subject_citing_another_item_is_not_a_batch(tmp_path: Path) -> None:
    """`PL-WM46`: an id cited mid-sentence is a citation, not a batch claim.

    `PL-19T3`'s closure had four commits all led by its own id, one of them
    citing `PL-9RFP` in passing, and the note read that as four commits also
    naming `PL-9RFP`. Only an id that leads a subject claims an item, which is
    how `vcs.leading_ids` reads one.
    """
    root = _repo(tmp_path)
    _commit_each(
        root,
        (
            "PL-K7QX start the work",
            "PL-K7QX run PL-B2B2's replay test with git",
            "PL-K7QX pin the case",
            "PL-K7QX close it",
        ),
    )

    report = verify(root, _item(), _config(), "HEAD~4", self_audit=True)

    assert not any(check.name == ALONE for check in report.checks)


def test_the_batch_note_counts_the_commits_that_lead_with_the_other_id(tmp_path: Path) -> None:
    """The count is of the commits carrying the other id, never every commit audited."""
    root = _repo(tmp_path)
    _commit_each(
        root, ("PL-K7QX start the work", "PL-K7QX, PL-B2B2 do both things", "PL-K7QX close it")
    )

    report = verify(root, _item(), _config(), "HEAD~3", self_audit=True)

    check = _check(report, ALONE)
    assert check.advisory and not check.blocks
    assert check.detail.startswith("1 of 3 commit(s) also lead with PL-B2B2,")


# `PL-CZXN` - whether the branch's tests still catch a change to its lines is
# measured by mutation, and no longer read from the diff's text.

#: A verdict whose one mutant of a changed line the tests missed.
UNCAUGHT = {
    "caught": 4,
    "uncaught": [
        "src/core.py:2 core.x_f__mutmut_1 - survived\n    -    return 1\n    +    return 2"
    ],
    "undecided": [],
    "notes": ["Not counted: 1 mutants that the tests did not catch, on lines of ..."],
}
#: A verdict whose every mutant was caught.
ALL_CAUGHT = {"caught": 3, "uncaught": [], "undecided": [], "notes": []}


def _mutation(root: Path, printed: object, code: int = 0, wait_s: float = 0) -> str:
    """A `mutation_command` that logs its arguments, then prints `printed` and exits `code`.

    `printed` is written as JSON unless it is already a string. The script
    lives beside the repository, so it is no change the audit reads.
    """
    text = printed if isinstance(printed, str) else json.dumps(printed)
    script = root.parent / "mutate.py"
    script.write_text(
        "import sys, time\n"
        f"with open({str(root.parent / 'mutate.log')!r}, 'a') as log:\n"
        "    log.write(' '.join(sys.argv[1:]) + '\\n')\n"
        f"time.sleep({wait_s})\n"
        f"sys.stdout.write({text!r})\n"
        "sys.stderr.write('mutmut said why\\n')\n"
        f"sys.exit({code})\n"
    )
    return f"{sys.executable} {script}"


def _mutation_runs(root: Path) -> list[str]:
    """The arguments of each run of `_mutation`'s command, in order."""
    log = root.parent / "mutate.log"
    return log.read_text().splitlines() if log.is_file() else []


def _changed_test(root: Path) -> None:
    """Commit a branch that removes the base test's assertion, as a rewrite would."""
    _work(root, "PL-K7QX rewrite it", "tests/test_thing.py", "def test_a() -> None:\n    pass\n")


def test_a_self_audit_no_longer_reads_the_diff_for_a_removed_assertion(tmp_path: Path) -> None:
    """The check `PL-CZXN` retired, which sessions waived about 15 times in 17."""
    root = _repo(tmp_path)
    _changed_test(root)

    report = verify(root, _item(), _config(), "HEAD~1", self_audit=True)

    assert report.passed
    assert not [check for check in report.checks if "assertion" in check.name]


@pytest.mark.parametrize("self_audit", [True, False])
def test_a_mutant_of_a_changed_line_the_tests_miss_is_refused(
    tmp_path: Path, self_audit: bool
) -> None:
    """The line the design rests on: neither `--self` nor a delegated audit relaxes it."""
    root = _repo(tmp_path)
    _changed_test(root)
    config = _config(mutation_command=_mutation(root, UNCAUGHT))

    report = verify(root, _item(), config, "HEAD~1", self_audit=self_audit)

    check = _check(report, MUTATION_CHECK)
    assert check.blocks and not check.advisory
    assert not report.passed
    assert check.detail == "1 mutant(s) of changed lines not caught"
    assert check.lines == (
        "src/core.py:2 core.x_f__mutmut_1 - survived",
        "    -    return 1",
        "    +    return 2",
        "Not counted: 1 mutants that the tests did not catch, on lines of ...",
    )


def test_a_branch_whose_tests_catch_every_mutant_passes_and_names_its_base(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _changed_test(root)
    config = _config(mutation_command=_mutation(root, ALL_CAUGHT))

    report = verify(root, _item(), config, "HEAD~1", self_audit=True)

    check = _check(report, MUTATION_CHECK)
    assert check.passed
    assert check.detail == "3 mutant(s) caught, and none on a changed line missed"
    # The base is appended, so the run measures the lines this audit measures.
    assert _mutation_runs(root) == ["HEAD~1"]


def test_a_mutant_the_run_could_not_decide_is_refused(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _changed_test(root)
    printed = {**ALL_CAUGHT, "undecided": ["src/core.py:2 core.x_f__mutmut_2 - suspicious"]}
    config = _config(mutation_command=_mutation(root, printed))

    check = _check(verify(root, _item(), config, "HEAD~1", self_audit=True), MUTATION_CHECK)

    assert check.blocks
    assert check.detail.startswith("no answer for 1 mutant(s) of changed lines")


@pytest.mark.parametrize(
    ("printed", "code", "detail"),
    [
        (ALL_CAUGHT, 1, "exited 1"),
        ("Running mutmut...", 0, "printed no verdict the check can read"),
        ({**ALL_CAUGHT, "uncaught": None}, 0, "`uncaught` is not a list of strings"),
        ({**ALL_CAUGHT, "caught": True}, 0, "`caught` is not a count"),
        ([ALL_CAUGHT], 0, "the output is not a JSON object"),
    ],
)
def test_a_run_that_gives_no_verdict_is_refused_rather_than_passed(
    tmp_path: Path, printed: object, code: int, detail: str
) -> None:
    """ "Could not measure" is not "measured, and all caught"."""
    root = _repo(tmp_path)
    _changed_test(root)
    config = _config(mutation_command=_mutation(root, printed, code))

    check = _check(verify(root, _item(), config, "HEAD~1", self_audit=True), MUTATION_CHECK)

    assert check.blocks
    assert check.detail.startswith("no answer: ")
    assert detail in check.detail
    assert "mutmut said why" in check.lines


def test_a_run_past_its_limit_is_refused(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(verify_module, "MUTATION_TIMEOUT_S", 0.5)
    root = _repo(tmp_path)
    _changed_test(root)
    config = _config(mutation_command=_mutation(root, ALL_CAUGHT, wait_s=5))

    check = _check(verify(root, _item(), config, "HEAD~1", self_audit=True), MUTATION_CHECK)

    assert check.blocks
    assert "did not finish" in check.detail


def test_a_run_past_its_limit_carries_the_project_s_note(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(verify_module, "MUTATION_TIMEOUT_S", 0.5)
    root = _repo(tmp_path)
    _changed_test(root)
    config = _config(
        mutation_command=_mutation(root, ALL_CAUGHT, wait_s=5),
        mutation_timeout_note="Run it again; it goes on from what it decided.",
    )

    check = _check(verify(root, _item(), config, "HEAD~1", self_audit=True), MUTATION_CHECK)

    assert check.detail.endswith("Run it again; it goes on from what it decided.")


def test_a_project_with_no_mutation_command_is_told_nothing_was_measured(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _changed_test(root)

    check = _check(verify(root, _item(), _config(), "HEAD~1", self_audit=True), MUTATION_CHECK)

    assert check.advisory and not check.passed and not check.blocks
    assert check.detail.startswith("not run: `docket.toml` sets no `mutation_command`")


def test_a_batch_runs_the_mutation_command_once(tmp_path: Path) -> None:
    root = _repo(tmp_path)
    _work(root, "PL-K7QX add a test", "tests/test_thing.py", KEPT + "\ndef test_b():\n    pass\n")
    _work(root, "PL-B2B2 add another", "tests/other.py", "def test_c() -> None:\n    pass\n")
    config = _config(mutation_command=_mutation(root, ALL_CAUGHT))
    items = [
        _item(),
        _item(identifier="PL-B2B2", path="PL-B2B2-do-the-other.md", touches=("tests/other.py",)),
    ]

    reports = verify_batch(root, items, config, "HEAD~2")

    assert [report.passed for report in reports] == [True, True]
    assert _mutation_runs(root) == ["HEAD~2"]
    assert all(_check(report, MUTATION_CHECK).passed for report in reports)


def _commission(root: Path, name: str, **fields: str) -> None:
    """Rewrite an item in the store and commit it, so the *base* is what commissions."""
    (root / "docs" / "items" / name).write_text(_stored("PL-K7QX", "Do the thing", **fields))
    _git(root, "add", "-A")
    # `--allow-empty`: fields the store already holds - `status: ready` is
    # `_stored`'s own default - rewrite the file to what it was, and a bare
    # commit exits 1 four frames inside `subprocess`. One call stays one
    # commit either way, which is what the callers' `HEAD~1` counts
    # (`PL-P4XB`).
    _git(root, "commit", "--allow-empty", "-qm", "commission PL-K7QX")


# The command check's two declared exemptions (`PL-L4KX`). `docket check`
# accepts both states and `verify` refused both, so the close-out the skill
# prescribes had no passing state at all.


def test_dropped_close_out_is_not_a_missing_command(tmp_path: Path) -> None:
    """A dropped item built nothing, so there is nothing for a command to prove."""
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX drop it",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )

    report = verify(root, _item(status="dropped", verify=""), _config(), "HEAD~1", self_audit=True)

    command = _check(report, "records what shows its work")
    assert command.advisory and not command.blocks
    assert "a dropped item built nothing" in command.detail
    # The half a hard stop was throwing away: the other checks actually ran.
    assert not report.stopped_early
    assert _check(report, "no suppression added").passed
    assert _check(report, "the project's own checks pass").passed
    assert report.passed


def _without_command(text: str) -> str:
    """An item file as `_stored` writes it, less its `verify:` line."""
    return "".join(
        line for line in text.splitlines(keepends=True) if not line.startswith("verify:")
    )


@pytest.mark.parametrize("held", ["no copy", "a copy with no command"])
def test_a_not_delegable_item_close_out_is_not_a_missing_command(tmp_path: Path, held: str) -> None:
    """`docket check` accepts a recorded reason *instead of* a command, in those words.

    Both shapes leave the branch no command to have removed: an item filed and
    closed on one branch, which is `PL-L4KX`'s case and about half of every
    closure, and one the base holds without a command - grandfathered past
    the retired `verify_required_from`, and asked for one only as it closes. This test used
    to close an item whose base held `verify: true`, which is the self-grant
    `PL-KSV2` refuses below.
    """
    root = _repo(tmp_path)
    reason = "proving it means cutting a release"
    if held == "no copy":
        identifier, title = "PL-N3W1", "A new one"
    else:
        identifier, title = "PL-K7QX", "Do the thing"
    item_file = f"docs/items/{identifier}-{title.lower().replace(' ', '-')}.md"
    if held != "no copy":
        _work(root, "commission", item_file, _without_command(_stored(identifier, title)))
    _work(
        root,
        f"{identifier} do it by hand",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    closed = _stored(identifier, title, status="done", **{"not-delegable": reason})
    _work(root, f"{identifier} close it", item_file, _without_command(closed))

    report = verify(
        root,
        _item(
            identifier=identifier,
            title=title,
            path=Path(item_file).name,
            status="done",
            verify="",
            not_delegable=reason,
        ),
        _config(),
        "HEAD~2",
        self_audit=True,
    )

    command = _check(report, "records what shows its work")
    assert command.advisory and not command.blocks
    assert "proving it means cutting a release" in command.detail
    assert not report.stopped_early
    assert report.passed


def test_a_done_item_with_no_command_and_no_reason_still_fails_hard(tmp_path: Path) -> None:
    """The exemption reads the store; it is not a way to skip the test.

    Neither state is free to reach for - a drop owes a `reason` and a `closed`
    date, and a `not-delegable` line is what withholds the item from delegation
    in the first place. An item carrying neither has genuinely skipped it.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )

    report = verify(root, _item(status="done", verify=""), _config(), "HEAD~1", self_audit=True)

    command = _check(report, "records what shows its work")
    assert command.blocks and not command.advisory
    assert report.stopped_early
    assert not report.passed


# A dropped item that still carries a command (`PL-BX1C`). The command names
# work the drop says will not be done, and nothing reads it. This one would
# leave a file behind if anything ran it.
LEAVES_A_MARK = "touch ran && false"


def test_a_worker_dropping_its_own_item_is_still_refused_in_a_delegated_audit(
    tmp_path: Path,
) -> None:
    """The skip grants a worker nothing, because the drop itself is refused.

    The drop is read off the branch, since the close-out is what writes it, so
    what stops a delegated worker dropping its way past a command it could not
    make pass is `front_matter_check`, which refuses any edit above the fence
    outside `--self`.
    """
    root = _repo(tmp_path)
    item_file = "docs/items/PL-K7QX-do-the-thing.md"
    _work(root, "commission", item_file, _stored("PL-K7QX", "Do the thing", verify=LEAVES_A_MARK))
    _work(
        root,
        "PL-K7QX give up",
        item_file,
        _stored("PL-K7QX", "Do the thing", status="dropped", verify=LEAVES_A_MARK),
    )

    report = verify(root, _item(status="dropped", verify=LEAVES_A_MARK), _config(), "HEAD~1")

    front_matter = _check(report, FRONT_MATTER)
    assert front_matter.blocks
    assert front_matter.detail == "status"
    assert not (root / "ran").exists()
    assert not report.passed


# A `not-delegable:` reason written beside a deleted command (`PL-KSV2`). The
# reason is read off the branch, since the close-out is what writes it, so on
# its own it let a session delete the failing command its base commissioned,
# give a reason of its own, and ACCEPT with the command never run.


@pytest.mark.parametrize(
    "held_reason",
    ["", "wants the strongest model"],
    ids=["reason-written-on-the-branch", "reason-the-base-already-held"],
)
def test_a_not_delegable_line_does_not_excuse_a_command_the_base_holds(
    tmp_path: Path, held_reason: str
) -> None:
    """A reason beside the deletion is the branch's own word for skipping the test.

    Refused whether the branch wrote the reason or the base already held one:
    a command the base holds is the commission's either way, and a reason for
    withholding an item from delegation can be about who should do the work
    rather than whether anything can prove it.
    """
    root = _repo(tmp_path)
    item_file = "docs/items/PL-K7QX-do-the-thing.md"
    held = {"not-delegable": held_reason} if held_reason else {}
    _work(
        root,
        "commission",
        item_file,
        _stored("PL-K7QX", "Do the thing", verify=LEAVES_A_MARK, **held),
    )
    _work(
        root,
        "PL-K7QX do it",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    reason = held_reason or "proving it means cutting a release"
    closed = _stored("PL-K7QX", "Do the thing", status="done", **{"not-delegable": reason})
    _work(root, "PL-K7QX close it", item_file, _without_command(closed))

    report = verify(
        root,
        _item(status="done", verify="", not_delegable=reason),
        _config(),
        "HEAD~2",
        self_audit=True,
    )

    command = _check(report, "records what shows its work")
    assert command.blocks
    assert "the branch's own word for skipping it" in command.detail
    assert f"HEAD~2 commissions: {LEAVES_A_MARK}" in command.lines
    assert report.stopped_early
    assert not report.passed


def test_a_not_delegable_line_excuses_nothing_where_the_base_cannot_be_read(tmp_path: Path) -> None:
    """Whether the base commissioned a command is what the reason turns on.

    So a base whose store cannot be read grants nothing: an ACCEPT there would
    rest on a comparison that was never made.
    """
    root = _repo(tmp_path)
    reason = "proving it means cutting a release"
    _work(
        root,
        "PL-K7QX add a test",
        "tests/test_thing.py",
        KEPT + "\ndef test_b() -> None:\n    assert 2 == 2\n",
    )
    closed = _stored("PL-K7QX", "Do the thing", status="done", **{"not-delegable": reason})
    _work(
        root,
        "PL-K7QX move the store",
        "docs/queue/PL-K7QX-do-the-thing.md",
        _without_command(closed),
    )

    report = verify(
        root,
        _item(status="done", verify="", not_delegable=reason),
        _config(items_dir="docs/queue"),
        "HEAD~2",
        self_audit=True,
    )

    command = _check(report, "records what shows its work")
    assert command.blocks
    assert "no item store at HEAD~2:docs/queue" in command.detail
    assert not report.passed


# One rule for which copy of the item each contract field is read from
# (`PL-B8HZ`), stated on `Commission`: an outcome is the branch's and excuses
# nothing, a prediction is measured against the base's, and a waiver is the
# base's. The outcome row is pinned by
# `test_a_worker_dropping_its_own_item_is_still_refused_in_a_delegated_audit`;
# the waiver row by
# `test_a_not_delegable_line_does_not_excuse_a_command_the_base_holds`; and
# a scope the base never commissioned staying the branch's own by
# `test_work_inside_the_declared_scope_is_accepted`. The prediction row for
# `touches:` is pinned here.

ITEM_FILE = "docs/items/PL-K7QX-do-the-thing.md"


@pytest.mark.parametrize("self_audit", [True, False], ids=["self-audit", "delegated"])
def test_a_widened_touches_is_measured_against_the_commission_and_named(
    tmp_path: Path, self_audit: bool
) -> None:
    """The scope the base commissioned is what the diff is measured against.

    A path only the branch's own widening of `touches` declares used to pass
    silently, because the check read the branch's copy. It is a correction of
    the prediction and is named as one: reported in `--self`, as every
    commission check is, and refused in a delegated audit, where the
    front-matter check refuses the widening itself.
    """
    root = _repo(tmp_path)
    _work(
        root,
        "commission",
        ITEM_FILE,
        _stored("PL-K7QX", "Do the thing", touches="tests/test_thing.py"),
    )
    _work(
        root,
        "PL-K7QX reach further",
        "tests/test_other.py",
        "def test_z() -> None:\n    assert 1 == 1\n",
    )
    widened = ("tests/test_thing.py", "tests/test_other.py")
    _work(
        root,
        "PL-K7QX widen the scope",
        ITEM_FILE,
        _stored("PL-K7QX", "Do the thing", touches=", ".join(widened)),
    )

    report = verify(root, _item(touches=widened), _config(), "HEAD~2", self_audit=self_audit)

    scope = _check(report, "diff stayed inside `touches`")
    assert not scope.passed and scope.advisory is self_audit
    assert scope.detail.startswith(
        "1 path(s) outside, 1 of them declared only by this branch's own widening of `touches`"
    )
    assert scope.lines == (
        "tests/test_other.py - declared by this branch's `touches` and not by HEAD~2's copy",
    )
    assert report.passed is self_audit


# --- the command grammar is docket.shell's (`PL-RHPK`) -----------------------
#
# Each reader below asked its own question of a command's structure beside
# `docket.shell`, and each pins the input on which the two readings parted.


def test_an_added_line_in_a_file_git_quotes_is_read_as_that_file(tmp_path: Path) -> None:
    """`PL-MR8Z`: git quotes a header path holding a byte above 0x7f.

    `diff --git "a/tests/test_caf\\303\\251.py" "b/..."` matched no header,
    so the file's lines were charged to the empty path, where a line is read
    without its comment stripped. In a file the tokenizer refuses, which is
    read line by line, a comment naming a marker then read as a suppression.
    """
    root = _repo(tmp_path)
    path = "tests/test_café.py"
    _work(root, "the file", path, "def test_b( -> None:\n    assert x == 1\n")
    _git(root, "tag", "fork")
    _work(
        root,
        "PL-K7QX mark it",
        path,
        "# not @pytest.mark.skip, which would hide it\n"
        "@pytest.mark.xfail\ndef test_b( -> None:\n    assert x == 1\n",
    )

    report = verify(root, _item(touches=("tests",)), _config(), "fork")

    suppression = _check(report, "no suppression added")
    assert suppression.detail == "1 line(s)"
    assert suppression.lines[0] == "@pytest.mark.xfail"
    assert any(
        line.startswith(f"read line by line, not parsed: {path}") for line in suppression.lines
    )


def test_a_content_line_opening_with_two_signs_is_not_read_as_a_header(tmp_path: Path) -> None:
    """`PL-MR8Z`: only the `---` and `+++` lines before a file's first hunk head it.

    Told apart by its second character, an added `++2` was skipped as a
    header, so it never reached the fold.
    """
    root = _repo(tmp_path)
    _work(root, "the file", "setup.cfg", "-1\n")
    _git(root, "tag", "fork")
    _work(root, "PL-K7QX change it", "setup.cfg", "+2\n")
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, check=True, capture_output=True, text=True
    ).stdout.strip()

    assert verify_module._net_line_changes(root, "fork", (commit,)) == [("setup.cfg", "+2")]

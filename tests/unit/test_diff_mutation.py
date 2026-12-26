"""`tools/diff_mutation.py` must run the mutants of what a branch changed, and report them truly.

Three of its rules decide what a reader is told. Which functions changed
decides which mutants run, and a function missed there drops out of the report
with nothing to say so. Which test files run decides whether a mutant can be
killed at all. And a mutant whose pytest run raised inside mutmut is run again,
so a rerun that fails for some other reason must never count as a kill.

None of these tests runs mutmut, which is installed only with the `mutation`
dependency group. The mutant names they expect are mutmut 3.8.0's, as
`mangle_function_name` and `get_mutant_name` in `mutmut/__main__.py` build them.
"""

from __future__ import annotations

import fnmatch
import json
import shutil
import subprocess
import sys
import threading
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType, SimpleNamespace

import diff_mutation
import pytest
from diff_mutation import (
    COMPARISON,
    COMPARISON_KEY,
    MUTANTS,
    NOTHING_MATCHES,
    TIERS_NOT_RUN,
    Change,
    Compared,
    Refusal,
    Unit,
    base_selection,
    branch_change,
    branch_selection,
    changed_rows,
    compare_tests,
    counts,
    deselected,
    is_mutated,
    main,
    module_name,
    mutated_rows,
    mutmut_table,
    named_modules,
    not_checked,
    recorded_exit_codes,
    report_all,
    report_branch,
    rule_disagreements,
    selection_file,
    settle,
    simulator_unit_tests,
    statuses,
    toolkit_packages,
    units,
    verdict,
)

REPO_ROOT = Path(__file__).resolve().parents[2]

TABLE: dict[str, object] = {
    "source_paths": ["src/"],
    "only_mutate": ["src/pkg/core/*", "src/pkg/app/formatting.py"],
    "do_not_mutate": ["src/pkg/core/generated.py"],
    "pytest_add_cli_args_test_selection": [
        "@selected-tests.txt",
        "--deselect",
        "tests/unit/test_slow.py::test_walk",
    ],
}

TABLE_TOML = """\
[tool.mutmut]
source_paths = ["src/"]
pytest_add_cli_args_test_selection = ["@selected-tests.txt"]
"""

#: A module holding each kind of definition that `units` must tell apart. The
#: line numbers in the tests count from the first line of this string.
SOURCE = """\
import functools

LIMIT = 3


@functools.cache
def decorated(x):
    return x + 1


def outer(x):
    def inner(y):
        return y * 2

    return inner(x)


class Model:
    rate = 0.5

    def step(self, dt):
        return self.rate * dt

    @staticmethod
    def make():
        return Model()

    class Nested:
        def hidden(self):
            return 1


async def fetch():
    return 1
"""


def _git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout


def _write(root: Path, path: str, text: str) -> None:
    (root / path).parent.mkdir(parents=True, exist_ok=True)
    (root / path).write_text(text, encoding="utf-8")


def _completed(
    stdout: str = "", returncode: int = 0, stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], returncode, stdout=stdout, stderr=stderr)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """A repository with `SOURCE` committed on `main`."""
    _git(tmp_path, "init", "-q", "-b", "main")
    for key, value in (("user.email", "t@example.com"), ("user.name", "T")):
        _git(tmp_path, "config", key, value)
    _write(tmp_path, "src/pkg/core/model.py", SOURCE)
    _write(tmp_path, "src/pkg/other.py", "def f():\n    return 1\n")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "seed")
    return tmp_path


def test_units_are_the_top_level_functions_and_the_methods_of_top_level_classes() -> None:
    found = [(u.cls, u.name, u.first, u.last) for u in units("src/pkg/core/model.py", SOURCE)]
    # A nested function is part of the function around it, and mutmut never
    # mutates a nested class. A span starts at the first decorator.
    assert found == [
        (None, "decorated", 6, 8),
        (None, "outer", 11, 15),
        ("Model", "step", 21, 22),
        ("Model", "make", 24, 26),
        (None, "fetch", 33, 34),
    ]


@pytest.mark.parametrize(
    ("patch", "rows"),
    [
        ("@@ -7 +7 @@\n-a\n+b\n", {7}),
        ("@@ -12,0 +13,2 @@\n+a\n+b\n", {13, 14}),
        # Lines deleted after line 19 count against the lines on both sides.
        ("@@ -20,2 +19,0 @@\n-a\n-b\n", {19, 20}),
        ("@@ -3 +3 @@\n-a\n+b\n@@ -30,2 +30,3 @@\n-c\n-d\n+e\n+f\n+g\n", {3, 30, 31, 32}),
    ],
)
def test_changed_rows_are_the_new_lines_of_each_hunk(patch: str, rows: set[int]) -> None:
    assert changed_rows(patch) == rows


@pytest.mark.parametrize(
    "patch", ["", "--- /dev/null\n+++ b/src/pkg/core/new.py\n@@ -0,0 +1,2 @@\n+a\n+b\n"]
)
def test_a_new_file_changes_every_line(patch: str) -> None:
    # An untracked file has no patch at all.
    assert changed_rows(patch) is None


def test_branch_change_reads_from_the_fork_to_the_working_tree(repo: Path) -> None:
    model = repo / "src/pkg/core/model.py"
    _git(repo, "checkout", "-qb", "work")
    model.write_text(SOURCE.replace("self.rate * dt", "self.rate * dt * 2"), encoding="utf-8")
    _git(repo, "commit", "-qam", "change step")
    # main moves on after the fork, in a function the branch never touched.
    _git(repo, "checkout", "-q", "main")
    model.write_text(SOURCE.replace("y * 2", "y * 3"), encoding="utf-8")
    _git(repo, "commit", "-qam", "change inner on main")
    _git(repo, "checkout", "-q", "work")
    # An uncommitted change outside any function, a module git does not track
    # yet, and a change to a file that mutmut does not mutate.
    model.write_text(
        model.read_text(encoding="utf-8").replace("LIMIT = 3", "LIMIT = 4"), encoding="utf-8"
    )
    _write(repo, "src/pkg/core/fresh.py", "def new():\n    return 1\n")
    _write(repo, "src/pkg/other.py", "def f():\n    return 2\n")

    change = branch_change(repo, "main", TABLE)

    assert [unit.label for unit in change.units] == [
        "pkg.core.fresh.new",
        "pkg.core.model.Model.step",
    ]
    assert change.outside == {"src/pkg/core/model.py": [3]}


@pytest.mark.parametrize(
    ("path", "mutated"),
    [
        ("src/pkg/core/model.py", True),
        ("src/pkg/app/formatting.py", True),
        ("src/pkg/core/generated.py", False),
        ("src/pkg/app/other.py", False),
        ("src/pkg/core/notes.txt", False),
    ],
)
def test_is_mutated_applies_the_tables_globs(path: str, mutated: bool) -> None:
    assert is_mutated(path, TABLE) is mutated


def test_is_mutated_needs_a_source_path_where_no_glob_narrows_it() -> None:
    table: dict[str, object] = {"source_paths": ["src/"]}
    assert is_mutated("src/pkg/model.py", table)
    assert not is_mutated("tools/model.py", table)


def test_mutant_names_follow_mutmuts_naming() -> None:
    path = "src/anesthesia_sim/core/uptake.py"
    assert module_name(path) == "anesthesia_sim.core.uptake"
    assert module_name("src/anesthesia_sim/core/__init__.py") == "anesthesia_sim.core"
    method = Unit(path, "UptakeSystem", "step", 3, 4)
    assert Unit(path, None, "step", 1, 2).pattern == "anesthesia_sim.core.uptake.x_step__mutmut_*"
    assert method.pattern == "anesthesia_sim.core.uptake.xǁUptakeSystemǁstep__mutmut_*"
    assert method.label == "anesthesia_sim.core.uptake.UptakeSystem.step"


def test_a_units_pattern_matches_no_other_units_mutants() -> None:
    step = Unit("src/pkg/core/model.py", None, "step", 1, 2).pattern
    assert fnmatch.fnmatch("pkg.core.model.x_step__mutmut_12", step)
    assert not fnmatch.fnmatch("pkg.core.model.x_step_size__mutmut_1", step)
    assert not fnmatch.fnmatch("pkg.core.model.xǁModelǁstep__mutmut_1", step)


def test_selection_file_is_the_one_at_file_the_table_names() -> None:
    assert selection_file(TABLE) == "selected-tests.txt"


@pytest.mark.parametrize("args", [["--deselect", "x"], ["@a.txt", "@b.txt"]])
def test_selection_file_refuses_anything_but_one_at_file(args: list[str]) -> None:
    with pytest.raises(Refusal, match="exactly one @ file"):
        selection_file({"pytest_add_cli_args_test_selection": args})


def test_every_module_outside_the_mutation_run_imports_qt_or_is_named_with_its_reason() -> None:
    # The repository's own table. A module left out by hand, with no reason,
    # is a change that `bin/docket verify` would pass with nothing measured.
    table = mutmut_table(REPO_ROOT)
    assert selection_file(table) == "selected-tests.txt"
    assert rule_disagreements(REPO_ROOT, table) == []


def test_the_toolkit_packages_are_the_two_routes_into_qt() -> None:
    assert toolkit_packages() == {"PySide6", "pyqtgraph"}


#: This table leaves `src/pkg/qt_view.py` and `src/pkg/broken.py` out, and
#: gives `broken.py` a reason.
RULED_TOML = """\
[tool.mutmut]
source_paths = ["src/"]
do_not_mutate = ["src/pkg/qt_view.py", "src/pkg/broken.py"]
pytest_add_cli_args_test_selection = ["@selected-tests.txt"]

[tool.diff_mutation.left_out]
"src/pkg/broken.py" = "mutmut cannot wrap it"
"""


@pytest.fixture
def ruled(repo: Path) -> Path:
    """Return `repo` with a widget module and a module left out for a reason, per `RULED_TOML`."""
    _write(repo, "pyproject.toml", RULED_TOML)
    _write(repo, "src/pkg/qt_view.py", "from PySide6 import QtWidgets\n")
    _write(repo, "src/pkg/broken.py", "def g():\n    return 2\n")
    return repo


def test_a_table_that_follows_the_rule_has_no_disagreement(ruled: Path) -> None:
    # `src/pkg/other.py` and `src/pkg/core/model.py` import no toolkit and are
    # mutated, though the table names neither.
    assert rule_disagreements(ruled, mutmut_table(ruled)) == []


def test_a_new_module_that_imports_no_toolkit_is_mutated_with_no_edit(ruled: Path) -> None:
    _write(ruled, "src/pkg/added.py", "def h():\n    return 3\n")
    table = mutmut_table(ruled)
    assert is_mutated("src/pkg/added.py", table)
    assert rule_disagreements(ruled, table) == []


@pytest.mark.parametrize(
    ("path", "text", "toml", "said"),
    [
        (
            "src/pkg/chart.py",
            "import pyqtgraph\n",
            RULED_TOML,
            "src/pkg/chart.py imports pyqtgraph and is mutated",
        ),
        (
            "src/pkg/lazy.py",
            "def f():\n    from PySide6.QtCore import Qt\n",
            RULED_TOML,
            "src/pkg/lazy.py imports PySide6 and is mutated",
        ),
        (
            "src/pkg/quiet.py",
            "x = 1\n",
            RULED_TOML.replace('"src/pkg/broken.py"]', '"src/pkg/broken.py", "src/pkg/quiet.py"]'),
            "src/pkg/quiet.py imports no toolkit and is not mutated",
        ),
        (
            "src/pkg/quiet.py",
            "x = 1\n",
            RULED_TOML.replace("source_paths", 'only_mutate = ["src/pkg/core/*"]\nsource_paths'),
            "src/pkg/quiet.py imports no toolkit and is not mutated",
        ),
        (
            "src/pkg/broken.py",
            "from PySide6 import QtCore\n",
            RULED_TOML,
            "src/pkg/broken.py imports PySide6, which is why it is left out",
        ),
        (
            "src/pkg/broken.py",
            "x = 1\n",
            RULED_TOML.replace(', "src/pkg/broken.py"]', "]"),
            "src/pkg/broken.py has a reason for being left out and is mutated",
        ),
        (
            "src/pkg/quiet.py",
            "x = 1\n",
            RULED_TOML + '"src/pkg/gone.py" = "it was renamed"\n',
            "names src/pkg/gone.py, which is no module under source_paths",
        ),
        (
            "src/pkg/quiet.py",
            "x = 1\n",
            RULED_TOML.replace('"src/pkg/broken.py"]', '"src/pkg/broken.py", "src/pkg/old_*"]'),
            "do_not_mutate holds 'src/pkg/old_*', which matches no module",
        ),
    ],
)
def test_each_departure_from_the_rule_is_named(
    ruled: Path, path: str, text: str, toml: str, said: str
) -> None:
    _write(ruled, "pyproject.toml", toml)
    _write(ruled, path, text)
    found = rule_disagreements(ruled, mutmut_table(ruled))
    assert [line for line in found if said in line], found


def test_a_module_left_out_needs_a_reason_in_words(ruled: Path) -> None:
    _write(ruled, "pyproject.toml", RULED_TOML.replace("mutmut cannot wrap it", " "))
    with pytest.raises(Refusal, match="must give each path its reason"):
        rule_disagreements(ruled, mutmut_table(ruled))


def test_main_refuses_to_run_on_a_table_that_departs_from_the_rule(
    ruled: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # No run is stubbed, so reaching mutmut would fail the test another way.
    _write(ruled, "src/pkg/chart.py", "import pyqtgraph\n")
    assert main(["--root", str(ruled), "--all"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "departs from the rule for which modules are mutated" in captured.err
    assert "src/pkg/chart.py imports pyqtgraph and is mutated" in captured.err


def test_the_tests_that_run_are_the_unit_tests_that_import_the_simulator(repo: Path) -> None:
    _write(repo, "tests/unit/test_core.py", "from anesthesia_sim.core import uptake\n")
    _write(repo, "tests/unit/test_tool.py", "import doc_check\n")
    _write(repo, "tests/unit/helpers.py", "import anesthesia_sim\n")
    _write(repo, "tests/integration/test_run.py", "import anesthesia_sim\n")
    _write(repo, "tests/unit/test_gone.py", "import anesthesia_sim\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "tests")
    # A test file that nobody has committed yet runs too, and one deleted from
    # the working tree but still tracked does not.
    _write(repo, "tests/unit/test_new.py", "import anesthesia_sim.app\n")
    (repo / "tests/unit/test_gone.py").unlink()

    assert simulator_unit_tests(repo) == ["tests/unit/test_core.py", "tests/unit/test_new.py"]


def _stub_reruns(
    monkeypatch: pytest.MonkeyPatch, files: dict[str, list[str]], exits: dict[str, int | None]
) -> list[tuple[tuple[str, ...], str]]:
    """Answer `settle`'s two subprocess helpers from tables, and record each pytest run."""
    runs: list[tuple[tuple[str, ...], str]] = []

    def pytest_in_mutants(
        root: Path, named: list[str], mutant: str, skipped: Iterable[str]
    ) -> int | None:
        runs.append((tuple(named), mutant))
        return exits[mutant]

    monkeypatch.setattr(diff_mutation, "_test_files", lambda root, name: files[name])
    monkeypatch.setattr(diff_mutation, "_pytest_in_mutants", pytest_in_mutants)
    return runs


def test_settle_reruns_each_mutant_whose_pytest_run_raised(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    raised = [f"m.x_f__mutmut_{n}" for n in range(1, 6)]
    found = dict.fromkeys([*raised, "m.x_h__mutmut_1", "m.x_k__mutmut_1"], "timeout")
    found["m.x_g__mutmut_1"] = "killed"
    codes = dict.fromkeys([*raised, "m.x_k__mutmut_1"], 255)
    codes |= {"m.x_g__mutmut_1": 1, "m.x_h__mutmut_1": -24}
    files = dict.fromkeys(raised, ["tests/unit/test_f.py"])
    files |= {"m.x_f__mutmut_2": ["tests/unit/test_e.py", "tests/unit/test_f.py"]}
    files |= {"m.x_k__mutmut_1": []}
    exits = dict(zip(["", *raised], [0, 1, 0, None, 2, 4], strict=True))
    runs = _stub_reruns(monkeypatch, files, exits)

    assert settle(tmp_path, found, codes, frozenset()) == {
        "m.x_f__mutmut_1": "killed",
        "m.x_f__mutmut_2": "survived",
        "m.x_f__mutmut_3": "timeout",
        "m.x_f__mutmut_4": "unsettled, pytest exited 2",
        "m.x_f__mutmut_5": "unsettled, pytest exited 4",
        # Only status 255 is rerun, so a real timeout keeps its verdict.
        "m.x_g__mutmut_1": "killed",
        "m.x_h__mutmut_1": "timeout",
        # pytest given no file would run the whole suite instead.
        "m.x_k__mutmut_1": "unsettled, mutmut names no test for it",
    }
    # The control run comes first, over every file, with no mutant applied.
    assert runs[0] == (("tests/unit/test_e.py", "tests/unit/test_f.py"), "")
    assert sorted(mutant for _, mutant in runs[1:]) == raised


def test_settle_reruns_each_survivor_whole_when_asked(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A test of what a decorator did runs only when its module is imported under the mutant.

    mutmut runs a mutant's tests by node id, and only the tests that call the
    mutated function while they run. On 2026-11-23 six mutants of a decorator
    in `app/halt_gate.py` survived that way, and each failed its test file run
    whole, because two of its tests check what the decorator did to the
    module's class at import (`PL-1QX0`).
    """
    gate = [f"m.x_gate__mutmut_{n}" for n in range(1, 4)]
    found = dict.fromkeys(gate, "survived")
    found |= {"m.x_f__mutmut_1": "timeout", "m.x_g__mutmut_1": "killed"}
    codes = dict.fromkeys(gate, 0)
    codes |= {"m.x_f__mutmut_1": 255, "m.x_g__mutmut_1": 1}
    files = {
        gate[0]: ["tests/unit/test_gate.py"],
        gate[1]: ["tests/unit/test_gate.py"],
        gate[2]: [],
        "m.x_f__mutmut_1": ["tests/unit/test_f.py"],
    }
    exits = {"": 0, gate[0]: 1, gate[1]: 0, "m.x_f__mutmut_1": 1}
    runs = _stub_reruns(monkeypatch, files, exits)

    assert settle(tmp_path, found, codes, frozenset(), survivors=True) == {
        gate[0]: "killed",
        gate[1]: "survived",
        # mutmut's own run stands where it names no test file to run whole.
        gate[2]: "survived",
        "m.x_f__mutmut_1": "killed",
        "m.x_g__mutmut_1": "killed",
    }
    assert runs[0] == (("tests/unit/test_f.py", "tests/unit/test_gate.py"), "")
    assert sorted(mutant for _, mutant in runs[1:]) == ["m.x_f__mutmut_1", gate[0], gate[1]]


def test_settle_keeps_a_survivor_whose_files_fail_with_no_mutant(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """A whole-file run that fails with no mutant applied counts as no kill of any mutant."""
    found = {"m.x_gate__mutmut_1": "survived", "m.x_f__mutmut_1": "timeout"}
    codes = {"m.x_gate__mutmut_1": 0, "m.x_f__mutmut_1": 255}
    files = dict.fromkeys(found, ["tests/unit/test_f.py"])
    runs = _stub_reruns(monkeypatch, files, {"": 1})

    assert settle(tmp_path, found, codes, frozenset(), survivors=True) == {
        "m.x_gate__mutmut_1": "survived",
        "m.x_f__mutmut_1": "unsettled, its test files fail with no mutant applied",
    }
    assert runs == [(("tests/unit/test_f.py",), "")]


def test_settle_reruns_the_mutants_at_once_on_every_worker(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """One rerun after another took over 20 minutes for 238 raised mutants (`PL-SGBT`).

    Each stubbed run waits until three are under way, so the reruns pass only
    if three run at the same time. One after another, the first waits out the
    barrier's timeout and raises.
    """
    raised = [f"m.x_f__mutmut_{n}" for n in range(1, 7)]
    barrier = threading.Barrier(3, timeout=10)

    def pytest_in_mutants(
        root: Path, named: list[str], mutant: str, skipped: Iterable[str]
    ) -> int | None:
        if mutant:
            barrier.wait()
        return 0 if not mutant else 1

    monkeypatch.setattr(diff_mutation, "RERUN_WORKERS", 3)
    monkeypatch.setattr(diff_mutation, "_test_files", lambda root, name: ["tests/unit/test_f.py"])
    monkeypatch.setattr(diff_mutation, "_pytest_in_mutants", pytest_in_mutants)

    found = dict.fromkeys(raised, "timeout")
    codes = dict.fromkeys(raised, 255)
    assert settle(tmp_path, found, codes, frozenset()) == dict.fromkeys(raised, "killed")


def test_settle_counts_no_kill_when_the_files_fail_with_no_mutant(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    found = {"m.x_f__mutmut_1": "timeout", "m.x_g__mutmut_1": "survived"}
    codes = {"m.x_f__mutmut_1": 255, "m.x_g__mutmut_1": 0}
    files = {"m.x_f__mutmut_1": ["tests/unit/test_f.py"]}
    runs = _stub_reruns(monkeypatch, files, {"": 1, "m.x_f__mutmut_1": 1})

    assert settle(tmp_path, found, codes, frozenset()) == {
        "m.x_f__mutmut_1": "unsettled, its test files fail with no mutant applied",
        "m.x_g__mutmut_1": "survived",
    }
    assert runs == [(("tests/unit/test_f.py",), "")]


def test_settle_runs_nothing_when_no_pytest_run_raised(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    runs = _stub_reruns(monkeypatch, {}, {})
    found = {"m.x_f__mutmut_1": "survived"}
    assert settle(tmp_path, found, {"m.x_f__mutmut_1": 0}, frozenset()) == found
    assert runs == []


def test_settle_leaves_out_the_deselected_tests_in_every_run(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """mutmut's own run leaves these tests out, because each fails on its copy of the code.

    Kept in the run with no mutant applied, one failed it, and every mutant
    whose pytest run raised was left unsettled.
    """
    raised = ["m.x_f__mutmut_1", "m.x_f__mutmut_2"]
    skipped = frozenset({"tests/unit/test_f.py::test_fails_on_the_copy"})
    left_out: list[frozenset[str]] = []

    def pytest_in_mutants(
        root: Path, named: list[str], mutant: str, skipped: Iterable[str]
    ) -> int | None:
        left_out.append(frozenset(skipped))
        return 0 if not mutant else 1

    monkeypatch.setattr(diff_mutation, "_test_files", lambda root, name: ["tests/unit/test_f.py"])
    monkeypatch.setattr(diff_mutation, "_pytest_in_mutants", pytest_in_mutants)

    found = dict.fromkeys(raised, "timeout")
    codes = dict.fromkeys(raised, 255)
    assert settle(tmp_path, found, codes, skipped) == dict.fromkeys(raised, "killed")
    # The run with no mutant applied, then one run for each mutant.
    assert left_out == [skipped, skipped, skipped]


def test_a_rerun_leaves_out_the_tests_it_is_told_to_skip(tmp_path: Path) -> None:
    tests = tmp_path / diff_mutation.MUTANTS
    tests.mkdir()
    (tests / "test_mixed.py").write_text(
        "def test_passes():\n    pass\n\n\n"
        "def test_fails_on_the_copy():\n    raise AssertionError\n"
    )

    def run(skipped: frozenset[str]) -> int | None:
        return diff_mutation._pytest_in_mutants(tmp_path, ["test_mixed.py"], "", skipped)

    assert run(frozenset()) == 1
    assert run(frozenset({"test_mixed.py::test_fails_on_the_copy"})) == 0


def test_a_module_that_raises_while_it_is_collected_counts_as_a_kill(tmp_path: Path) -> None:
    """pytest stops such a run with status 2, the status of an interrupted run (`PL-N3YB`).

    A real interrupt keeps status 2, because it says nothing about the mutant.
    """
    tests = tmp_path / diff_mutation.MUTANTS
    tests.mkdir()
    (tests / "test_raises.py").write_text('raise TypeError("built at import")\n')
    (tests / "test_passes.py").write_text("def test_passes():\n    pass\n")
    (tests / "test_stops.py").write_text("def test_stops():\n    raise KeyboardInterrupt\n")

    def run(name: str) -> int | None:
        return diff_mutation._pytest_in_mutants(tmp_path, [name], "", frozenset())

    assert run("test_raises.py") == 1
    assert run("test_passes.py") == 0
    assert run("test_stops.py") == 2


def test_statuses_reads_the_results_listing(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    listing = (
        "    pkg.core.model.x_f__mutmut_1: killed\n"
        "    pkg.core.model.xǁModelǁstep__mutmut_2: no tests\n"
    )
    monkeypatch.setattr(diff_mutation, "_mutmut", lambda root, *a, log=None: _completed(listing))
    assert statuses(tmp_path) == {
        "pkg.core.model.x_f__mutmut_1": "killed",
        "pkg.core.model.xǁModelǁstep__mutmut_2": "no tests",
    }


def test_statuses_refuses_a_failed_listing(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    failed = _completed(returncode=1, stderr="no stats\n")
    monkeypatch.setattr(diff_mutation, "_mutmut", lambda root, *a, log=None: failed)
    with pytest.raises(Refusal, match="exited 1: no stats"):
        statuses(tmp_path)


def test_test_files_are_the_files_of_the_tests_mutmut_names(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    listing = "tests/unit/test_b.py::test_z\ntests/unit/test_a.py::test_x[1]\n"
    listing += "tests/unit/test_a.py::test_y\n"
    monkeypatch.setattr(diff_mutation, "_mutmut", lambda root, *a, log=None: _completed(listing))
    assert diff_mutation._test_files(tmp_path, "m.x_f__mutmut_1") == [
        "tests/unit/test_a.py",
        "tests/unit/test_b.py",
    ]


def test_recorded_exit_codes_reads_each_files_meta(tmp_path: Path) -> None:
    meta = tmp_path / "mutants/src/pkg/core/model.py.meta"
    meta.parent.mkdir(parents=True)
    codes = {"pkg.core.model.x_f__mutmut_1": 255}
    meta.write_text(json.dumps({"exit_code_by_key": codes}), encoding="utf-8")
    # A file that mutmut wrote no meta for adds no codes.
    paths = ["src/pkg/core/model.py", "src/pkg/core/absent.py"]
    assert recorded_exit_codes(tmp_path, paths) == codes


def test_counts_puts_the_known_statuses_first() -> None:
    found = ["timeout", "odd", "killed", "survived", "killed"]
    assert counts(found) == "2 killed, 1 survived, 1 timeout, 1 odd"
    assert counts([]) == "none"


def test_the_branch_report_names_each_unit_and_shows_only_its_survivors(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    shown: list[str] = []

    def mutmut(root: Path, *args: str, log: Path | None = None) -> subprocess.CompletedProcess[str]:
        shown.append(args[1])
        return _completed(f"# {args[1]}: survived\n--- diff of {args[1]}\n")

    monkeypatch.setattr(diff_mutation, "_mutmut", mutmut)
    path = "src/pkg/core/model.py"
    step = Unit(path, "Model", "step", 21, 22)
    change = Change("main", [step, Unit(path, None, "decorated", 6, 8)], {path: [3, 4]})
    found = {
        "pkg.core.model.xǁModelǁstep__mutmut_1": "killed",
        "pkg.core.model.xǁModelǁstep__mutmut_2": "survived",
        "pkg.core.model.xǁModelǁstep__mutmut_3": "unsettled, pytest exited 4",
        "pkg.core.other.x_f__mutmut_1": "survived",
    }

    report = report_branch(tmp_path, change, found).splitlines()

    tally = "1 killed, 1 survived, 1 unsettled, pytest exited 4"
    assert report[0] == "Mutation run on the functions changed against main."
    assert f"  pkg.core.model.Model.step: 3 mutants - {tally}" in report
    assert any(line.startswith("  pkg.core.model.decorated: no mutants.") for line in report)
    assert (
        "  src/pkg/core/model.py: 2 changed lines outside any function, from line 3 to 4. "
        "mutmut never mutates module-level code or class attributes."
    ) in report
    assert f"All: 3 mutants - {tally}." in report
    # Only this change's survivor is shown, not another module's.
    assert shown == ["pkg.core.model.xǁModelǁstep__mutmut_2"]
    assert "--- diff of pkg.core.model.xǁModelǁstep__mutmut_2" in report
    assert "  pkg.core.model.xǁModelǁstep__mutmut_3: unsettled, pytest exited 4" in report
    assert report[-1] == TIERS_NOT_RUN


def test_the_whole_tree_report_gives_each_modules_kill_rate() -> None:
    found = {
        "a.b.x_f__mutmut_1": "killed",
        "a.b.x_f__mutmut_2": "survived",
        "a.b.xǁCǁm__mutmut_1": "killed",
        "a.b.xǁCǁm__mutmut_2": "timeout",
        "a.c.x_g__mutmut_1": "no tests",
    }
    report = report_all(found).splitlines()
    assert "  a.b: 2 / 3 (67%); 2 killed, 1 survived, 1 timeout" in report
    assert "  a.c: 0 / 0 (no mutant tested); 1 no tests" in report
    assert "All: 5 mutants - 2 killed, 1 survived, 1 timeout, 1 no tests." in report


@pytest.fixture
def tabled(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """`repo` with a `[tool.mutmut]` table, where the branch changed one function."""
    _write(repo, "pyproject.toml", TABLE_TOML)
    unit = Unit("src/pkg/core/model.py", None, "outer", 11, 15)
    changed = Change("main", [unit], {})
    monkeypatch.setattr(diff_mutation, "branch_change", lambda root, base, table: changed)
    # Every run lists the changed functions' mutants first. No mutmut is
    # installed for the unit tests, so the listing fails unless a test stubs it.
    monkeypatch.setattr(diff_mutation, "listing", lambda root, change: None)
    return repo


def _stub_run(monkeypatch: pytest.MonkeyPatch, root: Path, code: int, log_text: str) -> None:
    log = root / "run.log"
    log.write_text(log_text, encoding="utf-8")
    monkeypatch.setattr(diff_mutation, "run", lambda root, patterns, table, only=None: (code, log))


def _record_runs(
    monkeypatch: pytest.MonkeyPatch, root: Path, found: dict[str, str]
) -> list[tuple[list[str], list[str] | None]]:
    """Stub a mutmut run that reports `found`, and return the list that records its calls.

    Each call adds the patterns it was given and the files it may mutate.
    """
    ran: list[tuple[list[str], list[str] | None]] = []
    log = root / "run.log"
    log.write_text("done\n", encoding="utf-8")

    def run(
        root: Path,
        patterns: list[str],
        table: object,
        tests: object = None,
        only: list[str] | None = None,
        *,
        keep: bool = False,
    ) -> tuple[int, Path]:
        ran.append((list(patterns), None if only is None else list(only)))
        return 0, log

    monkeypatch.setattr(diff_mutation, "run", run)
    monkeypatch.setattr(diff_mutation, "statuses", lambda root: dict(found))
    monkeypatch.setattr(
        diff_mutation, "recorded_exit_codes", lambda root, paths: dict.fromkeys(found, 0)
    )
    return ran


def test_main_refuses_to_report_when_mutmut_fails(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub_run(monkeypatch, tabled, 1, "failed to run clean test\n")
    assert main(["--root", str(tabled), "--base", "main"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "no answer: mutmut exited 1" in captured.err
    assert "failed to run clean test" in captured.err


def test_main_reports_no_mutants_when_no_pattern_matched(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub_run(monkeypatch, tabled, 1, f"AssertionError: {NOTHING_MATCHES}\n")
    assert main(["--root", str(tabled), "--base", "main"]) == 0
    assert "  pkg.core.model.outer: no mutants." in capsys.readouterr().out


def test_main_refuses_a_listing_that_names_no_changed_mutant(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub_run(monkeypatch, tabled, 0, "done\n")
    monkeypatch.setattr(
        diff_mutation, "statuses", lambda root: {"pkg.other.x_f__mutmut_1": "killed"}
    )
    assert main(["--root", str(tabled), "--base", "main"]) == 1
    assert "listed no mutant of the changed functions" in capsys.readouterr().err


def test_main_all_refuses_an_empty_listing(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub_run(monkeypatch, tabled, 0, "done\n")
    monkeypatch.setattr(diff_mutation, "statuses", lambda root: {})
    assert main(["--root", str(tabled), "--all"]) == 1
    assert "listed no mutant" in capsys.readouterr().err


def test_main_refuses_a_tree_with_no_table(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(tmp_path, "pyproject.toml", '[project]\nname = "x"\n')
    assert main(["--root", str(tmp_path), "--base", "main"]) == 1
    assert "no [tool.mutmut] table" in capsys.readouterr().err


def _shown(name: str, hunk: str, *lines: str) -> str:
    """What `mutmut show` prints for one mutant: its status, two headers, then one hunk."""
    path = "src/pkg/core/model.py"
    return "\n".join([f"# {name}: survived", f"--- {path}", f"+++ {path}", hunk, *lines]) + "\n"


#: `Model.step` of `SOURCE` with its body's one line mutated, as `mutmut show`
#: prints a method: one indent shallower than it stands in the class.
STEP_SHOWN = _shown(
    "pkg.core.model.xǁModelǁstep__mutmut_1",
    "@@ -1,2 +1,2 @@",
    " def step(self, dt):",
    "-    return self.rate * dt",
    "+    return self.rate / dt",
)

#: A function with a comment directly above it, which libcst prints as its first line.
COMMENTED = "X = 1\n\n\n# The doubling.\ndef double(x):\n    y = x * 2\n    return y\n"


def test_a_mutant_is_placed_on_the_line_of_the_file_it_changes() -> None:
    step = Unit("src/pkg/core/model.py", "Model", "step", 21, 22)
    assert mutated_rows(step, SOURCE.splitlines(), STEP_SHOWN) == {22}


def test_a_comment_above_the_function_is_its_first_line_in_the_diff() -> None:
    double = Unit("src/pkg/core/model.py", None, "double", 5, 7)
    shown = _shown(
        "pkg.core.model.x_double__mutmut_1",
        "@@ -1,4 +1,4 @@",
        " # The doubling.",
        " def double(x):",
        "-    y = x * 2",
        "+    y = x / 2",
        "     return y",
    )
    assert mutated_rows(double, COMMENTED.splitlines(), shown) == {6}


@pytest.mark.parametrize(
    ("unit", "lines", "hunk"),
    [
        # The removed line reads as nothing in the function.
        (
            Unit("src/pkg/core/model.py", "Model", "step", 21, 22),
            SOURCE.splitlines(),
            ["@@ -2 +2 @@", "-    return self.rate - dt", "+    return 0"],
        ),
        # Two offsets fit, so the line it changes cannot be told.
        (
            Unit("src/pkg/core/model.py", None, "f", 3, 5),
            ["", "", "def f():", "    pass", "    pass"],
            ["@@ -3 +3 @@", "-    pass", "+    ..."],
        ),
    ],
)
def test_a_mutant_no_single_offset_places_is_not_placed(
    unit: Unit, lines: list[str], hunk: list[str]
) -> None:
    assert mutated_rows(unit, lines, _shown("pkg.core.model.x_f__mutmut_1", *hunk)) is None


@pytest.fixture
def judged(repo: Path, monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """`mutmut show`'s output by mutant name, answered from this table during the test."""
    shown: dict[str, str] = {}

    def mutmut(root: Path, *args: str, log: Path | None = None) -> subprocess.CompletedProcess[str]:
        assert args[0] == "show"
        return _completed(shown[args[1]])

    monkeypatch.setattr(diff_mutation, "_mutmut", mutmut)
    return shown


STEP = Unit("src/pkg/core/model.py", "Model", "step", 21, 22)
OUTER = Unit("src/pkg/core/model.py", None, "outer", 11, 15)


def _outer_shown(name: str) -> str:
    """A mutant of `outer`'s last line, which the tests in `verdict`'s table did not change."""
    return _shown(
        name,
        "@@ -3,3 +3,3 @@",
        "         return y * 2",
        " ",
        "-    return inner(x)",
        "+    return None",
    )


def test_the_verdict_counts_only_a_mutant_of_a_changed_line(
    repo: Path, judged: dict[str, str]
) -> None:
    judged["pkg.core.model.xǁModelǁstep__mutmut_1"] = STEP_SHOWN
    judged["pkg.core.model.x_outer__mutmut_1"] = _outer_shown("pkg.core.model.x_outer__mutmut_1")
    judged["pkg.core.model.xǁModelǁstep__mutmut_3"] = STEP_SHOWN
    change = Change(
        "main", [OUTER, STEP], {}, {"src/pkg/core/model.py": {12, 22}}, ["tests/unit/test_m.py"]
    )
    found = {
        "pkg.core.model.xǁModelǁstep__mutmut_1": "survived",
        "pkg.core.model.xǁModelǁstep__mutmut_2": "killed",
        "pkg.core.model.xǁModelǁstep__mutmut_3": "unsettled, pytest exited 4",
        "pkg.core.model.x_outer__mutmut_1": "survived",
        "pkg.core.model.x_outer__mutmut_2": "timeout",
    }

    found_verdict = verdict(repo, change, found)

    # A timeout is a catch, as PIT and Stryker count one.
    assert found_verdict["caught"] == 2
    assert found_verdict["uncaught"] == [
        "src/pkg/core/model.py:22 pkg.core.model.xǁModelǁstep__mutmut_1 - survived\n"
        "    -    return self.rate * dt\n"
        "    +    return self.rate / dt"
    ]
    assert [entry.splitlines()[0] for entry in found_verdict["undecided"]] == [
        "src/pkg/core/model.py:22 pkg.core.model.xǁModelǁstep__mutmut_3 - "
        "unsettled, pytest exited 4"
    ]
    notes = found_verdict["notes"]
    # `outer`'s survivor is on line 15, which the branch did not change.
    assert (
        "Not counted: 1 mutants that the tests did not catch, on lines of the changed "
        "functions that this branch did not change: pkg.core.model.x_outer__mutmut_1."
    ) in notes
    assert notes[-1] == TIERS_NOT_RUN


OUTER_SHOWN = _outer_shown("pkg.core.model.x_outer__mutmut_1")
UNPLACED_SHOWN = _shown(
    "pkg.core.model.x_outer__mutmut_2", "@@ -9 +9 @@", "-    nowhere", "+    else"
)


def _listed_by_script(monkeypatch: pytest.MonkeyPatch, shown: dict[str, str], code: int = 0):
    """Answer `listing`'s script run with `shown`, as JSON after a line of mutmut's chatter."""
    asked: list[list[str]] = []

    def run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        asked.append(command)
        return _completed(f"src/pkg/core/model.py\n{json.dumps(shown)}\n", code)

    monkeypatch.setattr(diff_mutation.subprocess, "run", run)
    return asked


def test_the_verdict_runs_only_the_mutants_of_changed_lines(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-88HC`. A mutant of a changed function's unchanged line cannot refuse, so it does not run.

    A mutant that cannot be placed still runs, because a guess at its line
    could pass a branch on a line it wrote.
    """
    shown = {
        "pkg.core.model.xǁModelǁstep__mutmut_1": STEP_SHOWN,
        "pkg.core.model.x_outer__mutmut_1": OUTER_SHOWN,
        "pkg.core.model.x_outer__mutmut_2": UNPLACED_SHOWN,
        "pkg.other.x_f__mutmut_1": OUTER_SHOWN,
    }
    asked = _listed_by_script(monkeypatch, shown)
    change = Change("main", [OUTER, STEP], {}, {"src/pkg/core/model.py": {12, 22}})

    listed = diff_mutation.listing(repo, change)

    assert listed is not None
    assert listed.run == {
        "pkg.core.model.xǁModelǁstep__mutmut_1",
        "pkg.core.model.x_outer__mutmut_2",
    }
    assert asked[0][-2:] == [OUTER.pattern, STEP.pattern]


def test_every_listed_mutant_of_a_new_file_runs(
    repo: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _listed_by_script(monkeypatch, {"pkg.core.model.x_outer__mutmut_1": OUTER_SHOWN})
    change = Change("main", [OUTER], {}, {"src/pkg/core/model.py": None})

    listed = diff_mutation.listing(repo, change)

    assert listed is not None and listed.run == {"pkg.core.model.x_outer__mutmut_1"}


@pytest.mark.parametrize(("stdout_code", "stdout"), [(1, "{}"), (0, "not json")])
def test_a_listing_that_fails_runs_every_mutant(
    repo: Path, monkeypatch: pytest.MonkeyPatch, stdout_code: int, stdout: str
) -> None:
    """mutmut's internals can move in a later release, and the run then goes on as before."""
    monkeypatch.setattr(
        diff_mutation.subprocess, "run", lambda command, **kwargs: _completed(stdout, stdout_code)
    )
    change = Change("main", [OUTER], {}, {"src/pkg/core/model.py": {12}})

    assert diff_mutation.listing(repo, change) is None


def test_a_mutant_that_did_not_run_is_counted_in_a_note_and_never_shown(
    repo: Path, judged: dict[str, str]
) -> None:
    """The verdict's lists are what they were when every mutant ran (`PL-88HC`)."""
    listed = diff_mutation.Listing(
        {
            "pkg.core.model.xǁModelǁstep__mutmut_1": STEP_SHOWN,
            "pkg.core.model.x_outer__mutmut_1": OUTER_SHOWN,
        },
        frozenset({"pkg.core.model.xǁModelǁstep__mutmut_1"}),
    )
    change = Change("main", [OUTER, STEP], {}, {"src/pkg/core/model.py": {12, 22}})
    # `judged` is empty, so a `mutmut show` call would fail the test.
    found = {
        "pkg.core.model.xǁModelǁstep__mutmut_1": "survived",
        "pkg.core.model.x_outer__mutmut_1": "not checked",
    }

    found_verdict = verdict(repo, change, found, listed=listed)

    assert [entry.splitlines()[0] for entry in found_verdict["uncaught"]] == [
        "src/pkg/core/model.py:22 pkg.core.model.xǁModelǁstep__mutmut_1 - survived"
    ]
    assert found_verdict["undecided"] == []
    assert (
        "Not run: 1 mutants of the changed functions that change only lines this branch did "
        "not change, so they cannot change this verdict: pkg.core.model.x_outer__mutmut_1."
    ) in found_verdict["notes"]


def test_main_runs_mutmut_on_the_listed_names_alone(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    listed = diff_mutation.Listing(
        {"pkg.core.model.x_outer__mutmut_1": OUTER_SHOWN, "pkg.core.model.x_outer__mutmut_2": ""},
        frozenset({"pkg.core.model.x_outer__mutmut_2"}),
    )
    monkeypatch.setattr(diff_mutation, "listing", lambda root, change: listed)
    changed = Change("main", [OUTER], {}, {"src/pkg/core/model.py": {12}})
    monkeypatch.setattr(diff_mutation, "branch_change", lambda root, base, table: changed)
    ran = _record_runs(monkeypatch, tabled, {"pkg.core.model.x_outer__mutmut_2": "killed"})
    monkeypatch.setattr(diff_mutation, "compare_tests", lambda root, change, table: None)

    assert main(["--root", str(tabled), "--base", "main", "--verdict"]) == 0
    assert ran == [(["pkg.core.model.x_outer__mutmut_2"], ["src/pkg/core/model.py"])]


def test_a_run_without_the_verdict_names_every_mutant_of_each_changed_function(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    names = ["pkg.core.model.x_outer__mutmut_1", "pkg.core.model.x_outer__mutmut_2"]
    listed = diff_mutation.Listing(dict.fromkeys(names, OUTER_SHOWN), frozenset({names[1]}))
    monkeypatch.setattr(diff_mutation, "listing", lambda root, change: listed)
    ran = _record_runs(monkeypatch, tabled, dict.fromkeys(names, "killed"))

    assert main(["--root", str(tabled), "--base", "main"]) == 0
    # The run is given the mutants' names, so that mutmut's pass with no mutant
    # applied runs only their tests. The run may mutate only the changed file,
    # so that no other file's functions are wrapped.
    assert ran == [(names, ["src/pkg/core/model.py"])]
    assert "pkg.core.model.outer: 2 mutants - 2 killed" in capsys.readouterr().out


def test_only_the_run_on_the_changed_functions_reruns_its_survivors_whole(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A survivor of a changed function refuses the branch, so it is worth a whole-file run.

    A whole-tree run is left as it is, because rerunning its hundreds of
    survivors would add about half its time (`settle`).
    """
    asked: list[bool] = []

    def recording_settle(
        root: Path,
        found: dict[str, str],
        codes: object,
        skipped: object,
        *,
        survivors: bool = False,
    ) -> dict[str, str]:
        asked.append(survivors)
        return dict(found)

    monkeypatch.setattr(diff_mutation, "settle", recording_settle)
    _record_runs(monkeypatch, tabled, {"pkg.core.model.x_outer__mutmut_1": "killed"})

    assert main(["--root", str(tabled), "--base", "main"]) == 0
    assert main(["--root", str(tabled), "--all"]) == 0
    assert asked == [True, False]


def test_a_run_whose_listing_failed_passes_one_glob_for_each_changed_function(
    tabled: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ran = _record_runs(monkeypatch, tabled, {"pkg.core.model.x_outer__mutmut_1": "killed"})

    assert main(["--root", str(tabled), "--base", "main"]) == 0
    assert ran == [(["pkg.core.model.x_outer__mutmut_*"], ["src/pkg/core/model.py"])]


def test_a_run_without_the_verdict_runs_nothing_when_the_listing_holds_no_mutant(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    listed = diff_mutation.Listing({}, frozenset())
    monkeypatch.setattr(diff_mutation, "listing", lambda root, change: listed)
    monkeypatch.setattr(
        diff_mutation, "run", lambda root, patterns, table, only=None: pytest.fail("ran")
    )

    assert main(["--root", str(tabled), "--base", "main"]) == 0
    assert "  pkg.core.model.outer: no mutants." in capsys.readouterr().out


def test_main_refuses_a_run_that_finds_none_of_the_mutants_the_listing_named(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # The listing and the run each generate the mutants. When a run finds none
    # of the listed names, it generated different mutants, and "no mutants" would
    # be a wrong result for functions the listing shows to have some.
    listed = diff_mutation.Listing(
        {"pkg.core.model.x_outer__mutmut_1": OUTER_SHOWN},
        frozenset({"pkg.core.model.x_outer__mutmut_1"}),
    )
    monkeypatch.setattr(diff_mutation, "listing", lambda root, change: listed)
    _stub_run(monkeypatch, tabled, 1, f"AssertionError: {NOTHING_MATCHES}\n")

    assert main(["--root", str(tabled), "--base", "main"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "found none of the 1 mutants that the listing named" in captured.err


def test_a_kept_run_leaves_what_mutmut_recorded_and_an_ordinary_run_empties_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(diff_mutation, "_python", lambda root, *args, log=None: _completed(""))
    table = {"pytest_add_cli_args_test_selection": ["@selected-tests.txt"]}
    recorded = tmp_path / MUTANTS / "src/b.py.meta"
    recorded.parent.mkdir(parents=True)
    recorded.write_text('{"exit_code_by_key": {}}', encoding="utf-8")

    diff_mutation.run(tmp_path, ["pkg.b.x_f__mutmut_1"], table, ["tests/unit/test_a.py"], keep=True)

    assert recorded.is_file()

    diff_mutation.run(tmp_path, ["pkg.b.x_f__mutmut_1"], table, ["tests/unit/test_a.py"])

    assert not recorded.is_file()


def test_run_starts_mutmut_with_the_files_it_may_mutate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    started: list[tuple[str, ...]] = []

    def python(root: Path, *args: str, log: Path | None = None):
        started.append(args)
        return _completed("")

    monkeypatch.setattr(diff_mutation, "_python", python)
    table = {"pytest_add_cli_args_test_selection": ["@selected-tests.txt"]}
    tests = ["tests/unit/test_a.py"]

    diff_mutation.run(
        tmp_path, ["pkg.b.x_f__mutmut_1"], table, tests, only=["src/b.py", "src/a.py"]
    )
    diff_mutation.run(tmp_path, [], table, tests)

    script = diff_mutation.RUN_SCRIPT
    assert started == [
        ("-c", script, '["src/a.py", "src/b.py"]', "pkg.b.x_f__mutmut_1"),
        # Under `--all`, the run is given `null`, so the files mutmut may mutate
        # (`only_mutate`) stay as `pyproject.toml` gives them.
        ("-c", script, "null"),
    ]


def test_the_run_script_hands_the_fork_server_each_mutant_s_tests_fastest_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """mutmut 3.8.0's fork server ran a mutant's tests in a set's order (`PL-33CG`).

    The fake modules stand in for the mutmut internals that the script reads.
    Two tests take the same time, so the test also shows how a tie is ordered.
    """
    handed: list[object] = []

    class ForkServerRunner:
        def submit(
            self, mutant_name: str, tests: object, cpu_time_limit: int, estimated_time: float
        ) -> None:
            handed.append(tests)

    durations = {"tests/b.py::slow": 20.0, "tests/b.py::fast": 0.1, "tests/a.py::tied": 0.1}

    def cli(args: list[str]) -> None:
        ForkServerRunner().submit("pkg.b.x_f__mutmut_1", set(durations), 60, 20.2)

    fakes = {
        "mutmut": ModuleType("mutmut"),
        "mutmut.__main__": ModuleType("mutmut.__main__"),
        "mutmut.configuration": ModuleType("mutmut.configuration"),
        "mutmut.state": ModuleType("mutmut.state"),
        "mutmut.workers": ModuleType("mutmut.workers"),
        "mutmut.workers.isolation": ModuleType("mutmut.workers.isolation"),
    }
    fakes["mutmut.__main__"].cli = cli  # type: ignore[attr-defined]
    fakes["mutmut.configuration"].config = object  # type: ignore[attr-defined]
    recorded = SimpleNamespace(duration_by_test=durations)
    fakes["mutmut.state"].state = lambda: recorded  # type: ignore[attr-defined]
    fakes["mutmut.workers.isolation"].ForkServerRunner = ForkServerRunner  # type: ignore[attr-defined]
    for name, module in fakes.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.setattr(sys, "argv", ["-c", "null"])

    exec(compile(diff_mutation.RUN_SCRIPT, "RUN_SCRIPT", "exec"), {})

    assert handed == [["tests/a.py::tied", "tests/b.py::fast", "tests/b.py::slow"]]


def test_a_compare_run_mutates_the_compared_files_alone(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ran = _record_runs(monkeypatch, tmp_path, {"pkg.app.formatting.x_f__mutmut_1": "killed"})
    files = ["src/pkg/app/formatting.py"]

    found = diff_mutation._compared_statuses(
        tmp_path, ["pkg.app.*"], ["tests/unit/test_d.py"], TABLE, files
    )

    assert ran == [(["pkg.app.*"], files)]
    assert found == {"pkg.app.formatting.x_f__mutmut_1": "killed"}


def test_a_compare_run_whose_tests_reach_no_mutant_catches_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """mutmut exits 1 when no selected test reaches a mutant, and that run caught nothing."""

    stopped = tmp_path / "stopped.log"
    stopped.write_text(
        "done in 3726ms (24 files mutated, 61 ignored, 0 unmodified)\n"
        "Stopping early, because we could not find any test case for any mutant. "
        "It seems that the selected tests do not cover any code that we mutated.\n",
        encoding="utf-8",
    )
    failed = tmp_path / "failed.log"
    failed.write_text("failed to run clean test\n", encoding="utf-8")
    logs = iter([stopped, failed])
    monkeypatch.setattr(
        diff_mutation,
        "run",
        lambda root, patterns, table, tests=None, only=None, *, keep=False: (1, next(logs)),
    )
    files = ["src/pkg/app/formatting.py"]

    assert (
        diff_mutation._compared_statuses(
            tmp_path, ["pkg.app.*"], ["tests/unit/test_d.py"], TABLE, files
        )
        == {}
    )
    with pytest.raises(diff_mutation.Refusal, match="failed to run clean test"):
        diff_mutation._compared_statuses(
            tmp_path, ["pkg.app.*"], ["tests/unit/test_d.py"], TABLE, files
        )


def test_main_runs_nothing_when_no_listed_mutant_can_change_the_verdict(
    tabled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    listed = diff_mutation.Listing({"pkg.core.model.x_outer__mutmut_1": OUTER_SHOWN}, frozenset())
    monkeypatch.setattr(diff_mutation, "listing", lambda root, change: listed)
    monkeypatch.setattr(
        diff_mutation, "run", lambda root, patterns, table, only=None: pytest.fail("ran")
    )
    monkeypatch.setattr(diff_mutation, "compare_tests", lambda root, change, table: None)

    assert main(["--root", str(tabled), "--base", "main", "--verdict"]) == 0
    assert "Not run: 1 mutants" in capsys.readouterr().out


def test_a_mutant_whose_line_cannot_be_placed_is_undecided(
    repo: Path, judged: dict[str, str]
) -> None:
    judged["pkg.core.model.xǁModelǁstep__mutmut_1"] = _shown(
        "pkg.core.model.xǁModelǁstep__mutmut_1", "@@ -9 +9 @@", "-    nowhere", "+    else"
    )
    change = Change("main", [STEP], {}, {"src/pkg/core/model.py": {22}})
    found = {"pkg.core.model.xǁModelǁstep__mutmut_1": "survived"}
    found_verdict = verdict(repo, change, found)
    assert found_verdict["uncaught"] == []
    assert found_verdict["undecided"] == [
        "src/pkg/core/model.py: pkg.core.model.xǁModelǁstep__mutmut_1 - survived, "
        "on a line not placed"
    ]


def test_every_mutant_of_a_new_file_is_on_a_changed_line(
    repo: Path, judged: dict[str, str]
) -> None:
    # Placing is not needed, so a diff no offset fits still counts the mutant.
    judged["pkg.core.model.x_outer__mutmut_1"] = _shown(
        "pkg.core.model.x_outer__mutmut_1", "@@ -9 +9 @@", "-    nowhere", "+    else"
    )
    change = Change("main", [OUTER], {}, {"src/pkg/core/model.py": None})
    found = {"pkg.core.model.x_outer__mutmut_1": "no tests"}
    entries = verdict(repo, change, found)["uncaught"]
    assert [entry.splitlines()[0] for entry in entries] == [
        "src/pkg/core/model.py pkg.core.model.x_outer__mutmut_1 - no tests"
    ]


def test_the_verdict_names_what_the_run_did_not_measure(repo: Path, judged: dict[str, str]) -> None:
    model = repo / "src/pkg/core/model.py"
    model.write_text(
        SOURCE.replace("return self.rate * dt", "return self.rate * dt  # pragma: no mutate"),
        encoding="utf-8",
    )
    change = Change(
        "main",
        [Unit("src/pkg/core/model.py", None, "decorated", 6, 8)],
        {"src/pkg/core/model.py": [3]},
        {"src/pkg/core/model.py": {3, 22}},
    )
    notes = verdict(repo, change, {})["notes"]
    assert notes[0].startswith("Not mutated: pkg.core.model.decorated changed and has no mutants.")
    assert notes[1].startswith("Not mutated: 1 changed lines of src/pkg/core/model.py outside")
    assert "Exempted by `# pragma: no mutate` on a changed line: src/pkg/core/model.py:22" in notes


def test_main_prints_a_verdict_where_nothing_mutmut_mutates_changed(
    repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(repo, "pyproject.toml", TABLE_TOML)
    _write(repo, "tests/unit/test_core.py", "import anesthesia_sim\n")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "table and test")
    _git(repo, "checkout", "-qb", "work")
    # A deleted simulator test is read from the fork's copy, and still named.
    # A test of the tooling is not the simulator's.
    (repo / "tests/unit/test_core.py").unlink()
    _write(repo, "tests/unit/test_tool.py", "import doc_check\n")
    # The deleted file holds no test, so its base version collects none.
    monkeypatch.setattr(diff_mutation, "_clean_run", lambda tree, tests: 5)

    assert main(["--root", str(repo), "--base", "main", "--verdict"]) == 0

    printed = json.loads(capsys.readouterr().out)
    assert printed["caught"] == 0
    assert printed["uncaught"] == printed["undecided"] == []
    assert printed["notes"][0] == "No function that mutmut mutates changed against main."
    assert "tests/unit/test_core.py" in printed["notes"][1]
    assert "tests/unit/test_tool.py" not in printed["notes"][1]


#: A display test file. The selection tests below change one part of it each.
DISPLAY_TEST = """\
from anesthesia_sim.app import formatting


def helper():
    return 1


def test_label():
    assert formatting.label() == "MAC"
    assert formatting.unit() == "%"


class TestReadout:
    def test_value(self):
        assert formatting.value() == 1.0
"""
#: The line `test_label` loses on the weakening branch below.
UNIT_ASSERTION = '    assert formatting.unit() == "%"\n'
UNIT_MUTANT = "anesthesia_sim.app.formatting.x_unit__mutmut_1"
LABEL_MUTANT = "anesthesia_sim.app.formatting.x_label__mutmut_1"


#: A test file holding each kind of part that `changed_tests` tells apart. Each
#: selection test below changes one part of it.
SELECTION_TEST = '''\
"""Tests of the readout."""

import pytest
from anesthesia_sim.app import formatting

UNIT = "%"
"""The unit the label carries."""

LIMIT = 2


def helper():
    return formatting.value()


def outer():
    return helper() + 1


def unused():
    return 0


@pytest.fixture
def reading():
    return 1


def test_label():
    """The label names MAC."""
    assert formatting.label() == "MAC"
    assert formatting.unit() == UNIT


def test_value():
    assert outer() == 2


@pytest.mark.parametrize("n", range(LIMIT))
def test_limit(n):
    assert n < LIMIT


class TestReadout:
    scale = 1

    def test_value(self):
        assert formatting.value() * self.scale == 1.0

    def test_unit(self):
        assert formatting.unit()
'''
SELECTION_PATH = "tests/unit/test_s.py"
LABEL = f"{SELECTION_PATH}::test_label"
VALUE = f"{SELECTION_PATH}::test_value"
LIMITED = f"{SELECTION_PATH}::test_limit"
READOUT = (
    f"{SELECTION_PATH}::TestReadout::test_value",
    f"{SELECTION_PATH}::TestReadout::test_unit",
)
EVERY_TEST = (LABEL, VALUE, LIMITED, *READOUT)
#: Adds a test to `SELECTION_TEST`.
MORE = "\n\ndef test_more():\n    assert formatting.more()\n"


@pytest.mark.parametrize(
    ("old", "new", "selected"),
    [
        # A loosened assertion selects the test that held it.
        ("    assert formatting.unit() == UNIT\n", "", (LABEL,)),
        # A line added to a method selects the base test of the same id.
        (
            "        assert formatting.unit()\n",
            "        assert formatting.unit()\n        return\n",
            READOUT[1:],
        ),
        # A docstring, a comment or a blank line cannot change what a test does.
        ('    """The label names MAC."""\n', '    """The label names the MAC."""\n', ()),
        ('"""Tests of the readout."""\n', '"""Tests of the readout, in percent."""\n', ()),
        ("def test_value():\n", "# Pins the sum.\n\ndef test_value():\n", ()),
        # A changed helper selects each test that reaches it, here through
        # another helper, and a helper that no test reaches selects none.
        ("    return formatting.value()\n", "    return formatting.value() + 0\n", (VALUE,)),
        ("    return 0\n", "    return 1\n", ()),
        # A constant selects the tests that read it, in a decorator too.
        ('UNIT = "%"\n', 'UNIT = "MAC"\n', (LABEL,)),
        ("LIMIT = 2\n", "LIMIT = 3\n", (LIMITED,)),
        # The rest of a test class reaches each of its tests.
        ("    scale = 1\n", "    scale = 2\n", READOUT),
        # A fixture or a module-level call can reach any test without the
        # test naming it, so it selects every test.
        ("    return 1\n", "    return 2\n", EVERY_TEST),
        ("LIMIT = 2\n", "LIMIT = 2\nformatting.reset()\n", EVERY_TEST),
        # A name imported from somewhere else selects the tests that read it.
        (
            "from anesthesia_sim.app import formatting\n",
            "from anesthesia_sim.core import formatting\n",
            (LABEL, VALUE, *READOUT),
        ),
        # A new import, helper or test leaves the base version's tests as they were.
        ("import pytest\n", "import math\nimport pytest\n", ()),
        ("", "\n\ndef added():\n    return 2\n", ()),
        ("", MORE, ()),
        # A deleted or renamed test selects the base test.
        ("def test_value():\n    assert outer() == 2\n", "", (VALUE,)),
        ("def test_label():\n", "def test_the_label():\n", (LABEL,)),
        # Code that reads the module's names without naming them, a star
        # import, or a name bound twice leaves the reach of each test unknown,
        # so each of them selects the whole file.
        ("    assert outer() == 2\n", '    assert globals()["outer"]() == 2\n', (SELECTION_PATH,)),
        ("import pytest\n", "import pytest\nfrom math import *\n", (SELECTION_PATH,)),
        ("LIMIT = 2\n", "LIMIT = 2\nLIMIT = 3\n", (SELECTION_PATH,)),
        # A test class that inherits has tests that are not its own methods.
        ("class TestReadout:\n", "class TestReadout(Base):\n", (SELECTION_PATH,)),
    ],
)
def test_base_selection_is_the_base_tests_the_branch_changed(
    old: str, new: str, selected: tuple[str, ...]
) -> None:
    branch = SELECTION_TEST.replace(old, new) if old else SELECTION_TEST + new
    assert branch != SELECTION_TEST
    assert base_selection(SELECTION_PATH, SELECTION_TEST, branch) == selected


def test_a_deleted_test_file_is_compared_whole() -> None:
    assert base_selection(SELECTION_PATH, SELECTION_TEST, None) == (SELECTION_PATH,)


@pytest.mark.parametrize(
    ("old", "new", "selected"),
    [
        # A new test, and the branch's version of a changed or renamed one.
        ("", MORE, (f"{SELECTION_PATH}::test_more",)),
        ("    assert formatting.unit() == UNIT\n", "", (LABEL,)),
        ("def test_label():\n", "def test_the_label():\n", (f"{SELECTION_PATH}::test_the_label",)),
        # A deleted test leaves nothing of its own in the branch's version.
        ("def test_value():\n    assert outer() == 2\n", "", ()),
        ("    assert outer() == 2\n", '    assert globals()["outer"]() == 2\n', (SELECTION_PATH,)),
    ],
)
def test_branch_selection_is_the_branch_tests_the_branch_changed_or_added(
    old: str, new: str, selected: tuple[str, ...]
) -> None:
    branch = SELECTION_TEST.replace(old, new) if old else SELECTION_TEST + new
    assert branch_selection(SELECTION_PATH, SELECTION_TEST, branch) == selected


def test_a_new_test_file_is_tried_whole() -> None:
    assert branch_selection(SELECTION_PATH, None, SELECTION_TEST) == (SELECTION_PATH,)


@dataclass
class Runs:
    """What the stubbed mutmut runs of `compare_tests` report, and what they were asked."""

    base: dict[str, str] = field(default_factory=dict)
    branch: dict[str, str] = field(default_factory=dict)
    #: What the branch run against whole files reports, where it differs from
    #: the run against the tests the branch changed.
    whole: dict[str, str] | None = None
    clean: int = 0
    #: Each run's tree name, patterns, tests, and the changed test file's text there.
    asked: list[tuple[str, list[str], list[str], str]] = field(default_factory=list)
    #: Whether each run was told it was resuming into a stopped run's trees.
    resumed: list[bool] = field(default_factory=list)
    #: Whether the base run raises, as it does when mutmut exits non-zero.
    refuse_the_base_run: bool = False


@pytest.fixture
def runs(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Runs:
    """`repo` with a display test on `main` and a branch `work`, and mutmut runs stubbed."""
    _write(repo, "pyproject.toml", TABLE_TOML)
    _write(repo, "tests/unit/test_d.py", DISPLAY_TEST)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "display test")
    _git(repo, "checkout", "-qb", "work")
    stubbed = Runs()

    def display_statuses(
        tree: Path,
        patterns: list[str],
        tests: list[str],
        table: object,
        files: object,
        *,
        resuming: bool = False,
    ) -> dict[str, str]:
        text = (tree / "tests/unit/test_d.py").read_text(encoding="utf-8")
        stubbed.asked.append((tree.name, list(patterns), list(tests), text))
        stubbed.resumed.append(resuming)
        if stubbed.refuse_the_base_run and tree.name == "base":
            raise diff_mutation.Refusal("mutmut exited 1 in the base tree")
        if tree.name == "base":
            return stubbed.base
        whole = stubbed.whole is not None and not any("::" in test for test in tests)
        return stubbed.whole if whole and stubbed.whole is not None else stubbed.branch

    shown = "@@ -1,1 +1,1 @@\n-    return unit\n+    return None\n"
    monkeypatch.setattr(diff_mutation, "_compared_statuses", display_statuses)
    monkeypatch.setattr(diff_mutation, "_clean_run", lambda tree, tests: stubbed.clean)
    monkeypatch.setattr(diff_mutation, "_mutmut", lambda root, *a, log=None: _completed(shown))
    return stubbed


def _weakened(repo: Path) -> Change:
    """The branch's change once it drops the unit assertion from `test_label`."""
    _write(repo, "tests/unit/test_d.py", DISPLAY_TEST.replace(UNIT_ASSERTION, ""))
    return branch_change(repo, "main", mutmut_table(repo))


def test_a_branch_that_weakens_a_display_test_is_refused(repo: Path, runs: Runs) -> None:
    runs.base = {
        UNIT_MUTANT: "killed",
        LABEL_MUTANT: "killed",
        "anesthesia_sim.app.formatting.x_value__mutmut_1": "survived",
    }
    runs.branch = {UNIT_MUTANT: "survived", LABEL_MUTANT: "killed"}
    change = _weakened(repo)

    found = verdict(repo, change, {}, compare_tests(repo, change, mutmut_table(repo)))

    # The base run holds the base version, and runs every display mutant
    # against the test the branch changed. The branch run takes only the
    # mutants that the base run caught, against the branch's version of that
    # test, and then the one it missed against the whole changed file.
    weakened = DISPLAY_TEST.replace(UNIT_ASSERTION, "")
    assert runs.asked == [
        ("base", ["anesthesia_sim.app.*"], ["tests/unit/test_d.py::test_label"], DISPLAY_TEST),
        ("branch", [LABEL_MUTANT, UNIT_MUTANT], ["tests/unit/test_d.py::test_label"], weakened),
        ("branch", [UNIT_MUTANT], ["tests/unit/test_d.py"], weakened),
    ]
    assert found["uncaught"] == [
        f"tests/unit/test_d.py: {UNIT_MUTANT} - caught by the base version, survived on this "
        "branch's version\n"
        "    -    return unit\n"
        "    +    return None"
    ]
    assert found["undecided"] == []


#: A unit test of two `core/` modules, imported in two ways, which names a
#: third module only in a comment: dosing.
CORE_TEST = """\
from anesthesia_sim.core import exceptions
from anesthesia_sim.core.concentration import to_percent


def test_percent():
    assert to_percent(0.5) == 50.0
    assert to_percent(0.01) == 1.0
"""
#: The line `test_percent` loses on the weakening branch below.
CORE_ASSERTION = "    assert to_percent(0.01) == 1.0\n"
CORE_MUTANT = "anesthesia_sim.core.concentration.x_to_percent__mutmut_1"


def _weakened_core(repo: Path) -> Change:
    """The branch's change once it drops an assertion from `CORE_TEST`, with core mutated."""
    _git(repo, "checkout", "-q", "main")
    _write(repo, "pyproject.toml", TABLE_TOML)
    for module in ("__init__", "concentration", "exceptions", "dosing"):
        _write(repo, f"src/anesthesia_sim/core/{module}.py", "def to_percent(x):\n    return x\n")
    _write(repo, "tests/unit/test_c.py", CORE_TEST)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "core test")
    _git(repo, "checkout", "-q", "work")
    _git(repo, "merge", "-q", "--ff-only", "main")
    _write(repo, "tests/unit/test_c.py", CORE_TEST.replace(CORE_ASSERTION, ""))
    return branch_change(repo, "main", mutmut_table(repo))


def test_a_branch_that_weakens_a_core_test_is_refused(repo: Path, runs: Runs) -> None:
    runs.base = {CORE_MUTANT: "killed"}
    runs.branch = {CORE_MUTANT: "survived"}
    change = _weakened_core(repo)

    found = verdict(repo, change, {}, compare_tests(repo, change, mutmut_table(repo)))

    # The base run takes the display mutants and those of the core modules the
    # test imports, and not those of dosing, which it does not import. The
    # package's own pattern takes only its own functions, not every submodule's.
    assert runs.asked[0][:3] == (
        "base",
        [
            "anesthesia_sim.app.*",
            "anesthesia_sim.core.x_*",
            "anesthesia_sim.core.xǁ*",
            "anesthesia_sim.core.concentration.x_*",
            "anesthesia_sim.core.concentration.xǁ*",
            "anesthesia_sim.core.exceptions.x_*",
            "anesthesia_sim.core.exceptions.xǁ*",
        ],
        ["tests/unit/test_c.py::test_percent"],
    )
    assert not any(
        fnmatch.fnmatch("anesthesia_sim.core.dosing.x_to_percent__mutmut_1", pattern)
        for pattern in runs.asked[0][1]
    )
    assert found["uncaught"] == [
        f"tests/unit/test_c.py: {CORE_MUTANT} - caught by the base version, survived on this "
        "branch's version\n"
        "    -    return unit\n"
        "    +    return None"
    ]


def test_a_branch_whose_changed_core_test_still_catches_every_mutant_passes(
    repo: Path, runs: Runs
) -> None:
    runs.base = runs.branch = {CORE_MUTANT: "killed"}

    compared = compare_tests(repo, _weakened_core(repo), mutmut_table(repo))

    assert compared.uncaught == compared.undecided == []
    assert compared.notes[-1].startswith(
        "Compared: 1 mutants of anesthesia_sim.app and of anesthesia_sim.core, "
        "anesthesia_sim.core.concentration, anesthesia_sim.core.exceptions that the base "
        "version of tests/unit/test_c.py catches"
    )


@pytest.mark.parametrize(
    ("source", "names"),
    [
        (
            "from anesthesia_sim.core.dosing import dose\n",
            {"anesthesia_sim.core.dosing", "anesthesia_sim.core.dosing.dose"},
        ),
        (
            "from anesthesia_sim.core import dosing, Fraction\n",
            {"anesthesia_sim.core", "anesthesia_sim.core.dosing", "anesthesia_sim.core.Fraction"},
        ),
        ("import anesthesia_sim.core.dosing as d\n", {"anesthesia_sim.core.dosing"}),
        # An import inside a test function counts too.
        (
            "def test_x():\n    from anesthesia_sim.core import dosing\n",
            {"anesthesia_sim.core", "anesthesia_sim.core.dosing"},
        ),
        # The result lists a module from any part of the package, since the
        # caller keeps the ones that mutmut mutates. A relative import adds
        # nothing, and neither does a package whose name only begins with
        # this one's.
        (
            "from anesthesia_sim.layout import sizing\nfrom . import core\n",
            {"anesthesia_sim.layout", "anesthesia_sim.layout.sizing"},
        ),
        ("import anesthesia_sim_extra.core\nfrom anesthesia_sim_extra import x\n", set()),
    ],
)
def test_named_modules_are_the_package_modules_a_test_file_names(
    source: str, names: set[str]
) -> None:
    assert named_modules(source) == names


def test_a_branch_whose_changed_test_still_catches_every_mutant_passes(
    repo: Path, runs: Runs
) -> None:
    runs.base = runs.branch = {UNIT_MUTANT: "killed"}

    compared = compare_tests(repo, _weakened(repo), mutmut_table(repo))

    assert compared.uncaught == compared.undecided == []
    assert compared.notes[-1].startswith("Compared: 1 mutants of anesthesia_sim.app")


def test_a_mutant_the_changed_tests_catch_is_not_run_against_the_whole_file(
    repo: Path, runs: Runs
) -> None:
    runs.base = runs.branch = {UNIT_MUTANT: "killed", LABEL_MUTANT: "killed"}

    compared = compare_tests(repo, _weakened(repo), mutmut_table(repo))

    assert [tests for _, _, tests, _ in runs.asked] == [
        ["tests/unit/test_d.py::test_label"],
        ["tests/unit/test_d.py::test_label"],
    ]
    assert compared.uncaught == compared.undecided == []
    assert (
        ", first against the 1 tests and test files it changed or added, and then the 0 mutants "
        "that those missed against the whole files." in compared.notes[-1]
    )


def test_a_mutant_another_test_of_the_file_still_catches_passes(repo: Path, runs: Runs) -> None:
    runs.base = {UNIT_MUTANT: "killed"}
    runs.branch = {UNIT_MUTANT: "survived"}
    runs.whole = {UNIT_MUTANT: "killed"}

    compared = compare_tests(repo, _weakened(repo), mutmut_table(repo))

    assert compared.uncaught == compared.undecided == []
    assert (
        "and then the 1 mutants that those missed against the whole files." in (compared.notes[-1])
    )


def test_only_a_retried_mutant_takes_the_whole_file_runs_status(repo: Path, runs: Runs) -> None:
    runs.base = {UNIT_MUTANT: "killed", LABEL_MUTANT: "killed"}
    runs.branch = {UNIT_MUTANT: "survived", LABEL_MUTANT: "killed"}
    # mutmut lists every mutant after a run, and one it did not run is not
    # checked, so the whole-file run's listing cannot undo the first run's catch.
    runs.whole = {UNIT_MUTANT: "survived", LABEL_MUTANT: "not checked"}

    compared = compare_tests(repo, _weakened(repo), mutmut_table(repo))

    assert len(compared.uncaught) == 1
    assert UNIT_MUTANT in compared.uncaught[0]
    assert compared.undecided == []


@pytest.mark.parametrize(
    ("status", "uncaught"), [("no tests", True), ("suspicious", False), ("timeout", None)]
)
def test_the_branch_runs_status_decides_where_a_mutant_goes(
    repo: Path, runs: Runs, status: str, uncaught: bool | None
) -> None:
    runs.base = {UNIT_MUTANT: "killed"}
    runs.branch = {UNIT_MUTANT: status}

    compared = compare_tests(repo, _weakened(repo), mutmut_table(repo))

    # A timeout is a catch on the branch's side too, and an unknown status
    # decides nothing.
    assert len(compared.uncaught) == (uncaught is True)
    assert len(compared.undecided) == (uncaught is False)


def test_a_mutant_the_branch_run_does_not_list_counts_as_untested(repo: Path, runs: Runs) -> None:
    runs.base = {UNIT_MUTANT: "killed"}

    compared = compare_tests(repo, _weakened(repo), mutmut_table(repo))

    assert compared.uncaught[0].startswith(f"tests/unit/test_d.py: {UNIT_MUTANT} - caught by")
    assert "no tests on this branch's version" in compared.uncaught[0]


def test_a_base_test_that_fails_on_the_branchs_source_is_not_compared(
    repo: Path, runs: Runs
) -> None:
    runs.clean = 1

    compared = compare_tests(repo, _weakened(repo), mutmut_table(repo))

    assert runs.asked == []
    assert compared == Compared(
        notes=[
            "Not compared: tests/unit/test_d.py, because the tests of its base version that "
            "this branch changed fail on this branch's source with no mutant applied, so the "
            "branch changed what they check."
        ]
    )


def test_a_finished_comparison_leaves_no_trees_behind(repo: Path, runs: Runs) -> None:
    runs.base = {LABEL_MUTANT: "killed"}
    runs.branch = {LABEL_MUTANT: "killed"}
    change = _weakened(repo)

    compare_tests(repo, change, mutmut_table(repo))

    assert not (repo / COMPARISON).exists()
    assert runs.resumed == [False, False]


def test_a_stopped_comparison_keeps_its_trees_and_the_next_run_resumes(
    repo: Path, runs: Runs
) -> None:
    runs.base = {LABEL_MUTANT: "killed"}
    runs.branch = {LABEL_MUTANT: "killed"}
    runs.refuse_the_base_run = True
    change = _weakened(repo)

    with pytest.raises(Refusal):
        compare_tests(repo, change, mutmut_table(repo))

    # The base tree holds the base version of the changed test, which is what
    # a second run must not build again.
    assert (repo / COMPARISON / "base/tests/unit/test_d.py").read_text(
        encoding="utf-8"
    ) == DISPLAY_TEST
    runs.refuse_the_base_run = False

    compare_tests(repo, change, mutmut_table(repo))

    assert runs.resumed == [False, True, False]
    assert not (repo / COMPARISON).exists()


#: Two display modules by path, and the mutant that a run of mutmut generates in
#: each. The tests below record a run by writing these files' `.meta` files.
DISPLAY_FILES = {
    "src/anesthesia_sim/app/formatting.py": UNIT_MUTANT,
    "src/anesthesia_sim/app/readout.py": "anesthesia_sim.app.readout.x_line__mutmut_1",
}


@dataclass
class Mutmut:
    """A stand-in for mutmut that writes the files mutmut writes, and can stop part way.

    The base version of the test kills every mutant, and the branch's version
    kills none.
    """

    #: How many files' mutants the next run generates before it is stopped, or
    #: `None` for a run that finishes.
    stop_after: int | None = None
    #: How many mutants the next run leaves without a result while it exits 0,
    #: as mutmut does when it is interrupted.
    leaves: int = 0
    #: The mutants each module holds.
    generated: dict[str, str] = field(default_factory=lambda: dict(DISPLAY_FILES))

    def run(
        self,
        tree: Path,
        patterns: list[str],
        table: object,
        tests: object = None,
        only: list[str] | None = None,
        *,
        keep: bool = False,
    ) -> tuple[int, Path]:
        if not keep:
            shutil.rmtree(tree / MUTANTS, ignore_errors=True)
        recorded = recorded_exit_codes(tree, only or [])
        for written, path in enumerate(only or []):
            if written == self.stop_after:
                raise KeyboardInterrupt
            name = self.generated.get(path)
            codes = {} if name is None else {name: recorded.get(name)}
            _write(tree, f"{MUTANTS}/{path}.meta", json.dumps({"exit_code_by_key": codes}))
        if self.stop_after is not None:
            raise KeyboardInterrupt
        asked = [
            path
            for path, name in self.generated.items()
            if any(fnmatch.fnmatch(name, pattern) for pattern in patterns)
        ]
        code = 1 if tree.name == "base" else 0
        for path in asked[self.leaves :]:
            text = json.dumps({"exit_code_by_key": {self.generated[path]: code}})
            _write(tree, f"{MUTANTS}/{path}.meta", text)
        _write(tree, "run.log", "")
        return 0, tree / "run.log"

    def statuses(self, tree: Path) -> dict[str, str]:
        words = {None: "not checked", 0: "survived", 1: "killed"}
        recorded = recorded_exit_codes(tree, DISPLAY_FILES)
        return {name: words[code] for name, code in recorded.items()}


@pytest.fixture
def mutmut(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Mutmut:
    """`repo` with two display modules and a test of one, on a branch `work`."""
    _write(repo, "pyproject.toml", TABLE_TOML)
    _write(repo, "tests/unit/test_d.py", DISPLAY_TEST)
    for path in DISPLAY_FILES:
        _write(repo, path, "")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "display test")
    _git(repo, "checkout", "-qb", "work")
    stub = Mutmut()
    monkeypatch.setattr(diff_mutation, "run", stub.run)
    monkeypatch.setattr(diff_mutation, "statuses", stub.statuses)
    monkeypatch.setattr(diff_mutation, "settle", lambda tree, found, codes, skipped: found)
    monkeypatch.setattr(diff_mutation, "_clean_run", lambda tree, tests: 0)
    monkeypatch.setattr(diff_mutation, "_mutmut", lambda root, *a, log=None: _completed(""))
    return stub


def _names_the_weakened_test(repo: Path, change: Change) -> bool:
    """Whether a comparison run now reports the mutant that only the base version catches."""
    found = compare_tests(repo, change, mutmut_table(repo)).uncaught
    return any(f"{UNIT_MUTANT} - caught by the base version, survived" in entry for entry in found)


def test_a_comparison_stopped_while_its_tree_is_copied_starts_from_nothing(
    repo: Path, mutmut: Mutmut, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`PL-XMTB`: the second run took half a tree as whole, and passed a weakened test."""
    change = _weakened(repo)
    copy_tree = diff_mutation.copy_tree

    def stopped(root: Path, tree: Path, table: dict[str, object]) -> None:
        _write(tree, "tests/unit/test_half_copied.py", "")
        raise KeyboardInterrupt

    monkeypatch.setattr(diff_mutation, "copy_tree", stopped)
    with pytest.raises(KeyboardInterrupt):
        compare_tests(repo, change, mutmut_table(repo))
    assert not (repo / COMPARISON / COMPARISON_KEY).exists()
    monkeypatch.setattr(diff_mutation, "copy_tree", copy_tree)

    assert _names_the_weakened_test(repo, change)


@pytest.mark.parametrize("generated", [0, 1, 2], ids=["none", "half", "all"])
def test_a_comparison_stopped_before_its_first_result_still_names_the_weakened_test(
    repo: Path, mutmut: Mutmut, generated: int
) -> None:
    """`PL-XMTB`: no mutant generated yet was read as every mutant already run."""
    change = _weakened(repo)
    mutmut.stop_after = generated
    with pytest.raises(KeyboardInterrupt):
        compare_tests(repo, change, mutmut_table(repo))
    mutmut.stop_after = None

    assert _names_the_weakened_test(repo, change)


def test_a_comparison_whose_recorded_mutants_are_cut_short_starts_again(
    repo: Path, mutmut: Mutmut
) -> None:
    """mutmut writes its record in place, so a run that is ended can leave half of one."""
    change = _weakened(repo)
    mutmut.stop_after = 2
    with pytest.raises(KeyboardInterrupt):
        compare_tests(repo, change, mutmut_table(repo))
    mutmut.stop_after = None
    path = next(iter(DISPLAY_FILES))
    _write(repo, f"{COMPARISON}/base/{MUTANTS}/{path}.meta", '{"exit_code_by_key": {')

    assert _names_the_weakened_test(repo, change)


def test_a_comparison_with_no_mutant_is_refused_each_time_it_runs(
    repo: Path, mutmut: Mutmut
) -> None:
    """`PL-XMTB`: a comparison that ran nothing said there was "nothing to keep catching"."""
    change = _weakened(repo)
    mutmut.generated = {}

    for _ in range(2):
        with pytest.raises(Refusal, match="compared on nothing"):
            compare_tests(repo, change, mutmut_table(repo))


def test_a_mutmut_run_that_ends_early_is_refused_and_the_next_run_finishes_it(
    repo: Path, mutmut: Mutmut
) -> None:
    """mutmut exits 0 when it is interrupted, so the mutants it left need asking about."""
    change = _weakened(repo)
    mutmut.leaves = 1
    with pytest.raises(Refusal, match="before it had run 1 of the mutants"):
        compare_tests(repo, change, mutmut_table(repo))
    mutmut.leaves = 0

    assert _names_the_weakened_test(repo, change)


def test_a_comparison_whose_source_has_moved_builds_its_trees_again(repo: Path, runs: Runs) -> None:
    runs.base = {LABEL_MUTANT: "killed"}
    runs.branch = {LABEL_MUTANT: "killed"}
    runs.refuse_the_base_run = True
    change = _weakened(repo)
    with pytest.raises(Refusal):
        compare_tests(repo, change, mutmut_table(repo))
    kept = (repo / COMPARISON / COMPARISON_KEY).read_text(encoding="utf-8")
    runs.refuse_the_base_run = False
    _write(repo, "src/pkg/other.py", "def f():\n    return 2\n")

    compare_tests(repo, change, mutmut_table(repo))

    # The second run is not a resume, because a result recorded against the
    # source as it was decides nothing about the source as it is.
    assert runs.resumed == [False, False, False]
    assert kept != _key_written_by(repo, change, runs)


def _key_written_by(repo: Path, change: Change, runs: Runs) -> str:
    """The key a stopped comparison of `repo` as it is now writes beside its trees."""

    runs.refuse_the_base_run = True
    with pytest.raises(Refusal):
        compare_tests(repo, change, mutmut_table(repo))
    runs.refuse_the_base_run = False
    return (repo / COMPARISON / COMPARISON_KEY).read_text(encoding="utf-8")


def test_not_checked_names_the_mutants_the_run_has_not_decided(tmp_path: Path) -> None:
    meta = tmp_path / MUTANTS / "src/anesthesia_sim/app/formatting.py.meta"
    meta.parent.mkdir(parents=True)
    meta.write_text(
        json.dumps({"exit_code_by_key": {"a.x_one__mutmut_1": 1, "a.x_two__mutmut_1": None}}),
        encoding="utf-8",
    )

    assert not_checked(tmp_path, ["src/anesthesia_sim/app/formatting.py"]) == ["a.x_two__mutmut_1"]


def test_not_checked_names_nothing_where_the_run_has_written_no_results(tmp_path: Path) -> None:
    assert not_checked(tmp_path, ["src/anesthesia_sim/app/formatting.py"]) == []


def test_a_branch_that_only_adds_a_test_runs_nothing(repo: Path, runs: Runs) -> None:
    _write(repo, "tests/unit/test_d.py", DISPLAY_TEST + "\n\ndef test_more():\n    assert 1\n")
    change = branch_change(repo, "main", mutmut_table(repo))

    assert compare_tests(repo, change, mutmut_table(repo)) == Compared()
    assert runs.asked == []


def test_a_changed_test_outside_the_unit_tests_is_named_and_not_compared(
    repo: Path, runs: Runs
) -> None:
    _write(repo, "tests/integration/test_run.py", "import anesthesia_sim\n")
    change = branch_change(repo, "main", mutmut_table(repo))

    compared = compare_tests(repo, change, mutmut_table(repo))

    assert compared.notes == [
        "Not measured: whether 1 changed test files outside tests/unit/ still catch what they "
        "caught before: tests/integration/test_run.py."
    ]
    assert runs.asked == []


def test_deselected_names_each_test_the_table_deselects() -> None:
    assert deselected(TABLE) == {"tests/unit/test_slow.py::test_walk"}


def _left_out(test: str) -> Compared:
    """What a comparison finds where the only changed test is one that mutmut never runs."""
    return Compared(
        notes=[
            f"Not compared: tests/unit/test_d.py::{test}, which this branch changed, because "
            "`[tool.mutmut]` in pyproject.toml deselects it, so mutmut never runs it."
        ]
    )


def test_a_changed_test_the_table_deselects_is_named_and_not_compared(
    repo: Path, runs: Runs
) -> None:
    change = _weakened(repo)
    table = {
        **mutmut_table(repo),
        "pytest_add_cli_args_test_selection": [
            "@selected-tests.txt",
            "--deselect",
            "tests/unit/test_d.py::test_label",
        ],
    }

    assert compare_tests(repo, change, table) == _left_out("test_label")
    assert runs.asked == []


def test_a_deselected_test_that_the_branch_renames_is_not_compared(repo: Path, runs: Runs) -> None:
    """The base's own table deselects the base version's test, not the branch's table.

    The branch renames `test_label` and deselects it under its new name. The
    base version is still named `test_label`, which only the base's table
    deselects. Run under mutmut, it would fail as the test it stands for does
    (`PL-P4F4`, found on #2413).
    """
    deselecting = TABLE_TOML.replace(
        '["@selected-tests.txt"]', '["@selected-tests.txt", "--deselect", "{test}"]'
    )
    _git(repo, "checkout", "-q", "main")
    _write(repo, "pyproject.toml", deselecting.format(test="tests/unit/test_d.py::test_label"))
    _git(repo, "commit", "-qam", "deselect the label test")
    _git(repo, "checkout", "-qB", "work", "main")
    _write(repo, "tests/unit/test_d.py", DISPLAY_TEST.replace("test_label", "test_name"))
    _write(repo, "pyproject.toml", deselecting.format(test="tests/unit/test_d.py::test_name"))
    change = branch_change(repo, "main", mutmut_table(repo))

    assert compare_tests(repo, change, mutmut_table(repo)) == _left_out("test_label")
    assert runs.asked == []


#: A stand-in for `COPY_SCRIPT`, which needs mutmut: it builds `mutants/` from
#: the source and the tests alone, as mutmut does for a file that `also_copy`
#: does not name.
_COPY_SOURCE_AND_TESTS = """
import shutil
shutil.rmtree("mutants", ignore_errors=True)
shutil.copytree("src", "mutants/src")
shutil.copytree("tests", "mutants/tests")
"""

#: A simulator unit test that reads a file outside the source and the tests.
_READS_A_FILE = """\
from pathlib import Path

import anesthesia_sim


def test_reads_the_notes() -> None:
    assert Path("notes.txt").read_text(encoding="utf-8") == "kept"
"""


@pytest.fixture
def copyable(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """`repo` with a simulator unit test that reads `notes.txt`, and a copy step without mutmut."""
    _write(repo, "pyproject.toml", TABLE_TOML)
    _write(repo, "src/anesthesia_sim/__init__.py", "")
    _write(repo, "tests/unit/test_notes.py", _READS_A_FILE)
    _write(repo, "notes.txt", "kept")
    monkeypatch.setattr(diff_mutation, "COPY_SCRIPT", _COPY_SOURCE_AND_TESTS)
    return repo


def test_first_step_fails_on_a_test_that_reads_a_file_the_copy_does_not_hold(
    copyable: Path, capfd: pytest.CaptureFixture[str]
) -> None:
    """The case `PL-GP8G` found on `main`: the test passes in the tree and fails in the copy."""
    assert main(["--root", str(copyable), "--first-step"]) == 1
    assert "every mutation run would stop at its first step" in capfd.readouterr().out
    assert (copyable / "mutants" / "selected-tests.txt").read_text(encoding="utf-8") == (
        "tests/unit/test_notes.py\n"
    )


def test_first_step_passes_once_the_copy_holds_the_file(
    copyable: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        diff_mutation,
        "COPY_SCRIPT",
        _COPY_SOURCE_AND_TESTS + 'shutil.copy2("notes.txt", "mutants/notes.txt")\n',
    )
    assert main(["--root", str(copyable), "--first-step"]) == 0


def test_first_step_refuses_when_the_copy_cannot_be_built(
    copyable: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(diff_mutation, "COPY_SCRIPT", "raise SystemExit(3)")
    assert main(["--root", str(copyable), "--first-step"]) == 1
    assert "no answer: mutmut could not build mutants/ (exit 3)" in capsys.readouterr().err


#: What mutmut printed on 2026-11-28 when its pytest plugin raised in every
#: test's teardown under pytest 9.2.0 (`PL-LR03`).
_PLUGIN_FAILED = "⠧ Running stats\nfailed to collect stats. runner returned 1\n"


@dataclass
class _SampleRun:
    """A stubbed mutmut run for `--sample-run`: what it returns, and what it was asked."""

    code: int
    found: dict[str, str]
    log_text: str = "done\n"
    calls: list[tuple[list[str], list[str] | None, list[str] | None]] = field(default_factory=list)


@pytest.fixture
def sampled(repo: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """`repo` with a `[tool.mutmut]` table, and `outer` in its model as the sample function."""
    _write(repo, "pyproject.toml", TABLE_TOML)
    monkeypatch.setattr(diff_mutation, "SAMPLE_SOURCE", "src/pkg/core/model.py")
    monkeypatch.setattr(diff_mutation, "SAMPLE_FUNCTION", "outer")
    monkeypatch.setattr(diff_mutation, "SAMPLE_TESTS", ("tests/unit/test_model.py",))
    return repo


def _stub_sample_run(monkeypatch: pytest.MonkeyPatch, root: Path, stub: _SampleRun) -> None:
    log = root / "run.log"
    log.write_text(stub.log_text, encoding="utf-8")

    def run(
        root: Path,
        patterns: list[str],
        table: object,
        tests: list[str] | None = None,
        only: list[str] | None = None,
    ) -> tuple[int, Path]:
        stub.calls.append((list(patterns), tests, only))
        return stub.code, log

    monkeypatch.setattr(diff_mutation, "run", run)
    monkeypatch.setattr(diff_mutation, "statuses", lambda root: dict(stub.found))


def test_sample_run_passes_when_a_mutant_of_the_function_is_killed(
    sampled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """It asks mutmut for the sample function alone, in its file alone, against its tests."""
    stub = _SampleRun(
        0,
        {
            "pkg.core.model.x_outer__mutmut_1": "killed",
            "pkg.core.model.x_outer__mutmut_2": "survived",
            "pkg.core.model.xǁModelǁstep__mutmut_1": "not checked",
        },
    )
    _stub_sample_run(monkeypatch, sampled, stub)
    assert main(["--root", str(sampled), "--sample-run"]) == 0
    assert stub.calls == [
        (
            ["pkg.core.model.x_outer__mutmut_*"],
            ["tests/unit/test_model.py"],
            ["src/pkg/core/model.py"],
        )
    ]
    assert capsys.readouterr().out == (
        "mutmut ran the whole way on pkg.core.model.outer: 1 killed, 1 survived.\n"
    )


def test_sample_run_fails_when_mutmut_stops_as_it_did_under_a_broken_plugin(
    sampled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The case `PL-LR03` found: mutmut stops before its first mutant, and the run fails."""
    _stub_sample_run(monkeypatch, sampled, _SampleRun(1, {}, _PLUGIN_FAILED))
    assert main(["--root", str(sampled), "--sample-run"]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "no answer: mutmut exited 1 on the mutants of pkg.core.model.outer" in captured.err
    assert "failed to collect stats. runner returned 1" in captured.err


def test_sample_run_fails_when_no_mutant_of_the_function_was_killed(
    sampled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """mutmut finished, but no test was recorded as calling the function, so none was killed."""
    found = {
        "pkg.core.model.x_outer__mutmut_1": "no tests",
        "pkg.core.model.x_outer__mutmut_2": "no tests",
        "pkg.other.x_f__mutmut_1": "killed",
    }
    _stub_sample_run(monkeypatch, sampled, _SampleRun(0, found))
    assert main(["--root", str(sampled), "--sample-run"]) == 1
    assert (
        "mutmut ran the 2 mutants of pkg.core.model.outer against tests/unit/test_model.py, "
        "and it killed none (2 no tests)."
    ) in capsys.readouterr().err


def test_sample_run_fails_when_the_results_list_no_mutant_of_the_function(
    sampled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _stub_sample_run(monkeypatch, sampled, _SampleRun(0, {"pkg.other.x_f__mutmut_1": "killed"}))
    assert main(["--root", str(sampled), "--sample-run"]) == 1
    assert "listed no mutant of pkg.core.model.outer" in capsys.readouterr().err


def test_sample_run_refuses_a_function_that_is_not_in_its_file(
    sampled: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A method of that name does not count, because the pattern would not match its mutants."""
    monkeypatch.setattr(diff_mutation, "SAMPLE_FUNCTION", "step")
    stub = _SampleRun(0, {})
    _stub_sample_run(monkeypatch, sampled, stub)
    assert main(["--root", str(sampled), "--sample-run"]) == 1
    assert stub.calls == []
    assert "src/pkg/core/model.py has no top-level function step." in capsys.readouterr().err


def test_the_sample_function_is_in_its_file_and_its_tests_exist() -> None:
    """The real constants name a function and a test file the tree holds."""
    source = (REPO_ROOT / diff_mutation.SAMPLE_SOURCE).read_text(encoding="utf-8")
    names = {u.name for u in units(diff_mutation.SAMPLE_SOURCE, source) if u.cls is None}
    assert diff_mutation.SAMPLE_FUNCTION in names
    assert is_mutated(diff_mutation.SAMPLE_SOURCE, mutmut_table(REPO_ROOT))
    for test in diff_mutation.SAMPLE_TESTS:
        assert (REPO_ROOT / test).is_file()

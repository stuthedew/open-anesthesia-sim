"""The bare-interpreter scripts must stay runnable by the interpreter that runs them.

Two directories qualify, for one reason. `tools/` is invoked by `make check`
and CI; `.claude/hooks/` is invoked by Claude Code, which runs
`python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/stop_hook_patch.py"` at session
start. Neither goes through the project virtualenv, so both carry a `ruff.toml`
pinning the formatter to the floor and both are covered here. `PL-W4H9` moved
the hook out of `tools/`, and covering it by directory rather than by name is
what keeps the next one from arriving unguarded.

`make check` invokes `python3 tools/rules_paths_check.py` and its neighbours with
whatever bare `python3` is on PATH - no virtualenv, no install step - and CI's
floor section does the same for `tools/doc_check.py` and more.
This suite, by contrast, runs under the project virtualenv on the version
`pyproject.toml` requires, so a tool that has become unparseable by the older
interpreter passes every test and fails only at the end of `make check`, with a
`SyntaxError` in a file nothing appeared to have touched.

That is not hypothetical. The repository targets 3.14, where PEP 758 makes the
parentheses in `except (OSError, TimeoutError):` redundant; `ruff format` at
that target removes them, and 3.11 cannot parse the result.
`subprojects/docket/` was broken this exact way once and now carries its own
`ruff.toml` and `tests/test_portability.py`. `tools/` makes the same promise
and, until this file, had the same exposure with the guard written for one file
and one construct.

Four checks. Three approximate the bare-interpreter run cheaply enough to sit
in `make check` before a push: the formatter target agrees with the declared
floor, every file here parses at it, and nothing here imports a package that
exists only inside the project virtualenv. The fourth holds
`.github/workflows/quality.yml`'s floor section to that same declared floor -
that section *performs* the run the other three approximate, so it, and not
they, is what proves the promise. It was a separate `floor` job until
`PL-D551` folded it into `checks`, ahead of the uv install so that no
virtualenv exists yet to leak from.

The approximations stay because they are not redundant: they name the offending
file, import or construct where a traceback from CI would not, they run before
a push rather than after one, and they reach a file or a lazily-imported branch
that section's four commands never touch.

**The promise is about what a tool depends on, not about what it can read**,
and the difference decides where a tool is invoked from. Everything here may
import only the standard library and must parse at the floor; that is what
these checks hold, and it is what lets a bare checkout run them. It does not
follow that every tool may *run* at the floor. One that parses repository
source with `ast` can only run under an interpreter that understands that
source, and `src/` is free to use the language `.python-version` pins.
`ast.parse`'s `feature_version` cannot bridge that: it only ever narrows the
syntax accepted, so it cannot teach an older parser a newer language.

So the tools that parse repository source, such as `contrast_check.py` and
`regex_check.py`, are invoked through `uv run python` in both `make check` and
`.github/workflows/quality.yml`. Those two files' `uv run python` lines are
the list of them. The tools are deliberately absent from that workflow's floor
section, while staying standard-library-only and floor-parseable themselves,
which is what keeps them in scope here. A tool added to that group belongs on
the `uv run python` lines in both files and in neither floor section.

`doc_check.py` and `possessive_section_check.py` are the exception, run both
ways. They parse repository source too - every module's docstrings, for the
citations in them - and CI's floor section runs them bare all the same, where
each names on a "Not checked" line the files the floor parser cannot read and
passes. Both gates also run them through `uv run python`, which is the run that
checks those files (`PL-MB3F`).

`PL-Y0RZ` established this for `import_boundary_check.py`. `PL-L17Q` found
`contrast_check.py` still at the floor, green only because `app/theme.py` and
`app/simulation_view.py` happened to carry no 3.12+ syntax; one PEP 695
generic added to either would have failed the floor section on a tool its
author had not touched. `PL-JBZK`, `PL-97VB`, `PL-FZ6T`, `PL-8XPQ`, `PL-7922` and
`PL-40SJ` added the other six, and `PL-7JYV` added `regex_check.py`, each for
the same reason about its own input.
"""

from __future__ import annotations

import ast
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

import yaml
from docket.digits import whole_number

REPO_ROOT = Path(__file__).resolve().parents[2]
#: The directories whose `*.py` runs under bare `python3`. Each declares its
#: own `ruff.toml`, and both are held to the floor below.
BARE_ROOTS = (REPO_ROOT / "tools", REPO_ROOT / ".claude" / "hooks")
SOURCES = sorted(path for root in BARE_ROOTS for path in root.rglob("*.py"))

#: The tools and hooks may import these modules, though none is in the standard
#: library, because a fresh clone contains them. A module added to this set must
#: be present in a fresh clone and depend on nothing outside the standard
#: library. `docket` is in the tree under `subprojects/docket/src` and uses
#: only the standard library. The documentation check (`tools/doc_check.py`)
#: reads the release-train grammar and the tag list from it by inserting that
#: path, without installing anything. `hook_input` meets both conditions too.
#: It is in `.claude/hooks/` and names where the guards log their refusals. A
#: tool, `tools/hook_blocks.py`, reads that location from it by inserting
#: `.claude/hooks/`, so the log has one home (`PL-SG93`). `open_pull_requests`
#: is the repository's one GitHub client (`tools/open_pull_requests.py`), and
#: every tool that queries GitHub imports it (`PL-S3TF`). `email_screen` is the
#: one email screen (`tools/email_screen.py`), which imports only the standard
#: library and `hook_input`. The gh guard in `.claude/hooks/` screens a `gh api`
#: write with it, through the `tools/` path that `guard.py` inserts (`PL-WBL6`).
VENDORED = frozenset({"docket", "email_screen", "hook_input", "open_pull_requests"})


def _bare_python_floor() -> tuple[int, int]:
    """The oldest interpreter anything under `tools/` may assume.

    Read from `subprojects/docket/pyproject.toml` rather than declared again
    here: `tools/doc_check.py` imports `docket.roadmap`, so the interpreter that
    can run the tools is exactly the interpreter that can run that package.
    Raising the floor there raises it here, and reading it is what keeps the two
    from drifting apart the way the guard itself did.
    """
    with (REPO_ROOT / "subprojects" / "docket" / "pyproject.toml").open("rb") as handle:
        requires = tomllib.load(handle)["project"]["requires-python"]
    lowest = requires.partition(">=")[2].partition(",")[0].strip()
    return _major_minor(lowest.split("."), requires)


def _major_minor(parts: list[str], source: str) -> tuple[int, int]:
    """The major and minor numbers that the first two of `parts` spell.

    A part that is not a whole number fails the test, naming `source`.
    """
    numbers = [whole_number(part) for part in parts[:2]]
    assert len(numbers) == 2, source
    major, minor = numbers
    assert major is not None and minor is not None, source
    return major, minor


def _ruff_target(root: Path) -> tuple[int, int]:
    """The Python version the formatter may emit syntax for under `root`.

    Resolved through `extend`, because `.claude/hooks/ruff.toml` inherits the
    pin from `tools/ruff.toml` rather than restating it: reading only the local
    key would report the inheriting config as declaring no target at all.
    """
    while True:
        with (root / "ruff.toml").open("rb") as handle:
            config = tomllib.load(handle)
        if "target-version" in config:
            break
        root = (root / config["extend"]).resolve().parent
    target = config["target-version"]
    digits = target.removeprefix("py")
    assert digits != target, target
    return _major_minor([digits[:1], digits[1:]], target)


def test_the_formatter_target_matches_the_declared_floor() -> None:
    """A formatter aimed past the floor rewrites the source into syntax it cannot run.

    Asked of every bare-interpreter directory, so a second one cannot be added
    with the repository's own 3.14 target left in force.
    """
    for root in BARE_ROOTS:
        assert _ruff_target(root) == _bare_python_floor(), root


def test_there_are_sources_to_check() -> None:
    assert SOURCES, "no bare-interpreter scripts found; the glob is wrong"
    for root in BARE_ROOTS:
        assert any(path.is_relative_to(root) for path in SOURCES), root


def test_every_tool_parses_under_the_interpreter_that_actually_runs_it() -> None:
    """Every file under every bare-interpreter directory, not the one that broke.

    `feature_version` is not a full older-interpreter parser - it gates the
    syntax CPython's own parser version-checks, PEP 758 among them - so this
    catches the rewrite that has actually happened here rather than proving
    compatibility in general. Proof for the files the CI floor section runs is
    that section parsing them for real; this covers every file under `tools/`
    and `.claude/hooks/`, including the ones it never invokes.
    """
    floor = _bare_python_floor()

    for path in SOURCES:
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=floor)


def _imported_roots(tree: ast.Module) -> Iterator[str]:
    """The top-level module name of every absolute import in `tree`.

    `import a.b` and `from a.b import c` both reach `a`, which is the name that
    has to be resolvable; the submodule cannot be present without it. Relative
    imports are skipped: `tools/` is a directory of scripts with no package
    around them, so a relative import there resolves to nothing and fails on
    the first run rather than only in a bare checkout, which is the failure
    this test exists to catch.
    """
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield alias.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            yield (node.module or "").split(".")[0]


def test_no_tool_imports_outside_the_standard_library() -> None:
    """The no-dependency promise is what lets a bare checkout run these.

    CI's floor section runs `python3 tools/doc_check.py check` under the
    declared floor, with no virtualenv and no install step, so an import
    satisfied only by `uv sync` turns that step into a `ModuleNotFoundError` in
    a file this whole suite passes - the import twin of the `SyntaxError`
    above.

    `sys.stdlib_module_names` rather than a hand-written allowlist: it is a
    frozenset the interpreter maintains, so nothing here goes stale as the
    standard library grows. It answers for the interpreter running this test
    and not for the floor, so a module added to the standard library between
    the two passes here - `annotationlib` and `compression`, at 3.14 against a
    3.11 floor. That is a bound rather than a hole: the CI floor section imports
    the tools at the floor for real and decides outright what this frozenset can
    only approximate. What is left to this test is naming the file and the
    import, and covering what that section's commands never reach.
    """
    allowed = sys.stdlib_module_names | VENDORED

    for path in SOURCES:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        # A sibling in the same directory is importable by construction:
        # `python3 tools/x.py` puts `tools/` first on `sys.path`, so a module
        # beside it needs no install and is in every fresh clone. Read from the
        # tree rather than listed, because a hand-maintained list of in-tree
        # names is the drift `PL-JBZK` records - and scoped per directory,
        # since a hook imports a `tools/` module only by inserting its path,
        # which `VENDORED` names.
        beside = {sibling.stem for sibling in path.parent.glob("*.py")} - {path.stem}
        for root in _imported_roots(tree):
            assert root in allowed | beside, (
                f"{path.relative_to(REPO_ROOT)} imports '{root}', which is neither in the "
                f"standard library nor in-tree; `python3 {path.relative_to(REPO_ROOT)}` "
                "cannot run in a checkout with no virtualenv"
            )


def _python_versions(node: object) -> Iterator[object]:
    """Each value of a `python-version` key anywhere in `node`, in document order."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "python-version":
                yield value
            else:
                yield from _python_versions(value)
    elif isinstance(node, list):
        for value in node:
            yield from _python_versions(value)


def _concrete_pins(workflow: Path) -> list[str]:
    """Every concrete `major.minor` `python-version:` pin in one workflow file.

    The file is read with PyYAML, so a comment about deliberately *not*
    setting this input is never read as a pin. `3.x` and similar are
    deliberately left out: `drift.yml` pins `'3.x'` to run on the *newest*
    interpreter, which is the whole point of that job, and holding it to the
    floor would invert it. A pin must be quoted, because YAML reads a bare
    `3.10` as the number 3.1.
    """
    pins = []
    for value in _python_versions(yaml.safe_load(workflow.read_text(encoding="utf-8"))):
        assert isinstance(value, str), (
            f"{workflow.name} pins python-version to {value!r}, which YAML read as a "
            "number; quote it"
        )
        parts = value.split(".")
        if len(parts) == 2 and all(whole_number(part) is not None for part in parts):
            pins.append(value)
    return pins


def _workflows() -> list[Path]:
    found = sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml"))
    assert found, "no workflows found; the glob is wrong"
    return found


def _ci_floor_pin() -> str:
    """The Python version `.github/workflows/quality.yml` installs for its floor section.

    Asserting there is exactly one such pin is load-bearing rather than
    defensive: since `PL-D551` merged the floor steps into `checks`, the floor
    interpreter and the project interpreter share a job, and a second concrete
    pin added here would split the floor in two without anything else noticing.
    """
    pins = _concrete_pins(REPO_ROOT / ".github" / "workflows" / "quality.yml")
    assert len(pins) == 1, f"expected exactly one python-version pin in the workflow, found {pins}"
    return pins[0]


def test_the_ci_floor_job_pins_the_declared_floor() -> None:
    """The job that proves the promise has to be running the interpreter it is about.

    Raising `requires-python` in `subprojects/docket/pyproject.toml` without
    touching the workflow would leave CI exercising an interpreter the project
    no longer supports, and the new floor guarded by nothing - the same drift
    the formatter-target check above exists to catch, one layer out.

    Exactly one pin, deliberately: no job sets a `python-version` input on
    `setup-uv`, because doing so would set `UV_PYTHON` and override
    `.python-version`. A second pin appearing anywhere in this file means that
    invariant has been broken or a third job has arrived unexamined, and either
    is worth stopping for.
    """
    major, minor = _bare_python_floor()

    assert _ci_floor_pin() == f"{major}.{minor}"


def test_every_concrete_workflow_pin_is_the_declared_floor() -> None:
    """One pin held to the floor is not enough once there is more than one workflow.

    `PL-79N5` is why this exists. `PL-3V8K` split the pull-request title check
    into its own workflow and dropped `uv` with it, correctly, since the script
    is standard library only - but that left it running on whatever interpreter
    the runner image shipped, under neither `.python-version` nor the floor.
    Pinning it fixes that and introduces a *second* constant that can drift from
    `subprojects/docket/pyproject.toml`, which is the defect one layer out.

    The predecessor of this test read `quality.yml` alone, so a pin anywhere
    else was unheld by construction. This reads every workflow, which also means
    a workflow added later is covered without anyone remembering to come here.

    Only concrete `major.minor` pins are held. `drift.yml` pins `3.x` to run on
    the newest interpreter available, which is that job's entire purpose.
    """
    floor = "{}.{}".format(*_bare_python_floor())

    offenders = {
        workflow.name: pins
        for workflow in _workflows()
        if (pins := [pin for pin in _concrete_pins(workflow) if pin != floor])
    }

    assert not offenders, (
        f"every concrete python-version pin must be the declared floor {floor}; found {offenders}"
    )


def test_the_merge_hold_job_runs_on_the_product_interpreter() -> None:
    """`PL-RTYG`: the merge gate parses product tests, so it needs the product's Python.

    On the docket floor (3.11) the job could not parse a product test that
    reuses an f-string's own quote, valid from Python 3.12, and held a pull
    request the owner had approved.
    """
    workflow = (REPO_ROOT / ".github" / "workflows" / "merge-hold.yml").read_text(encoding="utf-8")

    assert "python-version-file: .python-version" in workflow
    assert _concrete_pins(REPO_ROOT / ".github" / "workflows" / "merge-hold.yml") == []

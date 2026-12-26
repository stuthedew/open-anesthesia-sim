"""`tools/import_boundary_check.py` must accuse only what it can prove.

Two failure directions matter here and they are not symmetric. Missing a real
import leaves the boundary unguarded while `make check` reports it green, which
is the false-green the tool exists to remove. Accusing an import that is not
there is louder but cheaper: it fails a build somebody then reads.

The third direction is the one a boundary check is uniquely prone to and the
reason `analyze` reports an empty tree as an error: a check that inspects
nothing passes, and passing over nothing is indistinguishable from passing.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest
from import_boundary_check import (
    BOUNDARIES,
    STEPPING_MODULES,
    Boundary,
    analyze,
    format_report,
    main,
    module_imports,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _tree(root: Path, **modules: str) -> None:
    """Write a synthetic package, one keyword argument per module."""
    package = root / "src" / "pkg"
    package.mkdir(parents=True)
    for name, source in modules.items():
        (package / f"{name}.py").write_text(source, encoding="utf-8")


def _reaches(source: str, package: str, importer: str | None = None) -> bool:
    """Does any import in `source`, read as a module of package `importer`, reach `package`?"""
    return any(entry.reaches(package) for entry in module_imports(source, package=importer))


def _boundary(*allowed: str, package: str = "pydantic") -> Boundary:
    return Boundary(package=package, tree="src/pkg", allowed=allowed, why="a test fixture")


def _allowed_modules(package: Path) -> Path:
    """The modules the real allowances name, each making its imports, plus `layout/`.

    Every test that runs `main` against the real `BOUNDARIES` needs them,
    because an allowance naming a module that is absent, or one that no longer
    makes the import, is itself an error - which is what keeps a stale
    allowance from rotting, and what a fixture has to satisfy to be about
    anything else. A module under `layout/` for the same reason: the two
    boundaries declared over that package would otherwise each report a tree
    with nothing in it, which is an error too.
    """
    core = package / "core"
    core.mkdir(parents=True, exist_ok=True)
    (core / "parameters.py").write_text("from pydantic import BaseModel\n", encoding="utf-8")
    (package / "app_metadata.py").write_text("import subprocess\n", encoding="utf-8")
    layout = package / "layout"
    layout.mkdir(parents=True, exist_ok=True)
    (layout / "model.py").write_text("from dataclasses import dataclass\n", encoding="utf-8")
    app = package / "app"
    app.mkdir(parents=True, exist_ok=True)
    (app / "area_layout.py").write_text(
        "from PySide6.QtWidgets import QSplitter, QSplitterHandle\n", encoding="utf-8"
    )
    (app / "currency_code.py").write_text(
        "from babel.numbers import get_currency_precision\n", encoding="utf-8"
    )
    (app / "controller.py").write_text(
        "from anesthesia_sim.core.prediction import predicted_states\n"
        "from anesthesia_sim.core.simulation import SimulationState\n"
        "from anesthesia_sim.core.stored_states import StoredStates\n"
        "from anesthesia_sim.core.uptake_system import AgentUptakeSystem\n",
        encoding="utf-8",
    )
    return app


class TestModuleImports:
    """Every form that reaches a package, and every form that does not."""

    @pytest.mark.parametrize(
        ("source", "expected"),
        [
            ("import pydantic", "pydantic"),
            ("import pydantic.fields", "pydantic"),
            ("import pydantic as p", "pydantic"),
            ("from pydantic import BaseModel", "pydantic"),
            ("from pydantic.fields import Field", "pydantic"),
            ("from importlib import import_module\nx = import_module('pydantic')", "pydantic"),
            ("import importlib\nx = importlib.import_module('pydantic.fields')", "pydantic"),
            ("x = __import__('pydantic')", "pydantic"),
        ],
    )
    def test_reaches_the_package(self, source: str, expected: str) -> None:
        assert _reaches(source, expected)

    @pytest.mark.parametrize(
        "source",
        [
            "from . import pydantic",
            "from .pydantic import thing",
            "from ..core.pydantic import thing",
            "import importlib\nx = importlib.import_module('.pydantic', __package__)",
            "name = 'pyd' + 'antic'\nimport importlib\nx = importlib.import_module(name)",
            "import importlib\nx = importlib.import_module()",
            "pydantic = 1\nresult = pydantic + 1",
            "'a docstring mentioning pydantic'",
        ],
    )
    def test_does_not_reach_the_package(self, source: str) -> None:
        assert not _reaches(source, "pydantic")

    def test_a_computed_dynamic_name_is_a_stated_limit(self) -> None:
        """Not a defect to fix later: a computed name is undecidable from source.

        Recorded as a test so that a future reader meeting the gap knows it was
        chosen rather than overlooked. The guard is against an accidental
        import, not against a module determined to evade it.
        """
        found = module_imports("import importlib\nx = importlib.import_module(chosen_name)")
        assert [entry.names for entry in found] == [("importlib",)]

    def test_an_import_guarded_by_type_checking_still_counts(self) -> None:
        """No runtime dependency, but the module's API now mentions the type."""
        source = (
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            "    from pydantic import BaseModel\n"
        )
        assert _reaches(source, "pydantic")

    def test_an_import_inside_a_function_still_counts(self) -> None:
        source = "def load():\n    import pydantic\n    return pydantic\n"
        assert _reaches(source, "pydantic")

    def test_the_reported_line_is_the_import_statement(self) -> None:
        source = "import json\n\n\nfrom pydantic import BaseModel\n"
        (found,) = [entry for entry in module_imports(source) if entry.reaches("pydantic")]
        assert found.line == 4
        assert found.statement == "from pydantic import BaseModel"

    @pytest.mark.parametrize(
        ("source", "importer"),
        [
            ("from anesthesia_sim.app import formatting", None),
            ("from anesthesia_sim import app", None),
            ("import anesthesia_sim.app.formatting", None),
            ("from ..app import formatting", "anesthesia_sim.core"),
            ("from .. import app", "anesthesia_sim.core"),
            ("from ...app.formatting import x", "anesthesia_sim.core.tissue"),
            ("import importlib\nx = importlib.import_module('anesthesia_sim.app')", None),
        ],
    )
    def test_a_dotted_boundary_is_reached_by_every_form(
        self, source: str, importer: str | None
    ) -> None:
        """A root-only reading saw `anesthesia_sim` in every one of these (`PL-YXFF`)."""
        assert _reaches(source, "anesthesia_sim.app", importer)

    @pytest.mark.parametrize(
        ("source", "importer"),
        [
            ("from anesthesia_sim import app_metadata", None),
            ("from anesthesia_sim.core import units", None),
            ("from . import units", "anesthesia_sim.core"),
            ("from .... import app", "anesthesia_sim.core"),
        ],
    )
    def test_a_dotted_boundary_is_not_reached_by_a_neighbour(
        self, source: str, importer: str | None
    ) -> None:
        """A prefix continues past a dot or not at all; a climb past the top resolves to nothing."""
        assert not _reaches(source, "anesthesia_sim.app", importer)

    def test_one_statement_is_one_entry_however_many_names_match(self) -> None:
        (entry,) = module_imports("from pydantic import BaseModel, Field\n")
        assert entry.names == ("pydantic", "pydantic.BaseModel", "pydantic.Field")

    def test_unparseable_source_raises_rather_than_reporting_clean(self) -> None:
        """A file the parser cannot read is not a file with no imports."""
        with pytest.raises(SyntaxError):
            module_imports("def broken(:\n")


class TestAnalyze:
    def test_the_repository_holds_its_declared_boundaries(self) -> None:
        report = analyze(REPO_ROOT)
        assert not report.errors, format_report(report)
        assert report.scanned > 0

    def test_the_declared_boundaries_are_the_ones_this_file_is_about(self) -> None:
        """The rules, stated where a reader will look for them.

        A boundary added or dropped without a reason written beside it fails
        here, which is the point: `BOUNDARIES` is a specification, and a
        specification that can be edited without anybody noticing is prose.
        """
        assert tuple(boundary.package for boundary in BOUNDARIES) == (
            "pydantic",
            "subprocess",
            "time",
            "datetime",
            "random",
            "secrets",
            "uuid",
            "flet",
            "flet_charts",
            "PySide6",
            "pyqtgraph",
            "numpy",
            "babel",
            "anesthesia_sim.app",
            "PySide6",
            "pyqtgraph",
            "PySide6.QtWidgets.QSplitter",
            "PySide6.QtWidgets.QSplitterHandle",
            "anesthesia_sim.app",
            "anesthesia_sim.core.prediction",
            "anesthesia_sim.core.simulation",
            "anesthesia_sim.core.stored_states",
            "anesthesia_sim.core.uptake_system",
        )
        by_package = {boundary.package: boundary for boundary in BOUNDARIES}
        assert by_package["pydantic"].allowed == ("src/anesthesia_sim/core/parameters.py",)
        assert by_package["subprocess"].allowed == ("src/anesthesia_sim/app_metadata.py",)
        assert by_package["babel"].allowed == ("src/anesthesia_sim/app/currency_code.py",)
        assert by_package["flet"].allowed == ()
        assert by_package["flet_charts"].allowed == ()
        assert by_package["PySide6.QtWidgets.QSplitter"].allowed == (
            "src/anesthesia_sim/app/area_layout.py",
        )
        assert by_package["PySide6.QtWidgets.QSplitterHandle"].allowed == (
            "src/anesthesia_sim/app/area_layout.py",
        )
        assert all(boundary.why.strip() for boundary in BOUNDARIES)

    @pytest.mark.parametrize("package", ["flet", "flet_charts"])
    def test_the_flet_boundaries_permit_no_module_in_the_whole_package(self, package: str) -> None:
        """Nothing under `src/` may import Flet once the port is complete (`PL-7SVX`).

        The whole package rather than `core/`, and no module at all rather
        than a list: the interface left Flet with `PL-25KS`, so an import
        anywhere is the toolkit coming back rather than a widget in the
        wrong place. Two boundaries because Flet is two distributions, and
        the Flet chart module imported one without the other (`PL-9KDK`).
        """
        (boundary,) = [entry for entry in BOUNDARIES if entry.package == package]
        assert boundary.tree == "src/anesthesia_sim"
        assert boundary.allowed == ()

    @pytest.mark.parametrize(
        "package",
        ["time", "datetime", "random", "secrets", "uuid", "PySide6", "pyqtgraph", "numpy"],
    )
    def test_the_clock_and_generator_boundaries_permit_no_module_under_core(
        self, package: str
    ) -> None:
        """`CLAUDE.md`'s never-wall-clock rule, and the reproducibility guarantee, measured.

        `docs/VERIFICATION.md` § "The reproducibility guarantee" states the guarantee.
        The tree is `core/` and not the whole package deliberately: the
        interface schedules its ticks with the wall clock, which the guarantee
        permits. Widening this to `src/anesthesia_sim` would fail on a real
        import the design allows; narrowing the packages would leave a route in.

        Found by its tree as well as its package, because the toolkit's two
        packages are also refused in `layout/`, by entries of their own that
        the test below holds.
        """
        (boundary,) = [
            entry
            for entry in BOUNDARIES
            if entry.package == package and entry.tree == "src/anesthesia_sim/core"
        ]
        assert boundary.tree == "src/anesthesia_sim/core"
        assert boundary.allowed == ()

    @pytest.mark.parametrize("package", ["PySide6", "pyqtgraph"])
    def test_the_toolkit_boundaries_permit_no_module_in_the_layout_package(
        self, package: str
    ) -> None:
        """The layout is a pure-Python model, so neither route into Qt reaches it (`PL-1FT6`).

        `PL-C842` made the model the layout's one source of truth rather than
        the widget tree; a layout module importing Qt would make the widgets a
        second one. pyqtgraph is the second route because it imports Qt at
        module load.
        """
        (boundary,) = [
            entry
            for entry in BOUNDARIES
            if entry.package == package and entry.tree == "src/anesthesia_sim/layout"
        ]
        assert boundary.allowed == ()
        assert boundary.why.strip()

    @pytest.mark.parametrize(
        "statement",
        [
            "from anesthesia_sim.core.uptake_system import AgentUptakeSystem",
            "from anesthesia_sim.core import prediction",
            "import anesthesia_sim.core.simulation",
            "from ..core.stored_states import StoredStates",
        ],
    )
    def test_a_view_importing_what_steps_the_model_is_refused(
        self, tmp_path: Path, statement: str
    ) -> None:
        """A View that can step the model can show a value the run did not record (`PL-CD5H`)."""
        app = _allowed_modules(tmp_path / "src" / "anesthesia_sim")
        (app / "playback.py").write_text(f"{statement}\n", encoding="utf-8")

        (violation,) = analyze(tmp_path).violations

        assert violation.path == "src/anesthesia_sim/app/playback.py"
        assert violation.boundary.package.rpartition(".")[2] in STEPPING_MODULES

    def test_the_controller_and_the_length_of_a_step_are_let_through(self, tmp_path: Path) -> None:
        """`core/simulation_step.py` starts with a confined module's name and is not one."""
        app = _allowed_modules(tmp_path / "src" / "anesthesia_sim")
        (app / "playback.py").write_text(
            "from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S\n", encoding="utf-8"
        )

        report = analyze(tmp_path)

        assert not report.errors, format_report(report)

    def test_a_boundary_permitting_no_module_admits_nothing(self, tmp_path: Path) -> None:
        """An empty `allowed` is a confinement out of the tree, not a disabled rule."""
        _tree(tmp_path, compartment="import time\n", other="import json\n")
        report = analyze(tmp_path, [_boundary(package="time")])
        (violation,) = report.violations
        assert violation.path == "src/pkg/compartment.py"
        assert violation.imported.line == 1
        assert report.errors

    def test_a_boundary_permitting_no_module_has_no_allowance_to_go_stale(
        self, tmp_path: Path
    ) -> None:
        """The unused- and missing-allowance branches have nothing to iterate."""
        _tree(tmp_path, other="import json\n")
        report = analyze(tmp_path, [_boundary(package="time")])
        assert not report.errors
        assert report.unused == () and report.unenforced == ()

    def test_an_import_outside_the_allowed_module_is_a_violation(self, tmp_path: Path) -> None:
        _tree(
            tmp_path,
            allowed="from pydantic import BaseModel\n",
            other="import json\n\nfrom pydantic import BaseModel\n",
        )
        report = analyze(tmp_path, [_boundary("src/pkg/allowed.py")])
        (violation,) = report.violations
        assert violation.path == "src/pkg/other.py"
        assert violation.imported.line == 3
        assert report.errors

    def test_every_offending_import_in_one_module_is_reported(self, tmp_path: Path) -> None:
        """One line per site: a reader fixing this needs all of them, not the first."""
        _tree(
            tmp_path,
            allowed="import pydantic\n",
            other="import pydantic\nfrom pydantic import BaseModel\n",
        )
        report = analyze(tmp_path, [_boundary("src/pkg/allowed.py")])
        assert [entry.imported.line for entry in report.violations] == [1, 2]

    def test_the_allowed_module_may_make_the_import(self, tmp_path: Path) -> None:
        _tree(tmp_path, allowed="from pydantic import BaseModel\n", other="import json\n")
        report = analyze(tmp_path, [_boundary("src/pkg/allowed.py")])
        assert not report.errors

    def test_an_untracked_module_is_not_read(self, tmp_path: Path) -> None:
        """`PL-9NZ3`: the tree is what the repository holds, read from `tracked_files`.

        A scratch file a session has not added is nobody's to accuse, and the
        same walk read another checkout under `.claude/worktrees/` as this one.
        """
        _tree(tmp_path, allowed="from pydantic import BaseModel\n", other="import json\n")
        for command in (
            ("init", "-q"),
            ("add", "-A"),
            ("-c", "user.email=t@example.invalid", "-c", "user.name=T", "commit", "-qm", "init"),
        ):
            subprocess.run(("git", *command), cwd=tmp_path, check=True, capture_output=True)
        (tmp_path / "src" / "pkg" / "scratch.py").write_text("import pydantic\n", encoding="utf-8")
        report = analyze(tmp_path, [_boundary("src/pkg/allowed.py")])
        assert not report.errors
        assert report.scanned == 2

    def test_an_allowance_naming_a_missing_file_is_an_error(self, tmp_path: Path) -> None:
        """A rename would otherwise move the exception somewhere nothing checks."""
        _tree(tmp_path, other="import json\n")
        report = analyze(tmp_path, [_boundary("src/pkg/renamed_away.py")])
        assert [path for _, path in report.unenforced] == ["src/pkg/renamed_away.py"]
        assert report.errors

    def test_an_allowance_no_longer_used_is_an_error(self, tmp_path: Path) -> None:
        """The `KNOWN_SHORTFALLS`-that-starts-passing rule, for allowances."""
        _tree(tmp_path, allowed="import json\n", other="import json\n")
        report = analyze(tmp_path, [_boundary("src/pkg/allowed.py")])
        assert [path for _, path in report.unused] == ["src/pkg/allowed.py"]
        assert report.errors

    def test_a_tree_with_no_python_files_is_an_error(self, tmp_path: Path) -> None:
        """The failure this check is uniquely prone to: passing over nothing."""
        (tmp_path / "src").mkdir()
        report = analyze(tmp_path, [_boundary("src/pkg/allowed.py")])
        assert len(report.empty) == 1
        assert report.scanned == 0
        assert report.errors

    def test_nesting_trees_do_not_inflate_the_module_count(self, tmp_path: Path) -> None:
        """`scanned` is evidence of how much source is guarded, so it counts files.

        Two boundaries over nesting trees read the same module. A count of
        module-*reads* would grow when a boundary was added rather than when
        the source did, which is the one thing the number is for.
        """
        _tree(tmp_path, one="import json\n", two="import json\n")
        outer = _boundary(package="time")
        inner = Boundary(package="random", tree="src", allowed=(), why="a nesting fixture")
        assert analyze(tmp_path, [outer, inner]).scanned == 2

    def test_a_module_importing_something_else_is_not_a_violation(self, tmp_path: Path) -> None:
        _tree(
            tmp_path, allowed="import pydantic\n", other="import pydantic_settings\nimport json\n"
        )
        report = analyze(tmp_path, [_boundary("src/pkg/allowed.py")])
        assert not report.violations

    def test_nested_modules_are_walked(self, tmp_path: Path) -> None:
        _tree(tmp_path, allowed="import pydantic\n")
        nested = tmp_path / "src" / "pkg" / "deep"
        nested.mkdir()
        (nested / "buried.py").write_text("from pydantic import BaseModel\n", encoding="utf-8")
        report = analyze(tmp_path, [_boundary("src/pkg/allowed.py")])
        assert [entry.path for entry in report.violations] == ["src/pkg/deep/buried.py"]


class TestFormatReport:
    def test_a_clean_run_leads_with_its_verdict(self) -> None:
        report = analyze(REPO_ROOT)
        first = format_report(report).splitlines()[0]
        assert first.startswith(f"import boundaries: {len(BOUNDARIES)} declared,")
        assert first.endswith("0 errors")

    def test_a_violation_names_the_file_the_line_and_the_reason(self, tmp_path: Path) -> None:
        _tree(tmp_path, allowed="import pydantic\n", other="from pydantic import BaseModel\n")
        boundary = _boundary("src/pkg/allowed.py")
        rendered = format_report(analyze(tmp_path, [boundary]), [boundary])
        assert "src/pkg/other.py:1" in rendered
        assert "a test fixture" in rendered
        assert "src/pkg/allowed.py" in rendered

    def test_a_boundary_permitting_nothing_says_so_rather_than_naming_an_empty_list(
        self, tmp_path: Path
    ) -> None:
        """`", ".join(())` would render "allowed only in , because" - a defect."""
        _tree(tmp_path, compartment="import time\n")
        boundary = _boundary(package="time")
        rendered = format_report(analyze(tmp_path, [boundary]), [boundary])
        assert "permitted in no module under src/pkg/, because" in rendered
        assert "allowed only in ," not in rendered
        assert "a test fixture" in rendered

    def test_each_error_kind_says_what_to_do_about_it(self, tmp_path: Path) -> None:
        _tree(tmp_path, allowed="import json\n")
        boundary = _boundary("src/pkg/allowed.py", "src/pkg/gone.py")
        rendered = format_report(analyze(tmp_path, [boundary]), [boundary])
        assert "absent from the tree" in rendered
        assert "remove the entry" in rendered


class TestMain:
    def test_a_clean_tree_exits_zero(self, capsys: pytest.CaptureFixture[str]) -> None:
        assert main(["--root", str(REPO_ROOT)]) == 0
        assert "0 errors" in capsys.readouterr().out

    def test_a_violation_exits_one(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Against the real `BOUNDARIES`, which `main` does not let a caller replace."""
        package = tmp_path / "src" / "anesthesia_sim"
        app = _allowed_modules(package)
        (package / "core" / "tissue.py").write_text("import time\n", encoding="utf-8")
        (app / "main.py").write_text("from pydantic import BaseModel\n", encoding="utf-8")
        assert main(["--root", str(tmp_path)]) == 1
        out = capsys.readouterr().out
        assert "src/anesthesia_sim/core/tissue.py:1" in out
        assert "src/anesthesia_sim/app/main.py:1" in out
        # Exactly the two planted violations, so the fixture is not passing
        # on some stale-allowance error the real table raises about itself.
        assert "2 errors" in out

    def test_the_toolkit_and_its_numerics_are_refused_under_core(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The port's three packages, refused in a compartment before any of them exists.

        Written against the real `BOUNDARIES` and a tree in which no module
        under `src/` imports any of the three yet, which is the state the
        boundary was declared in: it has to fail the first commit that lets
        one in, not describe what the port already did (`PL-9KDK`).
        """
        package = tmp_path / "src" / "anesthesia_sim"
        _allowed_modules(package)
        (package / "core" / "tissue.py").write_text(
            "import numpy as np\nfrom PySide6.QtCore import QObject\nimport pyqtgraph\n",
            encoding="utf-8",
        )
        assert main(["--root", str(tmp_path)]) == 1
        out = capsys.readouterr().out
        assert "src/anesthesia_sim/core/tissue.py:1: import numpy" in out
        assert "src/anesthesia_sim/core/tissue.py:2: from PySide6.QtCore import QObject" in out
        assert "src/anesthesia_sim/core/tissue.py:3: import pyqtgraph" in out

    def test_the_layout_package_may_not_import_the_toolkit(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Both routes into Qt, refused in a layout module, and only those two (`PL-1FT6`).

        Against the real `BOUNDARIES`, so the two entries are pinned
        end-to-end rather than by their declaration alone. The count is the
        planted pair and nothing else, so the fixture is not passing on an
        error the table raises about itself.
        """
        package = tmp_path / "src" / "anesthesia_sim"
        _allowed_modules(package)
        (package / "layout" / "adapter.py").write_text(
            "from PySide6.QtWidgets import QWidget\nimport pyqtgraph\n", encoding="utf-8"
        )
        assert main(["--root", str(tmp_path)]) == 1
        out = capsys.readouterr().out
        adapter = "src/anesthesia_sim/layout/adapter.py"
        assert f"{adapter}:1: from PySide6.QtWidgets import QWidget" in out
        assert f"{adapter}:2: import pyqtgraph" in out
        assert "PySide6 is permitted in no module under src/anesthesia_sim/layout/" in out
        assert "pyqtgraph is permitted in no module under src/anesthesia_sim/layout/" in out
        assert "2 errors" in out

    def test_only_the_adapter_may_import_the_splitter(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A splitter or its handle anywhere but the adapter is a View holding layout state.

        Against the real `BOUNDARIES` (`PL-L8RN`). A View module importing
        each class is refused once per import. The adapter, which
        `_allowed_modules` writes making both imports, is not refused, and
        neither is another class from the same Qt module, because the
        boundary is the class and not `QtWidgets`.
        """
        package = tmp_path / "src" / "anesthesia_sim"
        app = _allowed_modules(package)
        (app / "run_view.py").write_text(
            "from PySide6.QtWidgets import QSplitter\n"
            "from PySide6.QtWidgets import QSplitterHandle, QWidget\n",
            encoding="utf-8",
        )
        (app / "qt_widgets.py").write_text(
            "from PySide6.QtWidgets import QLabel, QWidget\n", encoding="utf-8"
        )
        assert main(["--root", str(tmp_path)]) == 1
        out = capsys.readouterr().out
        view = "src/anesthesia_sim/app/run_view.py"
        assert f"{view}:1: from PySide6.QtWidgets import QSplitter" in out
        assert f"{view}:2: from PySide6.QtWidgets import QSplitterHandle, QWidget" in out
        assert (
            "PySide6.QtWidgets.QSplitter is allowed only in src/anesthesia_sim/app/area_layout.py"
            in out
        )
        assert "qt_widgets.py" not in out
        assert "2 errors" in out

    def test_the_layout_package_may_not_import_the_interface(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """A View module reached from the layout, by each route, is refused (`PL-L8RN`).

        The layout knows a View kind only as a tag, so an import of a module
        under `app/` from `layout/`, absolute or relative, couples the two
        directly. The other direction, `app/` reading the layout, is how the
        adapter works and is not refused.
        """
        package = tmp_path / "src" / "anesthesia_sim"
        app = _allowed_modules(package)
        (package / "layout" / "tree.py").write_text(
            "from anesthesia_sim.app.run_view import RunView\nfrom ..app import qt_chart\n",
            encoding="utf-8",
        )
        (app / "simulation_view.py").write_text(
            "from anesthesia_sim.layout.model import LayoutModel\n", encoding="utf-8"
        )
        assert main(["--root", str(tmp_path)]) == 1
        out = capsys.readouterr().out
        tree = "src/anesthesia_sim/layout/tree.py"
        assert f"{tree}:1: from anesthesia_sim.app.run_view import RunView" in out
        assert f"{tree}:2: from ..app import qt_chart" in out
        assert (
            "anesthesia_sim.app is permitted in no module under src/anesthesia_sim/layout/" in out
        )
        assert "2 errors" in out

    def test_any_module_importing_flet_is_a_violation(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """Either Flet package, in any module under `src/`, is the toolkit coming back (`PL-7SVX`).

        The entry point and a chart module, because those are the two places
        Flet last lived (`PL-25KS`), and an allowance that quietly returned
        for one of them is what this pins against.
        """
        package = tmp_path / "src" / "anesthesia_sim"
        app = _allowed_modules(package)
        (app / "main.py").write_text("import flet as ft\n", encoding="utf-8")
        (app / "chart_panel.py").write_text("import flet_charts as fch\n", encoding="utf-8")
        assert main(["--root", str(tmp_path)]) == 1
        out = capsys.readouterr().out
        assert "src/anesthesia_sim/app/main.py:1: import flet" in out
        assert "src/anesthesia_sim/app/chart_panel.py:1: import flet_charts" in out
        assert "flet is permitted in no module under src/anesthesia_sim/" in out
        assert "flet_charts is permitted in no module under src/anesthesia_sim/" in out
        assert "2 errors" in out

    def test_the_interface_may_read_the_clock_the_compartments_may_not(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The asymmetry, pinned end-to-end so widening the tree cannot pass quietly.

        `docs/VERIFICATION.md` "The reproducibility guarantee" permits the interface
        its wall clock - what it forbids is a tick's real duration reaching the
        run - so a boundary that failed here would be enforcing a rule the
        design does not hold.
        """
        package = tmp_path / "src" / "anesthesia_sim"
        app = _allowed_modules(package)
        (app / "playback.py").write_text(
            "import time\n"
            "from datetime import datetime\n"
            "import random\n"
            "import secrets\n"
            "import uuid\n"
            "import numpy\n"
            "import pyqtgraph\n"
            "from PySide6 import QtWidgets\n",
            encoding="utf-8",
        )
        assert main(["--root", str(tmp_path)]) == 0
        assert "0 errors" in capsys.readouterr().out

    def test_the_compartments_may_not_import_the_interface(
        self, tmp_path: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        """The layering's one direction, by each route into it, and the other direction left open.

        `tests/unit/test_formatting.py` credited this tool with the rule while
        it read only root packages, to which both layers are `anesthesia_sim`
        (`PL-YXFF`); the relative form is the one a root-only reading skipped
        outright.
        """
        package = tmp_path / "src" / "anesthesia_sim"
        app = _allowed_modules(package)
        (package / "core" / "tissue.py").write_text(
            "from anesthesia_sim.app.formatting import format_percent\n"
            "from anesthesia_sim import app\n"
            "from ..app import formatting\n",
            encoding="utf-8",
        )
        (app / "formatting.py").write_text(
            "from anesthesia_sim.core import units\nfrom ..core.units import SECONDS_PER_HOUR\n",
            encoding="utf-8",
        )
        assert main(["--root", str(tmp_path)]) == 1
        out = capsys.readouterr().out
        tissue = "src/anesthesia_sim/core/tissue.py"
        assert f"{tissue}:1: from anesthesia_sim.app.formatting import format_percent" in out
        assert f"{tissue}:2: from anesthesia_sim import app" in out
        assert f"{tissue}:3: from ..app import formatting" in out
        assert "anesthesia_sim.app is permitted in no module under src/anesthesia_sim/core/" in out
        assert "3 errors" in out


def test_an_older_interpreter_is_named(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """Under a Python older than `requires-python`, the check names the one to use, not a crash.

    `ast` parses `src/` with the running interpreter's grammar, so the
    container's bare `python3` 3.13 raised a `SyntaxError` on 3.14 syntax that
    read as a failing check (`PL-62PF`).
    """

    monkeypatch.setattr("sys.argv", ["tools/import_boundary_check.py"])
    monkeypatch.setattr("sys.version_info", (3, 13, 18, "final", 0))

    status = main([])

    monkeypatch.undo()
    assert status == 2
    assert capsys.readouterr().out == (
        "import_boundary_check.py: this check parses src/, which needs Python 3.15 or newer, "
        "and this is Python 3.13. Run it as: uv run python tools/import_boundary_check.py\n"
    )

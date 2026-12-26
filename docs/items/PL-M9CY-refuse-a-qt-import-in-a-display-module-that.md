---
id: PL-M9CY
title: Refuse a Qt import in a display module that docs/ARCHITECTURE.md says loads no toolkit
priority: P3
effort: S
status: done
classes: defect
feature: executable-instructions
milestone: v0.7.7
touches: tests/unit/test_toolkit_free_modules.py, docs/ARCHITECTURE.md
deferred-from: v0.8.0 - filed 2026-12-26, after the 2026-12-10 freeze
added: 2026-12-26
closed: 2026-12-26
pr: 2473
payoff: a module that decides what the interface says cannot come to depend on Qt without a check failing
tests: tests/unit/test_toolkit_free_modules.py::test_only_the_modules_that_draw_need_qt
---

**Problem.** `docs/ARCHITECTURE.md` § "Data flow" says that the display modules it lists, all but `app/qt_chart.py` and `app/qt_widgets.py`, can be read and tested with no toolkit loaded. Nothing checks that. `BOUNDARIES` in `tools/import_boundary_check.py` keeps `PySide6` and `pyqtgraph` out of `core/` and `layout/` only.

**Why it matters.** These modules decide what the interface says about a run. A Qt import in one would tie that decision to a window, and the sentence would then be false with every check passing. A blind reviewer of `PL-RNPK`'s branch raised it.

**What to build.** A test that makes every import of `PySide6` and `pyqtgraph` fail, imports each module under `src/anesthesia_sim/app/`, and compares those that failed with a named list of the modules that need Qt.

**Route not taken.** Two entries in `BOUNDARIES` were planned first. That table is matched against import statements, so it cannot see a module that loads Qt through another module. Measured 2026-12-26: `app/view_contract.py` and `app/view_registry.py` import neither package themselves, and importing either one loads Qt.

**Done when.** `make check` fails when a module under `app/` that is not on the list needs Qt to be imported, or when a module on the list no longer needs it.

**Built 2026-12-26.** `tests/unit/test_toolkit_free_modules.py` holds the list of the 16 modules under `app/` that need Qt, and `docs/ARCHITECTURE.md` § "Data flow" names the test. Shown to fail both ways: with a Qt import added to a module that is not on the list, and with a listed module that no longer needs Qt.

**Blind review, 2026-12-26 (one pass).** Its one finding, optional, was that the failure message told a developer who adds a new drawing module to move the code elsewhere. The message now names both remedies: list a module that draws, or move the drawing code out of one that does not.

**Generator check.** Not a generator: one sentence had no check, and the test covers every module under `app/`.

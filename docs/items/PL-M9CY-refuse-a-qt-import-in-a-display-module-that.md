---
id: PL-M9CY
title: Refuse a Qt import in a display module that docs/ARCHITECTURE.md says loads no toolkit
status: untriaged
feature: executable-instructions
touches: tests/unit/test_toolkit_free_modules.py
added: 2026-12-26
---

**Problem.** `docs/ARCHITECTURE.md` § "Data flow" says that the display modules it lists, all but `app/qt_chart.py` and `app/qt_widgets.py`, can be read and tested with no toolkit loaded. Nothing checks that. `BOUNDARIES` in `tools/import_boundary_check.py` keeps `PySide6` and `pyqtgraph` out of `core/` and `layout/` only.

**Why it matters.** These modules decide what the interface says about a run. A Qt import in one would tie that decision to a window, and the sentence would then be false with every check passing. A blind reviewer of `PL-RNPK`'s branch raised it.

**What to build.** A test that makes every import of `PySide6` and `pyqtgraph` fail, imports each module under `src/anesthesia_sim/app/`, and compares those that failed with a named list of the modules that need Qt.

**Route not taken.** Two entries in `BOUNDARIES` were planned first. That table is matched against import statements, so it cannot see a module that loads Qt through another module. Measured 2026-12-26: `app/view_contract.py` and `app/view_registry.py` import neither package themselves, and importing either one loads Qt.

**Done when.** `make check` fails when a module under `app/` that is not on the list needs Qt to be imported, or when a module on the list no longer needs it.

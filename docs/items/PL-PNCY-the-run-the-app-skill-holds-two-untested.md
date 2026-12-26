---
id: PL-PNCY
title: The run-the-app skill holds two untested scripts that rebuild main()'s composition by hand, and tests/benchmarks/readme_screenshot.py holds a third copy
priority: P3
effort: S
status: done
classes: infra, test
feature: executable-instructions
milestone: v0.7.8
touches: tests/unit/test_bytecode_guard.py, tests/benchmarks/dashboard_screenshot.py, tests/benchmarks/test_dashboard_screenshot.py, tests/benchmarks/readme_screenshot.py, .claude/skills/run-the-app/SKILL.md
added: 2026-12-26
closed: 2026-12-26
pr: 2488
payoff: a session that shows an image of the interface shows what a user would see
tests: tests/benchmarks/test_dashboard_screenshot.py::test_the_image_shows_the_shipped_interface_at_the_time_asked_for
---

**Problem.** The run-the-app skill holds two untested scripts that rebuild main()'s composition by hand, and tests/benchmarks/readme_screenshot.py holds a third copy.

**Why it matters.** A wrong image of the interface looks like a right one. The recipe that the skill replaced drew a run at 0 s after 120 s, with no error (`PL-CQRL`). `PL-SGRS` found a test fixture that hid the Branch section, and `PL-NVT4` had to change each copy by hand when the interface's style changed. A session shows these images to the owner as what a user would see.

**What was built.** `tests/benchmarks/dashboard_screenshot.py` composes the interface with the functions that `main()` calls, runs it for a given simulated time, redraws it, and draws the labelled box that a comparison of options needs. It runs as a command for the default case, and its functions can be imported for anything else. `readme_screenshot.py` now uses it. The image that script writes is the same, byte for byte, as the one the old script writes from the same tree (compared 2026-12-26). The skill gives the command and one short example, which was run as written.

**Blind review, 2026-12-26.** One pass read the pull request that carries this item and `PL-2LJ6` without either file.

1. Should-fix: `advance` could take no step on a paused run, or stop early at a bookmark, and still return. Fixed. It now compares the simulated time before and after, and raises.
2. Should-fix: `annotate` drew a box for a hidden widget, and a search of the interface also finds the hidden ones. Fixed. It refuses a widget that is not on screen in the view.
3. Should-fix: the record of the shorter skills in `docs/resident-instructions.md` was missing. Rejected, because the reviewed copy had been made before that paragraph was added. The pull request adds it.
4. Optional: the module did not call `open_dashboard`, which `main()` calls. Fixed. It calls it with an empty folder, so an image never shows a user's saved Workspaces.
5. Optional: the test read labels that could lie outside the image. Fixed. It counts only what lies inside.

`tests/unit/test_bytecode_guard.py` assumed that `tests/benchmarks/` holds one test module. It now finds the empty share for any number of modules.

**Why it is beside the benchmarks and not in `tools/`.** It imports the product package, and the scripts that already do that to draw the interface are in `tests/benchmarks/`.

**Where the idea came from.** It is one of the leads in `PL-4643`, the instruction audit of 2026-12-26.

**Generator check.** Not a head. The fact misread is how `main()` composes the interface, and one module now holds it for every script that draws an image.

**Done when.** The skill holds no script that composes the interface, and a test checks that the image shows the time asked for, the Branch section, and the box.

**Documents checked 2026-12-26.** `.claude/skills/run-the-app/SKILL.md`, `docs/ARCHITECTURE.md`, `docs/worker.md`, `docs/maintainer.md`, `docs/apparatus.md`, `README.md` and `CONTRIBUTING.md`, searched for `readme_screenshot` and for the steps of the old script. Only the skill described them.

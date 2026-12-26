---
id: PL-RNPK
title: Generate the package maps in docs/ARCHITECTURE.md and docs/apparatus.md from each module's docstring
priority: P2
effort: M
status: done
classes: infra
feature: executable-instructions
milestone: v0.7.6
touches: tools/, docs/ARCHITECTURE.md, docs/apparatus.md, Makefile, docket.toml, .github/workflows/quality.yml, .claude/skills/docket/modes/close-out.md, .claude/rules/where-new-code-goes.md, tests/unit/test_package_map_check.py, tests/unit/test_doc_check.py, src/anesthesia_sim/
added: 2026-12-26
closed: 2026-12-26
pr: 2456
payoff: a developer or session reading a package map gets each module's own description, so the map cannot say something the code no longer does
tests: tests/unit/test_package_map_check.py::test_a_map_that_differs_from_the_files_is_refused, tests/unit/test_package_map_check.py::test_write_fills_the_maps_and_leaves_the_text_around_them, tests/unit/test_package_map_check.py::test_a_module_that_does_not_describe_itself_in_one_line_is_named
---

**Problem.** The package maps in `docs/ARCHITECTURE.md` and `docs/apparatus.md` were written by hand. `tools/doc_check.py` compared only their file names with the tree, so nothing noticed when a line's description stopped being true. Each description also repeated what the module's own docstring says, which gave one fact two homes.

**Measured 2026-12-26.** The audit of agent-facing text (Order item 89) sampled the map and found false lines. This item compared all 145 lines with the modules they describe. About 25 were false or imprecise. Some examples: the map said that three guards in `core/validation.py` are built from `core/checked_number.py`, and there are four; it called `core/exponential_approach.py` the closed form that every compartment uses, and a run advances through one system matrix instead; and it said that `tools/doc_check.py` runs in a CI job that had been renamed.

**Why it matters.** A session or a contributor reads the map to learn what each module does before opening it. A false line sends them to the wrong module, or gives a wrong account of how the simulator computes a value.

**Practice.** PEP 257 says of a docstring's first line: "The summary line may be used by automatic indexing tools; it is important that it fits on one line and is separated from the rest of the docstring by a blank line" (https://peps.python.org/pep-0257/, § "Multi-line Docstrings", read 2026-12-26). The map is such an index. Google's documentation guide says to "cut out everything unnecessary, including out-of-date, incorrect, or redundant information" (https://google.github.io/styleguide/docguide/best_practices.html, § "Minimum Viable Documentation", read 2026-12-26).

**Done when.** `make check` writes both maps from the files' own summaries, CI refuses a map that differs, and no description is typed in a document.

**Built 2026-12-26.** `tools/package_map_check.py --write`, which `make check` runs, writes both maps whole from the tracked files. Each line is a file or directory and the first line of its docstring, or of a TOML file's opening comment. CI runs the tool without `--write` and refuses a map that differs, a module with no summary, and a summary longer than one line. The old check of file names is deleted from `tools/doc_check.py` with its tests. Facts that only the map stated were moved into the module's docstring first, and the false ones were corrected there. No code under `src/` changed.

**Limit.** The tool sees tracked files, so a new module needs `git add` before `make check` writes its line. The old check had the same limit.

**Not taken.**

1. Keeping the longer hand-written descriptions and checking them: whether a sentence is true is a judgment, which no check decides.
2. A generated documentation site: `.claude/rules/sources-and-docstrings.md` already declines one, because the project has no outside caller of its code.
3. Aligning the descriptions in a column: one long file name would then change every line in its directory.

**Documents checked 2026-12-26.** `docs/ARCHITECTURE.md`, `docs/apparatus.md`, `.claude/skills/docket/modes/close-out.md` and `.claude/rules/where-new-code-goes.md` changed. `docs/VERIFICATION.md` says that the package map "has checks of its own", which is still true. `README.md`, `CONTRIBUTING.md`, `docs/worker.md` and `docs/MODEL.md` say nothing about how the map is kept. No text left a file that loads at launch, so `docs/resident-instructions.md` needs no row.

**Generator check.** This is a cause of stale lines, and it ends here: every false map line found on 2026-12-26 came from a description typed away from its module, and no description is typed there now.

---
id: PL-XRZH
title: Workflow prose still says src/ and tests/ target Python 3.14, though PL-GLFS moved ruff and mypy to 3.15 and PL-8499 raised requires-python to 3.15: floor_interpreter_guard.py, push_check_guard.py, .claude/hooks/ruff.toml, Makefile comments, quality.yml and docs/apparatus.md
priority: P3
effort: S
status: done
classes: defect, docs
milestone: v0.7.0
touches: .claude/hooks/floor_interpreter_guard.py, .claude/hooks/push_check_guard.py, .claude/hooks/ruff.toml, Makefile, .github/workflows/quality.yml, docs/apparatus.md, docs/maintainer.md, tests/unit/test_floor_interpreter_guard.py
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-11-22
closed: 2026-11-28
pr: 2375
payoff: no comment tells a session the source targets a Python version it no longer targets
verify: grep -qF 'admits one CPython minor version' docs/maintainer.md
reenters: PL-8499
---

**Problem.** Workflow prose still says src/ and tests/ target Python 3.14, though PL-GLFS moved ruff and mypy to 3.15 and PL-8499 raised requires-python to 3.15: floor_interpreter_guard.py, push_check_guard.py, .claude/hooks/ruff.toml, Makefile comments, quality.yml and docs/apparatus.md

**Why it matters.** A session reading these comments believes `src/` targets 3.14 and may write or check code against the wrong version.

**Done when.** None of the files named says the source targets 3.14, and each reads the version from `pyproject.toml`'s `requires-python` or names it as 3.15.

**Generator check.** The target version is held in `pyproject.toml` and restated in prose; `PL-8499`, which raised it, should have swept the restatements. Recorded with `reenters`.

**Reproduced 2026-11-23.** 3.14 still appears as the target in `.claude/hooks/floor_interpreter_guard.py`, `.claude/hooks/push_check_guard.py`, `Makefile`, `.github/workflows/quality.yml` and `docs/apparatus.md`; `pyproject.toml` says `>=3.15,<3.16`.

**Reclassified 2026-11-28.** From `docs` to `defect, docs`, under `PL-W0WC`'s definition of a defect. The comments say that `src/` and `tests/` target Python 3.14, which has been untrue since `PL-8499` raised `requires-python` to 3.15.

**Done 2026-11-28.** The comments now name no target version. They say the source targets the Python that `pyproject.toml`'s `requires-python` names, so the next raise of the floor leaves them true, which is the fix for this item's `reenters` generator check. Sentences that state a fact about 3.14 itself, such as PEP 758 having been added in 3.14 or `ruff format` once rewriting `tools/doc_check.py` into 3.14-only syntax, are history and stay. The sweep also found `docs/maintainer.md` saying that `requires-python` admits two minor versions, 3.14 and 3.15, and the docstrings of `tests/unit/test_floor_interpreter_guard.py` saying the source targets 3.14; both are corrected. Files checked: `.claude/hooks/floor_interpreter_guard.py`, `.claude/hooks/push_check_guard.py`, `.claude/hooks/ruff.toml`, `Makefile`, `.github/workflows/quality.yml`, `.github/workflows/drift.yml` (its 3.14 mentions are dated history), `docs/apparatus.md`, `docs/maintainer.md`, `docs/mutation-testing.md` (a true statement about 3.14 and later), `docs/WORKING_NOTES.md` (dated measurements), `ROADMAP.md` (past milestones), `tests/unit/test_floor_interpreter_guard.py`.

---
id: PL-5SZ1
title: Remove docs/ARCHITECTURE.md's copy of the runtime dependency list, which omits a fifth that pyproject.toml has declared since #2241
priority: P3
effort: S
status: done
classes: docs, defect
feature: executable-instructions
milestone: v0.7.6
touches: docs/ARCHITECTURE.md, pyproject.toml
deferred-from: v0.8.0 - filed 2026-12-26, after the 2026-12-10 freeze
added: 2026-12-26
closed: 2026-12-26
pr: 2462
payoff: a contributor who asks what the simulator depends on reads the one list that installs it, with the reason for each package
verify: grep -qF 'lists the runtime dependencies' docs/ARCHITECTURE.md
---

**Problem.** `docs/ARCHITECTURE.md` § "Dependencies" says that `pyproject.toml` declares four runtime dependencies and names them. `pyproject.toml` has declared a fifth, `babel`, since pull request #2241.

**Why it matters.** A contributor or a session that reads the section learns that the project has no currency library, and the count is wrong again at each dependency added.

**Done when.** The list of runtime dependencies has one home, and `docs/ARCHITECTURE.md` points to it.

**Decided 2026-12-26: delete the copy rather than check it.** `pyproject.toml` holds the list, and a comment beside each entry says why the project needs it. So a check would only have kept a second copy in step. CLAUDE.md § "Architecture and development discipline" asks for one home for each fact.

**Built 2026-12-26.** The section now says where the list and its reasons are. In `pyproject.toml`, the comments on `pyqtgraph` and `pydantic` now say what each is for. The section keeps what `pyproject.toml` does not say: where numpy is used, the shared objects that Qt needs on Linux, and the license duties of a bundled build. § "Layering" points to `pyproject.toml` too.

**Documents checked 2026-12-26.** `README.md`, `CONTRIBUTING.md` and `docs/maintainer.md` hold no list of the dependencies.

**Generator check.** Not a generator: it is one list, and it is gone.

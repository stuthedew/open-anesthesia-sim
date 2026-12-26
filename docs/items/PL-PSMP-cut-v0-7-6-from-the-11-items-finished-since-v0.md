---
id: PL-PSMP
title: Cut v0.7.6 from the 11 items finished since v0.7.5
status: done
feature: release-process
resource: release-train
added: 2026-12-26
closed: 2026-12-26
pr: 2468
verify: grep -qF '## Current baseline: v0.7.6' ROADMAP.md
---

**Problem.** Cut v0.7.6 from the 11 items finished since v0.7.5

**Why a patch, and why now.** The coordinator asked for this cut on 2026-12-26, on the project owner's standing instruction to cut a release whenever the release rules call for one. `bin/docket release --dry-run` showed 10 items since v0.7.5, completing `gas-man-open-source`, and offered 0.7.6 as a patch, because `ROADMAP.md` gives 0.8.0 to the unfinished patient milestone. `PL-CD5H` had just merged and made it 11. `bin/docket wave` showed that milestone's gate open, with 6 entries it can still clear, so the milestone is not ready to release. `bin/docket flight` showed no release-train holder.

**What was measured.**

1. Trees, `git rev-parse` at `v0.7.5` and at the cut: `src/` `41d3f67` to `416ee4d`, `core/` `794efd5` to `8c89cfb`, `data/` `2c18351` to `61d68fe`, and `tests/reference/` `77f6d24` to `7d1483e`. `docs/INTERFACE.md` is the same file. `docs/MODEL.md`, `docs/VERIFICATION.md` and `docs/PARAMETERS.md` changed only to report the Gas Man comparison.
2. Code, `uv run python tools/ast_identity.py v0.7.5 HEAD src/anesthesia_sim`: 2 of 100 files changed, `app/area_layout.py` and `app/simulation_view.py`. In every other file that moved, only docstrings or comments changed. The two hold the drags on the Areas and compute no value, so no run was compared.
3. Dependencies: `uv.lock` had not moved before the cut, and `pyproject.toml` had gained only comments, so the libraries are the ones v0.7.5 shipped.
4. Tag span: the pull requests that closed the 11 items (`#2454` to `#2458` and `#2460` to `#2464`) are not ancestors of `v0.7.5` (`git merge-base --is-ancestor`), so `docs/releases/v0.7.5.md` gains no pointer line.
5. `tools/pr_body_check.py`: no squash commit lost its body. `bin/docket feature --similar`: the closest pairs are at 0.37 or less, so no features were merged.

**The cut named two files where defects keep landing**, `app/area_layout.py` and `app/simulation_view.py`. `PL-9QPJ` is the review of both.

**Open pull requests at the cut.** `#2465` (`PL-X54B`), `#2466` (`PL-DV2W`) and `#2467` (`PL-0VBB`) are drafts. If one merges before this release does, its item is in the tag, and the cut is made again where the merge would make this release's prose false.

**Docs checked.** `ROADMAP.md` (the version table, the baseline mark and § "Current baseline", all changed), `docs/releases/v0.7.6.md` (written by `make release`), `docs/releases/v0.7.5.md` (no pointer owed), and every Markdown mention of v0.7.5 outside the items and notes, which are all in `ROADMAP.md`.

---
id: PL-Z17C
title: Cut v0.7.5 from the 2 items finished since v0.7.4
status: done
feature: release-process
resource: release-train
added: 2026-12-24
closed: 2026-12-24
pr: 2453
verify: grep -qF '## Current baseline: v0.7.5' ROADMAP.md
---

**Problem.** Cut v0.7.5 from the 2 items finished since v0.7.4

**Why a patch, and why now.** The coordinator asked for this cut on 2026-12-24, on the project owner's standing instruction to cut a release whenever the release rules call for one. `bin/docket release --dry-run` showed 2 items since v0.7.4, completing `verify-false-reject`, and offered 0.7.5 as a patch, because `ROADMAP.md` gives 0.8.0 to the unfinished patient milestone. `bin/docket wave` showed that milestone's gate open, with 3 entries it can still clear, so the milestone is not ready to release. `bin/docket flight` showed no release-train holder.

**What was measured.**

1. Trees, `git rev-parse` at `v0.7.4` and at the cut: `src/` `41d3f67`, `core/` `794efd5`, `data/` `2c18351` and `tests/reference/` `77f6d24` are the same trees in both. `docs/MODEL.md`, `docs/INTERFACE.md`, `docs/VERIFICATION.md` and `docs/PARAMETERS.md` are the same files. So no run was compared: the code that computes and shows every value is the code v0.7.4 shipped.
2. Tag span: `#2452`, which closed both items, is not an ancestor of `v0.7.4` (`git merge-base --is-ancestor`), so `docs/releases/v0.7.4.md` gains no pointer line.
3. `tools/pr_body_check.py`: no squash commit lost its body. `bin/docket feature --similar`: the closest pairs are at 0.37 or less, so no features were merged.

**One open pull request at the cut.** `#2448` (`PL-9WDN`, the interface's design language) is a draft that changes only its own item file, so its merge would leave this release's prose true.

**Docs checked.** `ROADMAP.md` (the version table, the baseline mark and § "Current baseline", all changed), `docs/releases/v0.7.5.md` (written by `make release`), `docs/releases/v0.7.4.md` (no pointer owed), and every Markdown mention of v0.7.4 outside the items and notes, which now describes it as the previous release.

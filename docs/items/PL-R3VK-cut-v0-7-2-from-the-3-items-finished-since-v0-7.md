---
id: PL-R3VK
title: Cut v0.7.2 from the 3 items finished since v0.7.1
status: done
feature: release-process
resource: release-train
added: 2026-12-10
closed: 2026-12-10
pr: 2435
verify: grep -qF '## Current baseline: v0.7.2' ROADMAP.md
---

**Problem.** Cut v0.7.2 from the 3 items finished since v0.7.1

**Why a patch, and why now.** The coordinator asked for this cut after `#2433` (`PL-2Y1L`, `PL-57GB`) and `#2427` (`PL-029`) merged, if `bin/docket status` showed finished work since the last tag and no session held the release train. `bin/docket release --dry-run` showed 3 items since v0.7.1, completing `vaporizer-controls`, and offered 0.7.2 as a patch, because `ROADMAP.md` gives 0.8.0 to the unfinished patient milestone. `bin/docket flight` showed no release-train holder.

**What was measured.**

1. Trees, `git rev-parse` at `v0.7.1` and at the cut: `core/` `513b792`, `data/` `2c18351` and `tests/reference/` `4fdbf10`, all unchanged, so no run comparison was needed. `src/anesthesia_sim/app/` moved (`94b70cd` to `966677d`). `git diff --numstat v0.7.1 HEAD -- src/` shows only additions in `app/` apart from one changed line each in `run_view.py` (the transport row's layout) and `views.py` (a comment), so no line that formats a readout changed.
2. Tag span: `#2433` and `#2427` are not ancestors of `v0.7.1` (`git merge-base --is-ancestor`), so `docs/releases/v0.7.1.md` gains no pointer line.
3. `tools/pr_body_check.py`: no squash commit lost its body. `bin/docket feature --similar`: the closest pairs are at 0.36 or less, so no features were merged.

**Docs checked.** `ROADMAP.md` (the version table, the baseline mark and § "Current baseline", all changed), `docs/releases/v0.7.2.md` (written by `make release`), `docs/releases/v0.7.1.md` (no pointer owed), and every Markdown mention of v0.7.1 outside the items and notes, which now describe it as the previous release.

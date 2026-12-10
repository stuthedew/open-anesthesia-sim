---
id: PL-5XQ2
title: Cut v0.7.1 from the 3 items finished since v0.7.0
status: done
feature: release-process
resource: release-train
added: 2026-12-10
closed: 2026-12-10
pr: 2434
verify: grep -qF '## Current baseline: v0.7.1' ROADMAP.md
---

**Problem.** Cut v0.7.1 from the 3 items finished since v0.7.0

**Why a patch, and why now.** The coordinator asked for this cut after the Gate 4 freeze, if `bin/docket status` showed finished features since the last tag and no session held the release train. It showed 3 items since v0.7.0, completing `debt-gate`, and offered 0.7.1 as a patch, because `ROADMAP.md` gives 0.8.0 to the unfinished patient milestone.

**What was measured.**

1. Trees, `git rev-parse` at `v0.7.0` and at the cut: `core/` `f467ade` to `513b792`, `data/` `2c18351` unchanged, `tests/reference/` `4fdbf10` unchanged. `uv run python tools/ast_identity.py v0.7.0 HEAD src/anesthesia_sim/core src/anesthesia_sim/data` exits 1 (6 of 44 files moved, all in `core/`, from `PL-LHCL` slice 5, `#2429`), so the claim rests on runs.
2. Runs: `/mnt/project-files/release-trajectory/whole_second_traj.py` on this cut's tree `4a134f49` and on the v0.7.0 cut's tree `5d6787e0`, whose `core/` is the tag's (`f467ade`), compared with `whole_second_compare.py`: 10,935 samples, 174,960 readouts, 72 hourly samples and 1,152 readouts of three 24-hour runs, all identical; 271 halts at the same instant; 0 problems. The output is `/mnt/project-files/release-trajectory/v0.7.1-against-v0.7.0.txt`.
3. Tag span: `#2423` (`PL-02Z0`) is an ancestor of `v0.7.0` (`git merge-base --is-ancestor`), so `docs/releases/v0.7.0.md` gains its pointer line. `#2429` and `#2432` merged after the tag.
4. `tools/pr_body_check.py`: no squash commit lost its body. `bin/docket feature --similar`: the closest pairs are at 0.36 or less, so no features were merged.

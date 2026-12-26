---
id: PL-H8HQ
title: Cut v0.7.4 from the 10 items finished since v0.7.3
status: done
feature: release-process
resource: release-train
added: 2026-12-24
closed: 2026-12-24
pr: 2450
verify: grep -qF '## Current baseline: v0.7.4' ROADMAP.md
---

**Problem.** Cut v0.7.4 from the 10 items finished since v0.7.3

**Why a patch, and why now.** The coordinator asked for this cut on 2026-12-24, on the project owner's standing instruction to cut a release whenever the release rules call for one. `bin/docket release --dry-run` showed 9 items since v0.7.3, completing `verify-false-reject`, and offered 0.7.4 as a patch, because `ROADMAP.md` gives 0.8.0 to the unfinished patient milestone. `bin/docket wave` showed that milestone's gate open, so it is not ready to release. `bin/docket flight` showed no release-train holder.

**What was measured.**

1. Trees, `git rev-parse` at `v0.7.3` and at the cut: `data/` `2c18351` and `tests/reference/` `77f6d24` did not move. `core/` moved from `513b792` to `794efd5`. `tools/ast_identity.py` names two changed files, `concentration.py` and `governing_equations.py`, both changed by `#2447` for `PL-1GMV`. So the claim that no value moved rests on the two comparisons below.
2. Runs: `whole_second_traj.py` and `whole_second_compare.py` in `/mnt/project-files/release-trajectory/` ran 81 cases and three 24-hour runs on each tree. They found no difference in 11,007 sampled states, 176,112 formatted readouts or 271 stops.
3. Charts: `#2447` changed how the chart frame checks and converts each trace, which the run comparison does not read. So `chart_frames.py` and `chart_frames_compare.py`, new in the same folder, recorded 648 chart frames from each tree: three agents, 1.5-hour and 24-hour cases, one run and two, a dragged vaporizer, fresh gas flow or ventilation setting, three windows and three axis tops. The 7,637,980 drawn values, compared by their bits, and the 684,801 hover texts, sentences and notices have no difference. The comparison was checked by planting a change of one bit in the conversion to percent, which it reported 586,002 times in 72 frames. The results are in `v0.7.4-against-v0.7.3.txt` in that folder.
4. Tag span: `#2438`, `#2441`, `#2442`, `#2443`, `#2445`, `#2446` and `#2449`, which closed the 10 items, are not ancestors of `v0.7.3` (`git merge-base --is-ancestor`), so `docs/releases/v0.7.3.md` gains no pointer line.
5. `tools/pr_body_check.py`: no squash commit lost its body. `bin/docket feature --similar`: the closest pairs are at 0.37 or less, so no features were merged.

**Cut twice.** `#2449` merged while the first cut, of 9 items, was being checked, and it closed `PL-1GMV`. The first cut said that `PL-1GMV` was still open, which would have been false at the tag. So that cut was undone, `main` was brought in, and the release was cut again with 10 items. `#2449` changed only item files and a log of refused commands, so the comparisons above still apply: `src/`, `data/` and `tests/reference/` are the trees they read.

**Docs checked.** `ROADMAP.md` (the version table, the baseline mark and § "Current baseline", all changed), `docs/releases/v0.7.4.md` (written by `make release`), `docs/releases/v0.7.3.md` (no pointer owed), and every Markdown mention of v0.7.3 outside the items and notes, which now describes it as the previous release.

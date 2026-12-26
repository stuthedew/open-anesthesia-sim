---
id: PL-HMT7
title: Cut v0.7.8 from the 15 items finished since v0.7.7
status: done
feature: release-process
resource: release-train
added: 2026-12-26
closed: 2026-12-26
pr: 2496
verify: grep -qF '## Current baseline: v0.7.8' ROADMAP.md
---

**Problem.** Cut v0.7.8 from the 15 items finished since v0.7.7

**Why a patch, and why now.** The coordinator asked for this cut on 2026-12-26, on the project owner's standing instruction to cut a release whenever the release rules call for one. `bin/docket release 0.7.8 --dry-run` showed 15 items since v0.7.7, completing `one-source-of-truth`. `ROADMAP.md` gives 0.8.0 to the unfinished patient milestone, and `bin/docket wave` showed that milestone's gate open, with 3 entries it can still clear, so the milestone is not ready to release. `bin/docket flight` showed no release-train holder.

**What was measured.**

1. Trees, `git rev-parse` at `v0.7.7` and at the cut: `core/` `f1fefe6` to `08599f3`, `data/` `61d68fe` to `b0804b8`, and `tests/reference/` `6539564` at both. `docs/MODEL.md` is the same file.
2. Code, `uv run python tools/ast_identity.py v0.7.7 HEAD src/anesthesia_sim`: 8 of 100 files moved, and it exited 1. They are `app/controller.py`, `core/uptake_system.py`, `core/parameters.py` and five data files, all from `#2483` (`PL-SZ8Y`) and `#2490` (`PL-Q4B2`). The diff of `core/alveolar.py` and `core/circuit.py` is docstrings only.
3. Data: outside `sources` and `schema_version`, every value in the agent, machine and patient files is equal to v0.7.7's, compared key by key. In `sources`, only `read_depth` and `note` differ. The 56 entries give 28 `full-text`, 2 `part`, 23 `abstract` and 3 `database-record`.
4. Runs, `whole_second_traj.py` and `whole_second_compare.py` in the project's shared folder, on `v0.7.7` and on `main` at `86f9c93f`: 81 cases with their branches gave 10,935 samples a minute apart, and three 24-hour runs gave 72 samples an hour apart. No fraction, total or formatted readout differs (176,112 readouts), and all 271 stops are at the same instant.
5. Charts, `chart_frames.py` and `chart_frames_compare.py` beside them, on the same two trees: 648 frames, 7,637,980 values and 684,801 texts, with no difference.
6. Agent changes, `agent_change.py` beside them, written for this cut because the other scripts never change a run's agent: nine pairs of agents, each changed after 300 s of play and then played for 30 minutes, gave 288 snapshots with 10,944 fields and no difference.
7. Tag span: `#2481` (`PL-LQ6H`), `#2485` (`PL-FW2H`), `#2487` (`PL-XHLZ`, `PL-1C2S`, `PL-WWQR`) and `#2488` (`PL-2LJ6`, `PL-NRPG`, `PL-PNCY`) are ancestors of `v0.7.7` (`git merge-base --is-ancestor`), and `docs/releases/v0.7.7.md` now points to all eight items. The pull requests that closed the other seven are not.
8. `tools/pr_body_check.py`: no squash commit lost its body. `bin/docket feature --similar`: the closest pairs are at 0.37 or less, and none is one goal, so no features were merged.

**A first comparison that compared nothing.** The first run of the scripts started before the Python environment existed, so nothing was recorded, and the comparison of the two empty folders exited 0 with every difference at 0. Its sample counts were 0, which is how it was found. The figures above are from the second run. A later cut reads the sample counts before it reads the differences.

**Open pull requests at the cut.** `#2491` (`PL-TFLW`, closing the app on Ctrl-C, a draft that changes `core/`) and `#2495` (`PL-G65L`). The thread that builds `#2491` holds its merge until this release has merged.

**Docs checked.** `ROADMAP.md` (the version table, the baseline mark and § "Current baseline", all changed), `docs/releases/v0.7.8.md` (written by `make release`), `docs/releases/v0.7.7.md` (eight pointer lines added), and every Markdown mention of v0.7.7 outside the items and notes, which are all in `ROADMAP.md`.

---
id: PL-HMCH
title: Cut v0.7.7 from the 20 items finished since v0.7.6
status: done
feature: release-process
resource: release-train
added: 2026-12-26
closed: 2026-12-26
pr: 2486
verify: grep -qF '## Current baseline: v0.7.7' ROADMAP.md
---

**Problem.** Cut v0.7.7 from the 20 items finished since v0.7.6

**Why a patch, and why now.** The coordinator asked for this cut on 2026-12-26, on the project owner's standing instruction to cut a release whenever the release rules call for one. `bin/docket release --dry-run` showed 20 items since v0.7.6, completing `pr-body-integrity`, and offered 0.7.7 as a patch, because `ROADMAP.md` gives 0.8.0 to the unfinished patient milestone. `bin/docket wave` showed that milestone's gate open, with 4 entries it can still clear, so the milestone is not ready to release. `bin/docket flight` showed no release-train holder.

**What was measured.**

1. Trees, `git rev-parse` at `v0.7.6` and at the cut: `core/` `8c89cfb` to `f1fefe6`, `data/` `61d68fe` at both, and `tests/reference/` `7d1483e` to `6539564`. `docs/MODEL.md` is the same file. `docs/VERIFICATION.md` and `docs/PARAMETERS.md` changed only to name the new tests.
2. Code, `uv run python tools/ast_identity.py v0.7.6 origin/main src/anesthesia_sim`: 8 of 100 files moved. In `core/`, `checked_number.py` and `validation.py` changed only in docstrings, and `parameters.py` changed only the message of the refusal in `require_perfusion_fractions_sum_to_one`, read in the diff. In `app/`, `area_layout.py`, `qt_widgets.py`, `run_surfaces.py`, `run_view.py`, `simulation_view.py`, `view_contract.py` and `views.py` changed, all for `PL-DV2W`, `PL-0VY7` and `PL-QYCN`. `app/controller.py`, `app/formatting.py`, `app/chart_frame.py` and `app/qt_chart.py` did not change.
3. Runs, `whole_second_traj.py` and `whole_second_compare.py` in the project's shared folder, on `v0.7.6` and on `main` at `3e96a606` (`core/` `f1fefe6`): 81 cases with their branches gave 10,935 samples a minute apart, and three 24-hour runs gave 72 samples an hour apart. No fraction, total or formatted readout differs (176,112 readouts), and all 271 stops are at the same instant.
4. Charts, `chart_frames.py` and `chart_frames_compare.py` beside them, on the same two trees: 648 frames, 7,637,980 values and 684,801 texts, with no difference.
5. Dependencies: before the cut, `uv.lock` and `pyproject.toml` were the files v0.7.6 shipped.
6. Tag span: `#2465` (`PL-X54B`) and `#2469` (`PL-2X23`) are ancestors of `v0.7.6` (`git merge-base --is-ancestor`), and `docs/releases/v0.7.6.md` now points to both. The pull requests that closed the other 18 items are not.
7. `tools/pr_body_check.py`: no squash commit lost its body. `bin/docket feature --similar`: the closest pairs are at 0.37 or less, and none is one goal, so no features were merged.

**A correction before the merge.** The first version of the baseline section said that every computed value was the same because the diff showed only a message had changed. `ast_identity.py` had exited 1, and the release procedure does not let the notes make that claim from the code alone. So auto-merge was turned off, the runs and charts above were compared, and the section now rests on them. This session made both switch-offs of auto-merge on `#2486`, at 13:07 and 13:12 UTC. The second undid its own mistake: it had armed the pull request again before the first switch-off was recorded, although `bin/docket arm` answered hold.

**The cut named no file that is owed a design review.**

**Open pull requests at the cut.** `#2481` (`PL-LQ6H`, armed), `#2483` (`PL-SZ8Y`, a draft) and `#2485` (`PL-FW2H`, a draft). If one merges before this release does, its item is in the tag, and the cut is made again where the merge would make this release's prose false.

**Merged after the cut.** `#2481` (`PL-LQ6H`) and `#2485` (`PL-FW2H`) changed only tools, session instructions and item files. They ship in the v0.7.7 tag, and the next release's notes name them.

**Docs checked.** `ROADMAP.md` (the version table, the baseline mark and § "Current baseline", all changed), `docs/releases/v0.7.7.md` (written by `make release`), `docs/releases/v0.7.6.md` (two pointer lines added), and every Markdown mention of v0.7.6 outside the items and notes, which are all in `ROADMAP.md`.

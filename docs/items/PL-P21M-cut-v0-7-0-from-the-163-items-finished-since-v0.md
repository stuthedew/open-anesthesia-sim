---
id: PL-P21M
title: Cut v0.7.0 from the 163 items finished since v0.6.24
status: done
feature: release-process
resource: release-train
added: 2026-12-10
closed: 2026-12-10
pr: 2430
verify: grep -qF '## Current baseline: v0.7.0' ROADMAP.md
---

**Problem.** Cut v0.7.0 from the 163 items finished since v0.6.24

**Why a milestone, and whose word.** v0.7.0 is the milestone `ROADMAP.md` gives the schematic. Gate 3 cleared and all 19 Required scope ids were closed on 2026-11-22, and the project owner was told at 17:22Z that day that it was ready to test-drive. The owner wrote "Cut 0.7.0 as well" in the project's release thread on 2026-12-10 at 07:35Z (project owner, 2026-12-10). The commit the owner drove was not stated, and the coordinator recorded that it was not. So the pull request lists every item merged since that ready notice, 255 in all. 163 are this release's: no pull request its notes cite merged inside v0.6.24's tag span (checked with `git merge-base --is-ancestor` on each), and v0.6.24 was tagged on 2026-11-23 at 10:29Z. The other 92 shipped in patches: all 32 that v0.6.21 describes, the first of them merged at 17:42Z in `#2231`, and all 45 of v0.6.22, 11 of v0.6.23 and 4 of v0.6.24. No item that v0.6.20 describes merged after the notice (each cited pull request's squash commit time on `main`).

**Definition of done, checked before the cut.** Two passes at `b9ca3128` checked each bullet of v0.7.0's Definition of done against the tree. The first took the schematic, the agent cost View, the condition and the copy editor bullets: 341 tests passed and `tools/contrast_check.py` passed 47 of 47. The second took the whole-release bullets: v0.6.0's own Definition of done still holds (1,208 tests passed, `tools/import_boundary_check.py` exit 0). Three bullets held only in part, and `#2428` fixed all three before this item was filed: `PL-QYFQ` (the end-to-end test compared only the circuit's amount with an oracle), `PL-PRHZ` (the liquid caption named 20 °C but not 1 atm) and `PL-RXYP` (five stale passages in `README.md`, `docs/ARCHITECTURE.md` and `docs/MODEL.md`). `make check` is green on this branch. The owner's word is the test-drive bullet.

**What was measured.**

1. Trees, `git rev-parse` at `v0.6.24` and at the cut: `src/` `082416d` to `d7cab89`, `core/` `e63728e` to `f467ade`, `data/` `056f3e7` to `2c18351`, `app/` `7e92f82` to `ca8a409`, `layout/` `b879c43` to `c717875`, `tests/reference/` `2e5f2d7` to `4fdbf10`. `core/` moved by code (the checked types of `PL-LHCL` slices 1 to 4e, `PL-TLKY`'s balance limit, `PL-VS4V`'s tissue-flow allowance edges, `PL-2FZ9`'s machine profile loaded by id), so `tools/ast_identity.py` would exit 1 and the claim rests on runs.
2. Stored values: every numeric leaf of the agent, machine and patient JSON files is equal at both tags (`/tmp/bench/numdiff.py`, a leaf-by-leaf comparison by key path). The data files changed only in citations and notes (`PL-L46W` and the manuals it read) and in the Workspace layouts.
3. Runs: `/mnt/project-files/release-trajectory/whole_second_traj.py` on each tree, compared with `whole_second_compare.py`, at the cut's tree `5d6787e0`: 10,935 samples each minute, 174,960 formatted readouts, 72 hourly samples of three 24-hour runs and 1,152 of their readouts, all identical; 271 halts at the same instant, 0 problems. The output is `/mnt/project-files/release-trajectory/v0.7.0-against-v0.6.24.txt`.
4. The liquid conversion: `#2421` divides before it multiplies. `/mnt/project-files/release-trajectory/liquid_order.py` evaluates both orders over 5,000,001 amounts from 0 to 500 L of vapor for each agent: about 1.72 million differ in the last binary digit for each, the largest relative difference is 3.6e-16, and none differs in the whole milliliter the View shows.
5. Stepping cost: 6 simulated hours took 1.80 and 1.88 s at `b9ca3128` against 1.18 and 1.11 s at v0.6.24. `PL-07T5` records it as a performance item, filed after the freeze.
6. `tools/pr_body_check.py`: no squash commit lost its body. The first cut, at 162 items, passed `bin/docket verify --self`; `PL-2FZ9` (`#2424`) merged during that run and changed `core/`, so the cut was undone and made again on the merged tree, and every figure above is from the second. `bin/docket feature --similar`: the closest pairs are at 0.36 or less, so no features were merged.

**Features finished (29).** architecture-md-structure, branch-display-tests, chart-readout, chrome-colour-audit, ci-cost, claim-record, convergence-visibility, doc-consistency-checks, guards-keyed-on-the-action, irreversible-actions-refused-at-github, liquid-agent-consumption, machine-docs-structure, model-evidence, model-review, model-spec-accuracy, one-source-of-truth, projects-trial, prose-quality, provenance, public-history, qt-teardown-crashes, references-structure, release-process, replay-findings, run-computed-one-way, scenario-branching, schematic, stale-source-claims, unit-test-review. `hotspot-review` stays open: the dry run's hotspot advisory named `app/qt_widgets.py`, and `PL-Y1QS` was filed for it.

**Left as it was.** v0.7.0's section keeps its heading and place, as v0.6.0's did at its cut. `PL-3B3S` records the rename and move, which touch 29 files.

**Corrected 2026-12-10.** The squash commit on `main`, `e24b519`, says "162 items" in its subject, because the pull request's title was set before the re-cut and not changed after it. The release has 163 items, as `docs/releases/v0.7.0.md` and the version table say.

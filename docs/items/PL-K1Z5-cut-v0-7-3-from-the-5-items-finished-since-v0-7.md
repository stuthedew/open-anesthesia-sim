---
id: PL-K1Z5
title: Cut v0.7.3 from the 5 items finished since v0.7.2
status: done
feature: release-process
resource: release-train
added: 2026-12-24
closed: 2026-12-24
pr: 2439
verify: grep -qF '## Current baseline: v0.7.3' ROADMAP.md
---

**Problem.** Cut v0.7.3 from the 5 items finished since v0.7.2

**Why a patch, and why now.** The coordinator asked for this cut after `#2437` (`PL-VZHT`, `PL-N7N7`, `PL-R9GW`) merged on 2026-12-24. `bin/docket release --dry-run` showed 5 items since v0.7.2, completing `owner-rules-in-repo` and `planning-cadence`, and offered 0.7.3 as a patch, because `ROADMAP.md` gives 0.8.0 to the unfinished patient milestone. `bin/docket flight` showed no release-train holder.

**What was measured.**

1. Trees, `git rev-parse` at `v0.7.2` and at the cut: `src/` `df990ad`, `core/` `513b792` and `data/` `2c18351`, all unchanged, so no run comparison was needed. `tests/reference/` moved from `4fdbf10` to `77f6d24`. Its diff gives `abs=0` to one comparison in `test_circuit_wash_in_closed_form.py` and one in `test_compartment_amounts_against_oracles.py` (`PL-73TD`), and changes nothing else there.
2. Tag span: `#2425`, `#2436` and `#2437` are not ancestors of `v0.7.2` (`git merge-base --is-ancestor`), so `docs/releases/v0.7.2.md` gains no pointer line.
3. `tools/pr_body_check.py`: no squash commit lost its body. `bin/docket feature --similar`: the closest pairs are at 0.37 or less, so no features were merged.
4. The cut's defect count named `views.py`, with 26 items and no design review, so `PL-3X00` was filed for one.

**Docs checked.** `ROADMAP.md` (the version table, the baseline mark and § "Current baseline", all changed), `docs/releases/v0.7.3.md` (written by `make release`), `docs/releases/v0.7.2.md` (no pointer owed), and every Markdown mention of v0.7.2 outside the items and notes, which now describe it as the previous release.

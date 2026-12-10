---
id: PL-B3LG
title: tools/restated_constants.py crashes with IsADirectoryError when a perturbed constant makes a conftest fail to collect: with MAXIMUM_INPUT_FRACTION at 1.98, pytest reports the failure as the directory tests/integration/simulation_view, restating() reads it as a file, and the tool exits 1 before judging the rest, which is why drift.yml's restated-constants job has failed on main since run 20 (2026-12-01); reproduced on 2026-12-09
status: untriaged
added: 2026-12-09
---

**Problem.** tools/restated_constants.py crashes with IsADirectoryError when a perturbed constant makes a conftest fail to collect: with MAXIMUM_INPUT_FRACTION at 1.98, pytest reports the failure as the directory tests/integration/simulation_view, restating() reads it as a file, and the tool exits 1 before judging the rest, which is why drift.yml's restated-constants job has failed on main since run 20 (2026-12-01); reproduced on 2026-12-09

**Found 2026-12-09** while `PL-LHCL` step (e) slice 5 renamed the test that
`tools/restated_constants.py` names for `MAXIMUM_CUMULATIVE_AGENT_L`. The
tool ran in the slice's worktree and crashed after "perturbing
MAXIMUM_INPUT_FRACTION to 1.98", in `restating`'s call to `read`, on the path
`tests/integration/simulation_view`. The job log of drift run 46587587991 on
main ends in the same `IsADirectoryError`. `uncollected` lists a module that
failed to collect as not judged, but it expects the failure to name a file. A
`conftest.py` that fails to import is reported at its directory, and both
`restating` and `uncollected` then read that directory as a file.

---
id: PL-QLM3
title: Six workflow tools report the wrong state after an interrupted or unusual run
priority: P3
effort: M
status: ready
classes: defect
feature: implicit-state-machines
touches: .claude/hooks/stop_hook_patch.py, .claude/hooks/docket_branch_guard.py, tools/open_pull_requests.py, tools/headless_worker.py, tests/unit
deferred-from: v0.8.0 - found on 2026-12-26 by the search for implicit state machines; not safety or science, and connected to no entry on this gate's list, so it does not refill the gate
added: 2026-12-26
payoff: four workflow reports say what happened after an interrupted or cancelled run
---

**Problem.** Six workflow tools report the wrong state after an interrupted or unusual run

**What happens.**

1. **The clone's fetch setting** (`stop_hook_patch.py`). The repair removes the setting and then adds the wide one. If the second write fails, the next start takes the missing setting to mean that there is no remote, and never repairs it. One `git config --replace-all` would do both.
2. **A cancelled required check** (`open_pull_requests.py`, `failed_required`). It is counted as not failed, so `bin/docket flight` does not name the pull request that it blocks.
3. **The once-a-session branch warning** (`docket_branch_guard.py`). When its marker file cannot be written, the warning is treated as already given and is never shown.
4. **A re-run of an old CI run** (`ci_runs.py`). A run from before the refresh window that is run again and passes stays recorded as a failure.
5. **A rejected push** (`headless_worker.py`). It is reported as "pushed" when the remote already has a branch of that name.
6. **The effort line** (`effort_trial.py`). A start with no session id says that no cap was set while an earlier session's cap is still in the settings file. **Checked 2026-12-26:** gone, because the hook no longer caps a session or prints that line (`PL-8BP3`).

**Why it matters.** Each gives a session a wrong picture of the work. None touches a simulated value, and the first and third need a write to fail.

**Decided 2026-12-26, one by one.**

1. **The clone's fetch setting: fix.** Use one `git config --replace-all`, so there is no moment without the setting.
2. **A cancelled required check: fix.** GitHub counts only success, skipped and neutral as passing (https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/collaborating-on-repositories-with-code-quality-features/troubleshooting-required-status-checks), so a cancelled one blocks the merge until it is run again. `FAILED` in `main_ci_status.py` stays, because a cancelled run does not say that the change is wrong (`PL-351H`). `bin/docket flight` names the check separately, as cancelled and needing another run.
3. **The once-a-session warning: fix.** Only `FileExistsError` means that the warning was given. On any other error the hook gives the warning. It may then repeat, which is better than silence.
4. **A re-run of an old CI run: leave it.** The record is a history for counting. It looks back one day before its newest row, and a wider look would cost requests at every refresh for a rare case.
5. **A rejected push: fix.** Say "pushed" only when the remote branch is at the clone's own last commit.
6. **The effort line: leave it.** It needs a start with no session id, and it was reached only by leaving the id out by hand.

**Done when.** 1, 2, 3 and 5 are fixed, each with a test that fails before the fix. 4 and 6 stay as they are, for the reasons above.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in a clone, with a script for each case. The failures in 1 and 3 were forced.

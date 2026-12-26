---
id: PL-QLM3
title: Six workflow tools report the wrong state after an interrupted or unusual run
status: untriaged
feature: implicit-state-machines
touches: .claude/hooks/stop_hook_patch.py, tools/open_pull_requests.py, .claude/hooks/docket_branch_guard.py, tools/ci_runs.py, tools/headless_worker.py, tools/effort_trial.py
added: 2026-12-26
---

**Problem.** Six workflow tools report the wrong state after an interrupted or unusual run

**What happens.**

1. **The clone's fetch setting** (`stop_hook_patch.py`). The repair removes the setting and then adds the wide one. If the second write fails, the next start takes the missing setting to mean that there is no remote, and never repairs it. One `git config --replace-all` would do both.
2. **A cancelled required check** (`open_pull_requests.py`, `failed_required`). It is counted as not failed, so `bin/docket flight` does not name the pull request that it blocks.
3. **The once-a-session branch warning** (`docket_branch_guard.py`). When its marker file cannot be written, the warning is treated as already given and is never shown.
4. **A re-run of an old CI run** (`ci_runs.py`). A run from before the refresh window that is run again and passes stays recorded as a failure.
5. **A rejected push** (`headless_worker.py`). It is reported as "pushed" when the remote already has a branch of that name.
6. **The effort line** (`effort_trial.py`). A start with no session id says that no cap was set while an earlier session's cap is still in the settings file.

**Why it matters.** Each gives a session a wrong picture of the work. None touches a simulated value, and the first and third need a write to fail.

**Done when.** Each is fixed or judged not worth fixing, with a test for each fix.

**How it was found.** The search under `PL-Q370` (implicit state machines, 2026-12-26) ran this at commit `3f332290` (v0.7.5), in a clone, with a script for each case. The failures in 1 and 3 were forced.

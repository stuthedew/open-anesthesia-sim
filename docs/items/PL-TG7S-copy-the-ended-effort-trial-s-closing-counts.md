---
id: PL-TG7S
title: Copy the ended effort trial's closing counts into the first model review after 2027-01-25, then delete the trial's code: tools/effort_trial.py, the trial sections of tools/model_review.py and the planning statistics only they use
priority: P3
effort: S
status: blocked
classes: refactor, infra
feature: effort-trial
touches: docs/model-review.md, docs/effort-trial-arms.tsv, tools/effort_trial.py, tools/model_review.py, tools/trial_stats.py, .claude/skills/model-review/SKILL.md
blocked-by: 2027-01-26
deferred-from: v0.8.0 - waits until 2027-01-26 for the trial's last items to be followed for 30 days; workflow, and it changes no displayed value
added: 2026-12-26
filed-pr: 2492
payoff: the ended trial's counts are on record, and the review script loses the code that served only the trial
---

**Problem.** The effort trial ended on 2026-12-26 (`PL-8BP3`), but its code stays for one more use. The last items in it are followed until 2027-01-25, and only then are its counts by arm final.

**Why it matters.** A trial that ends without a report leaves the next reader to guess what it found. Code kept after its one remaining use is a cost to everyone who opens the review script.

**Done when.**

1. `python3 tools/effort_trial.py pending` names no session, after each one it prints has been recorded. On 2026-12-26 the sessions created between the December review and the end of the trial were still to be recorded.
2. The entry of the first model review run after 2027-01-25 holds the closing counts that `tools/model_review.py` prints, and says that they do not show either level to be better.
3. `tools/effort_trial.py` is deleted, with the trial sections of `tools/model_review.py` and the functions in `tools/trial_stats.py` that nothing else then calls. `docs/effort-trial-arms.tsv` stays as the record. `read_table` moves to `tools/model_review.py`, which reads the session ledger with it.
4. The model review skill drops its steps for the trial's arms.

**Generator check.** None. This is the last step of `PL-8BP3`.

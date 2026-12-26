---
id: PL-8BP3
title: The effort trial counts a failure that happens too rarely to settle its question, so choose a commoner one before anyone compares its two arms
priority: P2
effort: M
status: done
classes: defect, infra
feature: effort-trial
milestone: v0.7.8
touches: .claude/hooks/docket-digest.sh, .claude/hooks/hook_input.py, .claude/hooks/thread_hooks.py, tools/effort_trial.py, tools/model_review.py, tests/unit/test_effort_trial.py, tests/unit/test_model_review.py, docs/maintainer.md, docs/apparatus.md, docs/model-review.md, .claude/skills/model-review/SKILL.md, .claude/skills/docket/modes/start.md, .claude/skills/docket/modes/triage.md, .claude/skills/docket/modes/coordinator.md
added: 2026-12-26
closed: 2026-12-26
pr: 2492
filed-pr: 2476
payoff: sessions outside safety and science work run at high again, and no session is spent on a trial that could not answer its question
tests: tests/unit/test_model_review.py::test_the_ended_trial_reports_each_arm_and_leaves_out_later_items, tests/unit/test_effort_trial.py::test_pending_lists_trial_sessions_with_no_recorded_arm
---

**Problem.** The effort trial asks whether `high` is worse than `xhigh`. It counts a fix that did not hold within 30 days of its merge. The trial's plan needs 200 such failures and it has 8 after two months, so at the present rate it ends in about 45 months. Six of those 8 are faults that the item's own pull request found and filed before it merged. Without them the trial has 2 failures, and it would run for about 15 years. A measure of a commoner fault has to be chosen before anyone compares the two arms.

**Why it matters.** Half of the sessions run at `xhigh`, which costs more, to answer this question. By the run of 2027-04-24, at which the owner is asked whether to end the trial, it would have about 25 failures. A 95% confidence interval for the hazard ratio would then span a factor of about 2.2 either way, which cannot rule out the margin of 1.5.

**Evidence** (`uv run python tools/model_review.py`, 2026-12-26, pooled across the arms; no result by arm was read).

- 210 implementation items joined the trial, 111 of them in the last 30 days. The estimated share failed by day 30 is 3.8% (95% CI 1.9% to 7.5%), or 1.0% (0.2% to 3.8%) without the filings made in the item's own pull request.
- `bin/docket inflow` (`PL-C47M`) and the review's own check of blind review (`PL-PW83`) already leave those filings out. The trial's main measure does not.

**What the guidance says.** FDA, *Adaptive Designs for Clinical Trials of Drugs and Biologics*, 2019 (https://www.fda.gov/media/78495/download, sections II to VIII read in full on 2026-12-26):

- A change to a design is prospective when it "is planned and details specified before any comparative analyses of accumulating trial data are conducted" (section II.B).
- Adaptations based on pooled data "have no effect or a limited effect on the Type I error probability" when they are adequately specified in advance. It adds that a test of non-inferiority, which this trial uses, can see a limited inflation (section IV).
- Changing the primary endpoint after a comparison has been seen can make the result hard to interpret (section VI.H).

So the measure can still be changed, because no arm's outcomes have been read, and only until they are. The guidance is written for drug trials.

**Options.**

1. **Count the serious faults that the first blind review finds in each pull request (recommended).** 48 of the 67 trial pull requests that carry a review record had at least one new blocking or should-fix finding in pass 1 (72%), and 55 of the 67 merged in the last 30 days. To show that `high` is not worse by 15 percentage points takes 142 pull requests in each arm, about 5 months at that rate. For 10 points it is 319 in each arm, about 12 months. Both use a two-sided 0.05 level and 80% power, before any allowance for repeated looks or for shared sessions, whose design effect was 1.05.
   - It covers simulator work only, because other pull requests owe no blind review.
   - The reviewers must first run at one fixed level. Today each runs "at the session's own model and effort" (`.claude/skills/docket/modes/close-out.md`, the blind review step), so a reviewer in the `high` arm also works at `high` and could find fewer faults, which would make `high` look better than it is. Only pull requests reviewed after that change would count.
   - A fault found before the merge is not a fault that reached the simulator. It stands in for one.
2. **Keep the present measure until 2027-04-24, then decide.** It costs nothing to set up, and is expected to leave the question open.
3. **End the trial now without an answer.** Work outside the safety and science classes returns to the standing default of `high`.

A red CI run is as common (61 of 176 trial pull requests, 35%), but most of those runs failed a test, the title check or the formatter while the work was still being done, so it says little about the finished work.

**Decided 2026-12-26: end the trial** (project owner, 2026-12-26: "Stop test actually"). The owner was asked on a card with four options: option 1 with a limit of 15 points or of 10 points, option 2, and option 3. The owner picked option 1 with a limit of 15 points at 14:04:14 UTC, and wrote those words 19 seconds later. That is option 3, and it replaces the pick. No result by arm had been read.

**What changed.**

- The session-start hook no longer draws an arm or caps a session, so a session runs at the level it was started with. The `move` command went with the cap it moved.
- A session cannot raise its own level, so the coordinator starts a thread at the level that `bin/docket show` prints, and safety- and science-classed work still runs at `xhigh`.
- `tools/effort_trial.py` keeps only the record of each session's arm. `tools/model_review.py` leaves out sessions and items from after the end, and prints the closing counts by arm for any day after 2026-12-26. For 2026-12-26 and earlier it still prints the blinded report, so those runs can be repeated.
- The script's log of the whole history gave up at git's 10-second limit once on 2026-12-26, because that log took 9.6 seconds. It now uses the limit that the other reads of the whole history use.

**Not changed.** A thread that was already running keeps the cap it was given until its container is replaced. A thread drawn `high` cannot then be raised to `xhigh`, so safety work goes to a new thread.

**Done when.** No hook sets a session's effort level, the documents say that work outside the safety and science classes runs at `high`, and `docs/model-review.md` records the end of the trial and its reason. Met on 2026-12-26.

**Docs swept 2026-12-26.** `docs/maintainer.md`, `docs/model-review.md`, `docs/apparatus.md`, `.claude/skills/model-review/SKILL.md`, and `start.md`, `triage.md` and `coordinator.md` in `.claude/skills/docket/modes/`, each changed. `ROADMAP.md`, `docs/features.toml` and the release notes name the trial only as history.

**Generator check.** None is claimed. One trial has one measure.

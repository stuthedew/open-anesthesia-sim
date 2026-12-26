---
id: PL-8BP3
title: The effort trial counts a failure that happens too rarely to settle its question, so choose a commoner one before anyone compares its two arms
status: untriaged
feature: model-review
touches: docs/model-review.md, .claude/skills/model-review/SKILL.md, .claude/skills/docket/modes/close-out.md, tools/model_review.py
added: 2026-12-26
filed-pr: 2476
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

**Decision needed.** Which option, and for option 1 the largest rise the owner accepts, in percentage points. Both are the owner's, because the owner set the trial's present measure and margin (2026-11-24, `PL-JT1C`, `PL-1WTY`).

**Generator check.** None is claimed. One trial has one measure.

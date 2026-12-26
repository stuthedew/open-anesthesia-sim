---
id: PL-3H3M
title: Each monthly model review writes its analysis scripts again and discards them, so three measures have counted the wrong thing and an earlier run could not be reproduced
priority: P2
effort: M
status: done
classes: infra
feature: model-review
milestone: v0.7.7
touches: tools/, .claude/skills/model-review/SKILL.md, docs/model-review.md, tests/unit/
added: 2026-12-26
closed: 2026-12-26
pr: 2476
filed-pr: 2454
payoff: each monthly model review computes its measures the same way, so a change between two months is a change in the work
tests: tests/unit/test_trial_stats.py::test_failures_needed_are_the_published_ones, tests/unit/test_trial_stats.py::test_boundaries_are_the_published_ones, tests/unit/test_model_review.py::test_the_records_are_joined, tests/unit/test_model_review.py::test_the_report_gives_the_trials_outcomes_pooled_and_never_by_arm
---

**Problem.** Each monthly model review writes its analysis scripts again and discards them, so three measures have counted the wrong thing and an earlier run could not be reproduced

**Why it matters.** The review recommends which Claude model and effort level does the project's work. A measure that is written again each month can change its meaning between two runs, and nobody can tell whether the work changed or the script did.

**Decided: keep the calculation in one saved, tested script** (project owner, 2026-12-26, ratified, "Agree with best practice", over each review writing its own scripts). This replaces one part of the decision of 2026-10-17 (ratified, `PL-63CB`), which chose prose "over a tool that computes the analysis". The rest of that decision still applies: the bar for each conclusion, and the owner's choice of any change of model or effort.

**What changed since 2026-10-17.**

1. Three measures counted the wrong thing: later items that only cited an item (`PL-J7YG`), CI steps that fail by design (`PL-SW87`), and faults that a blind pass had itself filed (`PL-PW83`).
2. The runs of 2026-10-25 and 2026-11-24 each kept their analysis scripts "out of the tree" (`docs/model-review.md`). `PL-J7YG` then rebuilt the first run's population and found 605 items where the run had 881.
3. On 2026-11-24 the effort trial gained an analysis plan that names each calculation in advance. Its looks run monthly to 2027-04-24.

**Research.** Sandve et al. Ten Simple Rules for Reproducible Computational Research. PLoS Comput Biol 2013, doi:10.1371/journal.pcbi.1003285, full text read on 2026-12-26 in PubMed Central (PMC3812051). Rule 1 advises "specifying the full analysis workflow in a form that allows for direct execution", because a written description "can easily get out of sync with how the analysis was really performed". Rule 4 is to version control all custom scripts. The paper addresses computational research in general and does not test the advice against an alternative.

**What to do.**

1. Write one script under `tools/` that reads the records the skill names, joins each closed item to its sessions, applies the windows, and computes the outcome measures and the trial's plan in `docs/model-review.md`: the counts by arm, the failures needed and the boundary at each look.
2. Test it against values that are already published: the failures needed in the run of 2026-11-24 (476, 200, 69 and 28) and the boundaries in point 3 of the plan (4.80, 3.40, 2.79, 2.45, 2.23 and 2.08).
3. Keep the search for features that nobody named in advance, and every conclusion, in the skill as judgment. Delete the skill's text that the script replaces.
4. Run the December review with it. `docs/model-review.md` has no run after 2026-11-24, and the trial plans one a month.

**Done when.** `docs/model-review.md` holds a December run whose numbers the script printed, and the script's tests reproduce the published values above.

**Generator check.** None is claimed. Each of the three wrong measures misread a different record, as `PL-PW83` says.

**Built 2026-12-26.** `tools/model_review.py` prints every number of a run in about half a minute, and `tools/trial_stats.py` holds the statistics. Their tests reproduce 476, 200, 69 and 28 failures and the six boundaries. `docs/model-review.md` § "Run of 2026-12-26" is the first run it printed, and its table compares the script with both earlier runs.

- **The 605 against 881 items of the first run** is half explained. Counting from each item's `closed:` date to 2026-09-26 gives 881 exactly, so that run counted a day more and from another date than `PL-J7YG`'s rebuild did. The merge date gives 775. Why the rebuild had 605 was not traced, because its script was not kept.
- **Two outcomes the skill named are no longer listed.** The pushes made after a first red run, and the review threads on a pull request, were never reported by either run. The script does not compute them.
- **Two routes were considered for a thread's arm.** Its session-start line is not among the events the harness returns, so `effort_trial.py record --derive` applies the hook's own rule to the hook's session id. Leaving threads out would have dropped most of the trial.
- **The merge hold** ("nothing `bin/docket arm` reads from the pull request's commits holds its merge") joined the steps that fail by design. It was 368 of the 484 failed runs since 2026-11-24.
- **Found and not fixed here:** the trial's failure is too rare to settle it (`PL-8BP3`), and squash commits lose their session link (`PL-RK4Y`, evidence added).

**Documents checked for the change:** `.claude/skills/model-review/SKILL.md`, `docs/model-review.md`, `docs/maintainer.md` and `tools/effort_trial.py`'s docstring were changed. `docs/apparatus.md`, `docs/resident-instructions.md`, `docs/ci-runs.tsv`'s description in the skill, and `CLAUDE.md` needed no change beyond the generated tool list.

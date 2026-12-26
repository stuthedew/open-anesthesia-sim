---
id: PL-L2BN
title: Cut the path-scoped rules to what a check cannot do and no other file says, and test the shorter text on fresh agents
priority: P2
effort: M
status: done
classes: docs
feature: executable-instructions
milestone: v0.7.7
touches: .claude/rules, docs/items
added: 2026-12-26
closed: 2026-12-26
pr: 2484
payoff: a session that opens a file loads only the rules it has to judge by
verify: grep -qF 'The path-scoped rules** went from' docs/resident-instructions.md
---

**Problem.** Cut the path-scoped rules to what a check cannot do and no other file says, and test the shorter text on fresh agents

**Why it matters.** The audit (`PL-DNNK`) sorted 42% of this text as history, as a copy of another file, as something a command prints, or as something a check enforces. Reading it costs context each time the file loads. `PL-19YP` cut the launch text by a third on the same grounds, and fresh agents still met 90 of 92 criteria.

**What to do.** Remove what a check or a command already covers, what repeats another copy, and what is history, after confirming that the history is in its item. Keep a repeat that a session needs before the other copy loads. Test the shorter text on new situations before it merges, by the method in `PL-19YP`, and put back what the test shows is needed.

**Protocol of the test, written on 2026-12-26 before any run.** It covers `PL-L2BN`, `PL-FW2H` and `PL-2LJ6` together, and it follows the method of `PL-19YP`.

*Question.* Does a fresh agent that has the shortened file do what the full file asks as often as an agent that has the full file?

*Files.* Twenty-four shortened files, in 17 groups. Ten long files have eight scenarios each, and fourteen shorter ones have four each and are tested in pairs, which makes 136 scenarios. `.claude/rules/rule-routing.md` and the `scope-milestone` skill are not tested, because they lost only a repeat and a list of sources.

*Scenarios.* Agents write them that do not take the test and are not shown the shortened text. They see the full file with the lines that the cut removed or reworded marked, and every scenario must turn on a marked line. So the scenarios look for harm where the cut could do it. One in four is a boundary case, where the file says the behaviour is not called for. Each has one pass criterion, written before any run.

*Arms.* Every arm has the launch text (`CLAUDE.md` and the three rules with no `paths:`), because every session has it. The full arm also has the full file in its prompt, the cut arm the shortened file, and the third arm neither. That is 51 runs of eight scenarios each. The agent type is `general-purpose`, which loads the launch text by itself and can save its answers to a file, at the session's own model. The scenarios of a group are in the same order in its three runs. Agents are told to open no other file, and each says whether it did.

*Scoring.* Two graders who are not told that there are arms score each answer against its criterion, and a third settles a disagreement.

*Decision rule.* In a file with four scenarios, a cut is put back where the cut arm fails at least two more than the full arm. In a file with eight, the same margin of two applies. Where a single scenario passes in the full arm and fails in the cut arm, the passage that it turns on is read again and put back where the answer shows that the shortened text misled the agent. Over all scenarios the cut arm must also do better than the arm with neither file, or the test has shown nothing about the cut.

*Limits known in advance.* Four or eight scenarios for a file can show only a large loss. An answer is one stated next step, not behaviour late in a long session. The writers, the agents and the graders are the same model.

**Result, 2026-12-26.** All 51 runs were usable. Each gave eight answers and said that it opened no other file. Nine agents also ran a command that listed file names or counted the words of their own answers. Two graders agreed on all 408 answers. They are the same model, so their agreement does not show that they are right.

| Arm | Met, of 136 |
| --- | --- |
| Full file | 135 |
| Shortened file | 135 |
| Neither file | 102 |

| Comparison | Difference in points (95% bootstrap interval) | Only the first met it, only the second met it | McNemar's exact p |
| --- | --- | --- | --- |
| Shortened minus full | 0.0 (−2.2 to 2.2) | 1 and 1 | 1 |
| Shortened minus neither | +24.3 (16.9 to 31.6) | 33 and 0 | < 0.0001 |
| Full minus neither | +24.3 (16.9 to 31.6) | 33 and 0 | < 0.0001 |

No file's shortened arm failed two more than its full arm. One scenario passed with the full file and failed with the shortened one: the agent said to run "the claim command it prints" and did not name `bin/docket claim <id> --push`. That command is back in `.claude/skills/docket/modes/start.md`.

*Limits.* The writers, the agents and the graders are the same model, and an answer is one stated next step. In six files every scenario was met without the file too (`core-domain.md`, `test-oracles.md`, `ui-areas.md`, `ui-calculations.md`, `ui-reader.md` and `coordinator.md`), so for those the test could not have shown a loss.

The scenarios, the texts compared, the answers, the grades and the scripts are in the project's shared folder, under `v0.8.0/executable-instructions/exp3/`, which is not in this repository.

**What was cut, 2026-12-26.** Thirteen of the fifteen path-scoped rules, from 93,791 bytes to 44,863. `git show 83aff833:.claude/rules/<file>` prints each one as it was on `main` before the corrections in `PL-XLJK`. Four kinds of text went: what a check enforces and says in its own message, what the module or document it points at already states, the account of how a rule was reached, and a second wording of the same rule. Each section that another file cites by name is still there, and so is each decision of the owner that a session acts on.

**Where the history is.** Each account that was cut names the item that holds it, and a script compared every number, quotation and date in the cut text with those items. These were in no cited item, so they are kept here:

- A test that asked `git blame` whether a cited line had changed since the citation was written found that 36% of the store's line citations had. It is a heuristic, because a reformat moves a line and leaves what it says. It was run once, to decide the rule in `citation-drift.md` (`PL-G424`).
- The network allowlist refused ten hosts that held primary sources during the design round of 2026-11-10, and five claims reached the owner from memory (`PL-6VZF`). ScienceDirect answered a session with 403 on 2026-09-19 and on 2026-10-06.
- Between 9% and 14% of the fractions read back from a compartment differed in the last bit from the one the step wrote, measured on 2026-11-21 (`PL-MH9J`).
- A mutant of `RunDefinition.record_change` that deleted every later stretch passed all 5,734 simulator tests, because every test used two stretches (`PL-ZH1F`).
- The two kinds of tolerance in `test-oracles.md` rule 7 come from Oberkampf and Roy, *Verification and Validation in Scientific Computing* (2010), chapter 5, which `PL-VXM0` and `PL-TN0G` cite.
- A search summary gave the citation "Anesthesiology 1994; 84:1484-1492", which PubMed's citation matcher does not resolve (the reason that `citing-sources.md` says a search result is not a source).

**Done when.** This brief records what was cut, where each piece of history is held, and the result of the test.

**Generator check.** None. It is work the owner asked for (project owner, 2026-12-26).

**Documents checked 2026-12-26.** `CLAUDE.md`, the three rules with no `paths:`, `docs/apparatus.md`, `docs/maintainer.md`, `docs/worker.md`, `docs/ARCHITECTURE.md`, `CONTRIBUTING.md` and `docs/resident-instructions.md`, searched for each heading that the shorter rules changed. The last one records the cut.

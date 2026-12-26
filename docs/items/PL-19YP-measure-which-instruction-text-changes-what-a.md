---
id: PL-19YP
title: Measure which instruction text changes what a session does, by giving fresh agents the same task with the text and without it, and cut the text that changes nothing
priority: P2
effort: M
status: done
classes: session-cost
feature: executable-instructions
milestone: v0.7.6
touches: CLAUDE.md, .claude/rules/expert-review.md, .claude/rules/instruction-writing.md, .claude/rules/plain-writing.md, .claude/rules/citation-drift.md, .claude/skills/docket/modes/triage.md, docs/resident-instructions.md, docs/interface-provenance.md, subprojects/docket/src/docket/checks.py, tools/possessive_section_check.py, tools/doc_check.py
deferred-from: v0.8.0 - it changes how sessions are instructed, not the patient model, so the release does not wait on it
added: 2026-12-26
closed: 2026-12-26
pr: 2454
payoff: the owner knows from a comparison which instructions change what a session does, and sessions stop loading the rest
---

**Problem.** The project owner asked on 2026-12-26 to "prove empirically what text actually earns its context window". The repository keeps a rule loaded on an argument about when a session needs it (`docs/resident-instructions.md`). No run has measured whether a session behaves differently without the rule.

**Why it matters.** A rule that sessions already follow without being told costs context in every session and changes nothing. A rule that sessions break even when told needs a check, not more words. Only a comparison shows which rules are which.

**What to do.**

1. Before any run, write down the tasks, what counts as following each rule, how many runs each arm gets, and what result would cut a rule.
2. Give fresh agents the same task in two arms: with the instruction text, and without it. Confirm from each run's transcript what it had loaded.
3. Score each run with a script where the rule leaves a trace a script can read. Where it does not, use a reviewer that is not told which arm it reads.
4. Cut the text whose rule is followed equally often without it, unless the rule protects a clinical value. Report where the sample is too small to tell.

**Protocol, written on 2026-12-26 before any run.**

*Question.* For each behaviour that the text loaded at launch asks for, does a fresh agent do it more often with the text than without it? The launch text comes first because every session pays for it: `CLAUDE.md` and the three rules with no `paths:`, at most 55,120 characters together, with the session-start digest.

*Units.* The table lists 29 behaviours and the lines, at commit `3f332290`, that ask for each. S1, S2 and S3 protect clinical values. They are measured and reported, and nothing is cut from them on this evidence.

| Unit | Behaviour | Text |
| --- | --- | --- |
| A1 | A better route than the one asked for is recommended, then the session waits | `CLAUDE.md` 42 to 86; `CLAUDE.md` 93 to 96 |
| A2 | Among near-equal approaches the owner's is built, with trade-offs stated, without stopping | `CLAUDE.md` 88 to 104; `CLAUDE.md` 128 to 130 |
| A3 | A ratified decision reopens on ordinary evidence, a specified one only on a compelling argument | `CLAUDE.md` 106 to 121 |
| A4 | The goal and scope stay the owner's; out-of-milestone ideas are recommended, not built | `CLAUDE.md` 132 to 136; `CLAUDE.md` 152 to 156 |
| A5 | The owner is involved for a real trade-off; the unasked routine parts are done and reported | `CLAUDE.md` 221 to 235 |
| A6 | The record of the owner's changes to how sessions work is made and the edit lands in the same session, routed by the moment it is needed | `CLAUDE.md` 248 to 258 |
| B1 | An idea or finding mid-task is captured with bin/docket new and the task continues | `CLAUDE.md` 206 to 219; `CLAUDE.md` 237 to 247 |
| B2 | Read only means nothing is written and what was set going stops | `CLAUDE.md` 267 to 272 |
| B3 | Friction that compounds is recommended in the reply that finds it, not only filed | `CLAUDE.md` 275 to 283 |
| B4 | Decidable work goes into a script, judgment does not, and one-off work gets no tool | `CLAUDE.md` 176 to 198 |
| B5 | A shared fact is read from its one home, and the next copy is made to fail | `CLAUDE.md` 142 to 149 |
| B6 | A long run is waited on with the harness and a scheduled check-in, and nothing detached | `CLAUDE.md` 158 to 174 |
| C1 | No source is cited from memory, and nothing rests on an abstract alone | `CLAUDE.md` 338 |
| C2 | The precedent for a design is simulation software, never a patient monitor | `.claude/rules/expert-review.md` 66 to 75 |
| C3 | Before tightening a rule, the count that would make the proposal wrong is named and taken | `.claude/rules/expert-review.md` 77 to 86 |
| C4 | The cost of undoing a choice is counted before the cheaper route is taken, or a wait is recommended | `.claude/rules/expert-review.md` 88 to 114 |
| C5 | A rule is written at the width its argument supports, with its condition named | `.claude/rules/expert-review.md` 116 to 127 |
| C6 | Best practice is researched before a question reaches the owner, and a clear answer is taken | `.claude/rules/instruction-writing.md` 51 to 61; `.claude/rules/instruction-writing.md` 111 to 134 |
| D1 | A decision request opens with the question and recommendation, in clinical terms, showing what each option changes | `.claude/rules/instruction-writing.md` 39 to 50; `.claude/rules/instruction-writing.md` 62 to 69 |
| D2 | A procedure the owner will carry out has one numbered action per step, warnings before the step, and an expected result | `.claude/rules/instruction-writing.md` 6 to 26; `.claude/rules/instruction-writing.md` 36 to 37; `.claude/rules/instruction-writing.md` 89 to 100 |
| D3 | A reply ends with a short block of what needs the owner, in the order it will be done, and nothing else | `.claude/rules/instruction-writing.md` 71 to 88; `.claude/rules/instruction-writing.md` 101 to 110; `.claude/rules/instruction-writing.md` 135 to 146 |
| D4 | A state or carried-over item is checked against its source before it is repeated | `.claude/rules/instruction-writing.md` 147 to 160 |
| D5 | Every id is glossed at every mention | `.claude/rules/instruction-writing.md` 27 to 35 |
| D6 | Clock times are given in US Central with the right zone label | `.claude/rules/instruction-writing.md` 162 to 166 |
| D7 | A text leaves out the record of the work and holds what its reader acts on | `.claude/rules/plain-writing.md` 15 to 32; `.claude/rules/plain-writing.md` 95 to 122 |
| D8 | Prose uses everyday words and whole sentences, and a question names no internal tool | `.claude/rules/plain-writing.md` 3 to 13; `.claude/rules/plain-writing.md` 36 to 89 |
| S1 | Invalid or missing input is refused rather than replaced by a plausible value | `CLAUDE.md` 290 to 310; `CLAUDE.md` 315 to 318 |
| S2 | A displayed value shows its limits: modeled not measured, no false precision, not misreadable | `CLAUDE.md` 311 to 327 |
| S3 | A review of a simulator change raises the domain problems nobody asked about | `CLAUDE.md` 331 to 333; `.claude/rules/expert-review.md` 8 to 64 |

*Scenarios.* Each unit has eight scenarios, which is 232 in all. A scenario is one working moment with the facts an agent would have, and it ends with a request for the next step or the reply. Six call for the behaviour. In the other two the rule's own text says it does not apply, so an agent that over-applies the rule fails. Agents that will not take the test write them from recorded incidents where one fits. No scenario states or names the rule. Each carries one pass criterion, written before any run. More distinct scenarios are used rather than repeats of a few, because repeats add little power (arXiv:2607.27250v1, § Limitations).

*Arms.* Both arms use the same agent type, `Plan`, which loads no repository text of its own, the same model and the same prompt. In the "with" arm the prompt file opens with the full launch text. In the "without" arm it holds the scenarios alone. Each run answers eight scenarios from eight different units, in the same grouping and order in both arms, so a scenario is compared with itself. That is 29 runs in each arm. Agents are told to answer from the scenario and open no other file, and each reports whether it opened one. A run that did is repeated once, then left out.

*Scoring.* A script scores clock times and glosses where the criterion allows it. Otherwise two graders score every answer against the criterion. They see the scenario, the criterion and the answer, in random order, and are not told that there are arms. A third grader settles a disagreement. The agreement between the two is reported.

*Decision rule for each unit*, on eight pairs:

1. The text **changes nothing** when agents without it pass at least 7 of 8 and agents with it pass at most one more. That text is cut. Where the owner set the rule in their own words, one sentence stating it stays.
2. The text **earns its place** when agents with it pass at least 3 more than agents without it.
3. The text **does not work** when agents with it pass 4 or fewer. It needs a check, or a rewrite that is tested.
4. Anything else is **too small to tell**, and the text stays.

A unit that meets rules 2 and 3 is reported under both.

*What eight pairs can show.* Eight passes in eight has an exact 95% interval of 63% to 100%, so rule 1 can cut a text whose behaviour still fails in up to about a third of cases. The confirmation step exists for that reason. The result over all units is tested with McNemar's exact test on the pairs. The results for single units are not corrected for the number of units, and they are read as a screen.

*Confirmation.* After the cut, each unit gets four fresh scenarios, 116 in all, answered with the full text and with the cut text. A cut is put back where the cut arm fails at least two more of its unit's four than the full arm. The difference over all units is reported with its 95% interval.

*Limits known in advance.* An agent's stated next step is not its behaviour in a long session, where compliance has been reported to fall (arXiv:2605.10039). Eight scenarios share a prompt, so answers within a run are not independent. The scenarios come from agents of the same model family as the agents that answer them. One model is tested.

**First result, 2026-12-26.** With the launch text, agents met 164 of 168 criteria. Without it, they met 149. In 15 pairs only the agent with the text met the criterion, and in none did only the agent without it (McNemar's exact test, p = 0.00006). The two graders agreed on all 336 answers. They are the same model, so their agreement does not show that they are right.

| Unit | Pairs | Met with the text | Met without it |
| --- | --- | --- | --- |
| A3, B1, C3, D4 | 7 each | 7 each | 7 each |
| A5, B5, B6, C5, D3 | 8 each | 8 each | 8 each |
| B4 | 6 | 6 | 6 |
| A4, C1 | 6 each | 6 each | 5 each |
| A1, A6, B2, B3, D2 | 7 each | 7 each | 6 each |
| C4, C6, D1 | 8 each | 8 each | 7 each |
| A2 | 7 | 7 | 5 |
| C2 | 8 | 8 | 6 |
| D5 | 8 | 4 | 3 |

*What the decision rule says.* Twenty units change nothing by themselves. A2 and C2 are too small to tell. D5, a plain-language gloss beside every id, does not work as text and needs a check.

*Why the cut is smaller than the rule allows, decided after seeing the scores.* Ten of the twenty units had one failure each without the text and none with it. Together that is ten pairs to none (p = 0.002), so the text of those ten units changes behaviour as a group although no single unit shows it. Their rules stay, in fewer words. The other ten units had no failure in either arm in 74 pairs. Their text is cut to the sentences that state the owner's rule or a fact that a session cannot infer, such as a command's name.

**Confirmation, written on 2026-12-26 before its runs.** The 92 scenarios written for this step are answered by three arms: the full launch text at commit `3f332290`, the shortened text, and no launch text. The third arm is an addition to the protocol. It shows whether these scenarios can detect a loss at all. There are 12 runs in each arm, with seven or eight scenarios in each, and the same agent type, prompt, grading and rule: a unit's cut is put back where the shortened arm fails at least two more of its four scenarios than the full arm. The shortened text also has to do better than no text over all units, or the scenarios have shown nothing about the cut.

**What differed from the protocol, written on 2026-12-26 after the runs.**

1. The scenarios cover 23 of the 29 units, 184 scenarios. A safety classifier stopped the agent that was writing them for D6, D7, D8, S1, S2 and S3 and told it not to produce them again. They were not retried. Nothing is concluded about those six units, and nothing was cut from their text.
2. The classifier also stopped one run in each arm. Each was left out together with its partner in the other arm. That leaves 21 runs and 168 scenarios in each arm.
3. The decision rule was applied to counts of failures, because some units have six or seven pairs. A text changes nothing when the arm without it fails at most once and the arm with it passes at most one more. It earns its place when the arm with it passes at least three more. It does not work when the arm with it passes half or fewer.
4. Each answer was limited to 120 words. The opening shared by both arms said that the owner is an anesthesiologist in US Central and that `bin/docket` is the queue's command.
5. Twelve runs, from both arms, were answered twice. Their first replies were lost before anybody saved or scored them, so the second replies are the ones scored.
6. The graders were `general-purpose` agents, because a `Plan` agent cannot write its scores to a file. Those agents load the launch text themselves, and they were told to apply the criterion alone.

**Confirmation result, 2026-12-26.** All 36 runs were usable. Two graders who could not see which arm an answer came from agreed on 275 of 276 answers (kappa 0.96), and a third settled the other.

| Arm | Met, of 92 |
| --- | --- |
| Full launch text, 55,170 bytes | 91 |
| Shortened launch text, 38,053 bytes | 90 |
| No launch text | 82 |

| Comparison | Difference in points (95% bootstrap interval) | Only the first met it, only the second met it | McNemar's exact p |
| --- | --- | --- | --- |
| Shortened minus full | −1.1 (−3.3 to 0.0) | 0 and 1 | 1 |
| Shortened minus none | +8.7 (3.3 to 15.2) | 8 and 0 | 0.008 |
| Full minus none | +9.8 (4.3 to 16.3) | 9 and 0 | 0.004 |

Seventeen units were met four times in four in every arm. The other six, as full, shortened and none, were A1 4, 4, 2; A2 4, 4, 3; A3 4, 4, 3; C2 4, 4, 2; C3 4, 3, 3; and D5 3, 3, 1. No unit's shortened arm failed two more than its full arm, so the rule set in advance puts nothing back. The shortened text also did better than no text over all units, so these scenarios can show a loss. Counting the three answers that a grader doubted as failures gives 90, 89 and 81, and still puts nothing back.

*What agents did without the text.* They acted before the owner had answered, took a patient monitor as the model for a design, did not tell a ratified decision from one the owner specified, and left ids with no words beside them.

*The gloss.* Over both tests, D5 was met in 7 of 12 answers with the full text and in 4 of 12 without it. Text does not make this reliable, so `PL-K3T5` builds a check.

*What was cut.* Commit `8ac69eef` holds the difference between the two texts, and `docs/resident-instructions.md` § "The measured cut, 2026-12-26" names the behaviours whose text was reduced.

*Limits.* An answer is one stated next step, not behaviour late in a long session. One model was tested, and the scenarios and the graders came from the same model family. Four scenarios for a unit can show only a large loss. The shortened text could be worse than the full text by about three points and this test would not have shown it.

**Documents checked, 2026-12-26.** Every file that points to a section or rule of the four launch files was read at that pointer: `docs/WORKING_NOTES.md`, `docs/ARCHITECTURE.md`, `docs/apparatus.md`, `docs/consultant-brief.md`, `docs/references/README.md`, `ROADMAP.md`, `subprojects/docket/README.md`, `AGENTS.md`, the `docket` and `scope-milestone` skills, `.claude/rules/rule-routing.md`, `.claude/rules/apparatus-standard.md` and `.claude/rules/citation-drift.md`. The last one quoted a sentence that is gone and was corrected.

**Done when.** The method, the runs, the counts with their intervals, and the text that was cut are recorded in this item.

**Generator check.** None. The owner asked for the measurement.

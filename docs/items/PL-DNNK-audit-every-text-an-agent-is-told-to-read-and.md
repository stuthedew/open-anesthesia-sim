---
id: PL-DNNK
title: Audit every text an agent is told to read, and sort each rule by what can hold it: a check that exists, a check worth building, or judgment that no check can carry
priority: P2
effort: M
status: done
classes: session-cost
feature: executable-instructions
milestone: v0.7.6
touches: docs/resident-instructions.md, CLAUDE.md, docs/features.toml
deferred-from: v0.8.0 - it changes how sessions are instructed, not the patient model, so the release does not wait on it
added: 2026-12-26
closed: 2026-12-26
pr: 2454
payoff: each rule a session is asked to remember is either enforced by a check or known to need a person's judgment
---

**Problem.** The project owner asked on 2026-12-26 to audit "all unstructured agent-facing text in this repo (AGENTS.md, skills, cursor rules, architecture/spec markdown docs) and replace as much of it as possible with executable code, types, lints, and tests". Nothing in the repository lists that text, says when each file reaches a session, or says which of its rules a check already enforces.

**Why it matters.** Text is advice. A rule in a check is applied every time, and it costs a session nothing until it is broken. `PL-MR85` sorted the four files loaded at launch on 2026-11-21. The path-scoped rules, the skills, `docs/worker.md`, `docs/apparatus.md`, the architecture document and the specifications have never been sorted.

**What to do.**

1. List every file that a session loads or is told to read, with its size and the moment it arrives. The repository has no Cursor rules, so the list says so.
2. Sort each rule in the files that instruct a session into one of five groups: a check already enforces it, a check worth building could enforce it, the same rule is stated in another file, it is history or a reason, or it is judgment that no check can carry.
3. For the specifications, which clinicians and developers also read, count what a check already verifies and name what is a hand-kept copy of the code.
4. File one item for each check worth building, and one for each group of text that can go.

**The list, 2026-12-26.** Sizes are in bytes, after the launch files were shortened by `PL-19YP`. The repository has no Cursor, Copilot, Gemini, Windsurf or Cline instruction file.

| When it reaches a session | Files | Size |
| --- | --- | --- |
| At launch, in every session | `CLAUDE.md` and the three rules with no `paths:` (`expert-review.md`, `instruction-writing.md`, `plain-writing.md`) | 38,110 |
| At launch, for tools that read it | `AGENTS.md`, which sends the reader to `CLAUDE.md` and to `docs/worker.md` | 562 |
| When a file matching its `paths:` is opened | 15 rules in `.claude/rules/` | 100,797 |
| When the skill is used | `docket` and its ten mode files (202,056), `model-review` (23,990), `scope-milestone` and its two parts (17,575), `pull-request` (14,846), `run-the-app` (9,112) | 267,579 |
| When a delegated worker starts | `docs/worker.md` | 26,745 |
| When a rule or a skill points to it | the developer documents and the four specifications | about 2.9 million |

**The sort, 2026-12-26.** Agents sorted every row of the files that instruct a session, 493,217 characters before the cut. It is a first sort, and each row has to be checked against the tree before it is acted on.

| Group | Launch files | Path-scoped rules | Other skills and `docs/worker.md` | `docket` skill | Share of all |
| --- | --- | --- | --- | --- | --- |
| Judgment that no check can carry | 38,857 | 28,858 | 30,145 | 46,727 | 29% |
| History, or a reason | 3,370 | 23,562 | 32,039 | 33,269 | 19% |
| A check worth building could enforce it | 3,724 | 8,083 | 24,710 | 24,376 | 12% |
| A check already enforces it | 1,425 | 11,273 | 8,256 | 22,282 | 9% |
| A command already prints it | 160 | 446 | 18,163 | 26,783 | 9% |
| The same rule is stated in another file | 7,171 | 6,359 | 8,843 | 19,810 | 9% |
| A fact to look up | 543 | 12,191 | 6,388 | 20,208 | 8% |
| Headings and pointers | 3,707 | 9,207 | 4,014 | 8,268 | 5% |
| Total | 58,957 | 99,979 | 132,558 | 201,723 | |

**The specifications and the developer documents.** One digit was changed in each of 300 printed figures in the four specifications, and the checks noticed 86. Of 40 statements sampled from them, 19 have a test, 4 are tested in part and 17 have none, and one of the 17 is a real gap. The largest hand-kept copies of the code are the two package maps in `docs/ARCHITECTURE.md` and `docs/apparatus.md`.

**What was filed.**

| Replaces | Item |
| --- | --- |
| The rule against starting a detached run | `PL-789W` |
| The rule to add the product lane to `bin/docket next` | `PL-2X23` |
| The rule that a View never steps the model itself | `PL-CD5H` |
| The rule to declare a new colour's contrast | `PL-JXH1` |
| The steps to remember at a claim | `PL-Z5WB` |
| The ids and `--self` typed after `bin/docket verify` | `PL-XNJ5` |
| The rule against pushing a release tag | `PL-FK2B` |
| A refusal that leaves out the value it refused | `PL-MGNK` |
| The two package maps kept by hand | `PL-RNPK` |
| The docket manual's command and configuration blocks | `PL-T8J8` |
| The list of runtime dependencies | `PL-5SZ1` |
| Wrong statements in the developer documents | `PL-3QCX` |
| The rule to put words beside each id, and to give times in US Central | `PL-K3T5` |
| Model results printed in the specifications | `PL-0VBB` |
| Counts of sources by tier | `PL-WLBJ` |
| The other proposals, and the wrong statements in rules and skills | `PL-4643` |

**Proposals for the launch files that were refused, with the reason.**

- *A state refresh before each reply.* None of the 11 answers from agents with no launch text failed this (`PL-19YP`, unit D4).
- *A check of each decision card.* Agents met this rule in 8 of 8 answers with the text and 7 of 8 without it, so the text works.
- *A read-only switch.* A session would still have to recognise the request, and it is the recognition that the rule asks for.
- *A check of the decision marker.* The audit found one ratified decision in December that did not say what it was chosen over, so the fault is almost gone.

**Six ideas that touch an earlier decision, checked on 2026-12-26.** The project owner asked for the work "worth doing ... (according to researched best practice)" (2026-12-26).

1. *Run each defect's tests against the code before the fix: dropped.* The owner chose a written record "with no new check or field" (2026-10-17, ratified, `PL-6JKB`). Replaying 58 fixes found that every test reproduced its defect, so the check would have caught nothing. Since 2026-10-24 `bin/docket verify` also refuses a branch whose unit tests miss a mutant of a line it changed, which tests the same property at the time of the fix.
2. *Compute the model review with a script: agreed, and filed as `PL-3H3M`* (project owner, 2026-12-26, ratified, "Agree with best practice"). The owner chose prose "over a tool that computes the analysis" (2026-10-17, ratified, `PL-63CB`). Two things have changed since. Three of the review's measures counted the wrong thing (`PL-J7YG`, `PL-SW87`, `PL-PW83`), and both runs wrote their analysis scripts again and discarded them. `PL-J7YG` could not rebuild the first run's population: it found 605 items where the run had 881. The effort trial also gained an analysis plan on 2026-11-24 that names each calculation in advance, and it has five more monthly runs to 2027-04-24. Sandve et al. 2013, read in full, advise keeping the whole analysis "in a form that allows for direct execution" (rule 1) and keeping every custom script under version control (rule 4) (doi:10.1371/journal.pcbi.1003285).
3. *Generate tables in the specifications: not built, and replaced by a test.* `PL-0VBB` has the reason.
4. *Test the counts of sources by tier: filed as `PL-WLBJ`.* It reverses no decision.
5. *Print the session's spend at a claim: dropped.* The owner "chose the habit alone" over a printed line (2026-09-16). Projects threads, which do most of the work, do not follow the budget, and no failure was found that the line would have prevented.
6. *Refuse a triage answer before a claim: dropped.* The owner retired the check that every branch claims its item (2026-11-21, ratified, `PL-HS2T`) after it refused correct work 12 times and caught no mistake. Two passes last triaged the same items on 2026-11-03. `PL-JP35` then put the claim first in the triage procedure, and no later item records a repeat.

**Documents checked, 2026-12-26.** Every file that points to a section or rule of the four launch files was read at that pointer: `docs/WORKING_NOTES.md`, `docs/ARCHITECTURE.md`, `docs/apparatus.md`, `docs/consultant-brief.md`, `docs/references/README.md`, `ROADMAP.md`, `subprojects/docket/README.md`, `AGENTS.md`, the `docket` and `scope-milestone` skills, `.claude/rules/rule-routing.md`, `.claude/rules/apparatus-standard.md` and `.claude/rules/citation-drift.md`. The last one quoted a sentence that is gone and was corrected.

**Done when.** The list and the sort are in this item, with each check named by its file, and each build item is filed.

**Generator check.** None. The owner asked for the audit, and no fact was misread to produce it.

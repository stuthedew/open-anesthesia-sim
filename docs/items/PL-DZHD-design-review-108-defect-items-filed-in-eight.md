---
id: PL-DZHD
title: Design review: 108 defect items filed in eight weeks name the interface's controller, dashboard frame, simulation view or run view, and 37 name two of them; find the design cause or record that there is none
priority: P2
effort: M
status: done
classes: planning
feature: hotspot-review
milestone: v0.7.0
touches: src/anesthesia_sim/app/controller.py, src/anesthesia_sim/app/dashboard_frame.py, src/anesthesia_sim/app/simulation_view.py, src/anesthesia_sim/app/run_view.py
deferred-from: v0.7.0 - filed after the gate froze; a design review, which changes nothing a user sees until a change it recommends is built
added: 2026-11-24
closed: 2026-12-07
pr: 2402
filed-pr: 2317
payoff: the interface files where most simulator defects land get a design change that prevents a group of them, instead of one fix per defect
---

**Problem.** The release cut's reading of where simulator defects land (`PL-36R0`) named these four interface files first on 2026-11-24. Of the items classed defect, safety or science and filed from 2026-09-29 to 11-23, 108 name at least one of them in `touches`, and 37 name two or more:

1. `src/anesthesia_sim/app/controller.py`, 48 items, 4,429 lines.
2. `src/anesthesia_sim/app/dashboard_frame.py`, 48 items, 4,698 lines.
3. `src/anesthesia_sim/app/simulation_view.py`, 39 items, 2,908 lines.
4. `src/anesthesia_sim/app/run_view.py`, 35 items, 2,135 lines.

The pairs named together most often are `controller.py` with `run_view.py` (21 items) and `dashboard_frame.py` with `controller.py` (19).

**Why it matters.** Each of these defects was fixed on its own. A file that keeps collecting defects for different reasons usually has a design cause that no single item names. Kim, Zimmermann, Whitehead and Zeller, "Predicting Faults from Cached History", ICSE 2007, found that faults arrive in bursts in the same files. Gall, Hajek and Jazayeri, "Detection of Logical Coupling Based on Product Release History", found that files changed together reveal dependencies the code does not show. Xiao, Cai, Kazman, Mo and Feng, "Identifying and Quantifying Architectural Debt", ICSE 2016, doi:10.1145/2884781.2884825, found in seven projects that the five largest such design faults, each a group of files that change together, held 8% to 25% of the error-prone files and 20% to 61% of the maintenance effort. A declared file is an item's scope, not proof that the defect lay there, so this is a lead.

**What to do.**

1. List the items in the window whose `touches` name these files.
2. Group them by the fact each misread, from its `misread:` field where it has one (8 do), or else by the responsibility each touched, such as run state, preview, layout or formatting.
3. For each group of three or more, say whether one design change would have prevented most of it: one owner for a shared state, a narrower interface between the controller and a view, or a file split by responsibility.
4. Recommend each such change with what it costs and what it could break, or record that the defects are unrelated and the files are only large and busy.

**Done when.** The grouping and the recommendation are recorded here. Each recommended change is its own item, put to the owner where it is a major refactor, or this brief says why there is none. Closing this item covers these four files in the release cut's reading until three more defects name a file after it closed.

**Generator check.** None yet: this item looks for one.

**Review, 2026-12-07.** The grouping, what each group's design change was, and the recommendation follow. The one design change still owed is filed as `PL-C5TS`, held until after the v0.7.0 cut.

**The recount.** Counted from the store on 2026-12-07, with each item's classes as they stand that day. There are 130 items classed defect, safety or science, filed from 2026-09-29 to 2026-12-07, whose `touches` name one of the four files, and 44 of them name two or more. Every one of the 130 is closed.

1. `src/anesthesia_sim/app/controller.py`, 51 items, now 4,562 lines.
2. `src/anesthesia_sim/app/dashboard_frame.py`, 63 items, now 5,450 lines.
3. `src/anesthesia_sim/app/simulation_view.py`, 47 items, now 3,114 lines.
4. `src/anesthesia_sim/app/run_view.py`, 41 items, now 2,257 lines.

The window this brief first used, to 2026-11-23, now gives 113 items where the brief counted 108 on 2026-11-24. The review reads classes as they stand today and did not trace which ones changed. Seventeen of the 130 were filed on or after 2026-11-24: 12 name `dashboard_frame.py`, 6 `simulation_view.py`, 5 `run_view.py` and none `controller.py`. The pairs named together most often are now `dashboard_frame.py` with `run_view.py` (23 items), and `controller.py` with each of those two (21 each).

**How the items were grouped.** Each item went into one group, by the fact it got wrong. Where a generator head's `misread:` states that fact, the item went with that head. Otherwise its title and its own generator check decided. A group's design change counts as held where no item of the group was filed after the change closed.

| What the defects got wrong | Items | Design change | Filed since it closed |
| --- | --- | --- | --- |
| A value on screen from another state of the run than the values beside it | 26 | `PL-RF2S`, closed 2026-11-22 | none |
| A slot that reads a halted run outside the halt gate | 7 | `PL-HJKN`, closed 2026-10-25 | none |
| The run's settings record disagreeing with the core's patient | 8 | `PL-KFNP` and `PL-N7MM`, closed by 2026-10-25 | none |
| Which stretch an edit belongs to while a run stands on an instant | 10 | `PL-ZR49`, closed 2026-10-26 | none |
| A number used without the check its quantity needs | 8 | `PL-ZGYX` and the `parse-dont-validate` feature | none |
| How much room a Workspace's lesson has while other content grows | 7 | none built | 4, so filed as `PL-C5TS` |
| What a screen reader or a keyboard user is told | 17 | `PL-9XGQ`, closed 2026-11-28 | 1, a different fact |
| The wording or clinical meaning of a line of text | 16 | none owed | not a group |
| A second copy of a fact another module owns | 8 | none owed | not a group |
| Smaller groups and one-offs | 23 | none owed | not a group |

The groups, with their members:

1. **A value from another state of the run.** `PL-0LG6`, `PL-B1R9`, `PL-1YDD`, `PL-85LJ`, `PL-DTJQ`, `PL-G3K7`, `PL-MMNX`, `PL-T995`, `PL-X7D5`, `PL-YHR3`, `PL-BM6X`, `PL-F5KT`, `PL-P58M`, `PL-TLH4`, `PL-3B34`, `PL-6RJ0`, `PL-HF4B`, `PL-J5GC`, `PL-KDZW`, `PL-CSK0`, `PL-2WVC`, `PL-G3N1`, `PL-MVCF`, `PL-RF2S`, `PL-SV2Q`, `PL-1WFW`. Three earlier heads, `PL-X7D5`, `PL-5JTH` and `PL-J5GC`, each added a test over a hand-kept list of widgets, and a later defect got past each one, as `PL-RF2S`'s table of the four fixes records. `PL-RF2S` removed the cause: `app/run_presentation.py` builds one frozen value for everything shown about a run, and each widget is written from it on a drawn frame and on a halt alike. This group held the controller and run view together, so it explains most of the pairs counted above.
2. **A slot outside the halt gate.** `PL-7DJK`, `PL-V2HC`, `PL-08SS`, `PL-F2T2`, `PL-M3M2`, `PL-T2Q2`, `PL-HJKN`. `app/halt_gate.py` is now the one place where an exception raised in a slot becomes a halt, and `test_every_slot_that_touches_a_run_passes_the_halt_gate` fails on a slot that bypasses it.
3. **The settings record against the core's patient.** `PL-M4M0`, `PL-J39J`, `PL-KFNP`, `PL-VCP4`, `PL-HQF5`, `PL-Z0HN`, `PL-01GY`, `PL-XRN8`. Every mutable record in `core` now refuses a later write, checks it against the record's rule, or says why no rule ties the field to another (`PL-N7MM`).
4. **Which stretch an edit belongs to.** `PL-5291`, `PL-1ZQ4`, `PL-2N43`, `PL-HSP8`, `PL-K5BS`, `PL-NRR6`, `PL-TNYP`, `PL-XV0D`, `PL-ZR49`, `PL-VHQX`. Every branch door, a branch's reset and the halt record now read one rule (`PL-ZR49`).
5. **A number without its check.** `PL-YZ17`, `PL-0YYV`, `PL-7694`, `PL-1KQ9`, `PL-96SQ`, `PL-F9TC`, `PL-QX2G`, `PL-QVBR`. Checked quantity types replaced the bare numbers. `PL-QVBR`, a comparison of rounded values, belongs to the open head `PL-GJ1W`.
6. **How much room the lesson has.** `PL-NC0D`, `PL-T91K`, `PL-NNML`, `PL-2DMD`, `PL-11K6`, `PL-KCQX`, `PL-YXBZ`. `PL-R0BJ` pinned the height budget at the reference window and closed on 2026-10-25, with each test measuring one state. `PL-2DMD`, `PL-11K6`, `PL-KCQX` and `PL-YXBZ` were each filed after it, each finding one more state, and the open `PL-95TL` is a fifth. Three post-close instances make a generator whose fix did not hold, so `PL-C5TS` records it, with the research, the options and a recommendation for the owner.
7. **What a screen reader or keyboard user is told.** `PL-CXYV`, `PL-2D9Z`, `PL-81YL`, `PL-B45W`, `PL-9QY5`, `PL-J7Z5`, `PL-N5JB`, `PL-RK9Z`, `PL-T9RB`, `PL-R1M6`, `PL-YSFX`, `PL-596J`, `PL-96MX`, `PL-MP1X`, `PL-PN2C`, `PL-LS34`, `PL-VBFS`. All were filed from 2026-11-11 to 2026-11-29, as the interface first met screen readers and the keyboard. `PL-9XGQ` added a walk of every shipped Workspace that fails on an unnamed control or two controls with one name. The one item filed since, `PL-VBFS`, is about the spacing of a focus ring, which is a different fact. Nine days is too short to say the walk held.
8. **The wording or meaning of a line of text.** `PL-3PJZ`, `PL-KHXB`, `PL-QBQX`, `PL-X4X2`, `PL-T5NJ`, `PL-HQPF`, `PL-3DHK`, `PL-4246`, `PL-BLZJ`, `PL-DN13`, `PL-49D5`, `PL-7LZ7`, `PL-7PBB`, `PL-P3ZL`, `PL-VYN4`, `PL-PJWT`. Each got a different fact wrong. Four were about the wash-in plot's captions (`PL-49D5`, `PL-7PBB`, `PL-P3ZL`, `PL-PJWT`), found one after another by reviews of the same plot, and each fix's triage judged them one-offs or a pair. They land in `dashboard_frame.py` because its module docstring makes it the one home of every string a user sees, computed without a GUI toolkit. That is where such defects should land.
9. **A second copy of a fact.** `PL-1MGB`, `PL-Q3G9`, `PL-KFTM`, `PL-000W`, `PL-J791`, `PL-2TWX`, `PL-Z4MP`, `PL-GRC6`. Each copied a different fact, and the `one-source-of-truth` feature and the repository's checks for copies carry the rule.
10. **Smaller groups and one-offs.** A typed or previewed value at a start-over: `PL-HPD0`, `PL-412F`, `PL-69MQ`. Every route for a typed value now ends in one function that reports it (`PL-YX5Q`). A Workspace pinned to a run: `PL-1D3Z`, `PL-7H9X`, `PL-YQ5J`, three different facts. Stale docstrings and comments: `PL-N8G4`, `PL-PH3N`, `PL-VF3H`, `PL-G05S`, `PL-LPCB`, `PL-PZSF`. A qualifier scrolled away from its value: `PL-3NGZ`, reviewed under `PL-Y2CB`. An Area sized before its View drew: `PL-MXMG`, `PL-YJ21`, also under `PL-Y2CB`. One-offs: `PL-TPBH`, `PL-0T2H`, `PL-7KXN`, `PL-CHX0`, `PL-9389`, `PL-PYWF`, `PL-WZDM`, `PL-GWSY`.

**What the review found.** Xiao, Cai, Kazman, Mo and Feng, "Identifying and Quantifying Architectural Debt", ICSE 2016, doi:10.1145/2884781.2884825, was read in full on 2026-12-07 from the author's copy (https://personal.stevens.edu/~lxiao6/papers/ICSE-16-Debt.pdf). Of its four patterns, the most common and most costly was the "modularity violation": files that change together because they "share assumptions ('secrets') that are not represented in any structural connection". The first four groups above were that pattern. What the screen showed about a run, which slots must halt, and which stretch an edit belonged to were each assumed by the controller, the run view and the simulation view, with nothing in the code connecting them. Each design change gave the assumption one module or one rule that the others call. None of those groups has had a member since.

The paper also found that the files of each project's five costliest debts were spread over every size range, so the debts were not simply the largest files. That fits here. The two largest groups left, text and accessibility, are many different facts, and they land in `dashboard_frame.py` and the views because that is where text and controls live.

**Recommendation.** No refactor of the four files, and no split of them by size. The design changes that the defect groups called for were built, and every one has held since. The one exception is the room a Workspace's lesson has while other content grows, which `PL-C5TS` records as a live generator, deferred from v0.7.0, with an owner question on where a run's events and states are reported. The research and the recommendation for that question are in `PL-C5TS`.

**Closing this item** covers the four files in the release cut's reading until three more defects name one of them after today.

**Docs checked 2026-12-07.** No document changes. `docs/INTERFACE.md` § "Values that must stay reachable" was read for `PL-C5TS` and is still true. `docs/ARCHITECTURE.md` names `app/run_presentation.py` and `app/halt_gate.py` as this review describes them, read with `grep -n "run_presentation\|halt_gate" docs/ARCHITECTURE.md`.

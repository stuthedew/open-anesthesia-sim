---
id: PL-Q370
title: Search the whole repository for implicit state machines and file the wrong states they can reach
priority: P2
effort: M
status: done
classes: housekeeping
feature: implicit-state-machines
milestone: v0.7.6
touches: docs/items
added: 2026-12-26
closed: 2026-12-26
pr: 2458
payoff: the choice of which hidden state machines to make explicit starts from a list that was checked by running
verify: grep -qF '**Searched 2026-12-26, at commit' docs/items/PL-Q370-*.md
sweep: every implicit state machine in the simulator, the interface and the tooling, and files each wrong state that can be reached
---

**Problem.** Search the whole repository for implicit state machines and file the wrong states they can reach

**What counted as one.** Said, Quante and Koschke (MODELSWARD 2018, doi:10.5220/0006593501170128) call a variable a state variable when it keeps its value over several calls, the earlier value is used, and it influences a control decision. A state machine is implicit here when such variables hold its states and no single named state, table or type does.

**Searched 2026-12-26, at commit `3f332290` (v0.7.5).** A script listed every attribute that is written outside its constructor and read in a condition: 162 under `src/`, and 22 under `tools/`, `subprojects/docket/` and `.claude/hooks/`. Each was read and sorted into a machine or not one. Suspected wrong states were then tried by running the real code.

**What was found.** Twenty items, all under the feature `implicit-state-machines`. The most serious are `PL-0VY7` (a setting that climbs by itself), `PL-P9SG` (a corner drag that crashes the app or leaves a line across the chart), `PL-DV2W` (a preview that outlives its drag) and `PL-SZ8Y` (an agent change that fails part way). No wrong simulated value was found on any ordinary route.

**Which are worth making explicit.** The search recommends, in order: the setting slider with its box and its preview, the drags on the Area layout, the agent change as one replaced record, and the run's status as one named value where `app/dashboard_frame.py` now works it out in seven functions. The last has no defect behind it. [superseded 2026-12-26: the table under "Decided" below.]

**Go-ahead.** Asked for "the state machine stuff worth doing (according to researched best practice)" (project owner, 2026-12-26). So the choice of which machines to rebuild is settled from published sources, not put to the owner. The design round that follows this search makes that choice and records it in the items of this feature.

**Decided 2026-12-26: four machines are rebuilt, and the rest are not.** A machine is rebuilt when a combination that means nothing was reached by running it, and more than a one-line repair is needed to keep it from being reached again. The shape is always a plain named value, or one record that is replaced whole, and never a class for each state.

| Machine | Decision | Item |
| --- | --- | --- |
| Setting slider, its box and its preview | Rebuild: one value for the hold, one for the open box, and a preview that names its control | `PL-DV2W`, `PL-0VY7`, `PL-QYCN` |
| Drags on the Area layout | Rebuild: one value for the pointer drag, ended in one place | `PL-P9SG` |
| Agent change | Rebuild: work out the whole new run, then replace the old one | `PL-SZ8Y` |
| Stored step matrix, and Ctrl-C | Rebuild the matrix as one record; Ctrl-C closes the app | `PL-TFLW` |
| Run status | Leave alone. It is worked out from one frozen record each time and stored nowhere, so its parts cannot disagree, and no fault was found. | none |
| Hover box, branch list, chart window, tab names, price form, Workspace and preferences files | Small fixes | `PL-386P`, `PL-9PYP`, `PL-C8FY`, `PL-8LP8`, `PL-ZHY6`, `PL-MTBY`, `PL-MWKD` |
| Queue tool, checks and hooks | Small fixes | `PL-XMTB`, `PL-LQ6H`, `PL-G65L`, `PL-XHLZ`, `PL-WWQR`, `PL-1C2S`, `PL-QLM3` |
| Every other machine in the list | Leave alone. No meaningless combination was found. | none |

**What that rests on.** Each source was read in full unless a part is named.

1. *Where structure pays.* Prechelt, Unger, Tichy, Brössler and Votta (2001, IEEE Transactions on Software Engineering 27(12):1134-1144, https://ps.ipd.kit.edu/english/779.php) had 29 professionals change programs in two versions. In one program the simpler version was built from flags and if-sequences. Adding a function to it, 7 of 8 and 6 of 7 subjects made errors, and none did with the structured version. On a later task in the same program, creating an object with chosen functions, 6 of 14 got it wrong with the structured version and none with the simpler one. In other programs the structured version was slower to change where its flexibility was not needed. The State pattern was not among those tested, and the programs were small.
2. *Which to do first.* Chatzigeorgiou and Manakos (2013, doi:10.1007/s11334-013-0205-z) followed two open-source projects. Smells of this kind rarely went away by themselves. They rank one as urgent when its code has changed before, and warn that polymorphism "introduces needless complexity" where no change is expected.
3. *What shape.* React's guide "Choosing the State Structure" (https://react.dev/learn/choosing-the-state-structure, read as far as "Avoid duplication in state") groups state that changes together, replaces contradicting booleans with one status variable, and works out what can be worked out. That last rule is why the run's status stays.
4. *Gestures.* Myers (1990, ACM Transactions on Information Systems 8(3):289-320) describes a drag as one state machine that owns its temporary feedback, and that the program can abort at any time.
5. *All or nothing.* Abrahams, "Exception-Safety in Generic Components" (https://boost.org/doc/libs/1_34_0/more/generic_exception_safety.html, read to section 8), names the guarantee that an operation either completes or changes nothing. `PL-SZ8Y` uses it.

**Not checked.** A Mac, touch, a screen reader and GitHub itself. Several small machines were only read.

**Where the full list is.** Every machine, with its states, transitions and tests, is in the project's shared folder as `implicit-state-machines.md`, beside the scripts that reproduce each fault.

**Generator check.** One-off: a search asked for by the project owner, not a fault with a cause.

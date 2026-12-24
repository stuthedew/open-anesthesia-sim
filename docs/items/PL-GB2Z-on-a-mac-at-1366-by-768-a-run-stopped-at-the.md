---
id: PL-GB2Z
title: On a Mac at 1366 by 768, a run stopped at the supported run length leaves the Maintenance Workspace with its too-small notice in place of the schematic
priority: P2
effort: M
status: untriaged
classes: defect, interface
feature: presentation-safety
touches: src/anesthesia_sim/app/dashboard_frame.py, src/anesthesia_sim/data/workspaces/maintenance.json, docs/INTERFACE.md, tests/integration/simulation_view/test_simulation_view_page.py
deferred-from: v0.8.0 - measured on 2026-12-24, after the 2026-12-10 freeze, by the page-state walk PL-C5TS built
added: 2026-12-24
filed-pr: 2443
payoff: a user on a Mac with a 1366 by 768 window still sees the Maintenance schematic after a run stops at the supported run length, instead of a notice asking for a taller window
---

**Problem.** On a Mac at 1366 by 768, a run stopped at the supported run length leaves the Maintenance Workspace with its too-small notice in place of the schematic

**Problem.** On a Mac at 1366 by 768, once a run has stopped at the supported
run length, the Maintenance Workspace shows the notice that the area is too
small where the compartment schematic should be, so a user cannot read any
container's tension, amount or share until the window is taller.

**Measured on the macOS runner, 2026-12-24, by
`test_each_shipped_workspace_keeps_its_lesson_in_view_in_every_page_state`.**
The banner for a run stopped at the supported run length is three lines. Both
Linux fonts the other tests draw in leave the Maintenance lesson 18 px (Inter)
and 2 px (DejaVu Sans) below its Area's view at this size, which scrolling the
Area alone puts right. macOS's system font draws those three lines taller, and
the Area is then shorter than the schematic's own minimum, so the Area draws
its too-small notice instead of the lesson. The same banner costs the Induction
wash-in plot 19 px at 1440 by 900 on a Mac, where both Linux fonts leave it
whole; that one the user scrolls to, so it is behaviour the interface document
already allows.

**Why it matters.** `docs/INTERFACE.md` § "Values that must stay reachable"
promises that each Workspace shows its lesson at every supported window size,
whole or after scrolling its Area. A run that reaches the supported run length
is an ordinary end to a run, not an error, so a user meets this state often.
`PL-H100` fixed the same window size on a Mac for cut share lines, and this is
the room the taller banner takes on top of that.

**Where the room would come from.** Three candidates, none measured yet: the
banner's own three lines, which repeat the run's status that the readouts
already show; the spacing under the banner; and the schematic's minimum height,
which `PL-C14T` is already weighing for two compared runs at this size. Measure
which of the three gives back the 19 px before changing any of them.

**Done when** the Maintenance Workspace at 1366 by 768 on the macOS runner
shows its schematic after a run stops at the supported run length, and the walk
records the outcome it then has.

**Generator check.** Not a generator: this is the second finding of its kind
after `PL-H100`, both of them one font drawing taller lines than another at one
window size, and the walk that found it is itself the check that will catch
the next one.

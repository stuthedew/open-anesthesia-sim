---
id: PL-C14T
title: With two runs in the Maintenance Workspace at 1366 by 768, the schematic's Area is held at 110 px, so under its pinned names and units it shows about one line of a label at a time and never a whole container
priority: P2
effort: M
status: needs-decision
classes: defect
feature: interface-design-review
touches: src/anesthesia_sim/app/view_registry.py, src/anesthesia_sim/data/workspaces/maintenance.json
deferred-from: v0.8.0 - not safety or science (classes: defect). The project owner chose on 2026-12-26 to start v0.8.0 rather than wait for the interface design language that this entry waits on (PL-9WDN). No user sees a wrong value from it, checked 2026-12-26 against the tree: since PL-GWTR the schematic's Area shows its too-small notice in this state instead of a cut container, so nothing readable there can be misread
added: 2026-11-27
filed-pr: 2331
payoff: a user comparing two runs in the Maintenance Workspace at 1366 by 768 can read the schematic's containers whole, rather than a notice asking for a taller window
---

**Problem.** With a branch open in the Maintenance Workspace at 1366 by 768, the compartment schematic's Area is held at its least height, 110 px under its header (`_LEAST_HEIGHT_PX` in `app/view_registry.py`). `PL-3NGZ` keeps the model-output statement and both units above the scroll box (44 px) and each run's name and compartment names over its rows (42 px), so about 24 px is left for rows with the page scrolled to its end. After a branch, the dashboard scrolls the page 33 of its 47 px to keep the chart's plot whole (`SimulationView._keep_chart_in_view`), which leaves about 10 px of the box on screen. No label line is whole there, and the tensions in that band are cut at the window's lower edge. A user never sees a whole container, so no fill can be read against its marks without scrolling it in pieces. Every value that is seen keeps its run, compartment and unit in view.

**Why it matters.** With a branch open, the Maintenance Workspace is where a user compares the two runs' compartments, and at 1366 by 768, one of the sizes the shipped Workspaces are tested at, its schematic shows only its too-small notice (checked 2026-11-28, below). So the comparison that the Workspace is laid out for cannot be made at that size without making the window taller.

**What was measured** (`PL-3NGZ`, 2026-11-27, offscreen platform, the container's font). Holding the Area tall enough for the pinned row, a heading and one whole container (209 px with its header) made the page 119 px taller than the window, up from 47 px, and opened a page scroll of 23 px at 1536 by 864. After a branch the dashboard scrolls the page until the chart's plot is whole (`SimulationView._keep_chart_in_view`), which then put the top 51 px of the Concentrations View, its title and key, above the window's top. On `main` the same View's top sits 21 px below it. The patch that made the Area taller is the least-height change recorded in `PL-3NGZ`'s brief.

**Direction.** The Maintenance Workspace already overflows a 1366 by 768 window by 47 px once a branch is open, because the Parameters View holds a row of dials for each run whole and shares the right-hand column with the schematic. A fix gives the schematic room without growing the page: another arrangement of that Workspace for two runs, a schematic that draws its containers shorter when its Area is short, or a chart kept in view by its title rather than its plot's foot. Each changes what a user sees in a shipped Workspace, so it is a design round for the interface pass (`PL-9WDN`) and the project owner.

**Decided 2026-11-27.** The schematic keeps its 110 px least height for v0.7.0. Growing it put the concentration chart's title and key above the window after a branch, and NUREG-0700 Rev. 3 guideline 2.5.1.3-6 (p. 2-67) asks that displays not require excessive scrolling. The coordinator took this on the recommendation without putting it to the owner, under his rule that threads apply a sourced recommendation themselves.

**Reopened 2026-11-27, on a corrected measurement.** The decision above rested
on 24 px of rows. The review of `PL-3NGZ` after it merged measured about 10 px
once a branch is open, because the dashboard's page scroll after a branch was
left out of the first measurement. NUREG-0700 Rev. 3 guideline 2.5.2-10
(p. 2-68) asks that "windows used for scanning data should be at least four
lines of information", because "users perform better with windows of four
lines than with fewer than four lines". Guideline 1.1-50 (p. 1-13) asks for "a
sufficient viewing area to include all important information". The schematic's
box shows less than one line after a branch, so it falls short of both. Making
the Area taller falls short of guideline 2.5.1.3-6, as above.

**Recommendation, put to the coordinator on 2026-11-27.** Keep the 110 px Area
for v0.7.0. No value is seen without its run, compartment and unit, so what
remains is a view too short to read, in one Workspace, at 1366 by 768, with
two runs. Give the schematic room in the interface
pass (`PL-9WDN`), with four whole label lines as the least that its box shows,
and work `PL-GWTR` (a container cut by the heading) with it.

**Agreed by the coordinator on 2026-11-27, and put back the same day.** The
coordinator agreed to keep the 110 px Area for v0.7.0 and to fix it in the
interface pass, with four whole label lines as the bar. The review of
`PL-H55Q`'s pull request then found that what the band does show can be
misread: a container cut by the heading can look full, and a cut tension can
look like another. The case above did not weigh that, so the choice went back
to the coordinator with `PL-GWTR`, which holds the measurements.

**Checked 2026-11-28:** after `PL-GWTR`, this state no longer shows the
schematic's band. The Area shows its too-small notice, "It needs at least 720
by 198 px; this Area is 720 by 110. Make the window taller, or choose a smaller
View from the menu above." (offscreen platform, the container's font). The
notice also shows at 1440 by 900, 1536 by 864 and 1600 by 900 with a branch
open, and the schematic is shown from 1680 by 1050. So no cut value can be read
here now, but a user still cannot read the schematic at this size with two
runs. The Done-when below still needs the room that the interface pass
(`PL-9WDN`) is to give.

**Done when** a test opens a branch in the Maintenance Workspace at 1366 by 768 and finds, for each run, a scroll position at which all six containers are whole under the run's heading, with the chart's title and key in view.

**Generator check.** A consequence of `PL-3NGZ`'s pinned heading meeting the Workspace's overflow at this size; a one-off.

**Decision needed.** Which of the three routes in the Direction paragraph gives the schematic at least four whole label lines with two runs at 1366 by 768, with the chart's title and key still in view: another arrangement of the Maintenance Workspace for two runs, containers drawn shorter when their Area is short, or a chart kept in view by its title rather than by its plot's foot.

**No recommendation yet, and why** (triage, 2026-11-28). Each route changes how a shipped Workspace is arranged or scrolls. The interface pass weighs that for every Workspace at once, through its heuristic evaluation (`PL-8Q1P`) and its grey-box layouts (`PL-2V6V`), in the `interface-pass-design-round` feature. Choosing a route here would fix one Workspace's arrangement ahead of that pass. This item is one of the pass's inputs. Since `PL-GWTR`, the state shows a notice rather than a value that can be misread, so waiting costs readability and not a wrong reading.

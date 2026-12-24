---
id: PL-3QYG
title: Six faults planted at random in the Qt screen modules pass every test: the launch notice about a Workspaces file, the focus mark on the chart's three window buttons, two parts of a refused Workspace rename, a refused branch's reason on a halt, and the split preview's line
priority: P3
effort: S
status: done
classes: test
feature: tests-detect-wrong-values
milestone: v0.7.4
touches: docs/mutation-testing.md, tests/integration/test_workspace_saving.py, tests/integration/test_keyboard_focus.py, tests/integration/test_workspace_tabs.py, tests/integration/simulation_view/test_simulation_view_branch_control.py, tests/integration/test_layout_adapter.py, tests/integration/test_compartment_schematic_view.py, tests/integration/test_qt_chart.py
added: 2026-12-24
closed: 2026-12-24
pr: 2441
filed-pr: 2440
payoff: A change that hides the launch notice, a refusal's reason, the keyboard focus or the split preview fails a test instead of reaching a user.
tests: tests/integration/test_workspace_saving.py::test_the_dashboard_shows_the_notice_from_the_launch, tests/integration/test_keyboard_focus.py::test_each_button_that_moves_a_charts_window_shows_the_focus, tests/integration/test_workspace_tabs.py::test_a_taken_name_left_with_tab_is_refused_in_words_and_the_focus_goes_to_its_tab, tests/integration/simulation_view/test_simulation_view_branch_control.py::test_a_refused_branch_keeps_its_reason_through_a_halt_the_case_cannot_restate, tests/integration/test_layout_adapter.py::test_the_overlay_draws_a_stacked_split_s_line_at_the_height_of_the_pointer, tests/integration/test_compartment_schematic_view.py::test_a_canvas_paints_each_part_only_while_its_clear_part_holds_it_whole, tests/integration/test_qt_chart.py::test_each_plot_draws_its_reference_as_the_legend_shows_it
---

**Problem.** Six faults planted at random in the Qt screen modules pass every test: the launch notice about a Workspaces file, the focus mark on the chart's three window buttons, two parts of a refused Workspace rename, a refused branch's reason on a halt, and the split preview's line

**None of the six can change a number, a unit, or the name of an agent or a
run.** Each one hides or misplaces something else that the user should see:

| Gap | Where | What a user would see if the code broke |
| --- | --- | --- |
| 1 | `simulation_view.py`, `_build_page`: `notice=self._notice` dropped | No message when the saved Workspaces file could not be used. `test_workspace_saving.py` checks the message on the tab strip alone, never through the dashboard. |
| 2 | `views.py`, `_PlotControls.button`: `FocusRing(radius=None)` | An error while painting, and no focus mark, on the chart's three window buttons when the keyboard reaches them. |
| 3 | `workspace_tabs.py`, `finish_rename`: `keep_refusal=None` | The reason a Workspace name was refused vanishes when the editor closes. |
| 4 | `workspace_tabs.py`, `finish_rename`: `refocus` dropped | The keyboard focus is lost after a refused name. |
| 5 | `simulation_view.py`, `_restate_fork_panel`: `refusal=None` | On a halt, the branch panel does not repeat why a branch was refused. |
| 6 | `area_layout.py`, overlay `paintEvent`: `own.top() - round(...)` | The line that previews a top and bottom split is drawn at the wrong height. |

Gaps 1 and 2 were confirmed by running the app with the fault in place.

**How they were found.** The project owner asked on 2026-12-24 whether mutation
testing covers all tests, and whether it should. `make mutate` leaves out the
14 Qt modules (`pyproject.toml`, `do_not_mutate`), which hold 11,108 of the
25,973 code lines under `src/anesthesia_sim/`. mutmut 3.8.1 would make 15,571
mutants there. A random 150 of them (seed 20261224) were run at `8bd03639`
against the integration tests that cover the mutated line, then the survivors
against the whole integration, unit and reference suites:

| Result | Count of 150 |
| --- | --- |
| Caught | 126 (84%, 95% confidence interval 77% to 90%) |
| A real gap | 6 (4%, 95% confidence interval 1.5% to 8.5%) |
| Looks only | 8 |
| Equivalent | 8 |
| Message only | 2 |

The whole measurement took 56 minutes on four cores. Each of the 49 numbers in
the agent, patient and machine files was also raised by 10%, one at a time, and
a unit test failed each time.

**A second sample, drawn only from code that shows a value.** One of the two
blind reviews pointed out that few of the first 150 were in code that writes or
draws a value, about 20 to 25 of them, so the first sample could say little about
wrong values. A second 150 (seed 20261225) were therefore drawn the same day from
the 4,154 mutants in the 217 functions of eight Qt modules that write or draw a
value, its unit, its agent or its run's name. The scripts for both are in
`/mnt/project-files/mutation-sample/`. The tests caught 130 of these 150 (87%).
Of the other 20, 11 changed only how something looks, 6 were equivalent and 3
were real gaps:

| Gap | Where | What a user would see if the code broke |
| --- | --- | --- |
| 7 | `qt_schematic.py`, `_cut_notice`: `>=` for `>` | The line that says why the containers are hidden is missing where the space left is exactly as tall as the line. |
| 8 | `qt_chart.py`, `ConcentrationChart`: `brush=None` | The MAC-awake band is filled in pyqtgraph's own blue, not in the color its legend shows. |
| 9 | `qt_chart.py`, `WashInChart`: no dash pattern | The equilibrium line is solid where its legend says "wide dash". |

None of these three can change a number, a unit or a name either.

**What this means for the scope of mutation testing.** The recommendation given
to the owner is to leave the Qt modules out. The rule set before the count was
to add them if real gaps were clearly more common there than the 2.5% found
elsewhere (222 of 8,721, `docs/mutation-testing.md`), or if any gap could show
a wrong clinical value, unit or name. Neither happened in either sample. None of
150 leaves room for a true rate of up to 2.4%, so this is a sample and not proof.
Adding them
would lengthen the close-out of a typical branch that changes a Qt module by
roughly 40 minutes, and 123 of the 213 merges since 2026-10-24 did.

**Why it matters.** Each of the nine is something the interface already does and
a later change could break with every check green. A user would then lose a
message, or the place of the keyboard focus, with nothing on screen to say so.

**Generator check.** One-off: the nine have no common mechanism. They came from
two deliberate samples of modules that mutation testing leaves out, and the
samples found real gaps at 4% and 2%, which do not clearly exceed the 2.5% found
elsewhere.

**Done when** a test catches each of the nine, and `docs/mutation-testing.md`
records both samples beside its other baselines and gives the reason the Qt
modules are left out.

**Done 2026-12-24.** Each of the nine faults was put back, one at a time, and
its new test failed. Each test passes on the unchanged code. No file under
`src/` changed for this item, except for the link that `PL-KW8W` fixes.

**Documents checked:** `docs/mutation-testing.md` (changed),
`docs/INTERFACE.md`, `docs/ARCHITECTURE.md` and `.claude/rules/` for lines that
name the code or the tests this branch touches. No other line needed a change.

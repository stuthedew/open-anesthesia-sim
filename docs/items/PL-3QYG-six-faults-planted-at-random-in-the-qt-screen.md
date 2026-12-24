---
id: PL-3QYG
title: Six faults planted at random in the Qt screen modules pass every test: the launch notice about a Workspaces file, the focus mark on the chart's three window buttons, two parts of a refused Workspace rename, a refused branch's reason on a halt, and the split preview's line
status: untriaged
feature: tests-detect-wrong-values
added: 2026-12-24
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

**What this means for the scope of mutation testing.** The recommendation given
to the owner is to leave the Qt modules out. The rule set before the count was
to add them if real gaps were clearly more common there than the 2.5% found
elsewhere (222 of 8,721, `docs/mutation-testing.md`), or if any gap could show
a wrong clinical value, unit or name. Neither happened. None of 150 leaves room
for a true rate of up to 2.4%, so this is a sample and not proof. Adding them
would lengthen the close-out of a typical branch that changes a Qt module by
roughly 40 minutes, and 123 of the 213 merges since 2026-10-24 did.

**Done when** a test catches each of the six, and `docs/mutation-testing.md`
records this sample beside its other baselines and gives the reason the Qt
modules are left out.

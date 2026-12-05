---
id: PL-69MQ
title: A typed step in a setting's box is dropped with no word when the box's Area becomes too small for its View, where a Workspace switch now applies it
priority: P1
effort: S
status: ready
classes: defect, safety
feature: presentation-safety
touches: src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/dashboard_frame.py, src/anesthesia_sim/app/run_view.py, docs/INTERFACE.md, ROADMAP.md, tests/integration/test_qt_widgets.py, tests/unit/test_dashboard_frame.py
added: 2026-12-05
filed-pr: 2393
payoff: a typed setting is never lost without a word when its box's Area becomes too small
---

**Problem.** A user types a step in a setting's box, such as 6.5 in the flow box, and then scrolls the page sideways or resizes the window until the box's Area is too small for its View. The Area hides the View in place (`AreaFrame.show_too_small`), and `ParameterSlider._end_entry_out_of_reach` drops the typed step with no word, because the user did not leave the box. When the Area has room again, the slider shows the setting in force, and a user who looked away could believe that 6.5 L/min was set. Text that is not a step is reported in the run's banner on the same route. A step is not.

`PL-YX5Q` kept this rule from `main` on purpose. Applying the step instead would commit a value the user had not confirmed: they may only have been looking at its preview, or may have been part of the way through typing, such as "1" on the way to "10". Both blind review passes of `PL-YX5Q` made that finding against a version that applied it.

**Reach.** A probe for `PL-YX5Q` on 2026-12-05 found no shipped Workspace in which a resize or a sideways scroll hides the flow card, because the window is at least 1141 px wide. A layout the user arranges can reach it.

**What to decide at triage.** Two routes keep the step from going silently: report the dropped step in the banner, or keep the entry open while its View is hidden, so that the box comes back with the typed text when the Area has room. Research how Blender and the platform guides treat a field that the layout hides while the user types, before choosing.

**Decided 2026-12-05: report the dropped step in the banner.** The research found one clear answer, so the item was built on it (`.claude/rules/instruction-writing.md` rule 10). The banner's wording is new text that tells a user what to do about a setting, so it waits for the owner's read.

1. Blender drops the edit, the closest analog. When a region is hidden, `ED_region_visibility_change_update_ex` calls `UI_region_free_active_but_all`, and `button_active_free` sets `data->cancel = true` on the button being edited. Its comment says this "gets called when the button somehow disappears while it is still active, this is bad for user interaction, but we need to handle this case cleanly anyway" (`source/blender/editors/screen/area.cc` and `source/blender/editors/interface/interface_handlers.cc`, read at projects.blender.org on `main`, 2026-12-05). Blender says nothing when it does so.
2. Keeping the entry open would make a hidden mode. While the box is open, the charts draw its preview, and Return and Escape act on it. With the box hidden, the preview would stay on screen with nothing visible to say what draws it, and the keys would act on a box the user cannot see. Laubheimer, "Modes in User Interfaces: When They Help and When They Hurt Users", Nielsen Norman Group, 2019-04-14, lists "Clear visibility of the current active mode" first among the ways to reduce mode slips (read at nngroup.com/articles/modes, 2026-12-05). `.claude/rules/expert-review.md` asks for the fewest hidden modes too.
3. The platform guides do not cover a field that the layout hides. The GNOME guide says to "apply any changes when Return is pressed or when the field loses focus" (developer.gnome.org/hig/patterns/controls/text-fields.html, read 2026-12-05), and Apple's text-field guide says nothing on it (developer.apple.com/design/human-interface-guidelines/text-fields.md, read 2026-12-05). Applying the step is ruled out here already, because the user did not confirm it (`PL-YX5Q`).

So the step is dropped, as Blender drops it, and the banner reports it, because a setting lost without a word is the hazard this item is about. The banner follows the refused-setting notice's `label — detail` form, but opens "Setting not applied", because the run refused nothing. It says what to do next, as NUREG-0700 Rev. 3 guideline 2.7.3-1 asks ("an error message should state the error and possible subsequent operations", quoted in `.claude/rules/sources-and-docstrings.md`).

**Why it matters.** It is the hazard `PL-YX5Q` fixed for a keyboard Workspace switch: a typed step goes without a word, and a user can move on believing a setting is in force that the run never received. `PL-KCQX` already reports text that is not a step on this route, so only a typed step is silent.

**Done when.** A typed step in a box that the program hides in place is not lost without a word. Either the run's banner reports it, or the box keeps it until its Area has room again. Nothing is applied that the user did not confirm. A test shows it, and `docs/INTERFACE.md` § "A preview of an unapplied setting", item 6, says so.

**Generator check.** The fact misread is that a typed value the program drops is reported to the user. `PL-KCQX` misread it for text that is not a step, and this item for a typed step. Two items are fewer than the three a generator needs, and no head names the fact (`bin/docket generators --misread`, read 2026-12-05). Every route the program takes now ends in `ParameterSlider._drop_entry_and_report` (`PL-YX5Q`), so a fix there covers each of them.

**Reproduced 2026-12-05.** The changed widget tests, run against the code before the fix at `06498bb8` in a scratch worktree, fail as expected: `uv run pytest -q -p no:randomly tests/integration/test_qt_widgets.py -k "hidden_for_a_moment or by_the_program_that_does_not_come_back or setting_in_force_reports_nothing"` gives 2 failed and 1 passed. Each failure reads `assert [('preview', 6.5), ('ended',)] == [('preview', ...to apply it')]`, "Right contains one more item: ('refused', 'Setting not applied — the fresh gas flow box closed while it held 6.5 L/min. Type the value again to apply it')". The test that passes there, `test_a_box_the_program_closes_on_the_setting_in_force_reports_nothing`, guards against reporting too much, so it passes before the fix by design. The unit test imports `typed_setting_unapplied`, which the fix added, so the widget tests are its variant without that interface.

**Built 2026-12-05.** `ParameterSlider._drop_entry_and_report` now asks `_entry_report` what dropping the box's text loses (`app/qt_widgets.py`). Text that is not a step returns `typed_setting_refusal`'s banner, as before. A step other than the setting in force returns `dashboard_frame.typed_setting_unapplied`'s banner, which names the setting by its label and gives the step with its unit, as the readout above the slider prints it. A step equal to the setting in force returns nothing, because the run already uses it. `RunView.refuse_typed_setting` shows either banner, and `notice` adds that the simulation keeps its previous setting. For 6.5 in the flow box the banner reads "Setting not applied — the fresh gas flow box closed while it held 6.5 L/min. Type the value again to apply it. The simulation is unchanged and keeps its previous setting." The unit test's expected text is written out in full for the flow box and the vaporizer, so a wrong label, unit or number of decimals fails it.

**Docs checked 2026-12-05.** `docs/INTERFACE.md` § "A preview of an unapplied setting", items 5 and 6 and its note for developers, which now names `typed_setting_unapplied` and the new tests. Item 5 needed no change, because it covers text that is not a step. `README.md`, `docs/MODEL.md` and `docs/PARAMETERS.md` say nothing about a setting's box. `docs/VERIFICATION.md`'s table of display hazards has no row for a typed setting that the box drops, and neither `PL-KCQX` nor `PL-YX5Q` added one, so that gap is filed for triage as `PL-87L3` rather than fixed here. `ROADMAP.md`'s frozen-list entry for this item still describes it.

**How it was found.** The blind review of `PL-YX5Q`, 2026-12-05.

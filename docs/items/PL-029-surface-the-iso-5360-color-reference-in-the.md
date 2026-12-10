---
id: PL-029
title: Surface the ISO 5360 color reference in the interface
priority: P3
effort: S
status: done
classes: ux, docs
feature: vaporizer-controls
milestone: v0.7.2
touches: src/anesthesia_sim/app/run_view.py, src/anesthesia_sim/app/theme.py, src/anesthesia_sim/app/qt_widgets.py, src/anesthesia_sim/app/dashboard_frame.py, src/anesthesia_sim/app/stylesheets.py, docs/INTERFACE.md, tools/contrast_check.py, tests/
deferred-from: v0.7.0 - a visible new control in the header, and v0.7.0 waits only on the owner's test drive, so the coordinator placed it after the cut on 2026-12-07
added: 2026-08-24
closed: 2026-12-10
pr: 2427
tests: tests/unit/test_dashboard_frame.py::test_the_agent_color_note_names_the_iso_5360_color_of_the_running_agent, tests/unit/test_dashboard_frame.py::test_the_agent_color_note_reads_the_color_name_from_the_scheme_that_draws_it, tests/unit/test_stylesheets.py::test_the_note_button_is_drawn_as_a_circle_of_its_own_side, tests/integration/test_qt_widgets.py::test_a_click_on_the_note_button_shows_its_line_under_the_row_and_a_second_click_hides_it, tests/integration/test_qt_widgets.py::test_space_and_enter_toggle_the_line_and_a_held_enter_toggles_it_once, tests/integration/simulation_view/test_simulation_view_readouts.py::test_the_line_naming_the_agent_color_moves_the_values_below_it_rather_than_covering_them, tests/integration/simulation_view/test_simulation_view_agent_selector.py::test_the_note_button_names_the_running_agents_color_and_follows_an_agent_change
not-delegable: the work is choosing a surface that keyboard and touch users can reach, and a command reading run_view.py for standard_color_name passes equally for a hover-only tooltip, the surface the brief rules out
---

> **Groomed 2026-09-22 (`PL-Y4YG`): still owed; the surface has moved to Qt.**
> Nothing in the interface reads `standard_color_name`,
> `standard_color_munsell` or `standard_color_pantone` yet;
> `tests/unit/test_theme.py` is their only reader. The badge's writer is now
> `RunView._apply_agent_color_scheme` in `app/run_view.py`:
> `.claude/rules/ui-color.md` makes it the only writer of the ISO 5360
> identity pair and `tools/agent_identity_check.py` reads it to learn the
> identity set, so the name and source belong beside that method rather than
> in a second writer. `touches` names `app/run_view.py` in place of
> `app/simulation_view.py`. The **First step**'s trade-off is now Qt's:
> `setToolTip` is still hover-only, so a tooltip fails **Done when** for touch
> users, and `setAccessibleDescription` is exposed to assistive technology
> through `QAccessible` without being drawn. Visible text, or something a tap
> or a key reveals, is what can pass it.

**Problem.** `AgentColorScheme` records `standard_color_name`,
`standard_color_munsell`, and `standard_color_pantone` for every agent, but
nothing in the interface reads them. A user sees a colored badge with no
indication that the color reproduces a cited standard rather than being
decoration.
**Why it matters.** Not a correctness defect — the provenance is recorded in
`app/theme.py` and `docs/MODEL.md`. But a simulator that deliberately
reproduces a real safety feature teaches more when it says so: a user who
does not already know the ISO 5360 color convention cannot learn it from an
unlabeled colored badge.
**Where.** `app/simulation_view.py` (header badge and dropdown),
`app/theme.py`.
**First step.** Decide the surface. A tooltip on the badge is cheapest and
adds no persistent clutter, but tooltips are invisible to touch users and
usually to screen-reader users.
**Done when.** The agent's standard color name and its ISO 5360 source are
discoverable from the interface without reading the source, and the chosen
surface works for keyboard and touch users.

**Checked 2026-11-22** against `d4e8200`: still applies. Outside `app/theme.py`, nothing under `src/` reads `standard_color_name` or `standard_color_munsell`, so the interface still does not say that the agent colour is the ISO 5360 one.

**Surface researched 2026-12-07, and the build deferred until after the v0.7.0 cut.** Four guides agree that a tooltip may carry supplementary text such as this, and that it cannot be the only way to reach it on a touch screen. Nielsen Norman Group, "Tooltip Guidelines" (2019, https://www.nngroup.com/articles/tooltip-guidelines/): tooltips "are not normally available on touchscreens", and the touch alternative is a popup tip opened by touch or click on a "?" or "i" icon. GNOME HIG, Tooltips (https://developer.gnome.org/hig/patterns/feedback/tooltips.html): tooltips "aren't always accessible (such as when using a touch device)". Microsoft Learn, Tooltips (https://learn.microsoft.com/en-us/windows/apps/design/controls/tooltips): tooltip text "must be supplemental", and important text goes "directly in the UI". W3C, Understanding SC 1.4.13 (https://www.w3.org/WAI/WCAG22/Understanding/content-on-hover-or-focus.html): content shown on hover should also show on keyboard focus, and must be dismissible, hoverable and persistent. Apple's HIG, Offering help (https://developer.apple.com/design/human-interface-guidelines/offering-help), gives tooltips 60 to 75 characters and offers a popover tip for more. So the surface that meets **Done when** is a small "i" button beside the agent selector and beside the locked agent chip, which opens a short note on a click, a tap, or Enter or Space, such as "Yellow is the ISO 5360:2016 color for sevoflurane, as on its bottles and vaporizer." The same text can be the button's tooltip. A tooltip alone fails the touch half of **Done when**. The button adds a visible control to the header, so its layout must be tested in both CI fonts.

The coordinator decided on 2026-12-07 to build it after the v0.7.0 cut, so that the screen the owner is test-driving does not change under him, as for `PL-9WDN` and `PL-C14T`.

**Re-confirmed and built 2026-12-10.** The brief still applied against `b9ca3128`: outside `app/theme.py`, nothing under `src/` read `standard_color_name`. The owner picked this item with four others on 2026-12-10 ("Do all", project owner, 2026-12-10), so it was built before the v0.7.0 cut instead of after it.

What was built:

1. A round "i" button, `NoteButton` in `app/qt_widgets.py`, stands after the agent selector on each run's transport row, and after the running-agent chip in its place. A click, a tap, Space or Enter shows a line under the row, and the same again hides it. The line reads, for example, "Yellow is the color that ISO 5360:2016 assigns to sevoflurane, as on its vaporizers and bottles."
2. `agent_color_note` in `app/dashboard_frame.py` builds the line from the same `AgentColorScheme` that colors the selector. `AGENT_COLOR_STANDARD` in `app/theme.py` holds the standard's designation.
3. `RunView._write_agent_color_note` writes the line, the button's name and its description in the same call as the agent's colors. It is a method of its own because `tools/agent_identity_check.py` treats every call in `_apply_agent_color_scheme` as identity control.

Decisions and their sources:

1. The surface is the one the 2026-12-07 paragraph above chose: an "i" button that a touch, a click or a key opens. Nielsen Norman Group, "Tooltip Guidelines" (Kendrick, 2019), was read again in full.
2. The line is laid out under the row, so it moves the values below it down rather than covering them. The first build drew it as a floating note, the `EntryNote` that a setting's box uses. Both blind review passes found that it covered the readouts and, with two runs, the second run's line, which `docs/INTERFACE.md` § "No required value may be covered" forbids. So the button is a disclosure button, as the W3C ARIA Authoring Practices Guide's Disclosure (Show/Hide) pattern describes one (https://www.w3.org/WAI/ARIA/apg/patterns/disclosure/, read 2026-12-10). Enter and Space toggle the line, and the button's checked state tells a screen reader whether it shows. The app's failure details (`FailureDetails`) already use a checkable button the same way.
3. The button's accessible name is "About the agent color", not its "i". The Understanding document for WCAG 2.2 SC 2.5.3 (https://www.w3.org/WAI/WCAG22/Understanding/label-in-name.html, read 2026-12-10) says that text used as a symbol, such as "B" for bold, is not a visible label, and that the name should say what the control does. `SYMBOLIC_TEXTS` in `tests/integration/test_keyboard_focus.py` lists the "i" for that reason.
4. The button is 24 px square, the minimum target size in WCAG 2.2 SC 2.5.8, whose Understanding document was read on 2026-12-10.
5. The words "as on its vaporizers and bottles" rest on the Dräger Vapor 2000/3000 instructions for use (DB01273, edition 20, July 2022, p. 41, read from a distributor's copy). They tell the user to follow "the color code of the vaporizer and the anesthetic agent bottle". digital.gov's plain-language pages on clear, short writing and on style were read for the wording.
6. The brief allowed the same text as a tooltip. It was left out, because a press already shows the line and a tooltip would only repeat it.
7. ISO 5360:2016 itself could not be read again. iso.org and the ANSI preview returned 403, and the iTeh sample shows only the scope and the contents, which list clause 11, "Colour coding". The color names are those that `AGENT_COLOR_SCHEMES` records from its Table 2. Dräger p. 41 gives purple for isoflurane and yellow for sevoflurane, the same colors.
8. The line does not wrap. While it was a wrapping label, even hidden, it made every layout holding it trade height for width, and two tests of the schematic's too-small notice in `tests/integration/test_compartment_schematic_view.py` failed in DejaVu Sans, the CI runner's font, because the Areas settled at other heights. The line is shorter than the row of controls above it, so one line holds it.
9. The same two tests then failed in CI on Linux and macOS for a second reason. At their fixed height of 600 px no too-small notice showed, so the schematic's Area held the schematic. The button makes the transport row 32 px wider. A window 1060 px wide is narrower than the page's least width, so the page and its Areas grew with the row: from 1178 to 1210 px in DejaVu Sans in the container, and a wider Area needs less height. The tests now find the tallest height, in 5 px steps down from 600 px, at which the Area is too small and still holds the axis top row and the whole notice. In the container that is 610 px in both DejaVu Sans and Inter, measured 2026-12-10. The CI runners' fonts give a lower height, which is why the fixed 600 px failed there and passed here.

Review: both blind passes named the covered values, which the rebuild fixed. The second also named a tap on the floating note that pressed the control under it, which the same rebuild removed, and a held Enter that toggled the line at the key's repeat rate, which the button now ignores. An adversarial pass on the rebuilt button found no fault in its behavior and two tests that could not fail. Both were tightened.

Docs checked: `docs/INTERFACE.md` (§ "Color as a cue: agent colors and the alert color" and its developers' paragraph, § "No required value may be covered", and the focus-ring paragraph, which now names the "i" button), `README.md` (its sentence that the agent appears in its ISO 5360 color stays true), `docs/ARCHITECTURE.md` (the `qt_widgets.py` line, which lists only some widgets), `docs/MODEL.md` (which does not describe the colors), `.claude/rules/ui-color.md` (which says how the colors are fixed, not where their names appear), and `tools/contrast_check.py` (the INK on PANEL and MUTED on BACKGROUND entries now name the button).

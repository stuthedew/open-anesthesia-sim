---
id: PL-NVT4
title: Under Qt's Fusion style, four control edges drawn from the declared palette measure 1.1 to 2.0:1, below the 3:1 that docs/INTERFACE.md says is met
priority: P3
effort: M
status: done
classes: defect, ux, docs
feature: chrome-colour-audit
milestone: v0.7.0
touches: src/anesthesia_sim/app/qt_style.py, src/anesthesia_sim/app/qt_widgets.py, pyproject.toml, src/anesthesia_sim/app/main.py, tests/integration/test_qt_style.py, tests/unit/test_bootstrap.py, tests/benchmarks/readme_screenshot.py, tests/benchmarks/frame_cost.py, assets/screenshots/dashboard.png, .claude/skills/run-the-app/SKILL.md, tools/contrast_check.py, docs/INTERFACE.md, docs/ARCHITECTURE.md, .claude/rules/ui-color.md, docs/items/PL-8G4V-move-the-trial-s-custom-qt-style-into-the-app.md
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-09-22
closed: 2026-11-29
pr: 2388
payoff: docs/INTERFACE.md's claim to meet SC 1.4.11 is true of the scroll bar, the check box, the entry and the spin box on every platform
tests: tests/integration/test_qt_style.py::test_a_field_edge_meets_3_to_1_against_the_panel, tests/integration/test_qt_style.py::test_a_check_box_edge_meets_3_to_1_against_the_panel, tests/integration/test_qt_style.py::test_a_focused_check_box_keeps_its_resting_edge, tests/integration/test_qt_style.py::test_a_date_field_s_border_meets_3_to_1_beside_its_arrow, tests/integration/test_qt_style.py::test_a_focused_date_field_s_ring_runs_over_its_arrow, tests/integration/test_qt_style.py::test_a_date_field_tabbed_into_shows_no_line_of_fusion_s_beside_its_arrow, tests/integration/test_qt_style.py::test_a_spin_box_s_top_and_bottom_edges_lie_on_fusion_s_frame, tests/integration/test_qt_style.py::test_a_focused_field_changes_by_3_to_1_where_its_ring_is, tests/integration/test_qt_style.py::test_a_check_box_shows_a_ring_round_its_label_only_when_tabbed_into, tests/integration/test_qt_style.py::test_a_check_box_with_no_label_keeps_fusion_s_frame_inside_its_box, tests/integration/test_qt_style.py::test_the_style_changes_only_the_edge_of_an_entry, tests/integration/test_qt_style.py::test_a_scroll_bar_handle_meets_3_to_1_against_its_groove, tests/integration/test_qt_style.py::test_the_handle_drawn_covers_the_whole_of_fusion_s_handle, tests/integration/test_qt_style.py::test_a_handle_under_the_pointer_or_dragged_turns_ink, tests/integration/test_qt_style.py::test_a_handle_stays_as_at_rest_while_the_pointer_is_over_the_groove, tests/integration/test_qt_style.py::test_the_pixels_past_a_handle_s_ends_keep_their_resting_colour_under_the_pointer, tests/integration/test_qt_style.py::test_a_disabled_control_is_drawn_as_fusion_draws_it, tests/integration/test_qt_style.py::test_the_style_is_installed_only_over_fusion, tests/unit/test_bootstrap.py::test_application_launcher_opens_a_sized_window_and_runs_the_event_loop
not-delegable: the done state forks on what WCAG's Understanding text for SC 1.4.11 says, read at source, and one branch is a route choice the brief reserves for the project owner, so no command can state it in advance
---

**Problem.** Under Qt's Fusion style, four control edges drawn from the
declared palette measure 1.1 to 2.0:1, below the 3:1 that `docs/INTERFACE.md`
says is met.

**Rewritten 2026-11-28, when the item was started.** The brief asked whether
WCAG 2.2 success criterion 1.4.11 reaches a scroll bar's handle at all. The
criterion was read at source, and it does under Fusion. The same reading
reaches the check box, the entry and the spin box, which Fusion draws from
the same palette, so the item now covers four edges. The measurement of 2026-09-22 (1.90:1, handle edge
on a white groove) was taken under an older Qt, and the figures below replace
it.

**What the criterion says, read at source on 2026-11-28.**

1. The criterion's text, in the W3C's repository `w3c/wcag` at commit
   `2766fae2` (`guidelines/sc/21/non-text-contrast.html`): user interface
   components need 3:1 "except for inactive components or where the
   appearance of the component is determined by the user agent and not
   modified by the author".
2. The Understanding document in the same commit
   (`understanding/21/non-text-contrast.html`): "For visual information
   required to identify a state, such as the check in a checkbox or the
   thumb of a slider, that part might be within the component so the
   adjacent color might be another part of the component." So a scroll bar's
   handle is measured against its groove. Its examples also ask 3:1 of a text
   entry's border: "Where a text-input has an indicator such as a complete
   border (#767676), that indicator must meet 3:1 contrast ratio."
3. W3C's note on applying WCAG to desktop software, WCAG2ICT (W3C Group Note,
   11 December 2025, https://www.w3.org/TR/wcag2ict-22/, the whole note
   fetched and its 1.4.11 section read): the criterion "applies directly as
   written", "replacing 'user agent' with 'user agent or other platform
   software'". Its Note 1 says: "An example of appearance modification by the
   author is content that sets the visual style of a control, such as a color
   or border, to differ from the default style for the user agent or
   platform."

So a control that the platform draws in its own colours is exempt, and a
control drawn in colours this interface set is not.

**Where the platform draws these controls, read in Qt 6.12.0's source**
(`qt/qtbase` at tag `v6.12.0`, fetched from GitHub on 2026-11-28; the project
runs PySide6 6.12.0).

1. macOS (`src/plugins/styles/mac/qmacstyle_mac.mm`, `CC_ScrollBar`): the
   scroll bar is the system's own `NSScroller`. The palette only chooses a
   dark or a light knob by the background's brightness, by the system's own
   rule. Exempt.
2. Windows 11 (`src/plugins/styles/modernwindows/qwindows11style.cpp`,
   `CC_ScrollBar`): the handle is filled with a fixed system colour,
   `controlStrongFill`, black at alpha `0x72` in the light scheme. Exempt.
3. Fusion, the style Qt uses on Linux and in this project's CI
   (`src/widgets/styles/qfusionstyle.cpp` and `qfusionstyle_p_p.h`): every
   edge is `outline()`, which is the palette's `Window` colour darkened by
   `darker(140)`. The scroll bar's groove is the `Button` colour darkened by
   `darker(105)`, and its handle is filled with the `Button` colour.
   `declare_application_colours` sets both roles to `PANEL`. So under Fusion
   these colours are this interface's, and the criterion applies.

**Measured 2026-11-28**, under Fusion and the declared palette, offscreen in
the web container, with `tools/contrast_check.py`'s `contrast_ratio`:

| Edge | Pixels | Ratio |
| --- | --- | --- |
| Scroll bar handle's fill on its groove | `#FFFFFF` on `#F3F3F3` | 1.11:1 |
| Scroll bar handle's edge on its groove | `#CACACA` on `#F3F3F3` | 1.48:1 |
| Check box's box on the panel | `#C8C8C8` on `#FFFFFF` | 1.66:1 |
| Entry's and spin box's border on the panel | `#B6B6B6` on `#FFFFFF` | 2.03:1 |

All of these are on the dashboard. The six legend check boxes show and hide
the chart's traces. The entries and spin boxes are in the marks editor
(`MarkEditor`, in the Bookmarks View) and the price form (`PriceEntry`, in
the agent cost View). Qt's own Fusion palette, undeclared, draws these edges at about the
same ratios, so the declaration did not create the shortfall. It made the
colours the project's.

**The custom style changes which platforms this reaches.** `PL-BVC5` (the
trial of a custom Qt style) chose a style built over Fusion and installed on
the application, and `PL-8G4V` (moving that style into the app) installs it.
Its brief says that such a style "gives Fusion's look to every control that
no style sheet draws, such as a scroll bar or a spin box", on a Mac too. Once
it ships, these four edges are the project's on every platform. `PL-8G4V`
also says to leave the check box indicator to Fusion until `PL-MF90` (one
token set and one component set) designs it.

**Decision needed** (put to the coordinator 2026-11-28, decided 2026-11-29 below).

- **A. Recommended.** State it truthfully now and fix it in the custom style.
  `docs/INTERFACE.md` says which controls meet 1.4.11 and that, under Fusion,
  these four edges measure 1.1 to 2.0:1. A test renders the four under Fusion
  and measures them, so the figures stay true, and fails when a fix lands so
  that the text is updated. `PL-8G4V` is then blocked by nothing new, but it
  carries the requirement that the style draws each of these edges at 3:1 or
  more before it is installed. Cost: a reader on Linux keeps edges as faint as
  Qt's own Fusion draws them until the custom style lands. Reason: the style
  the owner approved will redraw these controls on every platform, and
  `PL-8G4V`'s brief already leaves the check box to Fusion until it is
  designed.
- **B.** Build a small `QProxyStyle` now, installed only where the platform
  style draws from the palette, that draws the four edges at 3:1. Qt's
  "Styling Approaches for Qt Widgets"
  (https://doc.qt.io/qt-6/qtwidgets-styling-approaches.html, read
  2026-11-28) names a proxy style as the way to "keep the native look but
  change a few details, such as a metric, a color, or a style hint". Cost: an
  application-wide style installed ahead of the order `PL-BVC5` and
  `PL-8G4V` set, and a check box drawn before `PL-MF90` designs it. `PL-8G4V`
  would later absorb or replace it.

**Decided 2026-11-29: route B.** The owner asked on 2026-11-29 for current
best practice to be researched, and for a clear answer to be taken without
asking again. Four sources were read that day, and they settle it.

1. WCAG 2.2 (W3C Recommendation, https://www.w3.org/TR/WCAG22/), § 5.2.1:
   "For Level AA conformance, the web page satisfies all the Level A and
   Level AA success criteria". Its only statements of partial conformance,
   §§ 5.4 and 5.5, cover content from third parties and unsupported
   languages. So no statement can keep an AA claim while the project's own
   controls fail 1.4.11. Route A would have to withdraw the claim.
2. UK Government Digital Service, "Understanding accessibility requirements
   for public sector bodies" (gov.uk, last updated 30 September 2024): "A
   simple code change that improves your website or app's colour contrast is
   relatively low cost and would improve things for a lot of people with
   sight impairments. You might not be able to argue that changing this is a
   disproportionate burden." And: "You cannot take things like lack of time
   or knowledge into account in your assessment - or argue that making things
   accessible is a disproportionate burden because you've not given it
   priority." Route A's only reason was the order of planned work.
3. W3C WAI, "Developing an Accessibility Statement" (updated 11 March 2021):
   state any known limitation in common terms. This still applies to
   anything left unmet after the fix.
4. Qt 6.12, "QProxyStyle Class": "a convenience class that simplifies
   dynamically overriding QStyle elements". It is also the mechanism
   `PL-BVC5` chose, so the fix is the first part of that style rather than a
   detour from it.

The rule in `PL-8G4V` to leave the check box to Fusion until `PL-MF90`
designs it was written because the trial's replacement indicator drew some
states wrongly. The fix draws over the box's edge only, and Fusion still
draws every state, so that reason does not apply to it.

**How it is drawn.** A `QProxyStyle` over Fusion, installed on the
application only when the platform style is Fusion, draws over each of the
four edges in `MUTED`, which is the edge colour of the interface's own
selectors (`selector_stylesheet`). The scroll bar's handle turns `INK` under
the pointer and while dragged, as Start, Pause and Reset turn `INK` when
pressed (`transport_button_stylesheet`). A disabled control keeps Fusion's
own drawing, because SC 1.4.11 exempts it. On macOS and Windows the platform
still draws these controls, so nothing changes there. The setting box under
each slider, added on 2026-11-29 by `PL-LS34`, is an entry too and gets the
same edge. A date field with a calendar, which the agent cost View's price
form uses, is drawn by Fusion as an entry with a button-like arrow over the
right of its border, so the style draws the whole border again over it.
Fusion's handle reaches one pixel past each end of the handle's own
rectangle. Those two pixels stay `MUTED` under the pointer, because the bar
repaints only the handle's own rectangle when the pointer moves on or off
it, and an `INK` pixel there would be left behind.

Fusion marks the focus by drawing a control's edge in a dark shade of the
highlight colour, `#12566C`, which measures 1.6:1 against `MUTED`. Left to
Fusion, a focused control would barely change from a resting one. So the
style draws the focus ring that the rest of the interface shows, through
`paint_focus_ring` in `app/qt_widgets.py`, which `FocusRing` also calls:
`FOCUS_RING_WIDTH` px wide, in `INK`. It follows Fusion on when to show the
focus. An entry, a spin box and a date field show it whenever they have the
focus, and the ring covers the edge and the pixel inside it, because a spin
box's text box covers everything further in. Fusion also draws a line in the
highlight colour beside a date field's arrow when the keyboard focused it,
so Fusion draws a focused date field as at rest and the ring goes on top. A
check box shows the ring when the keyboard gave it the focus, round its
label where Fusion draws its focus frame, because a ring inside the box
would cross the tick. A check box with no label keeps Fusion's own frame,
which Fusion draws inside the box. The interface builds none.

**Why it went to the coordinator.** Route B installs an application-wide
style ahead of an order the owner ratified in `PL-BVC5`, and route A leaves a
known accessibility shortfall in place for months.

**Why it matters.** `docs/INTERFACE.md` § "Color contrast, and the standard
this interface is held to" states SC 1.4.11 as met. Under Fusion, a reader
with low vision finds a scroll bar handle, a check box and an entry border at
1.1 to 2.0:1 under a claim that reads as covering them, which is a false
statement in the authoritative specification. The scroll bar is how a reader
reaches everything below the fold, and the legend check boxes are how a reader
shows and hides a chart trace.

**Done when**, under A: `docs/INTERFACE.md` names the four edges and their
measured ratios under Fusion, and says that the platform draws them on macOS
and Windows; a test measures the four under Fusion; and `PL-8G4V`'s brief
holds the 3:1 requirement for each. Under B: the four edges measure 3:1 or
more under Fusion in a test, `tools/contrast_check.py` measures the declared
colours they are drawn in, and `docs/INTERFACE.md` says so.

**Checked 2026-11-22** against `d4e8200`: still applies. No requirement in `tools/contrast_check.py` measures the native scroll bar's handle, and `docs/INTERFACE.md` still lists SC 1.4.11 as held. One obstacle is gone. On 2026-11-22 the Understanding page for SC 1.4.11 at `www.w3.org` answered 200, and `tools/contrast_check.py` has read the same document in the W3C's GitHub repository since 2026-11-09, so the reading this item starts with can now be done.

**Reclassified 2026-11-28.** From `ux, docs` to `defect, ux, docs`, under `PL-W0WC`'s definition of a defect. `docs/INTERFACE.md` states WCAG success criterion 1.4.11 as met while no requirement measures the scroll bar's handle against its groove. Either the interface fails the criterion there, or the section's claim has to say that the handle is outside it.

**Corrected 2026-11-28, after review.** The measured table first held a fifth
row, a list's frame at 1.73:1. That figure came from a `QListWidget` built
alone for the measurement. `src/anesthesia_sim/app/` builds no list widget,
and each of its scroll areas sets `QFrame.Shape.NoFrame`, so the interface
draws no such frame. The row was removed. The same review found that the
entries and spin boxes were placed in a bookmark dialog, which no longer
exists. They are on the dashboard, as the table's note now says.

**Done 2026-11-29.** Route B is built.

1. `src/anesthesia_sim/app/qt_style.py` holds `InterfaceStyle`, drawn as
   § "How it is drawn" says. `main()` installs it through
   `style_application`, which installs the style and then declares the
   palette. The README screenshot script, the frame-cost benchmark and the
   run-the-app skill call the same function, so their pictures and timings
   are of the dashboard as it ships. The README image was retaken: the legend
   check boxes and the bookmark entries now have the darker edge.
2. `tests/integration/test_qt_style.py` held 15 tests when first built. With the style's
   three drawing functions made to return at once, which leaves plain
   Fusion, `uv run pytest -q -p no:randomly tests/integration/test_qt_style.py`
   gave 12 failed and 3 passed. The failures were
   `assert 2.0278734249392305 >= 3.0` for the entry and the spin boxes,
   `assert 1.6730922959950039 >= 3.0` for the check boxes,
   `assert 1.109620634183961 >= 3.0` for the handles,
   `assert '#F6F6F6' == '#243B53'` for a hovered handle, and "nothing
   changed, so the style drew nothing over the entry". The three that passed
   hold Fusion's own drawing in place: a focused or disabled field, and
   installation over Fusion and over the Windows style.
   `tests/unit/test_bootstrap.py` now holds `main()` to installing the style
   before the palette. With the two calls swapped it failed with
   "At index 1 diff: 'asked for Light' != 'styled with InterfaceStyle'".
   After the blind review below, it holds 22, and the test of a focused
   field held to Fusion's drawing was replaced by the focus tests. With
   `_has_focus` made to return `False` and the date field's border left to
   Fusion, `uv run pytest -q -p no:randomly tests/integration/test_qt_style.py`
   gave 6 failed and 16 passed: `assert 2.0278734249392305 >= 3.0` above the
   date field's arrow, `assert 1.2928100731001633 >= 3.0` and
   `assert 1.2525435070898046 >= 3.0` for the change inside a focused field's
   edge, and `assert 1.8925492726584237 >= 3.0` for the change round a
   check box's label.
   After the second review below, it holds 36. Each fix that review led
   to was undone in turn in a copy of `qt_style.py`, and the same command
   gave one or more failures each time: a date field drawn by Fusion with
   the focus failed
   `test_a_date_field_tabbed_into_shows_no_line_of_fusion_s_beside_its_arrow`,
   a ring on a check box with no label failed
   `test_a_check_box_with_no_label_keeps_fusion_s_frame_inside_its_box`,
   and `INK` past the handle's ends failed
   `test_the_pixels_past_a_handle_s_ends_keep_their_resting_colour_under_the_pointer`.
   The mutations that the review found no test for were run again: the
   handle always in `INK`, `INK` whenever the pointer is on the bar, the
   handle moved 3 px or drawn short, the spin box's frame drawn one row too
   far out, each control drawn over while disabled, the date field's ring
   left off, and the check box ring shown after a click. Each now fails at
   least one test.
3. `tests/benchmarks/frame_cost.py`, run twice each way: the median frame
   was 40.8 and 35.0 ms without the style, and 38.3 and 35.6 ms with it. The
   paint stage was 10.2 and 9.4 ms without, and 10.3 and 9.8 ms with. The
   difference is inside the run-to-run spread, and less than the 1 ms that
   `PL-BVC5`'s comparison could resolve.
4. Documents checked: `docs/INTERFACE.md` § "Minimum contrast for text and
   graphics" (the SC 1.4.11 bullet now names the four edges), § "How the
   ratios are measured, and why the window is always light" (its count of 27
   requirements still holds, because the edges joined the existing `MUTED`
   on `PANEL` requirement), § "The code and tests behind the color
   requirements" (now four mechanisms), and § "How the readout row fits the
   window's width" on the window opening maximized; `docs/ARCHITECTURE.md`'s module map, its
   paragraphs on `app/main.py` and § "Where new code belongs";
   `.claude/rules/ui-color.md`; `.claude/skills/run-the-app/SKILL.md`;
   `docs/INTERFACE.md` § "Color contrast, and the standard this interface is
   held to" on the focus ring, and the paragraph on `FocusRing` after the
   alert colour; `app/qt_widgets.py`'s `FocusRing`;
   `docs/worker.md`'s paragraph on rendering the dashboard; `README.md`'s
   image, alt text and caption; and `PL-8G4V`'s brief. `docs/MODEL.md`,
   `docs/VERIFICATION.md` and `docs/PARAMETERS.md` describe no control's
   look, and no model value changed. The README image was retaken after the
   second review and differed only in the version label, so it was kept.
5. `bin/docket verify --self PL-NVT4` gave ACCEPT at `e4bac22d` merged with
   main, with `make check` passing inside it.

**Blind review 2026-11-29.** Two passes ran on the branch at `f36e5a2b`.

1. Pass 1 found, as should-fix, that a focused entry or spin box kept
   Fusion's focus edge, which is 1.6:1 against the new `MUTED` edges, so the
   focus barely showed. Measured: the pixel inside a focused entry's edge
   changed by 1.25 to 1.29:1 when the focus arrived. Fixed by drawing the
   interface's focus ring, as § "How it is drawn" says. Extending the fix
   found the same fault on a check box focused from the keyboard, fixed by
   the ring round its label.
2. Pass 2 found, as should-fix, that a date field with a calendar kept
   Fusion's faint edge over its arrow, measured at 2.03:1. Fixed by drawing
   the whole border over the arrow. It also found, as optional, that the
   tests' fixture restored Fusion rather than the style the application had
   before. Fixed: it now restores the style by name.

**Second review 2026-11-29.** The change touches more than 200 lines under
`src/`, so three more passes reviewed the finished branch, one each for the
style's states, what a user sees in the real interface, and whether the
tests and documents hold. Each finding was checked against the code.

1. The tests and documents pass found, as should-fix, that four groups of
   the style's behaviour had no test that failed when broken: the edge of a
   check box focused from the keyboard, the date field's ring over its
   arrow, the handle's colour at rest and away from the pointer, and a
   disabled spin box, date field, check box or scroll bar. It also found the
   spin box's top and bottom rows and the handle's extent untested. Fixed
   with the tests listed above. It found, as optional, a second copy of the
   ring's width in the module docstring, and a comparison with
   `outlined_button_stylesheet` that should name
   `transport_button_stylesheet`. Both fixed. A field's corner radius set to
   0 passes the tests, which was left: it moves one pixel at each corner and
   changes no measured contrast.
2. The pass on what a user sees found, as optional, Fusion's line in the
   highlight colour beside a date field's arrow on keyboard focus. Fixed, as
   § "How it is drawn" says. It found that a scroll box's `FocusRing` now
   changes by only 2.3:1 where it crosses the darker handle, filed as
   `PL-W5J2`. It also found two faults that plain Fusion shows too, filed as
   `PL-2DMD` (a readout card's value overlapping the line under it in a
   1136 by 760 px window) and `PL-VBFS` (a focus ring touching a letter).
3. The pass on states found, as should-fix, that a check box with no label
   got the ring inside its box. Fixed. It found, as optional, a stale row on
   the handle after the pointer moved onto it, fixed, and that the tests'
   fixture could not restore `InterfaceStyle` by name, fixed. A read-only
   date field keeps Fusion's faint edge, because Qt marks its drawing as
   disabled, and a 2 px ring can cover two pixels of a tall capital such as
   "Å". Both were left, because the interface builds no read-only date field
   and no check box label reaches the ring.


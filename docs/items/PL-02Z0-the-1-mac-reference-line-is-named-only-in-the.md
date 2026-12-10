---
id: PL-02Z0
title: The 1 MAC reference line is named only in the chart's legend and heading, so a reader has to look away from the plot to tell it from a trace; label it directly at its left end
priority: P2
effort: S
status: done
classes: feature
feature: presentation-safety
milestone: v0.7.1
touches: src/anesthesia_sim/app/qt_chart.py, tests/integration/test_qt_chart.py, tests/integration/test_chart_screen_scale.py, tests/integration/simulation_view/test_simulation_view_run_values.py, tools/contrast_check.py, docs/INTERFACE.md
added: 2026-11-23
closed: 2026-12-10
pr: 2423
filed-pr: 2271
payoff: a user can tell the 1 MAC reference line from a trace without looking away from the plot
tests: tests/integration/test_qt_chart.py::test_the_one_mac_line_is_named_just_above_its_left_end, tests/integration/test_qt_chart.py::test_the_one_mac_line_s_name_takes_the_chart_s_new_font, tests/integration/test_qt_chart.py::test_a_trace_that_crosses_the_one_mac_line_s_name_is_drawn_over_it, tests/integration/test_qt_chart.py::test_the_one_mac_line_s_name_is_drawn_whole_at_the_least_size
---

**Problem.** The concentration chart draws 1 MAC as a dashed `MUTED` line and names it only in the legend and the heading's reference text. A reader has to look from the line to the legend to tell it from a compartment trace. `PL-6W49` (tell the fat trace from the 1 MAC line) moved the fat trace off grey, so the two no longer look alike, but the line is still identified only at a distance from it.

**Recommendation.** Label the line at its left end, just above it, inside the plot, as "1 MAC", and draw the label under the traces. The 2026-11-23 brief said the right end. The check it asked for, against the traces at equilibrium, rules that end out, as the paragraph below says.

**Done when.** The 1 MAC line carries its own label in the plot, the label never covers a trace's end value, and the label stays legible at the chart's minimum size.

**Why it matters.** The 1 MAC line is the reference a user reads every trace against. While it is named only in the legend and the heading, a user whose eye is on the plot has to look away to confirm which line is the reference, and that look is repeated at every glance.

**Generator check.** Not owed: the item is new work, classed `feature`.

**Reproduced 2026-11-23.** `src/anesthesia_sim/app/qt_chart.py` draws the line with `ONE_MAC_LINE_COLOR` and `ONE_MAC_LINE_DASH_PATTERN` and names it through `ONE_MAC_LINE_LEGEND_NAME` only, with no label in the plot.

**Re-confirmed 2026-12-10, changed shape.** The problem still holds at `b9ca3128`: `ConcentrationChart` draws the line and names it only through the legend. The brief placed the label at the right end. A render of a 40-minute run at 2.5% sevoflurane, in a 15-minute window that follows the run, shows the vessel-rich and brain traces ending on the 1 MAC line, a short way in from the right edge. While the window follows the run, every trace ends `CHART_LIVE_HEADROOM_FRACTION` of the width from that edge, so a label at the right end would sit where a user reads each trace's newest value, which **Done when** forbids. The right axis's "1.0" label also stands at the line's right end. So the label goes at the left end.

**Placement, decided from sources 2026-12-10.** Three sources were read in full:

1. Wilke, *Fundamentals of Data Visualization* (O'Reilly, 2019), chapter 20, https://clauswilke.com/dataviz/redundant-coding.html. Section 20.2, "Designing figures without legends", says that a legend makes the reader move information from one part of the figure to another, and that direct labelling places each name next to the end of its line (Figure 20.8, where the names sit just past the lines' ends).
2. Office for National Statistics, Service manual, Data visualisation, "Annotations", https://service-manual.ons.gov.uk/data-visualisation/guidance/annotations. It says to place annotations as close as possible to what they relate to, to leave white space between annotation text and other text, to keep annotation text from overlapping other chart elements, and that a line annotation always has text explaining it.
3. data.europa.eu, Data Visualisation Guide, "Direct labelling", https://data.europa.eu/apps/data-visualisation-guide/direct-labelling. It describes direct labelling as positioning each label next to its element.

What was chosen, and which source each part rests on:

1. The label is "1 MAC", from `ONE_MAC_LINE_LEGEND_NAME`, in the line's own colour, at one end of the line (Wilke § 20.2, Figure 20.8).
2. It stands just above the line, at the left end, for the reason in the paragraph above (ONS: as close as possible to the line, and not over other elements).
3. It is drawn under the traces, at the reference line's drawing order. Inside a live plot a trace can cross any point, so no position avoids every overlap. Under the traces, a crossing trace stays whole, which is the chart's existing rule for its references (the drawing-order comment above `_Z_GRIDLINE` in `app/qt_chart.py`).
4. Its words start one line of the plot's font in from the left edge. The percent axis's labels stand just outside that edge. A render showed "1 MAC" level with the "2" label at 1.8% sevoflurane, reading as one label until the inset was added (ONS: white space between annotation text and other text).
5. The text is held to WCAG 2.2 SC 1.4.3's 4.5:1 against `PANEL`, a new entry in `tools/contrast_check.py`'s `REQUIREMENTS`.


**Built 2026-12-10.** `ConcentrationChart` draws "1 MAC" just above the line's left end, under the traces, with its words one line of the plot's font in from the edge, and gives the name the chart's font again when the font changes. `docs/INTERFACE.md` § "MAC-awake and 1 MAC as chart references" states the requirement and names the four tests. `tools/contrast_check.py` holds the text at 4.5:1 on `PANEL`. Each of the four tests fails against a version of the chart that is wrong in the way the test is about: the name drawn over the traces, the name at the right end, no inset, and no new font after a font change. PL-BV95 records the same gap for the MAC-awake band and the wash-in equilibrium line.

**Blind review 2026-12-10.** The two passes named three findings, all should-fix, and all three were rejected for the reasons below.

1. Pass 1: the bare "1 MAC" leaves out what the legend says, the value, "(age 40)", "reference adult" and "alveolar", so a reader looking only at the plot could take a vessel-rich, brain or circuit trace on the line as being at 1 MAC. Rejected. The words name the line, as the legend entry starts, and do not label any trace. Traces are read against the right axis, whose ticks are bare numbers under the title "×MAC" (`docs/INTERFACE.md` § "What a MAC multiple means"). Adding the qualifiers would at least double the label's width, and with it how often a trace crosses the words.
2. Pass 1: early in a run, before it fills the window, the left edge stays at zero, so trace ends lie inside the label's width during induction. Rejected. The label is drawn under the traces, so a trace end inside it is drawn whole on top of it, and `test_a_trace_that_crosses_the_one_mac_line_s_name_is_drawn_over_it` shows that no trace pixel changes. **Done when** forbids covering an end value, not standing behind one.
3. Pass 2: in maintenance with the dial just above 1 MAC, traces run flat through the words at the left edge, which makes them harder to read, more so at the chart's least height. The reviewer suggested choosing the side of the line from the traces at the left edge. Renders confirmed the crossing: at 2.5% sevoflurane after 40 minutes, the circuit trace runs through "1 MAC" with the page 1366 by 768 pixels. Rejected, because no position near the line stays clear during maintenance near 1 MAC. In that render a trace crosses the space the label would take above the line and also the space below it, so choosing a side would only make the label jump. Three placements would keep the words clear, and each breaks a rule the chart already keeps. Drawing the words over the traces with a halo, as data.europa.eu's "Text halos" page advises for text on coloured ground (https://data.europa.eu/apps/data-visualisation-guide/text-halos), would hide parts of the traces, and the chart's rule is that a reference never hides a trace. Writing "1 MAC" in place of the right axis's "1.0", which puts the name beside the line's end outside the data, as Wilke's Figure 20.8 does, would put an unqualified "MAC" on the scale that labels all six traces, which `docs/INTERFACE.md` § "What a MAC multiple means" keeps as bare numbers. So the name gives way to the traces, the legend keeps naming the line, and `docs/INTERFACE.md` now says a trace can run through the name. Datawrapper's "How to create range highlights and reference lines" (https://www.datawrapper.de/academy/range-highlights-and-lines) was also read: it draws annotations on top of reference lines, and it does not address a label that data crosses.

**Docs checked 2026-12-10.** `docs/INTERFACE.md` (§ "MAC-awake and 1 MAC as chart references", § "Minimum displayed outputs", § "Values required only with their chart" and each line `tools/doc_check.py candidates` named), `docs/ARCHITECTURE.md` (each paragraph naming `app/qt_chart.py`), `ROADMAP.md`, `docs/VERIFICATION.md`, `.claude/rules/ui-color.md` and `.claude/skills/run-the-app/SKILL.md`. None stated that the line is named only in the legend, and none needed a change beyond the INTERFACE.md section.

---
paths:
  - "/src/anesthesia_sim/app/**"
---

# Picking a color in this interface

The target is **WCAG 2.2 Level AA**. Read `docs/INTERFACE.md` § "Color contrast,
and the standard this interface is held to" before changing a color. It is the
full statement, with the places where this project holds itself higher.

**`tools/contrast_check.py` measures the ratios, and `make check` runs it.** Run
it rather than working out a ratio by hand or judging a pair by eye. It
measures only the pairs that somebody declared.

**Every control you add declares its colours:**

- **Its text.** Give it a foreground, or name it in `FOREGROUND_NOT_DECLARED`
  in `tests/integration/simulation_view/test_simulation_view_foreground.py` with
  the reason it draws no text.
- **The parts that Qt paints from palette roles**, such as an entry's fill, a
  spin box's stepper, a list's rows, a check box's indicator and a dialog's own
  surface. Call `qt_widgets.declare_interface_colours` on the widget. A
  stylesheet costs a spin box its stepper and a check box its tick. The one
  exception is a combo box's popup, which `popup_stylesheet` declares.
- **A container's surface, as a palette.** A stylesheet on a parent makes
  everything under it resolve from the application palette instead of from the
  parent.
- **An edge that Fusion works out from the palette.** Draw it over in
  `InterfaceStyle` (`src/anesthesia_sim/app/qt_style.py`), with a test in
  `tests/integration/test_qt_style.py` that measures the drawn pixels
  (`PL-NVT4`).

**A control that carries an agent's identity is never drawn disabled** (project
owner, 2026-09-08), because Qt then paints its text in the platform's grey.
Hide it on the same condition, or carry the identity in a control with no
disabled state, as `_running_agent_display` does.
`tools/agent_identity_check.py` refuses the rest, and its message says what it
needs.

**A disabled colour is the platform's here, with two declared exceptions**: the
unavailable transport button (project owner, 2026-09-17, ratified, over leaving
the label to the platform) and an unavailable entry of a header menu
(`PL-2KXB`). Adding a third is a decision rather than a style choice. Keep a
disabled control's *border* at full strength, because the edge is what
identifies the control (`PL-JX0Z`).

## The four judgments the tool leaves to you

1. **Give a color one `REQUIREMENTS` entry for each surface it is drawn on.**
   The tool refuses a color in `app/theme.py` that no entry names (`PL-JXH1`),
   and one entry satisfies it, so only you can see a second surface. Read the
   source and confirm which background the color is drawn on, rather than
   assuming `PANEL`. Then name that pair, the criterion, and the reason in a
   few words, and cite the method or attribute the color is set on by its bare
   name in backticks (`` `_status_text` ``). A use that SC 1.4.11 does not bind
   at all goes in the `EXEMPT` table instead; § "The shortfall list is not a
   suppression list" below says what that takes.

2. **Color is never the only channel carrying a distinction.** SC 1.4.1 asks
   for this, and here a mis-seen color could become a mis-identified agent. The
   agent name accompanies the color everywhere. Any new encoding that carries
   meaning by color needs its own second channel: text, shape, line style, or
   position.

3. **Chart traces need a non-color channel as a matter of arithmetic.** With
   six traces that must each clear 3:1 against the white panel, no arrangement
   gives every pair a ratio above **1.48**, so re-picking the palette cannot
   separate them (`PL-GVXP`). `python3 tools/contrast_check.py --matrix` prints
   the bounds and the measured pairs.

   Separation between pairs is this project's bar and not the criterion's
   (`PL-JX0Z`). SC 1.4.11 asks each line for 3:1 against its *background*, and
   its line-graph example excuses the pairs only because its lines barely
   overlap. These traces start together, converge and cross. So keep the bar,
   and give this reason for it rather than citing the criterion.

   The ratio of each trace against the panel is a different question, and it is
   worth re-picking a color for. The tool measures it as displayed and under
   simulated colour blindness.

4. **A standard-fixed color is not yours to change.** The three agent
   identification colors are fixed by ISO 5360:2016 Table 2. Where one fails a
   contrast requirement, fix the presentation around it, with a border or a
   different surface (`PL-2SVR`).

## The shortfall list is not a suppression list

`KNOWN_SHORTFALLS` records pairs that fail today, each against the item that
closes it.

- **Add an entry only for a shortfall you are tracking, never to make your own
  change pass.** A new color that cannot meet its minimum is a color to
  reconsider.
- The tool refuses an entry added with its colour, and a listed pair that gets
  worse (`PL-VJFQ`, `PL-L1NX`). It passes an entry for a colour that the change
  leaves alone, and that half is yours to judge. Such an entry is right when a
  requirement is newly declared or a measurement changes. It is wrong when a
  layout change has moved an element onto a surface that it fails.

**`EXEMPT` is for a pair that the minimum does not apply to**: a graphic whose
information text also carries, or a control boundary that visible content
already identifies (`PL-HKTB`). To write an entry, read the criterion's own
exclusion at its source and give that as the ground. A colour that ought to
clear 3:1 and does not is a colour to re-pick or a shortfall to track.

---
id: PL-NVT4
title: Under Qt's Fusion style, four control edges drawn from the declared palette measure 1.1 to 2.0:1, below the 3:1 that docs/INTERFACE.md says is met
priority: P3
effort: S
status: needs-decision
classes: defect, ux, docs
feature: chrome-colour-audit
touches: src/anesthesia_sim/app/qt_widgets.py, tests/integration/test_dark_appearance.py, docs/INTERFACE.md
deferred-from: v0.7.0 - reclassified as a defect on 2026-11-28 (PL-W0WC) with the problem unchanged; not safety or science, and no user sees a wrong value from it, so it is deferred rather than holding the release
added: 2026-09-22
payoff: docs/INTERFACE.md's claim to meet SC 1.4.11 is true of the scroll bar, the check box, the entry and the spin box on every platform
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

**Decision needed** (put to the coordinator 2026-11-28).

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

**Why it is not the session's alone.** Route B installs an
application-wide style ahead of an order the owner ratified in `PL-BVC5`, and
route A leaves a known accessibility shortfall in place for months.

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

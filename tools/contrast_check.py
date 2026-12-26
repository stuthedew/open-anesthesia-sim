#!/usr/bin/env python3
"""Compute the interface's color-contrast ratios and hold them to WCAG 2.2 AA.

Every contrast claim in this repository used to be prose. `app/theme.py` states
that each agent fill/foreground pair "exceeds WCAG 2.2's 4.5:1 minimum for
normal text"; nothing computed it. `docs/INTERFACE.md` records the agent colors'
behaviour under simulated dichromacy; nothing recomputed it when a color
changed. A color edit could silently falsify a documented safety claim, and
the only thing between that and a reader was whoever remembered to re-measure.

Contrast ratio is closed-form arithmetic over two sRGB triples, so it is the
decidable half of the project's accessibility standard and belongs here rather
than in a session's head. `.claude/rules/ui-color.md` carries the other half.

**What this decides.** Whether a declared requirement meets its declared
ratio. Most are one foreground against one background (`Requirement`); an
element whose edge is carried by either of two channels declares both and is
held to the better of them (`EitherRequirement`), because measuring such an
element one channel at a time reports a shortfall on a badge that is legible
and would report one on the others if the other channel were picked.

**What it must never decide.** Whether a color is text or a graphical object,
whether a graphical object is required to understand the content or falls
under one of SC 1.4.11's own carve-outs, which pairs actually appear on screen
together, whether a non-color channel is genuinely redundant, *which* channels
an element really has, or how far apart two chart traces ought to be. Those are
judgments; they live in `REQUIREMENTS` and `EXEMPT` below, written by a person,
and this file only evaluates them - taking the maximum over channels somebody
else declared is arithmetic, not judgment. A tool that guesses the judgment
half is worse than no tool, because its output looks authoritative and is not.

**What it cannot decide, and now says so.** Whether anything declared a color
at all. A requirement exists only where somebody wrote one down, so a control
that declares none is absent from the numerator *and* the denominator and reads
here as covered - which is how PL-DHBX's three invisible buttons reached a
release. That question needs a built widget tree rather than an `ast` walk, so
it is decided in `CONTROL_COVERAGE_TEST` and only counted here, into the report
line: `read_undeclared_controls` says how many control kinds nothing measures.
Those names are the one input here a toolkit does own, and the deciding test is
what fails on a kind the dashboard has stopped building.

**A colour that neither table names is an error (PL-JXH1).** Nothing measures a
colour that no requirement names, so `check_every_colour_is_named` refuses one
declared in the theme until `REQUIREMENTS` or `EXEMPT` names it. An alias counts
as the colour it names. Which surfaces the colour is drawn on stays a person's
judgment: one entry satisfies this check, and a second surface that nobody
declared is still measured by nothing.

**The arithmetic.** WCAG 2.2's relative-luminance and contrast-ratio
definitions, https://www.w3.org/TR/WCAG22/#dfn-relative-luminance and
https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio. Validated against three
published reference values in `tests/unit/test_contrast_check.py`: black on
white is exactly 21:1, `#767676` on white is 4.54:1 (the darkest grey that
fails nothing at AA), and `#949494` on white is 3.03:1.

**Colors are read, not imported, from every module under `app/`.** The
interface imports PySide6, so a standard-library-only tool cannot import it. The constants
are extracted with `ast` from every `.py` under `APP` - the theme first, so an
alias of a theme name resolves, then the rest in path order - which also means
this runs in a bare checkout with no virtualenv, the promise every tool here
makes. Every module rather than two named paths since PL-BXB2: a colour
declared in a module this tool did not read was measured by nothing and missed
by nothing, and the decomposed Qt view is what would have created such modules.

**Descriptions cite code by symbol, and the citation is checked.** A `why`
below names where its pair is drawn by putting a symbol in backticks - from
`app/theme.py`, which holds every color since PL-2CS8, or from whichever
module under `app/` holds the method that draws them. It used to
give line numbers, and every one of them rotted: on 2026-09-05 fourteen cited
lines were read and not one landed on what its entry claimed - `:682`, cited as
the run-status word, was a list of chart control marks (PL-GJDW). A wrong
citation is worse than none, because it looks authoritative and quietly makes
the check's own coverage unauditable. `check_citations` now refuses a line
number outright and resolves every cited symbol against every module under
`app/`, so the form that rotted cannot come back.
Whether the named symbol is really where that color matters stays a
person's judgment, exactly as the pair itself does.

**Known shortfalls, and why they do not simply fail the build.** The
requirements listed in `KNOWN_SHORTFALLS` do not meet their minimum today. Listing them
there against the item that closes each one keeps `make check` green while making the
gap visible and owned, which is the opposite of the comment-that-nobody-checks
this file replaces. The list cannot rot. A shortfall that starts *passing* is
an error too, so fixing one forces its entry out; and so is an entry whose key
names no requirement `REQUIREMENTS` declares, so renaming, retyping or deleting
the requirement forces its entry out as well. Every other reading of the list
starts from a requirement, which is how such an entry used to outlive its
requirement unread (PL-KNHX). The report line counts the requirements an entry
excuses rather than the entries, so a dead entry is never counted as a gap.

**Nor can an entry arrive with the colour it excuses (PL-VJFQ).** Given
`--base`, which `make check` and the pull-request run in CI both pass, an entry
the merge base lacks fails when its foreground or background is new since that
base or holds a different value there - the use `.claude/rules/ui-color.md`
forbids, decided from the diff rather than left to prose. An entry for a colour
the change leaves alone passes, because that is also how a correct one arrives,
and a base that cannot be read fails rather than passing unread.
`shortfalls_added_with_their_colour` says what stays with review.

**And an entry excuses a pair only as bad as it was when listed.** Each entry
records the ratio it excuses, and that ratio must be what the pair measures, so
a change that moves the pair also moves its entry where review sees it. Given
`--base`, a pair that now measures below the ratio the base's entry recorded
fails (PL-L1NX). A colour renamed with its value kept is read as the base's
colour under a new name, so its entry moves with it and is not new (PL-NDGS).

**Exemptions, and why they are not shortfalls (PL-HKTB).** SC 1.4.11 binds a
graphical object *required to understand the content*, and its Understanding
document says which are not: one whose information text also carries ("labels
and values on a chart"), one that is aesthetic, one whose information is
available in another form, and a control boundary where visible content already
identifies the control. A colour drawn only in such uses has no minimum to fall
short of, so a `REQUIREMENTS` entry would assert a bar the criterion does not
set and a `KNOWN_SHORTFALLS` entry would call a pass a failure - and until
PL-HKTB the one such colour here, `GRIDLINE`, carried neither and was argued in
a comment nothing reported. `EXEMPT` is the record: keyed by constant, one entry
per use, each naming the surface, the criterion's ground in a few words and the
code that draws it, cited by symbol and resolved exactly as a `why` is. The
verdict line counts the uses, and two hard errors keep the table honest - an
exempt name the palette does not hold, and a colour both required and exempt on
one surface, since the two tables answer one question about one pair and must
not disagree. Whether a use genuinely falls under a carve-out stays a person's
judgment, written into the entry, exactly as a requirement's pair does.

**What a Qt port costs this check, measured rather than estimated (PL-JRS3).**
It survives, because its colour input is module-level `NAME = "#RRGGBB"`
constants and no toolkit owns those. Measured 2026-09-14 by rewriting
`app/theme.py` and `app/simulation_view.py` on the AST - every Flet property
assignment replaced by the PySide6 setter call that supplants it - and running
this tool against the result: it reported `0 errors` on the ported tree, which
is the correct answer. Every way of *removing* a declared color is loud:
renaming `FAT_COLOR` failed with the constant named in `missing`, and moving
`SimulationView` to its own module - which PL-B9PY records the port doing from
the start - failed with 68 unresolved citations. That last failure is gone
since PL-BXB2, correctly: a symbol is resolved against every module under
`app/`, so a class moving to its own module is a citation that still resolves
rather than one that has to be re-pointed.

**The one hole was additive, and PL-BXB2 closed it before the port could open
it.** A color declared in a module that was neither `app/theme.py` nor
`app/simulation_view.py` was measured by nothing and missed by nothing: PL-JRS3's
probe D1 put a selection color at 1.07:1 on the panel in a new chart-panel
module and this tool reported `0 errors`. Every module under `app/` is read
now, so that color is measured, and `check_colors_live_in_the_theme` refuses it
for being outside the theme - as a named constant, or as a hex color written
inline, in a call or inside a longer string such as a stylesheet, which has no
name a requirement could cite and so could never be measured at all. A color
built from literals joined by `+` is read whole, as Python builds it (PL-PXT7).
The report says how many modules it read, so a decomposed view being measured
is visible rather than assumed. What remains unread, and is stated rather than
hidden: a color that is neither a module-level constant nor a literal - one
computed, or taken from a toolkit's own palette by name - is not a value this
tool can see, and `tools/agent_identity_check.py` exists for the one such case
that has bitten; nor is one written in any form but six hex digits, such as
`#RGB`, `rgb()` or a color's name, which no module here writes.

**Disabled states are out of scope, and that is a decision rather than an
oversight (PL-NGF7, decided 2026-09-16).** Every colour a control takes when it
is disabled comes from `QPalette`'s `Disabled` colour group, which the platform
style fills in - measured 2026-09-16 as `#BEBEBE` for every disabled text role
under Fusion, confirmed per widget on a disabled `QPushButton`, `QComboBox` and
`QLabel`. That value is declared nowhere in `app/theme.py`, so it is not merely
undeclared but unreachable to the `ast` extraction above; and `app/main.py`
never calls `setStyle`, so it is the *platform's* number rather than the
product's and differs on the machine a user uses. There is nothing here for
this tool to measure, and a requirement written against `#BEBEBE` would assert
a value this project does not choose.

*What covers them instead, since "nothing covers them and nothing says so" is
what PL-NGF7 was filed for.* The safety-relevant half is covered by
`tools/agent_identity_check.py`: no control carrying agent identity may be
*rendered* disabled (project owner, 2026-09-08), enforced as the
`setDisabled`/`setHidden` pairing, so the ISO 5360 obligation to show the right
agent colour is never left to a style's grey. What remains is the splitter
handle and the start, pause and reset buttons - plain controls carrying no
identity, no value and no clinical meaning, whose labels are the only thing at
stake. W3C WCAG 2.2 SC 1.4.3 exempts "text ... that is part of an inactive user
interface component" from any contrast requirement
(https://www.w3.org/TR/WCAG22/#contrast-minimum), which is the same exemption
`agent_identity_check` declines to claim for identity controls and which applies
squarely here.

*What that paragraph did not say, and PL-DHBX cost - twice.* "The start, pause
and reset buttons" were undeclared in **both** states, not only the disabled one.
The enabled half went first: a button with no foreground takes the platform's
`ButtonText`, which follows the *host appearance*, so under macOS Dark the three
labels drew white on this interface's white. That is squarely inside SC 1.4.3,
and `transport_button_stylesheet` now declares it.

The disabled half went for the same reason, and the exemption did not save it.
Declaring only `:enabled` left the *unavailable* button whole to the platform -
Start while running, Pause while paused - and the project owner's screenshots of
`0.4.26+g22bc6d82` showed that one still absent. **That is the cost PL-NGF7's
case did not carry**: its argument was that these labels are exempt and that the
platform's number, whatever it is, is somebody else's to choose. Under a dark
host appearance the platform's number does not merely fall below a minimum, it
renders the control invisible, and an exemption from a contrast *minimum* is not
a licence for a control to disappear. So the disabled label is declared too, at
`MUTED` (project owner, 2026-09-17, ratified - chosen over leaving the
disabled label to the platform on SC 1.4.3's exemption, which is what `PL-NGF7`
had decided).

*Which means this tool now measures exactly one authored disabled colour, and
claims no exemption for it.* `MUTED` on `PANEL` is 5.00:1, above SC 1.4.3's
4.5:1 for normal text, so the disabled transport label is held to the full
minimum rather than excused from it. That is deliberate and it is what keeps the
paragraph below honest: nothing in this file rests on an exemption whose wording
could not be read.

*The rest of the scope decision stands.* Every other disabled colour under
`app/` is still the platform style's, still `#BEBEBE` under Fusion, still
undeclared and unreachable to the `ast` extraction above, and still covered the
way PL-NGF7 said - by `tools/agent_identity_check.py` for anything carrying
agent identity, and by SC 1.4.3's exemption for the splitter handle, which has
no label at all.

*What is deliberately not claimed.* SC 1.4.11 exempts inactive components: its
text reads "except for inactive components", and its Understanding document
says that disabled controls "are not required to meet contrast requirements".
Both were read in the W3C's own repository, https://github.com/w3c/wcag at
commit `c9ea04d4` (`guidelines/sc/21/non-text-contrast.html` and
`understanding/21/non-text-contrast.html`), because `www.w3.org` was refused at
the CONNECT from this container on 2026-11-09. Nothing here uses the exemption. The
transport button's *edge* keeps `MUTED` in both states and meets 1.4.11's 3:1
outright, because the edge is what shows the control's boundary.

*And the scope note cannot rot silently*, which is the half a docstring alone
would not buy. `check_authored_disabled_colours_are_measured` fails the build on
a disabled-state rule - `:disabled`, or the same state negated as `:!enabled` -
written anywhere a requirement does not cite, and on any `setPalette` call. It
used to refuse the first form outright; it now enforces what PL-NGF7 said was
owed the moment the premise changed - declare the colour in the theme and give
it a requirement - which is what this file did rather than delete the check.
"""

from __future__ import annotations

import argparse
import ast
import re
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from typing import NamedTuple

# Every module under `APP`, the interface's package, is read; nothing under it
# is named by path. `agent_identity_check` reads the same tree, and its `APP`
# is the one spelling of where that tree is (`PL-LGDV`).
from agent_identity_check import APP
from workflow_paths_check import tracked_under

# isort: split
# After `workflow_paths_check`, whose import puts docket on the path.
from docket.vcs import answered, call_git

#: The one module colors belong in (PL-2CS8), read first so that a name another
#: module aliases from it resolves to a color.
THEME = APP / "theme.py"
#: This file, where `--base` reads the base's own `KNOWN_SHORTFALLS` from.
SHORTFALLS_SOURCE = Path("tools/contrast_check.py")

#: A six-digit sRGB hex color, the only form a color takes in this tree,
#: wherever it stands in a string: alone, or in a stylesheet's
#: `color: #D9E2EC;`, which matching the whole string never read (PL-PXT7).
#: Not inside a longer run of hex digits or a word, and not a character
#: reference such as `&#128512;`, which a rich-text label can hold.
# regex: a hex color is a flat token of six hex digits, searched for through a string, with edges
# that need lookarounds.
HEX_COLOR_RE = re.compile(r"(?<![0-9A-Za-z_&])#[0-9A-Fa-f]{6}(?![0-9A-Za-z_])")
#: A constant's whole value written as a hex color, of any length: what a
#: name has to hold to be read as a color. Any length, so that a `#RGB` stays
#: a color here and fails loudly where it is measured; the whole value, since
#: a `+` also builds a stylesheet opening with an id selector,
#: `"#transport { color: " + INK`, which is no color (PL-PXT7).
# regex: a hex color written as a whole value is a flat token of a fixed shape.
HEX_VALUE_RE = re.compile(r"#[0-9A-Fa-f]+")
#: A stylesheet rule for the disabled state: `:disabled`, or the same state
#: negated, `:!enabled` (PL-PXT7). Qt reads a pseudo-state's name in any case,
#: and only written straight after its `:` or `!`: measured on Qt 6.11.2, where
#: `:DISABLED` and `:!ENABLED` restyled a disabled `QPushButton`, `: disabled`
#: and `:! enabled` dropped the rule, and `:!disabled` restyled it only enabled.
# regex: a disabled state in a stylesheet is a flat token in either of two spellings, and the
# standard library has no Qt stylesheet parser.
DISABLED_RULE_RE = re.compile(r":(?:disabled|!enabled)", re.IGNORECASE)
#: What stands in a string's text for a piece its source does not spell out -
#: an f-string's replacement field, or a side of a `+` that is no string - so
#: that nothing is read across the piece. No stylesheet or color holds it.
UNSPELLED = "\0"

#: Where the other half of the coverage question is decided: whether a control
#: on the *built* dashboard, or in a dialog it opens, declares a foreground at
#: all. That needs a built widget tree - which widget a stylesheet reached is
#: settled by Qt, not by the source - so it cannot be decided here, and a tool
#: that reported only what it could measure would read identically either way
#: (PL-4L49).
CONTROL_COVERAGE_TEST = Path("tests/integration/simulation_view/test_simulation_view_foreground.py")

#: The mapping in that module naming every control kind that declares no
#: foreground, against the reason it may not. Read rather than duplicated: the
#: judgment of which controls are allowed to draw nothing is the test's, and a
#: second copy here would be the comment-that-nobody-checks this file replaces.
CONTROL_EXEMPTION_NAME = "FOREGROUND_NOT_DECLARED"

#: How a requirement description cites the code its pair is drawn in: a bare
#: symbol from a module under `APP`, in backticks. Bare, so `mount` and
#: not `mount()`; a span holding anything else - a path, a prose word, an item
#: id - is left alone, which is what keeps `.claude/rules/ui-color.md` and
#: `docs/INTERFACE.md` readable as the citations they are.
# regex: an identifier in a code span is a flat token of a fixed shape.
SYMBOL_SPAN_RE = re.compile(r"`([A-Za-z_][A-Za-z0-9_]*)`")

#: `simulation_view.py:320`, and the ranged form `:248-257`. Refused rather
#: than merely discouraged: a convention against it is exactly what failed
#: before, and the rotting is silent (PL-GJDW). Any such line number is
#: refused, in backticks or not, so this is not `doc_check.LINE_CITATION_RE`,
#: which reads a backticked citation to check that its line exists.
# regex: a Python file's path and a line number is a flat token, searched for through prose and code
# alike.
LINE_NUMBER_RE = re.compile(r"\b[\w./]+\.py:\d+(?:-\d+)?")

#: Ratios are compared at the precision they are printed at. A verdict that
#: disagrees with the number beside it ("it says 4.50 and it failed") is a
#: presentation-correctness problem in a tool whose whole subject is
#: presentation correctness, and the leniency this costs is 0.005 on a 4.5
#: threshold.
DISPLAY_DECIMALS = 2

#: WCAG 2.2 SC 1.4.3, Contrast (Minimum), Level AA: normal-size text.
#: https://www.w3.org/TR/WCAG22/#contrast-minimum
AA_TEXT = 4.5

#: WCAG 2.2 SC 1.4.11, Non-text Contrast, Level AA: user-interface components
#: and graphical objects required to understand the content.
#: https://www.w3.org/TR/WCAG22/#non-text-contrast
AA_NON_TEXT = 3.0


#: Dichromacy simulation: the linear-sRGB transform for each of the three
#: dichromacies, from Brettel H, Vienot F, Mollon JD, "Computerized simulation
#: of color appearance for dichromats", J Opt Soc Am A 1997;14(10):2647-2655,
#: https://doi.org/10.1364/JOSAA.14.002647.
#:
#: **The algorithm.** Brettel projects a stimulus onto the reduced surface a
#: dichromat can see, which is two half-planes meeting at the neutral axis, so
#: each deficiency needs two matrices and a rule for which one applies. The
#: rule is the sign of the dot product with `plane_normal`; both matrices and
#: the normal are given here already composed into linear sRGB, so no explicit
#: trip through LMS is needed. The later Vienot F, Brettel H, Mollon JD,
#: "Digital video colourmaps for checking the legibility of displays by
#: dichromats", Color Res Appl 1999;24(4):243-252, collapses this to one matrix
#: per deficiency and is the more widely copied form; it is *not* used here,
#: because its simplification is inaccurate for tritanopia and this project
#: reports all three.
#:
#: **The coefficients** are the precomputed sRGB-space forms published by
#: libDaltonLens (public domain, https://github.com/DaltonLens/libDaltonLens),
#: which derives them from Brettel's construction over the Smith & Pokorny
#: (1975) cone fundamentals; the derivation is written out at
#: https://daltonlens.org/understanding-cvd-simulation/. They are a *composed*
#: form of the paper's algorithm rather than a second method, which is why they
#: can be cited to it - but they are also one implementation's arithmetic, so
#: `tests/unit/test_contrast_check.py` holds them to the properties the paper
#: itself states: a dichromat's confusion lines collapse, and the neutral axis
#: and the deficiency's own copunctal-free primaries are left alone.
#:
#: **What this is not.** A simulation of appearance for a normal observer, not
#: a measurement of what a dichromat perceives, and not a WCAG measure: SC
#: 1.4.11 is defined on the color the display actually emits. Ratios computed
#: on simulated output are this project's own bar, recorded as such in
#: `docs/INTERFACE.md` § "Where the chart goes beyond AA", and are used for
#: exactly two things - the trace floor below, and the pairwise matrix that
#: shows why line style rather than color has to separate these curves.
DICHROMACY_TRANSFORMS: dict[str, tuple[tuple[float, ...], tuple[float, ...], tuple[float, ...]]] = {
    "protanopia": (
        (0.14980, 1.19548, -0.34528, 0.10764, 0.84864, 0.04372, 0.00384, -0.00540, 1.00156),
        (0.14570, 1.16172, -0.30742, 0.10816, 0.85291, 0.03892, 0.00386, -0.00524, 1.00139),
        (0.00048, 0.00393, -0.00441),
    ),
    "deuteranopia": (
        (0.36477, 0.86381, -0.22858, 0.26294, 0.64245, 0.09462, -0.02006, 0.02728, 0.99278),
        (0.37298, 0.88166, -0.25464, 0.25954, 0.63506, 0.10540, -0.01980, 0.02784, 0.99196),
        (-0.00281, -0.00611, 0.00892),
    ),
    "tritanopia": (
        (1.01277, 0.13548, -0.14826, -0.01243, 0.86812, 0.14431, 0.07589, 0.80500, 0.11911),
        (0.93678, 0.18979, -0.12657, 0.06154, 0.81526, 0.12320, -0.37562, 1.12767, 0.24796),
        (0.03901, -0.02788, -0.01113),
    ),
}

#: The four ways every trace is measured: as displayed, and as simulated for
#: each dichromacy. Normal vision is named rather than implied so a report
#: column and a row of the table in `docs/INTERFACE.md` § "The six compartment
#: traces: what separates them" cannot come to mean different things.
VISION_MODELS: tuple[str, ...] = ("normal", *DICHROMACY_TRANSFORMS)

#: What every chart trace must clear against the panel in *all four* models.
#:
#: The number is SC 1.4.11's; extending it past normal vision is this project's
#: judgment and not the criterion's. The reason is that the criterion's purpose
#: - that a graphical object be findable against its background - is not served
#: by a trace measured only as emitted: `ALVEOLAR_COLOR` was 2.93:1 as
#: displayed and 2.61:1 simulated for protanopia, and `MUSCLE_COLOR` cleared
#: the bar as displayed at 3.19:1 and missed it at 2.98:1 simulated for
#: deuteranopia. The second of those was invisible to a checker that measured
#: normal vision alone, which is the whole argument for measuring all four
#: (PL-GVXP).
TRACE_FLOOR = AA_NON_TEXT

#: The palette name of the MAC-awake band's fill over the panel, which this
#: tool derives rather than reads (`palette_from_sources`). Inside the band each
#: trace is drawn against this colour, so SC 1.4.11's "against adjacent
#: color(s)" makes it a background every trace must clear `TRACE_FLOOR`
#: against, in all four models for the reason `TRACE_FLOOR` gives (PL-GT8W).
BAND_COMPOSITE = "MAC_AWAKE_BAND_COMPOSITE"

#: How a report names `BAND_COMPOSITE` to a reader.
BAND_COMPOSITE_NAME = "the MAC-awake band composite"

#: The preview region's fill over the panel, derived the same way. While a
#: control is dragged, each trace right of the run's reach is drawn over it.
PREVIEW_COMPOSITE = "PREVIEW_REGION_COMPOSITE"

#: The preview region's fill and the band's fill over the panel together,
#: where a dragged preview crosses the band. Both fills sit at one depth, so
#: either may be painted last, and this is the darker of the two orders.
BAND_AND_PREVIEW_COMPOSITE = "MAC_AWAKE_BAND_AND_PREVIEW_COMPOSITE"

#: The six chart traces, in the order `chart_frame.COMPARTMENT_TRACES` lists them.
TRACES: tuple[str, ...] = (
    "CIRCUIT_COLOR",
    "ALVEOLAR_COLOR",
    "MIXED_VENOUS_COLOR",
    "VESSEL_RICH_COLOR",
    "MUSCLE_COLOR",
    "FAT_COLOR",
)

#: The `criterion` of a requirement that no success criterion sets, which a
#: report prints as this project's own bar rather than as an SC number.
PROJECT_BAR = "project"


@dataclass(frozen=True)
class Requirement:
    """One pair that must hold, and the judgment behind holding it.

    The right model for text, which has one channel and no fallback: the
    string is drawn in `foreground` and there is nothing else to read it by.
    `EitherRequirement` is the model for an element carrying two.
    """

    foreground: str
    background: str
    minimum: float
    criterion: str
    why: str
    #: Whether the pair is measured in all four `VISION_MODELS` and held at the
    #: worst of them, rather than as displayed only. A mark that has no text
    #: beside it to fall back on, such as a chart line, is told apart by
    #: lightness alone under a dichromacy, which is the reason `TRACE_FLOOR`
    #: gives for measuring traces that way.
    every_model: bool = False

    @property
    def candidates(self) -> tuple[str, ...]:
        """The foregrounds measured against the background - here, the one."""
        return (self.foreground,)

    @property
    def label(self) -> str:
        """How the foreground side is named in a report line."""
        return self.foreground

    @property
    def key(self) -> tuple[str, str]:
        """This requirement's identity in `KNOWN_SHORTFALLS`."""
        return (self.foreground, self.background)


@dataclass(frozen=True)
class EitherRequirement:
    """Several candidate foregrounds against one background, best one held.

    For an element whose edge is carried by more than one channel, where
    perceiving *any* of them is enough to locate it. The header agent badge
    is the case this exists for: a rectangle filled in the agent's
    identification color and outlined 1px in the agent's own text color
    (`_apply_agent_color_scheme` writes the border, `_agent_header_badge` is
    the container it is set on), so a reader finds its shape by the fill or by
    the outline, and it is perceivable if either clears the minimum.

    **Measuring such an element one channel at a time is wrong in both
    directions.** Against the page, the sevoflurane fill is 1.27:1 and its
    border 10.70:1; for isoflurane and desflurane the fill clears the bar
    and the white border does not. Held to the fill alone, one of the three
    reads as a shortfall; held to the border alone, the other two do. All
    three badges have a perceivable boundary, and a checker reporting
    otherwise is the failure this module's own docstring names - output that
    looks authoritative and is not (PL-GNN1).

    **A disjunction over channels, and deliberately not a boolean language.**
    Two-channel redundancy is the case this interface has. Whether a channel
    is genuinely redundant is a judgment, written into `why` by a person,
    exactly as a single pair's surface is; this only takes the maximum of
    what it is told to measure. An arbitrary requirement grammar would move
    that judgment into the tool, which is the line the module does not cross.
    """

    foregrounds: tuple[str, ...]
    background: str
    minimum: float
    criterion: str
    why: str

    @property
    def candidates(self) -> tuple[str, ...]:
        """The foregrounds measured against the background, the best one taken."""
        return self.foregrounds

    @property
    def label(self) -> str:
        """How the foreground side is named in a report line."""
        return " or ".join(self.foregrounds)

    @property
    def key(self) -> tuple[str, str]:
        """This requirement's identity in `KNOWN_SHORTFALLS`."""
        return (self.label, self.background)


#: Either kind. Two types rather than one with an optional second foreground:
#: text has no second channel, and a model letting it declare one would invite
#: a fallback that is not on the screen.
AnyRequirement = Requirement | EitherRequirement


@dataclass(frozen=True)
class Exemption:
    """One use of a colour that SC 1.4.11 does not bind, and the ground it stands on.

    The criterion asks 3:1 only of a graphical object *required to understand
    the content*, and its Understanding document names the cases that are
    not: a graphic whose information text also carries ("labels and values on
    a chart"), one that is aesthetic, one whose information is available in
    another form, and a control boundary where visible content already
    identifies the control. Whether a use falls under one of those is a
    judgment, written here by a person; this file only checks that the names
    exist, that nothing also requires the colour on the same surface, and
    that the code the entry cites resolves.

    Not a `KNOWN_SHORTFALLS` entry, and the difference is the claim being
    made. A shortfall is a pair that *should* meet a minimum and does not; an
    exemption is a pair the minimum does not reach. `.claude/rules/ui-color.md`
    forbids the shortfall list being used to make a colour go green, and the
    same rule holds here: the bar for an entry is the criterion's own
    carve-out, read at source, never a failing ratio.
    """

    #: The surface the use is drawn on, read from the widget tree as a
    #: requirement's is.
    background: str
    #: What the colour is in this use - "the plot's ruling" - so the verdict
    #: line's count has a name behind each unit.
    drawn_as: str
    #: The criterion's own carve-out, in a few words.
    ground: str
    #: Where it is drawn, cited by symbol in backticks, and the judgment.
    why: str


#: The specification. Every entry names a pair that actually appears on screen
#: together and the reason it is held to that number. Adding a color to the
#: interface means adding it here.
#:
#: **The surface is read from the widget tree, never assumed.** The first
#: version of this table put the run-status text on `PANEL`; it is not there.
#: `SimulationView` paints its page `BACKGROUND` and places the transport row,
#: the notice banner and the disclaimer directly on it, so the run-status
#: word, the halted-run notice and the disclaimer all sit on `BACKGROUND`,
#: while the readouts, the setting controls, the sidebar panels and the
#: new-case confirmation set their own `PANEL` surface (`MetricPanel`,
#: `ParameterSlider`, `RunView`, `NewCaseDialog`). `BACKGROUND` is the darker
#: surface, so it is the binding one wherever a color appears on both - which
#: is what made `MUTED` a worse failure than the panel measurement showed
#: (PL-X0RG).
#:
#: `MUTED` is judged at the normal-text minimum rather than the large-text one
#: even where it is bold: WCAG's large-text exception starts at 18pt, or 14pt
#: bold (18.66px), and no size `app/theme.py` gives MUTED text reaches it.
#: Larger text, such as the 22px readout values, is held to the normal-text
#: minimum as well, so the exception is not claimed anywhere in this
#: interface.
#: What each compartment colour marks: its chart trace, and the fill of its
#: container and of the share bar under its label on the compartment schematic
#: (`SchematicCanvas`, PL-RNYV, PL-8PL4). A fill's edge against the empty part
#: of its container or bar is the PANEL pair.
_COMPARTMENT_MARK = (
    "a plotted compartment trace, the fill of its schematic container, "
    "and the fill of its share bar"
)

#: What each trace is against inside the MAC-awake band: the adjacent colour
#: there is the band's fill over the panel, which `BAND_COMPOSITE` names and
#: `palette_from_sources` derives from `MAC_AWAKE_BAND_FILL_OPACITY` (PL-GT8W).
_BAND_CROSSING = (
    "a plotted compartment trace where it crosses the MAC-awake band, measured against "
    f"{BAND_COMPOSITE_NAME}, the band's fill over the panel"
)

#: The same inside the preview region a drag shows (`_PreviewMarks`), alone and
#: where it overlaps the band (PL-GT8W).
_PREVIEW_CROSSING = (
    "a plotted compartment trace inside the preview region a drag shows, measured "
    "against the region's fill over the panel"
)
_BAND_AND_PREVIEW_CROSSING = (
    "a plotted compartment trace where the preview region a drag shows overlaps the "
    "MAC-awake band, measured against both fills over the panel"
)

REQUIREMENTS: tuple[AnyRequirement, ...] = (
    Requirement(
        "INK",
        "BACKGROUND",
        AA_TEXT,
        "1.4.3",
        "the readout heading line of each run, which `RunView` places on the "
        "page surface above its readout cards: the substance the run "
        "administers (`_compartment_substance_text`) and its delivered "
        "concentration (`_delivered_text`, PL-NWTM), and the View chooser's "
        "title under the pointer and while its menu is open, when the chooser "
        "is filled in BACKGROUND (`view_chooser_stylesheet`, PL-RBXL Q1). Also "
        "the current Workspace's tab label in bold, an inactive tab's label and "
        "the '+' under the pointer, and the 1px edge a tab carries with the "
        "keyboard focus (`workspace_tab_stylesheet`, `WorkspaceTab`, PL-QW1Z Q2). "
        "Also the ring that marks the keyboard focus on the page's scroll area "
        "and the control-change record's (`FocusRing`, PL-63FQ)",
    ),
    Requirement(
        "INK",
        "PANEL",
        AA_TEXT,
        "1.4.3",
        "every numeric readout and its unit (`MetricPanel` for the compartment "
        "grid, `ParameterSlider` for the four settings beside their sliders), "
        "each panel heading (`ParameterSlider` for a setting's name, "
        "`AccountingPanel` for a run's accounting panel, `RunView` for the "
        "control-change panel it builds for its run, "
        "`SimulationView` for the chart's and the wash-in section's), and every "
        "legend label beside a swatch (`TraceLegend` for the concentration "
        "chart's three rows, `WashInLegend` for the wash-in plot's), and the "
        "body of the notice an Area shows in place of a View it cannot draw "
        "(`AreaNotice`, PL-DB5G, PL-R1WQ), with the label and edge of the button "
        "it offers for a renamed View. Also the View chooser's title at rest on "
        "the Area header's PANEL surface (`ViewChooser`, `AreaFrame`, PL-RBXL, "
        "PL-MS34), the 1px edge it carries with the keyboard focus "
        "(`view_chooser_stylesheet`), and every entry of the menu it opens "
        "(`menu_stylesheet`). Also a pressed transport button, drawn in "
        "reverse with its PANEL label on an INK fill, the same pair "
        "(`transport_button_stylesheet`, PL-CXYV). Also the 'i' of the round "
        "button beside the agent selector, at rest and reversed while pressed "
        "(`note_button_stylesheet`, `NoteButton`, PL-029). Also the ring that marks "
        "the keyboard focus on a "
        "slider, a selector, a run button, the scroll area that holds a View "
        "or a chart's "
        "key, and a list in the Bookmarks View (`FocusRing`, PL-63FQ), a "
        "graphical object needing SC 1.4.11's 3:1, met by the text minimum "
        "here. Also the "
        "six compartment checkboxes that show and hide the chart's traces "
        "(`TraceLegend`), whose label is INK text while that trace is drawn and "
        "MUTED while it is hidden - `_on_toggled` is the one writer of that. "
        "Also the compartment schematic's heading, the run name over each "
        "schematic, each container's outline and its painted name, tension and "
        "amount (`CompartmentSchematicView`, `SchematicCanvas`, PL-RNYV). The "
        "outline is the edge that locates an empty container, a graphical "
        "object needing SC 1.4.11's 3:1, met by the text minimum here. "
        "The box is a user-interface component, so SC 1.4.11's 3:1 would "
        "suffice for it - the text minimum is met anyway, and is what the label "
        "needs. Deliberately not one of the six trace colours nor ACCENT: the "
        "legend row has already spent its colour budget on six compartments "
        "(.claude/rules/ui-color.md, judgment 3), so the control is drawn as "
        "furniture rather than competing with the swatch beside it (PL-CG7J). "
        "Also the title and the opening statement of the new-case confirmation "
        "(`NewCaseDialog`), whose surface is set to PANEL explicitly rather "
        "than left to the platform style, so that these three text colours "
        "stand on a background this table measures them against (PL-R3KB), and "
        "its outlined discard button - INK text inside a 1px INK border on "
        "PANEL, the border being a user-interface component that needs only SC "
        "1.4.11's 3:1 (PL-25KS). Also both dropdowns whose "
        "fill is set to PANEL explicitly for that same reason: the playback "
        "rate beside the transport controls (`_playback_rate_dropdown`), which "
        "names the rate the clock is advancing at, which docs/INTERFACE.md requires "
        "displayed, so it is read rather than merely operated (PL-SN2C); and "
        "the chart's time base (`TimeBaseSelector`), which names how much of "
        "the run is on screen and is read the same way. Also the labels of the "
        "three transport buttons while they are usable "
        "(`transport_button_stylesheet`, applied in `RunView`): they set no "
        "foreground until PL-DHBX and so took Qt's palette ButtonText role, which "
        "is the host appearance's value rather than this interface's - near-white "
        "under macOS Dark, which put Start, Pause and Reset to white-on-white "
        "while every surface around them stayed this light theme's. The pair is "
        "measured here only because the stylesheet writes it. Also everything "
        "drawn from palette Text on palette Base, which `declare_interface_colours` "
        "declares as this pair for the same reason: the instant and the height a "
        "reader types into the marks editor and the rows its two lists state "
        "(`MarkEditor`), and the tick of each compartment check box, whose "
        "*label* the legend declares and whose indicator it did not "
        "(`TraceLegend`). A palette rather than a stylesheet because an entry's "
        "fill, a spin box's stepper and a check box's indicator are painted from "
        "a role no stylesheet reaches, and styling them as one costs the native "
        "stepper and the drop-down arrow (PL-RKRY, PL-7W9N). Also the rows of the "
        "list a selector opens (`popup_stylesheet`), which a stylesheet on the "
        "selector had left resolving from the application palette - the host "
        "appearance's - however the selector itself was declared (PL-0NVN). Also "
        "whatever is left resolving from the application palette itself: the page's "
        "scroll bars, and any surface a widget added later declares nothing for. "
        "`declare_application_colours` writes this same role set on the "
        "application at startup, so what neither a stylesheet nor a widget palette "
        "reaches falls back to this interface rather than to the host appearance "
        "(PL-KRZW)",
    ),
    Requirement(
        "MUTED",
        "BACKGROUND",
        AA_TEXT,
        "1.4.3",
        "the run-status word while paused, beside the transport controls "
        "(`_status_text`, whose colour `show_presentation` writes for every run "
        "state), the 'Playback' caption beside the rate selector in that row "
        "(`build_transport_row`), and the interpretation line beside the "
        "readout heading (`_interpretation_text`, PL-2K1R), and the agent's 1 "
        "MAC stated at the end of that heading (`_one_mac_text`, PL-NWTM). "
        "Also the run's banner (`_notice_text`) when it reports no fault: a stop "
        "at the supported run length, and the banner that announces that stop "
        "before it arrives (PL-0889, PL-H2K2). Also the border of "
        "the playback-rate dropdown drawn beside them "
        "(`_playback_rate_dropdown`), which is a user-interface component "
        "and so needs only SC 1.4.11's 3:1 - met with room to spare by the text "
        "minimum this pair already carries (PL-SN2C), and the border of each "
        "usable transport button in the same row (`transport_button_stylesheet`), "
        "which is the edge that locates the control once its fill is PANEL "
        "rather than the platform's bevel (PL-DHBX), and the edge of the round "
        "'i' button after the agent selector in that row, which locates it the "
        "same way (`note_button_stylesheet`, PL-029). Also each inactive "
        "Workspace tab's label and the '+' at the strip's end "
        "(`workspace_tab_stylesheet`, `WorkspaceTab`, PL-QW1Z Q2), and the rule "
        "between the shipped tabs and the reader's own "
        "(`workspace_separator_stylesheet`), which is a graphical object "
        "needing SC 1.4.11's 3:1. It is the one mark of where the shipped tabs "
        "end, so it is drawn in MUTED rather than the GRIDLINE PL-QW1Z Q4 named "
        "(PL-2KXB)",
    ),
    Requirement(
        "MUTED",
        "PANEL",
        AA_TEXT,
        "1.4.3",
        "the compartment name and the smaller clinical gloss under it on each "
        "readout, and the MAC multiple under the value (`MetricPanel`), the "
        "chart's axis description (`time_axis_caption`; the wash-in chart's "
        "own went with the prose `PL-F9TQ` removed, having restated that "
        "chart's axis titles), the sub-headings and status lines the chart and "
        "its neighbours hold (`SimulationView` for the chart column's, "
        "`RunView` for the control-change panel's), the legend rows' captions "
        "and the label of a compartment whose trace is hidden (`TraceLegend`), "
        "and the agent-accounting detail lines (`_agent_accounting_detail_text`, "
        "`_agent_amounts_text`). The "
        "gloss is judged at the same 4.5:1 as the name above it: at 12px it "
        "is normal text by WCAG's definition, nowhere near the 18.66px the "
        "large-text exception starts at, and it is the same MUTED colour on "
        "the same PANEL surface, so it adds no pair to this table (PL-8M05). "
        "Also the line of the new-case confirmation saying what carries over "
        "into the new case (`NewCaseDialog`, PL-R3KB), the "
        "playback rate drawn under the simulated-time readout "
        "(`_playback_rate_text`), which shares the surface and the size of the "
        "MAC multiples beside it (PL-SN2C), and the border of the chart's "
        "time base selector (`TimeBaseSelector`), a user-interface component "
        "needing only SC 1.4.11's 3:1, and the edge of the View chooser's menu "
        "(`menu_stylesheet`), which bounds a PANEL menu drawn over a PANEL "
        "Area. Also the gloss under a setting's name "
        "in the controls row (`ParameterSlider`, PL-71CF), which is the "
        "readout gloss one panel row up: the same colour on the same surface "
        "at the same size, so it too adds no pair. Also the label of a "
        "transport button while it is *unavailable* "
        "(`transport_button_stylesheet`) - Start while the run is going, Pause "
        "while it is not. That is one of two authored disabled colours in this "
        "interface, and it is measured at the full 4.5:1 rather than under SC "
        "1.4.3's exemption for text in an inactive component: 5.00:1 here, so "
        "no exemption is claimed and none has to be (PL-DHBX). The other is an "
        "unavailable entry of a header menu (`menu_stylesheet`), such as a join "
        "the layout cannot make, which is drawn in MUTED on the menu's PANEL so "
        "that it reads as unavailable (PL-2KXB). Also the grip an Area's corner "
        "draws while the pointer is in the Area (`_CornerZone`), which is how a "
        "reader finds the corner drag and so needs SC 1.4.11's 3:1, met here "
        "(PL-30L5 Q1). The enabled "
        "label is INK on the same surface, and the 11.50:1 against this "
        "5.00:1 is what separates the two states; `_status_text` beside them "
        "says which in words. Also the placeholder in the marks editor's two "
        'name entries - the word "Optional" standing where a mark\'s name would '
        "be - which `declare_interface_colours` declares as palette PlaceholderText "
        "(`MarkEditor`). It is the role a half-fix makes worse rather than "
        "better: declaring a light fill and leaving this one the host's puts a "
        "near-white hint on PANEL, so the pair has to be declared with the fill "
        "(PL-RKRY). `declare_application_colours` writes the same role on the "
        "application, so a placeholder in a control added later starts from this "
        "pair rather than from the host appearance's (PL-KRZW). Also the "
        "compartment schematic's interpretation statement and scale caption, "
        "and the lines joining its containers, which are graphical objects "
        "needing SC 1.4.11's 3:1 (`CompartmentSchematicView`, "
        "`SchematicCanvas`, PL-RNYV). Also the edge that `InterfaceStyle` "
        "draws over Qt's Fusion style on an entry, a spin box and a check box "
        "(`_draw_field_edge`, `_draw_box_edge`), each a user-interface "
        "component needing SC 1.4.11's 3:1 against the panel (PL-NVT4). The "
        "same style's scroll bar handle is MUTED, or INK under the pointer, on "
        "a groove that Fusion derives from PANEL, which no constant names. "
        "`tests/integration/test_qt_style.py` measures that pair as drawn.",
    ),
    Requirement(
        "ACCENT_TEXT",
        "BACKGROUND",
        AA_TEXT,
        "1.4.3",
        "the run-status word while running (`_status_text`, set by `show_presentation`)",
    ),
    Requirement(
        "ACCENT_TEXT",
        "PANEL",
        AA_TEXT,
        "1.4.3",
        "the agent-accounting status word when conservation holds "
        "(`_agent_accounting_status_text`, in each `AccountingPanel`, written "
        "by `RunView.show_presentation`). Rendered at 20px bold, which is large text, "
        "so SC 1.4.3's 3:1 would suffice - the stricter bar is applied "
        "deliberately",
    ),
    Requirement(
        "ACCENT",
        "PANEL",
        AA_NON_TEXT,
        "1.4.11",
        "the active track of all four parameter sliders, which is how each "
        "control shows its current value (`_fresh_gas_flow_slider`, "
        "`_delivered_concentration_slider`, `_alveolar_ventilation_slider`, "
        "`_cardiac_output_slider`, each a `ParameterSlider` whose stylesheet "
        "paints the filled track in ACCENT on the PANEL surface the control "
        "sets)",
    ),
    Requirement(
        "PRIMARY",
        "BACKGROUND",
        AA_NON_TEXT,
        "1.4.11",
        "the line an Area border draws under the pointer (`_AreaHandle`, whose "
        "`paintEvent` fills a centred line in PRIMARY across the gap, and "
        "`_relight`, which lights every border on the same joined line). The "
        "gap between two Areas paints nothing of its own, so the line sits on "
        "the page's BACKGROUND. It is how a reader sees which line a drag will "
        "move before pressing, so it identifies a component's state (PL-RQT1 "
        "Q2, PL-W9P6). Also the 2px line under the current Workspace's tab, "
        "which marks which tab is current beside the bold label "
        "(`workspace_tab_stylesheet`, PL-QW1Z Q2)",
    ),
    Requirement(
        "WARNING",
        "BACKGROUND",
        AA_NON_TEXT,
        "1.4.11",
        "the line an Area border draws while a drag of it is stopped at an "
        "Area's least size (`_AreaHandle`, whose `paintEvent` fills the line "
        "in WARNING when `_relight` marks it). It sits in the gap between two "
        "Areas, on the page's BACKGROUND, and tells the reader the border will "
        "go no further (PL-RQT1 Q3)",
    ),
    Requirement(
        "WARNING",
        "BACKGROUND",
        AA_TEXT,
        "1.4.3",
        "the run's banner when a run fails or a setting is refused (`_notice_text`, "
        "a `NoticeLabel` written by `show_presentation`), the run-status word "
        "after a failure (`_status_text`), and "
        "the educational-use disclaimer, which `SimulationView` places at the "
        "foot of the page. Also why a Workspace name typed into a tab was "
        "not taken, beside the tabs (`WorkspaceTabs`, PL-2KXB)",
    ),
    Requirement(
        "WARNING",
        "PANEL",
        AA_TEXT,
        "1.4.3",
        "the agent-accounting status word when validation fails "
        "(`_agent_accounting_status_text`, in each `AccountingPanel`), the "
        "notice naming a compartment trace that is above the top of the chart "
        "(the off-scale lines each `ConcentrationView` writes), the lines naming "
        "a schematic container above the scale and the bar marking that "
        "container's top (`CompartmentSchematicView`, `SchematicCanvas`, "
        "PL-RNYV), the line the canvas paints in place of its containers while "
        "any of them is cut off (`SchematicCanvas`, PL-GWTR), the line of the new-case "
        "confirmation stating what a switch would discard (`NewCaseDialog`, "
        "PL-R3KB), and the title of the notice an Area shows in place of a "
        "View it cannot draw (`AreaNotice`, PL-DB5G, PL-R1WQ). Also the line a "
        "corner drag draws where a split would leave a part too small for its "
        "header, and the outline around an Area a corner drag cannot join, "
        "both drawn over the Area's PANEL (`_LayoutOverlay`, PL-30L5 Q2). They "
        "need only SC 1.4.11's 3:1 and meet the text minimum here",
    ),
    Requirement(
        "PRIMARY",
        "PANEL",
        AA_NON_TEXT,
        "1.4.11",
        "the line a corner drag draws across an Area where a split will fall, "
        "and the outline around the Area a join will make (`_LayoutOverlay`, "
        "PL-30L5 Q2). Both are drawn over the Areas' PANEL, and both are how a "
        "reader sees what releasing the drag will do before it is done. The "
        "MUTED tint over the Area that would close only marks which of the two "
        "goes, and the outline carries the preview without it",
    ),
    Requirement(
        "PANEL",
        "PRIMARY",
        AA_TEXT,
        "1.4.3",
        "the label of the new-case confirmation's keep button, PANEL text on a "
        "PRIMARY fill (`NewCaseDialog`): the one filled button in the "
        "interface, filled so that the safe action reads as the default and "
        "filled-versus-outlined is a second channel beside its trailing "
        "position. The text is at the application default size, so the "
        "normal-text minimum applies; 6.02:1 when declared (PL-25KS). Also the "
        "selected row of either list in the marks editor and of the list a "
        "selector opens, declared as palette HighlightedText on Highlight by "
        "`declare_interface_colours` and as `selection-color` on "
        "`selection-background-color` by `popup_stylesheet`, and the entry under "
        "the pointer or the keyboard in the View chooser's menu "
        "(`menu_stylesheet`, PL-RBXL Q2). The selection is "
        'what "Remove selected" acts on, so which row is selected is a claim a '
        "reader acts on rather than decoration (PL-RKRY, PL-0NVN). "
        "`declare_application_colours` writes the pair on the application too, so a "
        "list added later is selected in it from the start (PL-KRZW)",
    ),
    Requirement(
        "sevoflurane.foreground",
        "sevoflurane.fill",
        AA_TEXT,
        "1.4.3",
        "the agent name over its ISO 5360 identification color, in all three "
        "places it is drawn: the header badge's subtitle (`_subtitle_text`), "
        "the selector while the run is stopped or paused (`_agent_dropdown`) "
        "with the ring it draws inside its edge in the same colour while it has "
        "the keyboard focus (`FocusRing`, PL-63FQ), "
        "and the static chip that stands in the selector's place while it is "
        "going (`_running_agent_display`, whose name and lock caption are "
        "`_running_agent_text` and `_running_agent_lock_text`). All three are "
        "written by `_apply_agent_color_scheme`. The chip is why this entry "
        "still describes what is on screen during a run: the selector used to "
        "be merely disabled while running, and Flet/Material painted a disabled "
        "label in the theme's disabled-content grey - a colour app/theme.py "
        "never declares, so this tool could not reach it and reported a "
        "passing ratio for a pair that had stopped being rendered. Nothing "
        "carrying agent identity is disabled now, which is what makes the "
        "measured pair and the rendered pair the same again (PL-61WW)",
    ),
    Requirement(
        "isoflurane.foreground",
        "isoflurane.fill",
        AA_TEXT,
        "1.4.3",
        "the agent name over its ISO 5360 identification color, in all three "
        "places it is drawn: the header badge's subtitle (`_subtitle_text`), "
        "the selector while the run is stopped or paused (`_agent_dropdown`) "
        "with the ring it draws inside its edge in the same colour while it has "
        "the keyboard focus (`FocusRing`, PL-63FQ), "
        "and the static chip that stands in the selector's place while it is "
        "going (`_running_agent_display`, whose name and lock caption are "
        "`_running_agent_text` and `_running_agent_lock_text`). All three are "
        "written by `_apply_agent_color_scheme`. The chip is why this entry "
        "still describes what is on screen during a run: the selector used to "
        "be merely disabled while running, and Flet/Material painted a disabled "
        "label in the theme's disabled-content grey - a colour app/theme.py "
        "never declares, so this tool could not reach it and reported a "
        "passing ratio for a pair that had stopped being rendered. Nothing "
        "carrying agent identity is disabled now, which is what makes the "
        "measured pair and the rendered pair the same again (PL-61WW)",
    ),
    Requirement(
        "desflurane.foreground",
        "desflurane.fill",
        AA_TEXT,
        "1.4.3",
        "the agent name over its ISO 5360 identification color, in all three "
        "places it is drawn: the header badge's subtitle (`_subtitle_text`), "
        "the selector while the run is stopped or paused (`_agent_dropdown`) "
        "with the ring it draws inside its edge in the same colour while it has "
        "the keyboard focus (`FocusRing`, PL-63FQ), "
        "and the static chip that stands in the selector's place while it is "
        "going (`_running_agent_display`, whose name and lock caption are "
        "`_running_agent_text` and `_running_agent_lock_text`). All three are "
        "written by `_apply_agent_color_scheme`. The chip is why this entry "
        "still describes what is on screen during a run: the selector used to "
        "be merely disabled while running, and Flet/Material painted a disabled "
        "label in the theme's disabled-content grey - a colour app/theme.py "
        "never declares, so this tool could not reach it and reported a "
        "passing ratio for a pair that had stopped being rendered. Nothing "
        "carrying agent identity is disabled now, which is what makes the "
        "measured pair and the rendered pair the same again (PL-61WW)",
    ),
    EitherRequirement(
        ("sevoflurane.fill", "sevoflurane.foreground"),
        "BACKGROUND",
        AA_NON_TEXT,
        "1.4.11",
        "the identification swatch in the header, read as a shape - by its "
        "fill or by its border, whichever carries the edge. "
        "`_apply_agent_color_scheme` outlines the badge 1px in the agent's own "
        "text colour and `_agent_header_badge` is the container both are set "
        "on, so either "
        "channel locating the badge satisfies SC 1.4.11. This one is carried "
        "by its border: ISO 5360 yellow is far too light to hold an edge "
        "against the page, which is why the badge is outlined at all",
    ),
    EitherRequirement(
        ("isoflurane.fill", "isoflurane.foreground"),
        "BACKGROUND",
        AA_NON_TEXT,
        "1.4.11",
        "the identification swatch in the header, read as a shape - by its "
        "fill or by its border, whichever carries the edge. Carried by its "
        "fill: the border is white, which is near-invisible against the page, "
        "so the ISO 5360 purple is the channel a reader finds this badge by",
    ),
    EitherRequirement(
        ("desflurane.fill", "desflurane.foreground"),
        "BACKGROUND",
        AA_NON_TEXT,
        "1.4.11",
        "the identification swatch in the header, read as a shape - by its "
        "fill or by its border, whichever carries the edge. Carried by its "
        "fill, for the same reason as isoflurane above: the white border "
        "disappears into the page and the ISO 5360 blue is what remains",
    ),
    Requirement("CIRCUIT_COLOR", "PANEL", AA_NON_TEXT, "1.4.11", _COMPARTMENT_MARK),
    Requirement("ALVEOLAR_COLOR", "PANEL", AA_NON_TEXT, "1.4.11", _COMPARTMENT_MARK),
    Requirement("MIXED_VENOUS_COLOR", "PANEL", AA_NON_TEXT, "1.4.11", _COMPARTMENT_MARK),
    Requirement("VESSEL_RICH_COLOR", "PANEL", AA_NON_TEXT, "1.4.11", _COMPARTMENT_MARK),
    Requirement("MUSCLE_COLOR", "PANEL", AA_NON_TEXT, "1.4.11", _COMPARTMENT_MARK),
    Requirement("FAT_COLOR", "PANEL", AA_NON_TEXT, "1.4.11", _COMPARTMENT_MARK),
    *(
        Requirement(trace, fill, AA_NON_TEXT, "1.4.11", why, every_model=True)
        for fill, why in (
            (BAND_COMPOSITE, _BAND_CROSSING),
            (PREVIEW_COMPOSITE, _PREVIEW_CROSSING),
            (BAND_AND_PREVIEW_COMPOSITE, _BAND_AND_PREVIEW_CROSSING),
        )
        for trace in TRACES
    ),
    Requirement(
        "MAC_AWAKE_BAND_COLOR",
        "PANEL",
        AA_NON_TEXT,
        "1.4.11",
        "the MAC-awake reference band on the chart, and its legend swatch. The "
        "pair measured is the band's *boundary*: a 1.5px stroke on the upper "
        "edge and the fill's own cut-off on the lower, both this color at full "
        "opacity, which is what a reader has to perceive to know where the band "
        "is. The fill between them is this color at "
        "MAC_AWAKE_BAND_FILL_OPACITY and is decoration - it is deliberately "
        "light enough for six traces to stay legible across it, which a fill "
        "meeting 3:1 in its own right would not be. That is a fill judged by "
        "SC 1.4.11's own carve-out for a graphical object whose meaning another "
        "part carries, not a shortfall: no entry belongs in KNOWN_SHORTFALLS "
        "for it (PL-F52R)",
    ),
    Requirement(
        "ONE_MAC_LINE_COLOR",
        "PANEL",
        AA_NON_TEXT,
        "1.4.11",
        "the 1 MAC reference line on the chart, and its legend swatch. Held to "
        "the graphical-object minimum rather than to the 4.5:1 the same color "
        "meets as MUTED text elsewhere: this instance is a ruled line, not a "
        "string. It is deliberately quieter than MAC_AWAKE_BAND_COLOR - the two "
        "traces have converged by the time a run reaches 1 MAC and have not at "
        "MAC-awake, so the band is the trace-critical mark of the two (PL-F52R)",
    ),
    Requirement(
        "ONE_MAC_LINE_COLOR",
        "PANEL",
        AA_TEXT,
        "1.4.3",
        "the 1 MAC line's name, drawn on the chart just above the line's left end "
        "(`ConcentrationChart`, PL-02Z0). It is text, so it is held to the "
        "normal-text minimum, not to the 3:1 that the line itself needs",
    ),
    Requirement(
        "FAT_COLOR",
        "ONE_MAC_LINE_COLOR",
        1.5,
        PROJECT_BAR,
        "the 1 MAC reference line told apart from the fat trace by lightness as "
        "well as by its dash. Both are dashed lines, and after a long case the fat "
        "trace is nearly flat, which is the look `ONE_MAC_LINE_COLOR`'s comment "
        "gives a reference. No success criterion asks two lines to contrast with "
        "each other. The minimum is set above the 1.48 that six traces cannot all "
        "exceed against each other, so the reference is more distinct from fat "
        "than any two traces can be made (PL-6W49)",
        every_model=True,
    ),
    Requirement(
        "FAT_COLOR",
        "MAC_AWAKE_BAND_COLOR",
        1.5,
        PROJECT_BAR,
        "the MAC-awake band's edges told apart from the fat trace by lightness, "
        "for the reason the 1 MAC line is. After a long case the nearly flat fat "
        "trace lies near the band, a third of the way to 1 MAC, and the edges are "
        "flat lines too (PL-6W49)",
        every_model=True,
    ),
)


class Shortfall(NamedTuple):
    """One `KNOWN_SHORTFALLS` entry: who closes the gap, and how wide it is.

    A literal call rather than a dataclass built elsewhere, because `--base`
    reads the base's copy of this file with `ast` and never imports it.
    """

    #: The item that closes the shortfall.
    item: str
    #: The ratio the entry excuses, as the report prints it (`DISPLAY_DECIMALS`).
    ratio: float


#: Declared pairs that do not meet their minimum today, each against the item
#: that closes it. Not a suppression list: an entry here that starts passing is
#: reported as an error, so a fix cannot leave its excuse behind, and so is one
#: whose key names no declared requirement, so a rename or a deletion cannot
#: either (PL-KNHX). Under `--base`, an entry added in the change that
#: introduces or alters a colour of its pair fails too, so the list grows only
#: for a colour that change leaves alone (PL-VJFQ).
#:
#: Each entry is a `Shortfall`: the item that closes it and the ratio it
#: excuses, which must be the ratio the pair measures. Under `--base`, a pair
#: measuring below the ratio the base's entry recorded fails, so an entry
#: cannot go on excusing a pair that a change has made worse (PL-L1NX).
#:
#: **Empty since 2026-09-16, and that is the state to keep it in.** `ACCENT` was
#: listed twice with the same measured value and two different owners - the
#: alveolar trace and the slider track, two on-screen elements sharing one
#: constant, which was itself the defect each item described. `PL-GVXP` ended
#: the sharing by giving the trace `ALVEOLAR_COLOR` of its own and clearing it;
#: `PL-W8DQ` then darkened `ACCENT` from `#18A999` to `#17A192`, taking the
#: slider track from 2.93:1 to 3.21:1 and clearing the last entry. Every
#: declared pair meets its minimum today.
#:
#: An empty dict is not a reason to delete the mechanism. A shortfall that is
#: found, owned and visible is the thing this replaced a comment-nobody-checks
#: with, and the next one wants somewhere to go that is not a silent failure.
KNOWN_SHORTFALLS: dict[tuple[str, str], Shortfall] = {}

#: Uses of a colour that SC 1.4.11 does not bind, keyed by the constant: each
#: use names the surface it is drawn on, the criterion's ground in a few words
#: and the code that draws it, cited by symbol as a `why` is and resolved the
#: same way. Counted into the verdict line, so `make check` says how many uses
#: stand on a recorded judgment rather than on a measurement.
#:
#: **Two things keep the table honest, both hard errors.** An exempt name the
#: palette does not hold - a rename or a deletion leaves the entry excusing
#: nothing, exactly as it would a shortfall's. And a colour that is also a
#: `REQUIREMENTS` foreground on the same surface, since a colour cannot be
#: required and exempt at once: the two tables answer one question about one
#: pair and must not disagree.
#:
#: **`GRIDLINE` is recorded as exempt in every thing it draws, and not
#: darkened** (project owner, 2026-09-27, ratified, over darkening the grey to
#: 3:1; PL-HKTB). It measures 1.31:1 on `PANEL`, far under the 3:1 a graphical
#: object needs, and until this table it carried no requirement and no record
#: `make check` could report - the question had been argued in `app/theme.py`'s
#: comment, which also misread the criterion's line-graph example as exempting
#: gridlines outright. Each use falls under a carve-out the
#: criterion states in its own words, given per use below. Darkening was
#: refused on the chart's hierarchy rather than on the criterion: a ruling at
#: 3:1 would be 87% as dark as the lightest trace (`MUSCLE_COLOR`, 3.43:1), so
#: furniture would weigh as much as data, and the order the chart rests on -
#: ruling at 1.31:1, under `MUTED` reference lines at 5.00:1, under traces at
#: 3.43-7.57:1, with widths 1 / 1.5 / 2-3 px carrying the same order - would
#: collapse at its bottom rung. 1.31:1 is where charting practice puts a ruling
#: deliberately: ggplot2's `theme_bw`
#: rules its panel at grey92, 1.19:1 on white, and Matplotlib's default
#: `grid.color` is `#b0b0b0`, 2.17:1, the darker of the two and still under 3:1
#: (both read at source on 2026-09-27; the item names the files). A little
#: darker without claiming 3:1 was refused as a change with no bar behind it,
#: which is the state this record exists to end.
EXEMPT: dict[str, tuple[Exemption, ...]] = {
    "GRIDLINE": (
        Exemption(
            "PANEL",
            "the plot's ruling",
            "text conveys the same information - the labels and values on a chart",
            "one line per labelled tick on each axis, drawn under every trace "
            "(`_GridLines`, at `_Z_GRIDLINE`) from the same tick lists the axes are "
            "labelled from, so the ruling and the labelling are one scale (PL-Q4VH). "
            "The Understanding document's line-graph example counts such 'background "
            "lines for the values' as graphical objects and asks 3:1 of them, and in "
            "that example the rulings are how a value is perceived at all; this chart "
            "gives a reader three other carriers. Every ruling stands at a tick the "
            "axis labels in `MUTED` text at 5.00:1, the readouts state every "
            "compartment's current value as text (`MetricPanel`), and the hover states "
            "the exact value at any drawn point (`_hover_items`, PL-YVHK). The "
            "criterion's own test for an object under 3:1 - assume that area is "
            "invisible; is the graphic still understandable? - is passed: with the "
            "rulings gone the chart is six labelled traces against two labelled axes, "
            "which is where a reader takes a value from, and the ruling only speeds "
            "the carry across",
        ),
        Exemption(
            "PANEL",
            "the three axis lines",
            "text conveys the same information - the tick labels carry the scale",
            "the left, bottom and right axis lines of each plot (`_plot`), drawn in "
            "the same grey as the ruling they frame. The scale is the tick labels', in "
            "`MUTED` text at 5.00:1, so the frame is the ruling's case again: with the "
            "lines invisible the axes are still read from their labels",
        ),
        Exemption(
            "PANEL",
            "the rule under each Area's header",
            "not required for understanding - the header's controls carry the boundary",
            "the 1px rule `AreaFrame` draws between an Area's header and its View "
            "(PL-MS34 Q3, which called it decorative). The header holds the View "
            "chooser, whose title is INK text, and the View under it opens with its "
            "own heading or panel, so the boundary the rule marks is carried by text "
            "on both sides and the criterion's own test is passed with the rule "
            "invisible. Joined the table with PL-50PZ, which built the header",
        ),
        Exemption(
            "PANEL",
            "the slider's unfilled groove",
            "a control with visible content needs no boundary of its hit area",
            "the unfilled track of each `ParameterSlider` (`slider_stylesheet`). The "
            "criterion's Boundaries paragraph says in terms that a border or other "
            "indication of a control's hit area is not required where visible content "
            "identifies the control, and this one has two: the handle, a `PANEL` disc "
            "edged 1px in `MUTED` at 5.00:1, and the filled track in `ACCENT` at "
            "3.21:1, which is how the control shows where its value sits and is "
            "measured above as a requirement. The groove is the edge of the unfilled "
            "remainder and identifies nothing the other two do not",
        ),
    )
}


def relative_luminance(hex_color: str) -> float:
    """Relative luminance of an sRGB color, per WCAG 2.2.

    Args:
        hex_color: Six-digit sRGB hex, with or without a leading `#`.

    Returns:
        Relative luminance in [0, 1].
    """
    digits = hex_color.lstrip("#")
    if len(digits) != 6:
        raise ValueError(f"expected a six-digit sRGB hex color, got {hex_color!r}")
    channels = [int(digits[index : index + 2], 16) / 255 for index in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast_ratio(first: str, second: str) -> float:
    """Contrast ratio between two sRGB colors, per WCAG 2.2.

    Args:
        first: Six-digit sRGB hex.
        second: Six-digit sRGB hex.

    Returns:
        A ratio in [1, 21]; order-independent.
    """
    a, b = relative_luminance(first), relative_luminance(second)
    lighter, darker = max(a, b), min(a, b)
    return (lighter + 0.05) / (darker + 0.05)


def simulate_dichromacy(hex_color: str, model: str) -> str:
    """The color a `model` dichromat's reduced gamut renders this one as.

    Brettel 1997's projection, applied in linear sRGB with the composed
    matrices in `DICHROMACY_TRANSFORMS`. Which of the deficiency's two
    half-planes a stimulus projects onto is decided by the sign of its dot
    product with that deficiency's separation-plane normal - the paper's own
    construction, since the reduced surface is two planes meeting at the
    neutral axis rather than one.

    Args:
        hex_color: Six-digit sRGB hex, with or without a leading `#`.
        model: A key of `DICHROMACY_TRANSFORMS`.

    Returns:
        Six-digit sRGB hex, upper case and `#`-prefixed. Out-of-gamut results
        are clamped per channel, which is what the projection can produce for
        saturated inputs and what every published implementation does.

    Raises:
        ValueError: If `hex_color` is not six hex digits, or `model` is not
            one of the three simulated dichromacies.
    """
    if model not in DICHROMACY_TRANSFORMS:
        raise ValueError(f"expected one of {sorted(DICHROMACY_TRANSFORMS)}, got {model!r}")
    digits = hex_color.lstrip("#")
    if len(digits) != 6:
        raise ValueError(f"expected a six-digit sRGB hex color, got {hex_color!r}")
    channels = [int(digits[index : index + 2], 16) / 255 for index in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]

    plane_one, plane_two, normal = DICHROMACY_TRANSFORMS[model]
    matrix = (
        plane_one if sum(v * n for v, n in zip(linear, normal, strict=True)) >= 0 else plane_two
    )
    projected = [
        sum(matrix[3 * row + column] * linear[column] for column in range(3)) for row in range(3)
    ]

    encoded = []
    for value in projected:
        clamped = min(1.0, max(0.0, value))
        srgb = clamped * 12.92 if clamped <= 0.0031308 else 1.055 * clamped ** (1 / 2.4) - 0.055
        encoded.append(round(srgb * 255))
    return "#" + "".join(f"{channel:02X}" for channel in encoded)


def as_seen(hex_color: str, model: str) -> str:
    """This color as `model` renders it, where `"normal"` renders it unchanged.

    The one place the four vision models are treated uniformly, so a caller
    iterating `VISION_MODELS` needs no special case for the model that is not
    a simulation.

    Args:
        hex_color: Six-digit sRGB hex, with or without a leading `#`.
        model: A member of `VISION_MODELS`.

    Returns:
        Six-digit sRGB hex.

    Raises:
        ValueError: If `model` is not one of `VISION_MODELS`.
    """
    if model == "normal":
        return hex_color
    return simulate_dichromacy(hex_color, model)


def separation_ceiling(count: int) -> float:
    """The largest ratio every adjacent pair of `count` traces can share.

    Ratios compose along the luminance axis, and the axis is bounded: black to
    white is 21:1 in total. Sorting `count` traces by luminance, the smallest
    adjacent gap is largest when the gaps are equal, so no arrangement can give
    every pair more than the `count - 1`-th root of 21. At six traces that is
    about 1.84 - well under SC 1.4.11's 3:1 - which is why luminance alone
    cannot carry this chart and a second, non-color channel is a requirement
    rather than an embellishment. Individual non-adjacent pairs exceed it; the
    bound is on the worst pair, which is the one that decides legibility.
    """
    if count < 2:
        raise ValueError("a separation ceiling needs at least two traces")
    return float(21.0 ** (1.0 / (count - 1)))


def separation_ceiling_above_floor(count: int, floor: float) -> float:
    """The same bound, once every trace must also clear `floor` on the panel.

    The bound above spends the whole black-to-white axis; a trace cannot. Being
    legible against a white panel at `floor`:1 caps its luminance, which
    shortens the axis the `count` traces have to spread along and lowers the
    bound with it. At six traces and SC 1.4.11's 3:1 the ceiling falls from
    1.84 to about 1.48 - so the gap between what luminance can deliver and the
    3:1 that would make color sufficient is wider than the unconstrained figure
    suggests, not narrower.

    Args:
        count: How many traces share the axis.
        floor: The contrast each must hold against the white panel.

    Returns:
        The largest ratio every adjacent pair can share.

    Raises:
        ValueError: If `count` is below two, or `floor` is below 1 - a
            contrast ratio's own minimum, and below it the cap is not a
            luminance any color has.
    """
    if count < 2:
        raise ValueError("a separation ceiling needs at least two traces")
    if floor < 1.0:
        raise ValueError(f"a contrast floor cannot be below 1:1, got {floor}")
    # The lightest admissible trace, from the panel's own luminance of 1.0.
    brightest = 1.05 / floor - 0.05
    return float(((brightest + 0.05) / 0.05) ** (1.0 / (count - 1)))


def _string_value(node: ast.expr, known: dict[str, str]) -> str | None:
    """Resolve a literal string, a reference to an already-known constant, or a `+` of them.

    The `+` because a color built from parts, `"#D9E2" + "EC"`, is the color
    Python builds, and is measured and placed as one (PL-PXT7).
    """
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.Name):
        return known.get(node.id)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _string_value(node.left, known), _string_value(node.right, known)
        if left is not None and right is not None:
            return left + right
    return None


def _string_text(node: ast.expr) -> tuple[str, tuple[ast.expr, ...]] | None:
    """The text a string expression spells out, and the nodes that spell it.

    A string literal; an f-string, each replacement field standing as
    `UNSPELLED`; or a `+` joining either to anything, a side that is no string
    standing as `UNSPELLED`. The `+` is how a stylesheet split across two
    literals still holds `:disabled` (PL-QY94) and a color split across two
    still holds `#D9E2EC` (PL-PXT7); adjacent literals and the pieces of one
    f-string need nothing here, since `ast` hands them over joined. `None`
    where the expression holds no string text at all.

    The nodes are the literals and joins read, and not a replacement field or
    a side that is no string, which the caller still walks: a string inside
    one is a string of its own.
    """
    if isinstance(node, ast.Constant):
        return (node.value, (node,)) if isinstance(node.value, str) else None
    if isinstance(node, ast.JoinedStr):
        pieces: list[str] = []
        literals: list[ast.expr] = []
        for part in node.values:
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                pieces.append(part.value)
                literals.append(part)
            else:
                pieces.append(UNSPELLED)
        return "".join(pieces), (node, *literals)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _string_text(node.left), _string_text(node.right)
        if left is None and right is None:
            return None
        text = (UNSPELLED if left is None else left[0]) + (UNSPELLED if right is None else right[0])
        return text, (
            node,
            *(() if left is None else left[1]),
            *(() if right is None else right[1]),
        )
    return None


def _string_sites(tree: ast.AST) -> Iterator[tuple[str, ast.expr, str]]:
    """Each string a module builds, read whole, with the name holding it and its text.

    A string read as part of a `+` is not read again on its own, so a color or
    a rule is reported once, at the expression's first line. A string standing
    as a statement - a docstring, or one written as a comment - is thrown away
    where it stands, so no stylesheet or color can be in it, and it is passed
    over (PL-QY94).
    """
    read: set[int] = set()
    for holder, node in _named_holders(tree):
        if id(node) in read:
            continue
        if isinstance(node, ast.Expr) and (discarded := _string_text(node.value)) is not None:
            read.update(id(part) for part in discarded[1])
        elif isinstance(node, ast.expr) and (spelled := _string_text(node)) is not None:
            read.update(id(part) for part in spelled[1])
            yield holder, node, spelled[0]


def _collect_agent_schemes(node: ast.expr, known: dict[str, str]) -> dict[str, str]:
    """Pull `<agent>.fill` and `<agent>.foreground` out of the scheme table."""
    found: dict[str, str] = {}
    if not isinstance(node, ast.Dict):
        return found
    for key, value in zip(node.keys, node.values, strict=True):
        if not (isinstance(key, ast.Constant) and isinstance(key.value, str)):
            continue
        if not isinstance(value, ast.Call):
            continue
        for keyword in value.keywords:
            if keyword.arg not in ("fill", "foreground"):
                continue
            resolved = _string_value(keyword.value, known)
            if resolved is not None:
                found[f"{key.value}.{keyword.arg}"] = resolved
    return found


def app_modules(root: Path) -> tuple[Path, ...]:
    """Every module under `APP`, relative to `root`, the theme first.

    The theme first because `_string_value` resolves a name against what has
    already been read, so `STRAY = INK` in another module is a color only once
    `INK` is known; the rest in path order, so a report reads the same way
    twice. Recursive, so a subpackage the port adds is read rather than
    skipped. Two named paths until PL-BXB2, which is how a color in a third
    module was measured by nothing. Read from `tracked_files`, so it is the
    modules the repository holds and not an untracked scratch file (`PL-9NZ3`).

    Raises:
        FileNotFoundError: The theme is not in the tree. Every color lives
            there (PL-2CS8), so a tree without it has nothing to measure and
            saying so beats reporting every requirement as missing.
    """
    return _theme_first(path.relative_to(root) for path in tracked_under(root, APP, ".py"))


def _theme_first(modules: Iterable[Path]) -> tuple[Path, ...]:
    """`app_modules`'s order, for a tree on disk or one read at a base."""
    ordered = sorted(modules)
    if THEME not in ordered:
        raise FileNotFoundError(
            f"{THEME.as_posix()} is not in the tree; every color is declared there "
            "(PL-2CS8), so there is nothing to measure without it"
        )
    return (THEME, *(module for module in ordered if module != THEME))


def read_palette(root: Path) -> dict[str, str]:
    """Extract every named color from every module under `app/`.

    PL-2CS8 moved every color into `app/theme.py`, and
    `check_colors_live_in_the_theme` below is what holds them there. This still
    reads every module, deliberately: narrowing it to the theme would make a
    color added anywhere else invisible here, which is the exact failure that
    item existed to fix - `"#D9E2EC"` sat unmeasured at five view sites while
    the file it was in reported as checked. Enforce the convention, and keep
    measuring what the convention is meant to prevent.

    Read with `ast` rather than imported: the interface imports PySide6, which
    a standard-library-only tool running in a bare checkout does not have.

    Args:
        root: Repository root.

    Returns:
        Color name to six-digit sRGB hex. Agent entries are keyed
        `<agent>.fill` and `<agent>.foreground`.
    """
    return palette_from_sources(
        (relative, (root / relative).read_text(encoding="utf-8")) for relative in app_modules(root)
    )


def palette_from_sources(sources: Iterable[tuple[Path, str]]) -> dict[str, str]:
    """`read_palette`'s extraction over source text, so a base read with git shares it.

    Args:
        sources: Each module's path and text, in `app_modules`'s order.

    Returns:
        Color name to six-digit sRGB hex, as `read_palette` returns it.
    """
    palette: dict[str, str] = {}
    opacities: dict[str, float | None] = {
        "MAC_AWAKE_BAND_FILL_OPACITY": None,
        "PREVIEW_REGION_FILL_OPACITY": None,
    }
    for relative, source in sources:
        tree = ast.parse(source, filename=relative.as_posix())
        for statement in tree.body:
            targets: list[ast.expr] = []
            value: ast.expr | None = None
            if isinstance(statement, ast.Assign):
                targets, value = list(statement.targets), statement.value
            elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
                targets, value = [statement.target], statement.value
            if value is None:
                continue
            for target in targets:
                if not isinstance(target, ast.Name):
                    continue
                if target.id == "AGENT_COLOR_SCHEMES":
                    palette.update(_collect_agent_schemes(value, palette))
                    continue
                if (
                    target.id in opacities
                    and isinstance(value, ast.Constant)
                    and isinstance(value.value, float)
                ):
                    opacities[target.id] = value.value
                    continue
                resolved = _string_value(value, palette)
                if resolved is not None and HEX_VALUE_RE.fullmatch(resolved):
                    palette[target.id] = resolved
    panel = palette.get("PANEL")
    band = palette.get("MAC_AWAKE_BAND_COLOR")
    band_opacity = opacities["MAC_AWAKE_BAND_FILL_OPACITY"]
    preview = palette.get("PREVIEW_REGION_COLOR")
    preview_opacity = opacities["PREVIEW_REGION_FILL_OPACITY"]
    if panel is not None and band is not None and band_opacity is not None:
        palette[BAND_COMPOSITE] = composite_over(band, band_opacity, panel)
    if panel is not None and preview is not None and preview_opacity is not None:
        palette[PREVIEW_COMPOSITE] = composite_over(preview, preview_opacity, panel)
    if BAND_COMPOSITE in palette and PREVIEW_COMPOSITE in palette:
        assert band is not None and band_opacity is not None
        assert preview is not None and preview_opacity is not None
        palette[BAND_AND_PREVIEW_COMPOSITE] = min(
            composite_over(preview, preview_opacity, palette[BAND_COMPOSITE]),
            composite_over(band, band_opacity, palette[PREVIEW_COMPOSITE]),
            key=relative_luminance,
        )
    return palette


def composite_over(foreground: str, opacity: float, background: str) -> str:
    """The colour a fill at `opacity` shows over `background`, as Qt paints it.

    QPainter's default composition, source-over, blends the stored sRGB values
    and not linear light, so this does the same and rounds each channel to the
    nearest of the 256 levels a pixel holds.

    Args:
        foreground: The fill's colour, six-digit sRGB hex.
        opacity: The fill's opacity, from 0 to 1.
        background: The colour under the fill, six-digit sRGB hex.

    Returns:
        The composite, six-digit sRGB hex.

    Raises:
        ValueError: `opacity` is outside 0 to 1.
    """
    if not 0.0 <= opacity <= 1.0:
        raise ValueError(f"an opacity lies from 0 to 1, got {opacity!r}")
    top = foreground.lstrip("#")
    under = background.lstrip("#")
    channels = (
        round(
            int(under[index : index + 2], 16) * (1.0 - opacity)
            + int(top[index : index + 2], 16) * opacity
        )
        for index in (0, 2, 4)
    )
    return "#" + "".join(f"{channel:02X}" for channel in channels)


def read_symbols(root: Path) -> frozenset[str]:
    """Every name any module under `app/` defines, for resolving a citation.

    Four kinds, because those are the four a description has cause to cite:
    module-level constants, classes, functions and methods, and the `self.X`
    attributes the view builds its controls into. Read with `ast` for the same
    reason the palette is - the interface imports PySide6.

    Deliberately a flat set rather than a scope-aware resolution. It answers
    "does this name exist here", which is the whole of what a citation check
    can decide; it does not answer whether a method belongs to the class a
    reader would expect, and no message here implies that it does.

    Args:
        root: Repository root.

    Returns:
        Every defined name, unqualified.
    """
    names: set[str] = set()
    for relative in app_modules(root):
        path = root / relative
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                names.add(node.name)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                names.add(node.id)
            elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                names.add(node.attr)
    return frozenset(names)


def read_undeclared_controls(root: Path) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """The control kinds nothing measures, read from where that is judged.

    This tool counts requirements, and a requirement exists only where somebody
    wrote a color down. A control that writes none is absent from the numerator
    *and* the denominator, so `24 of 24` reads the same whether the interface is
    covered or has three invisible controls on it - which is the state PL-DHBX
    was found in, by the project owner, on his own screen. Saying how many are
    measured by nothing is the smallest thing that makes the line honest.

    The count is read rather than kept here, and from a test rather than from
    `app/`, because the question is only decidable against a built widget tree:
    a stylesheet declares a color for whatever Qt's selector matching says it
    reached, which an `ast` walk cannot resolve. `CONTROL_COVERAGE_TEST` builds
    the dashboard, opens every dialog, and holds every content-painting widget to resolving a color
    the theme declares; what it exempts is what nothing here can measure.

    Reading a test is a departure - every other input this file has is under
    `app/` - and it is one-directional: the test decides, this counts. The
    failure modes are loud rather than silent, which is the property that
    matters, since a reader that quietly returned zero would restate the defect
    it exists to report.

    Args:
        root: Repository root.

    Returns:
        The exempted kind names, sorted, and one message per reason the
        mapping could not be read. Exactly one of the two is ever non-empty.
    """
    path = root / CONTROL_COVERAGE_TEST
    unreadable = (
        f"  {CONTROL_EXEMPTION_NAME} could not be read from {CONTROL_COVERAGE_TEST.as_posix()}"
    )
    try:
        source = path.read_text(encoding="utf-8")
    except OSError as error:
        return (), (
            f"{unreadable}: {error.strerror}. The report line cannot say how "
            "many controls nothing measures without it.",
        )

    tree = ast.parse(source, filename=str(path))
    for statement in tree.body:
        targets: list[ast.expr] = []
        value: ast.expr | None = None
        if isinstance(statement, ast.Assign):
            targets, value = list(statement.targets), statement.value
        elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
            targets, value = [statement.target], statement.value
        if value is None:
            continue
        if not any(
            isinstance(target, ast.Name) and target.id == CONTROL_EXEMPTION_NAME
            for target in targets
        ):
            continue
        if not isinstance(value, ast.Dict):
            return (), (
                f"{unreadable}: it is not a mapping. Each entry is a control "
                "kind against the reason it declares no foreground, and a "
                "count of anything else would not be that.",
            )
        names = [
            key.value
            for key in value.keys
            if isinstance(key, ast.Constant) and isinstance(key.value, str)
        ]
        if len(names) != len(value.keys):
            return (), (
                f"{unreadable}: a key is not a literal class name, so the "
                "kinds it exempts cannot be counted.",
            )
        return tuple(sorted(names)), ()

    return (), (
        f"{unreadable}: the module defines no such name. It is where a "
        "control that declares no foreground is named and excused, so "
        "without it nothing states what this tool cannot measure.",
    )


def check_colors_live_in_the_theme(root: Path) -> tuple[str, ...]:
    """Refuse a color declared in any module under `app/` other than the theme.

    PL-2CS8 consolidated every display token into `app/theme.py`; this is what
    keeps them there. Without it the convention is a habit, and the failure it
    would allow is the one that item was filed for: `"#D9E2EC"` sat at five
    sites in `app/simulation_view.py`, named nowhere, so the tool that reports
    on colors could not see it while the file it sat in reported as checked.

    Two forms are refused. A module-level constant resolving to a color, which
    `read_palette` deliberately still reads so that it is *measured* rather than
    lost - the error is then the difference between a convention and a
    guarantee. And a hex color written inline, in a call or anywhere else,
    which has no name a requirement could cite and so could never be measured
    at all: the only correct treatment is to send it to the theme, where it
    gains one. Every module rather than the view alone since PL-BXB2. Inline is
    read anywhere in a string since PL-PXT7, a stylesheet's `color: #D9E2EC;`
    as much as a literal holding the color alone, and a string built with `+`
    as the one string Python builds; a docstring is prose, and is not read.

    Returns:
        One message per offending declaration, empty when only the theme
        declares a color.
    """
    theme = read_palette(root)
    offenders: list[str] = []
    for relative in app_modules(root):
        if relative == THEME:
            continue
        path = root / relative
        module = relative.as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        # Values already reported as a named constant, so the literal walk
        # below does not report the same line a second time.
        reported: set[int] = set()
        for statement in tree.body:
            targets: list[ast.expr] = []
            value: ast.expr | None = None
            if isinstance(statement, ast.Assign):
                targets, value = list(statement.targets), statement.value
            elif isinstance(statement, ast.AnnAssign) and statement.value is not None:
                targets, value = [statement.target], statement.value
            if value is None:
                continue
            for target in targets:
                if not isinstance(target, ast.Name):
                    continue
                resolved = _string_value(value, theme)
                if resolved is not None and HEX_VALUE_RE.fullmatch(resolved):
                    reported.add(id(value))
                    offenders.append(
                        f"  {target.id} is declared in {module}; every color belongs in "
                        f"{THEME.as_posix()} (PL-2CS8). Move the constant, and its comment "
                        "with it."
                    )
        for _, node, text in _string_sites(tree):
            if id(node) in reported:
                continue
            for color in dict.fromkeys(found.group() for found in HEX_COLOR_RE.finditer(text)):
                offenders.append(
                    f"  {color} is written inline at {module}:{node.lineno}; a literal "
                    "has no name a requirement can cite, so it can never be measured. "
                    f"Declare it in {THEME.as_posix()} and cite the constant (PL-2CS8, "
                    "PL-BXB2)."
                )
    return tuple(offenders)


def check_every_colour_is_named(root: Path) -> tuple[str, ...]:
    """Report each colour the theme declares that neither table names.

    A colour is named when it is a candidate or the background of a
    requirement, or is an exempt colour or its surface. An alias, such as
    `WASH_IN_COLOR = ALVEOLAR_COLOR`, is named when the colour it stands for
    is: it adds no value of its own to measure. A colour declared outside the
    theme is `check_colors_live_in_the_theme`'s to refuse.

    Args:
        root: Repository root.

    Returns:
        One line for each unnamed colour, in the theme's order.
    """
    source = (root / THEME).read_text(encoding="utf-8")
    aliases = {
        target.id: statement.value.id
        for statement in ast.parse(source, filename=THEME.as_posix()).body
        if isinstance(statement, ast.Assign) and isinstance(statement.value, ast.Name)
        for target in statement.targets
        if isinstance(target, ast.Name)
    }
    named = {
        name
        for requirement in REQUIREMENTS
        for name in (*requirement.candidates, requirement.background)
    } | {
        name for colour, uses in EXEMPT.items() for name in (colour, *(u.background for u in uses))
    }
    unnamed: list[str] = []
    for name, value in palette_from_sources([(THEME, source)]).items():
        stands_for = name
        while stands_for not in named and stands_for in aliases:
            stands_for = aliases[stands_for]
        if stands_for not in named:
            unnamed.append(f"  {name} = {value}")
    return tuple(unnamed)


def check_authored_disabled_colours_are_measured(root: Path) -> tuple[str, ...]:
    """Refuse a disabled colour this project chose and did not measure.

    Until `PL-DHBX` this refused *any* authored disabled styling, because the
    scope decision it guards rested on there being no such colour to measure
    (`PL-NGF7`). The project owner's macOS Dark screenshots ended that premise
    for the transport row: the platform's disabled grey did not merely fall
    below a minimum there, it rendered the button's label absent. So the
    decision's own stated remedy was taken - declare the colour in
    `app/theme.py` and give it a requirement - and this check now enforces that
    remedy instead of forbidding the move.

    The rule stays exact, which is why it stays a hard error. A `:disabled`
    rule is admitted only from a function some requirement *cites by name*, so
    the colour it writes is measured above; anywhere else it is refused with
    what is owed. That is decidable by reading the tree: the enclosing
    definition's name either appears in a `why` or it does not, and whether
    that requirement names the right pair stays a reader's judgment exactly as
    `check_citations` leaves it. A rule is what `DISABLED_RULE_RE` reads - the
    same state written `:!enabled` included (PL-PXT7) - in a string as
    `_string_sites` reads one: joined across a `+`, and never a docstring,
    which no stylesheet is (PL-QY94).

    `setPalette` is admitted on the same terms and refused everywhere else,
    which is narrower than it was. It used to be refused outright, because a
    palette assigned wholesale replaces the `Disabled` colour group too - for
    every role at once, so there is no pair a requirement could name - and the
    only known case was a colour a stylesheet could have written instead. That
    premise does not cover the controls `PL-RKRY` and `PL-7W9N` found: an
    entry's fill, a spin box's stepper and a check box's indicator are painted
    from palette roles that no stylesheet reaches, and styling them as one
    costs the native stepper and the tick. So a palette is the only mechanism
    available there, and refusing it outright would have meant leaving those
    controls painting the host appearance's near-black surfaces.

    What the refusal was protecting is now held where it can be checked
    exactly: `qt_widgets.declare_interface_colours` writes the `Active` and
    `Inactive` groups only, leaving `Disabled` as the platform supplied it, and
    `tests/integration/test_dark_appearance.py` holds that role by role. This
    check keeps the part that stays decidable by reading the tree - that the
    function doing it is one a requirement names - exactly as it does for a
    `:disabled` rule.

    Returns:
        One message per offending site, empty when every authored disabled
        colour is one a requirement covers.
    """
    cited = {
        name for requirement in REQUIREMENTS for name in SYMBOL_SPAN_RE.findall(requirement.why)
    }
    offenders: list[str] = []
    for relative in app_modules(root):
        path = root / relative
        module = relative.as_posix()
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        strings = {id(site): (site, text) for _, site, text in _string_sites(tree)}
        for holder, node in _named_holders(tree):
            if id(node) in strings:
                site, text = strings[id(node)]
                rule = DISABLED_RULE_RE.search(text)
                if rule is not None and holder not in cited:
                    owner = f"`{holder}`" if holder else "module level"
                    offenders.append(
                        f"  {module}:{site.lineno}: a '{rule.group()}' rule at {owner}, which no "
                        "requirement cites. An authored disabled colour is this project's "
                        "value rather than the style's, so it owes a constant in "
                        "app/theme.py and a requirement here naming the pair it is drawn "
                        "against (PL-NGF7, PL-DHBX)"
                    )
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == "setPalette" and holder not in cited:
                    owner = f"`{holder}`" if holder else "module level"
                    offenders.append(
                        f"  {module}:{node.lineno}: a setPalette at {owner}, which no "
                        "requirement cites. A palette assigned wholesale carries the "
                        "Disabled colour group with it, so it owes a requirement naming "
                        "the pairs it writes and a guarantee that it leaves that group to "
                        "the platform - `declare_interface_colours` is the worked example "
                        "(PL-NGF7, PL-RKRY)"
                    )
    return tuple(offenders)


def _named_holders(tree: ast.AST) -> Iterator[tuple[str, ast.AST]]:
    """Every node, paired with the name of the definition or assignment holding it.

    The enclosing name is what a requirement can cite, so it is what decides
    whether an authored disabled colour is measured. Nested definitions resolve
    to the innermost, which is the symbol `check_citations` resolves too; a node
    under no name at all yields the empty string and is never cited.
    """

    def walk(node: ast.AST, holder: str) -> Iterator[tuple[str, ast.AST]]:
        yield holder, node
        for child in ast.iter_child_nodes(node):
            inner = holder
            if isinstance(child, ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef):
                inner = child.name
            elif isinstance(child, ast.Assign):
                targets = [t.id for t in child.targets if isinstance(t, ast.Name)]
                inner = targets[0] if targets else holder
            elif isinstance(child, ast.AnnAssign) and isinstance(child.target, ast.Name):
                inner = child.target.id
            yield from walk(child, inner)

    yield from walk(tree, "")


def check_citations(root: Path) -> tuple[str, ...]:
    """Resolve every symbol the requirement descriptions cite.

    Two rules, both decidable by reading the tree, which is why they are here
    rather than in a session's head. A description may not cite a line number,
    and every symbol it does cite must exist. What the citation is *for* -
    whether that method is really where the pair is drawn, and whether every
    site is named - stays with the reader, the same division `tools/doc_check.py`
    draws between resolving a path and judging the sentence around it.

    Args:
        root: Repository root.

    Returns:
        One message per unresolved citation; empty when every one resolves.
    """
    symbols = read_symbols(root)
    # An exemption cites the code that draws its use exactly as a requirement
    # cites the code that draws its pair, and rots the same way, so both are
    # resolved here rather than the second being trusted.
    cited: list[tuple[str, str]] = [
        (f"{requirement.label} on {requirement.background}", requirement.why)
        for requirement in REQUIREMENTS
    ]
    cited.extend(
        (f"{name} on {use.background} (exempt, {use.drawn_as})", use.why)
        for name, uses in EXEMPT.items()
        for use in uses
    )
    errors: list[str] = []
    for pair, why in cited:
        for match in LINE_NUMBER_RE.finditer(why):
            errors.append(
                f"  {pair}: cites {match.group(0)}, a line number. Name the symbol the "
                "color is set on instead - a line number is stale by the next edit "
                "and says nothing when it is."
            )
        for name in SYMBOL_SPAN_RE.findall(why):
            if name not in symbols:
                errors.append(
                    f"  {pair}: cites `{name}`, which no module under {APP.as_posix()}/ "
                    "defines. A renamed symbol leaves the entry pointing at nothing."
                )
    return tuple(errors)


class BaseUnreadable(Exception):
    """What `--base` names could not be read; the message says which part."""


@dataclass(frozen=True)
class Base:
    """The palette and the shortfall entries where this change started from."""

    #: The ref `--base` named, as the report prints it.
    ref: str
    palette: dict[str, str]
    shortfalls: dict[tuple[str, str], Shortfall]


def _git_read(root: Path, *args: str) -> str:
    """One git read for `read_base`, raising where it would otherwise answer empty.

    An empty string is a legitimate answer from `ls-tree` and from `show`, so a
    call that failed must not be able to look like one: that is a partial
    reading handed over as a whole one.

    Through `vcs.call_git`, so it is decoded and bounded as docket reads the
    same question (`PL-S9JK`): a `show`, which here only ever reads
    `<commit>:<path>`, is a blob and comes back translated as `read_text`
    translates its file (`PL-0R4M`). Every read here names something that has
    to be there - the merge base, a file the base listed, this file's own
    copy - so the no `vcs.git_answer` reads in a non-zero exit is a failure too.
    """
    call = call_git(args, root)
    text = call.answer
    if call.code != 0 or not answered(text):
        raise BaseUnreadable(f"git {' '.join(args)}: {call.reason}")
    return text


def _shortfall(node: ast.expr) -> Shortfall | None:
    """The entry a literal `Shortfall(...)` call writes, or `None` for any other value."""
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)):
        return None
    if node.func.id != Shortfall.__name__:
        return None
    try:
        given = [ast.literal_eval(arg) for arg in node.args]
        named = {k.arg: ast.literal_eval(k.value) for k in node.keywords if k.arg is not None}
    except (ValueError, TypeError, SyntaxError):
        return None
    fields = dict(zip(Shortfall._fields, given, strict=False)) | named
    if len(given) > len(Shortfall._fields) or set(fields) != set(Shortfall._fields):
        return None
    item, ratio = fields["item"], fields["ratio"]
    if not isinstance(item, str) or isinstance(ratio, bool) or not isinstance(ratio, int | float):
        return None
    return Shortfall(item, float(ratio))


def shortfall_entries(source: str) -> dict[tuple[str, str], Shortfall]:
    """The entries of the `KNOWN_SHORTFALLS` literal in a copy of this file.

    Raises:
        BaseUnreadable: The copy defines no such literal, or holds a key that
            is not a literal pair of names or a value that is not a literal
            `Shortfall(...)`, so which entries it has cannot be said.
    """
    for statement in ast.parse(source, filename=SHORTFALLS_SOURCE.as_posix()).body:
        targets: list[ast.expr] = []
        value: ast.expr | None = None
        if isinstance(statement, ast.Assign):
            targets, value = list(statement.targets), statement.value
        elif isinstance(statement, ast.AnnAssign):
            targets, value = [statement.target], statement.value
        if not any(isinstance(t, ast.Name) and t.id == "KNOWN_SHORTFALLS" for t in targets):
            continue
        if not isinstance(value, ast.Dict):
            raise BaseUnreadable("KNOWN_SHORTFALLS is not a literal mapping there")
        entries: dict[tuple[str, str], Shortfall] = {}
        for key, entry in zip(value.keys, value.values, strict=True):
            try:
                pair = None if key is None else ast.literal_eval(key)
            except (ValueError, TypeError, SyntaxError):
                pair = None
            if not (
                isinstance(pair, tuple) and len(pair) == 2 and all(isinstance(n, str) for n in pair)
            ):
                raise BaseUnreadable("a KNOWN_SHORTFALLS key there is not a literal pair of names")
            shortfall = _shortfall(entry)
            if shortfall is None:
                raise BaseUnreadable(
                    "a KNOWN_SHORTFALLS value there is not a literal Shortfall(item, ratio)"
                )
            entries[(pair[0], pair[1])] = shortfall
        return entries
    raise BaseUnreadable("it defines no KNOWN_SHORTFALLS")


def read_base(root: Path, ref: str) -> Base:
    """The palette and the shortfall entries at the merge base of `HEAD` and `ref`.

    The merge base rather than `ref` itself: a colour `ref` has changed since
    this branch left it is not this change's, and read at `ref` it would look
    altered here. What is on disk is compared with it, so a change not yet committed is part of the
    change, which is what a gate run before committing has to see.

    Raises:
        BaseUnreadable: Any part of it could not be read. Nothing is compared
            then, and the run fails rather than passing on a partial reading.
    """
    commit = _git_read(root, "merge-base", "HEAD", ref).strip()
    # `-z`, so a path git would otherwise quote - a non-ASCII name, as
    # `"vu\303\251.py"` - is listed as written and read (PL-PXT7).
    listed = _git_read(root, "ls-tree", "-r", "-z", "--name-only", commit, "--", APP.as_posix())
    at = f"{ref} (merge base {commit[:12]})"
    try:
        modules = _theme_first(Path(name) for name in listed.split("\0") if name.endswith(".py"))
    except FileNotFoundError as error:
        raise BaseUnreadable(f"at {at}: {error}") from error
    sources = [(path, _git_read(root, "show", f"{commit}:{path.as_posix()}")) for path in modules]
    ledger = _git_read(root, "show", f"{commit}:{SHORTFALLS_SOURCE.as_posix()}")
    try:
        palette = palette_from_sources(sources)
        shortfalls = shortfall_entries(ledger)
    except SyntaxError as error:
        raise BaseUnreadable(f"at {at}: {error.filename} does not parse: {error.msg}") from error
    except BaseUnreadable as error:
        raise BaseUnreadable(f"{SHORTFALLS_SOURCE.as_posix()} at {at}: {error}") from error
    return Base(ref, palette, shortfalls)


@dataclass(frozen=True)
class AddedWithColour:
    """An entry the base lacks, beside a colour of its pair the change introduces or alters."""

    requirement: AnyRequirement
    #: The colour of the pair that is new or altered - a foreground or the background.
    colour: str
    #: Its value at the base, or `None` where the base has no colour by that name.
    was: str | None
    now: str


def shortfalls_added_with_their_colour(
    palette: dict[str, str], base: Base
) -> tuple[AddedWithColour, ...]:
    """Every `KNOWN_SHORTFALLS` entry added in the change that introduces or alters its colour.

    `.claude/rules/ui-color.md` forbids an entry added to make a change go
    green, and this is the part of that rule a diff decides: an entry the base
    lacks, whose foreground or background is absent from the base palette or
    holds a different value there. An entry for a colour the change leaves
    alone passes, because that is also how a correct one arrives - `#187`
    declared `ACCENT` as text for the first time, found it failing and listed it
    against the item that fixed it. Whether a layout change has moved an
    element onto a surface it fails is not in any palette, so that stays with
    review (PL-VJFQ).

    Names are compared rather than values alone, so a new constant holding a
    value another already has is still a new colour. A rename is the exception,
    as `renamed_colours` reads one: the base's entry moves to the new name, so
    it was not added (PL-NDGS).
    """
    by_key = {requirement.key: requirement for requirement in REQUIREMENTS}
    renames = renamed_colours(palette, base)
    found: list[AddedWithColour] = []
    for key in KNOWN_SHORTFALLS:
        requirement = by_key.get(key)
        # A key naming no requirement is `stale_shortfalls`' to report, and a
        # name the palette lacks is `missing`'s, so neither is said twice.
        if requirement is None or base_key(requirement, renames) in base.shortfalls:
            continue
        for name in (*requirement.candidates, requirement.background):
            now = palette.get(name)
            if now is None:
                continue
            was = base.palette.get(renames.get(name, name))
            if was is None or was.upper() != now.upper():
                found.append(AddedWithColour(requirement, name, was, now))
    return tuple(found)


def renamed_colours(palette: dict[str, str], base: Base) -> dict[str, str]:
    """Each colour renamed since the base with its value kept, as `{new name: old name}`.

    A name the base lacks is a rename when exactly one base name holds the same
    value and is gone from the palette now. A new constant that reuses the
    value of a constant still defined is not a rename, so it stays a new
    colour. Two base names gone with the same value leave which one was renamed
    unknown, so neither is read as the rename and the colour stays new.
    """
    renames: dict[str, str] = {}
    for name, value in palette.items():
        if name in base.palette:
            continue
        gone = [
            old
            for old, was in base.palette.items()
            if old not in palette and was.upper() == value.upper()
        ]
        if len(gone) == 1:
            renames[name] = gone[0]
    return renames


def base_key(requirement: AnyRequirement, renames: dict[str, str]) -> tuple[str, str]:
    """The key `requirement`'s entry had at the base, before the colours in `renames` moved."""
    label = " or ".join(renames.get(name, name) for name in requirement.candidates)
    return (label, renames.get(requirement.background, requirement.background))


@dataclass(frozen=True)
class MadeWorse:
    """A listed pair that measures below the ratio the base's entry excused."""

    result: Result
    #: The ratio the base's entry recorded.
    excused: float


def shortfalls_made_worse(
    excused: Iterable[Result], palette: dict[str, str], base: Base
) -> tuple[MadeWorse, ...]:
    """Every excused pair measuring below the ratio its entry recorded at the base.

    An entry excuses a gap as wide as it was when listed. Without this, an
    entry already on the base went on excusing its pair whatever a later change
    did to the pair's colours, so a change could make a listed pair worse and
    stay green (PL-L1NX). A pair whose entry the base lacks is
    `shortfalls_added_with_their_colour`'s to judge.
    """
    renames = renamed_colours(palette, base)
    found: list[MadeWorse] = []
    for result in excused:
        was = base.shortfalls.get(base_key(result.requirement, renames))
        if was is not None and result.rounded < was.ratio:
            found.append(MadeWorse(result, was.ratio))
    return tuple(found)


@dataclass(frozen=True)
class Result:
    """One evaluated requirement, at the ratio that decided it.

    For a single pair that is the pair's own ratio; for an `EitherRequirement`
    it is the best channel's, which is the one the verdict turns on.
    """

    requirement: AnyRequirement
    ratio: float
    #: The vision model the ratio was measured in: "normal" unless the
    #: requirement is measured in every model, when it is the worst of them.
    model: str = "normal"

    @property
    def rounded(self) -> float:
        return round(self.ratio, DISPLAY_DECIMALS)

    @property
    def meets(self) -> bool:
        return self.rounded >= self.requirement.minimum


@dataclass(frozen=True)
class Report:
    """Everything one run decided."""

    results: tuple[Result, ...]
    missing: tuple[str, ...]
    unexpected: tuple[Result, ...]
    repaired: tuple[Result, ...]
    #: The declared requirements below their minimum that an entry excuses,
    #: which are the gaps the verdict line counts. Counted from what was
    #: measured rather than from the list's length, so an entry that is stale
    #: or has started passing is never counted as a gap (PL-KNHX).
    excused: tuple[Result, ...]
    #: `KNOWN_SHORTFALLS` keys naming no requirement in `REQUIREMENTS`. Every
    #: other field reads the list from a requirement, so an entry whose
    #: requirement was renamed, retyped or deleted is seen here or nowhere
    #: (PL-KNHX).
    stale_shortfalls: tuple[tuple[str, str], ...]
    #: Excused pairs whose entry records a ratio other than the one they
    #: measure, so the entry no longer says how wide the gap is (PL-L1NX).
    misrecorded: tuple[Result, ...]
    #: The ref `--base` named, or `None` when the run compared nothing with one.
    base: str | None
    #: Entries the base lacks, beside a colour of their pair the change
    #: introduces or alters - the use `.claude/rules/ui-color.md` forbids
    #: (PL-VJFQ).
    added_with_colour: tuple[AddedWithColour, ...]
    #: Excused pairs measuring below the ratio the base's entry recorded
    #: (PL-L1NX).
    made_worse: tuple[MadeWorse, ...]
    #: Why the base could not be read, when it could not. An error rather than a
    #: pass: this comparison is the only gate on the rule it enforces.
    base_unreadable: tuple[str, ...]
    #: Every use `EXEMPT` records SC 1.4.11 as not binding, with both its names
    #: in the palette. Counted into the verdict line, so a reader of `make
    #: check` sees how many uses rest on a recorded judgment rather than on a
    #: measurement (PL-HKTB).
    exempt: tuple[tuple[str, Exemption], ...]
    #: Names `EXEMPT` uses that the palette does not hold - the constant or its
    #: surface. A rename or a deletion leaves an exemption excusing nothing,
    #: exactly as it would a requirement or a shortfall.
    exempt_missing: tuple[str, ...]
    #: `(colour, surface)` pairs that a requirement holds to a minimum and an
    #: exemption records as not bound by one. A colour cannot be both.
    exempt_and_required: tuple[tuple[str, str], ...]
    citations: tuple[str, ...]
    #: Colors declared anywhere under `app/` other than the theme (PL-2CS8).
    misplaced_colors: tuple[str, ...]
    #: Colours in the theme that neither `REQUIREMENTS` nor `EXEMPT` names
    #: (PL-JXH1).
    unnamed_colours: tuple[str, ...]
    #: Sites taking the disabled colours back from the platform style, which
    #: ends this tool's scope decision about them (PL-NGF7).
    author_styled_disabled: tuple[str, ...]
    #: `(trace, trace, vision model, ratio)`, every pair in every model.
    trace_pairs: tuple[tuple[str, str, str, float], ...]
    #: `(trace, vision model, ratio)` for each trace under `TRACE_FLOOR`.
    below_trace_floor: tuple[tuple[str, str, float], ...]
    #: How many modules under `APP` the palette and the symbols came from, so
    #: the report says what it read rather than leaving that to be assumed.
    modules_read: int
    #: The control kinds on the built dashboard and in its dialogs that declare no foreground, so
    #: the report says what nothing measures and not only what this does.
    undeclared_controls: tuple[str, ...]
    #: Why that count could not be read, when it could not. An error rather
    #: than a zero: a silent zero would restate the defect it reports.
    undeclared_controls_errors: tuple[str, ...]

    @property
    def error_count(self) -> int:
        """How many errors this run found, which is the number the verdict line prints.

        The one place the error kinds are listed, so the count and `errors`
        cannot disagree. Each kind used to be listed twice - here for the exit
        code, and again in `format_report` for the header - and
        `below_trace_floor` reached only the first, so a run failing on a chart
        trace alone exited 1 under a verdict line reading `0 errors` (PL-TP75).
        """
        return sum(
            len(kind)
            for kind in (
                self.missing,
                self.unexpected,
                self.repaired,
                self.stale_shortfalls,
                self.misrecorded,
                self.added_with_colour,
                self.made_worse,
                self.base_unreadable,
                self.exempt_missing,
                self.exempt_and_required,
                self.citations,
                self.misplaced_colors,
                self.unnamed_colours,
                self.author_styled_disabled,
                self.undeclared_controls_errors,
                self.below_trace_floor,
            )
        )

    @property
    def errors(self) -> bool:
        return self.error_count > 0


def analyze(root: Path, base: str | None = None) -> Report:
    """Evaluate every declared requirement against the palette on disk.

    Args:
        root: Repository root.
        base: A ref whose merge base with `HEAD` the shortfall list is compared
            with, as `shortfalls_added_with_their_colour` says; `None` compares
            nothing.
    """
    palette = read_palette(root)
    results: list[Result] = []
    missing: list[str] = []

    for requirement in REQUIREMENTS:
        names = (*requirement.candidates, requirement.background)
        absent = [name for name in names if name not in palette]
        if absent:
            missing.extend(absent)
            continue
        results.append(measure(requirement, palette))

    unexpected = tuple(
        result
        for result in results
        if not result.meets and result.requirement.key not in KNOWN_SHORTFALLS
    )
    repaired = tuple(
        result for result in results if result.meets and result.requirement.key in KNOWN_SHORTFALLS
    )
    excused = tuple(
        result
        for result in results
        if not result.meets and result.requirement.key in KNOWN_SHORTFALLS
    )
    # The one reading that starts from the list rather than from a requirement,
    # so an entry that has outlived its requirement is still seen.
    declared = {requirement.key for requirement in REQUIREMENTS}
    stale_shortfalls = tuple(key for key in KNOWN_SHORTFALLS if key not in declared)
    added_with_colour: tuple[AddedWithColour, ...] = ()
    made_worse: tuple[MadeWorse, ...] = ()
    base_unreadable: tuple[str, ...] = ()
    if base is not None:
        try:
            read = read_base(root, base)
        except BaseUnreadable as error:
            base_unreadable = (str(error),)
        else:
            added_with_colour = shortfalls_added_with_their_colour(palette, read)
            made_worse = shortfalls_made_worse(excused, palette, read)
    # A pair made worse is reported once, as made worse, whatever its entry now says.
    worse = {each.result.requirement.key for each in made_worse}
    misrecorded = tuple(
        result
        for result in excused
        if result.requirement.key not in worse
        and result.rounded != KNOWN_SHORTFALLS[result.requirement.key].ratio
    )
    exempt: list[tuple[str, Exemption]] = []
    exempt_missing: set[str] = set()
    for name, uses in EXEMPT.items():
        for use in uses:
            absent = [each for each in (name, use.background) if each not in palette]
            if absent:
                exempt_missing.update(absent)
                continue
            exempt.append((name, use))
    # A colour cannot be required and exempt at once on one surface: the two
    # tables answer one question about one pair, and this is what stops them
    # disagreeing. Every channel of a disjunction counts as required, since
    # the element is located by whichever of them a reader perceives.
    required = {
        (candidate, requirement.background)
        for requirement in REQUIREMENTS
        for candidate in requirement.candidates
    }
    exempt_and_required = tuple(
        sorted(
            {(name, use.background) for name, use in exempt if (name, use.background) in required}
        )
    )
    drawn = tuple(name for name in TRACES if name in palette)
    trace_pairs = tuple(
        (
            first,
            second,
            model,
            contrast_ratio(as_seen(palette[first], model), as_seen(palette[second], model)),
        )
        for model in VISION_MODELS
        for first, second in combinations(drawn, 2)
    )
    # The floor is judged at the printed precision, exactly as a declared
    # requirement is: a verdict disagreeing with the number beside it is the
    # defect `DISPLAY_DECIMALS` exists to prevent, and it would be no less one
    # here.
    below_trace_floor = tuple(
        (name, model, ratio)
        for model in VISION_MODELS
        for name in drawn
        if (ratio := contrast_ratio(as_seen(palette[name], model), palette["PANEL"]))
        and round(ratio, DISPLAY_DECIMALS) < TRACE_FLOOR
    )
    undeclared_controls, undeclared_controls_errors = read_undeclared_controls(root)
    return Report(
        results=tuple(results),
        missing=tuple(sorted(set(missing))),
        unexpected=unexpected,
        repaired=repaired,
        excused=excused,
        stale_shortfalls=stale_shortfalls,
        misrecorded=misrecorded,
        base=base,
        added_with_colour=added_with_colour,
        made_worse=made_worse,
        base_unreadable=base_unreadable,
        exempt=tuple(exempt),
        exempt_missing=tuple(sorted(exempt_missing)),
        exempt_and_required=exempt_and_required,
        citations=check_citations(root),
        misplaced_colors=check_colors_live_in_the_theme(root),
        unnamed_colours=check_every_colour_is_named(root),
        author_styled_disabled=check_authored_disabled_colours_are_measured(root),
        trace_pairs=trace_pairs,
        below_trace_floor=below_trace_floor,
        modules_read=len(app_modules(root)),
        undeclared_controls=undeclared_controls,
        undeclared_controls_errors=undeclared_controls_errors,
    )


def measure(requirement: AnyRequirement, palette: dict[str, str]) -> Result:
    """Measure one requirement whose colours `palette` all holds.

    The best channel decides. For a single pair there is only one, so this is
    the pair's own ratio. For a disjunction it is the channel the reader
    actually perceives the element by. A requirement measured in every vision
    model is held at the model where that ratio is lowest, and the result
    names it.
    """
    models = (
        VISION_MODELS
        if isinstance(requirement, Requirement) and requirement.every_model
        else ("normal",)
    )
    return min(
        (
            Result(
                requirement,
                max(
                    contrast_ratio(
                        as_seen(palette[name], model),
                        as_seen(palette[requirement.background], model),
                    )
                    for name in requirement.candidates
                ),
                model,
            )
            for model in models
        ),
        key=lambda result: result.ratio,
    )


def criterion_text(criterion: str) -> str:
    """How a report names a requirement's criterion: an SC number, or this project's own bar."""
    return "this project's own bar" if criterion == PROJECT_BAR else f"SC {criterion}"


def _plural(count: int, noun: str) -> str:
    """`1 use`, `4 uses`: the verdict line is read by people, not parsed."""
    return f"{count} {noun}{'' if count == 1 else 's'}"


def format_report(report: Report, *, matrix: bool) -> str:
    """Render a report the way `bin/docket check` renders one: verdict first."""
    met = sum(1 for result in report.results if result.meets)
    exempt_colours = len({name for name, _ in report.exempt})
    lines = [
        f"contrast: {met} of {len(report.results)} declared requirements meet WCAG 2.2 AA, "
        f"{report.modules_read} modules read under {APP.as_posix()}/, "
        f"{len(report.undeclared_controls)} control kinds declare no foreground and are "
        f"measured by nothing ({CONTROL_COVERAGE_TEST.as_posix()} names each), "
        f"{len(report.excused)} known shortfalls, "
        f"{_plural(len(report.exempt), 'use')} of {_plural(exempt_colours, 'colour')} exempt "
        f"from SC 1.4.11 (EXEMPT names each), "
        f"{report.error_count} errors"
    ]

    if report.undeclared_controls_errors:
        lines.append("")
        lines.append("How many controls nothing measures could not be read:")
        lines.extend(report.undeclared_controls_errors)

    if report.base_unreadable:
        lines.append("")
        lines.append(
            f"KNOWN_SHORTFALLS was not compared with {report.base}, which could not be read:"
        )
        lines.extend(f"  {reason}" for reason in report.base_unreadable)
        lines.append(
            "  Fetch it with its history - a shallow clone shares no merge base with it - or "
            "name a base that exists. An unread base fails rather than passing unread."
        )

    if report.misplaced_colors:
        lines.append("")
        lines.append("Colors declared outside the theme:")
        lines.extend(report.misplaced_colors)

    if report.unnamed_colours:
        lines.append("")
        lines.append(
            "Colours in app/theme.py that no contrast entry names, so nothing measures them:"
        )
        lines.extend(report.unnamed_colours)
        lines.append(
            "  Add a REQUIREMENTS entry for each surface the colour is drawn on, or an EXEMPT "
            "entry for a use SC 1.4.11 does not bind (.claude/rules/ui-color.md, judgment 1)."
        )

    if report.author_styled_disabled:
        lines.append("")
        lines.append("Disabled colours taken back from the platform style:")
        lines.extend(report.author_styled_disabled)
        lines.append(
            "  This tool treats disabled states as out of scope because the style "
            "chooses them. These sites choose them here, so declare each colour in "
            "app/theme.py and add a requirement - do not delete the check."
        )

    if report.citations:
        lines.append("")
        lines.append("Requirement descriptions citing code that cannot be resolved:")
        lines.extend(report.citations)

    if report.missing:
        lines.append("")
        lines.append("Colors named in REQUIREMENTS but absent from the palette:")
        lines.extend(f"  {name}" for name in report.missing)
        lines.append("  A renamed or deleted constant leaves its requirement unchecked.")

    if report.unexpected:
        lines.append("")
        lines.append("Below the required ratio, and not a known shortfall:")
        for result in report.unexpected:
            requirement = result.requirement
            seen = "" if result.model == "normal" else f" under {result.model}"
            lines.append(
                f"  {requirement.label} on {requirement.background}: "
                f"{result.rounded:.2f}{seen} < {requirement.minimum} "
                f"({criterion_text(requirement.criterion)}) - {requirement.why}"
            )

    if report.repaired:
        lines.append("")
        lines.append("Listed as a known shortfall but now passing - remove the entry:")
        for result in report.repaired:
            requirement = result.requirement
            lines.append(
                f"  {requirement.label} on {requirement.background}: {result.rounded:.2f}, "
                f"tracked by {KNOWN_SHORTFALLS[requirement.key].item}"
            )

    if report.stale_shortfalls:
        lines.append("")
        lines.append(
            "Listed as a known shortfall but naming no declared requirement - the entry is stale:"
        )
        for foreground, background in report.stale_shortfalls:
            lines.append(
                f"  {foreground} on {background}, tracked by "
                f"{KNOWN_SHORTFALLS[(foreground, background)].item}"
            )
        lines.append(
            "  A renamed, retyped or deleted requirement leaves its entry excusing nothing, "
            "and this says nothing about whether that pair now meets its minimum. Move the "
            "entry to the requirement's current key if it still falls short, or remove it."
        )

    if report.added_with_colour:
        lines.append("")
        lines.append(
            "Added to KNOWN_SHORTFALLS in the change that introduces or alters its colour "
            f"(base {report.base}):"
        )
        for added in report.added_with_colour:
            requirement = added.requirement
            change = (
                "new since the base"
                if added.was is None
                else f"altered since the base, from {added.was} to {added.now}"
            )
            lines.append(
                f"  {requirement.label} on {requirement.background}, tracked by "
                f"{KNOWN_SHORTFALLS[requirement.key].item}: {added.colour} is {change}"
            )
        lines.append(
            "  An entry is for a shortfall found on a colour this change leaves alone. "
            "Re-pick it, or fix what is drawn around it (.claude/rules/ui-color.md, judgment 4)."
        )

    if report.made_worse:
        lines.append("")
        lines.append(
            "Listed as a known shortfall and made worse than its entry excused "
            f"(base {report.base}):"
        )
        for worse in report.made_worse:
            requirement = worse.result.requirement
            lines.append(
                f"  {requirement.label} on {requirement.background}: {worse.result.rounded:.2f}, "
                f"below the {worse.excused:.2f} the base's entry excused, tracked by "
                f"{KNOWN_SHORTFALLS[requirement.key].item}"
            )
        lines.append(
            "  An entry excuses a gap only as wide as it was when listed. Restore the colour, "
            "or fix what is drawn around it (.claude/rules/ui-color.md, judgment 4)."
        )

    if report.misrecorded:
        lines.append("")
        lines.append("Listed as a known shortfall at a ratio the pair does not measure:")
        for result in report.misrecorded:
            requirement = result.requirement
            entry = KNOWN_SHORTFALLS[requirement.key]
            lines.append(
                f"  {requirement.label} on {requirement.background}: measures "
                f"{result.rounded:.2f}, listed at {entry.ratio:.2f}, tracked by {entry.item}"
            )
        lines.append(
            "  Record the ratio the pair measures, so the entry says how wide the gap is "
            "and a change that widens it is seen."
        )

    if report.exempt_missing:
        lines.append("")
        lines.append("Names in EXEMPT that the palette does not hold:")
        lines.extend(f"  {name}" for name in report.exempt_missing)
        lines.append(
            "  A renamed or deleted constant leaves its exemption excusing nothing, and "
            "an exemption on a surface that does not exist describes nothing on screen."
        )

    if report.exempt_and_required:
        lines.append("")
        lines.append("Required and exempt at once, on one surface:")
        lines.extend(f"  {name} on {background}" for name, background in report.exempt_and_required)
        lines.append(
            "  A colour is held to SC 1.4.11 in REQUIREMENTS or recorded as not bound by it "
            "in EXEMPT, never both: decide which claim is true of the pair and delete the "
            "other."
        )

    if report.excused and not report.errors:
        lines.append("")
        lines.append("Known shortfalls (tracked, not failing):")
        for result in report.excused:
            requirement = result.requirement
            lines.append(
                f"  {requirement.label} on {requirement.background}: {result.rounded:.2f} < "
                f"{requirement.minimum} - {KNOWN_SHORTFALLS[requirement.key].item}"
            )

    if report.below_trace_floor:
        lines.append("")
        lines.append(f"Chart traces below {TRACE_FLOOR}:1 against PANEL:")
        for name, model, ratio in report.below_trace_floor:
            lines.append(f"  {name:<20} {model:<13} {ratio:.2f}")
        lines.append(
            "  Every trace clears this as displayed and as simulated for each "
            "dichromacy - see TRACE_FLOOR for why all four."
        )

    if matrix and report.trace_pairs:
        lines.append("")
        lines.append(
            f"Chart-trace pairwise separation (not decided here; PL-GVXP sets the bar). "
            f"No arrangement of six traces gives every pair more than "
            f"{separation_ceiling(len(TRACES)):.2f} on luminance alone, and no more than "
            f"{separation_ceiling_above_floor(len(TRACES), TRACE_FLOOR):.2f} once each "
            f"also clears {TRACE_FLOOR}:1 on the panel. Both are under SC 1.4.11's 3:1, "
            f"so a non-color channel is required, not optional."
        )
        for first, second, model, ratio in sorted(report.trace_pairs, key=lambda pair: pair[3]):
            lines.append(f"  {first:<20} {second:<20} {model:<13} {ratio:.2f}")

    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.partition("\n")[0])
    parser.add_argument("--root", type=Path, default=None, help="path to the repository")
    parser.add_argument(
        "--matrix", action="store_true", help="also print the chart-trace pairwise ratios"
    )
    parser.add_argument(
        "--base",
        metavar="REF",
        default=None,
        help="fail on a KNOWN_SHORTFALLS entry added since the merge base with REF whose "
        "colour is new or altered since then",
    )
    args = parser.parse_args(argv)

    root = (args.root or Path(__file__).resolve().parent.parent).resolve()
    report = analyze(root, base=args.base)
    print(format_report(report, matrix=args.matrix))
    return 1 if report.errors else 0


if __name__ == "__main__":
    raise SystemExit(main())

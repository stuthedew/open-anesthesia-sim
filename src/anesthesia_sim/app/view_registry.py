"""The View registry: every View kind this build can draw, and every tag it has retired.

A saved layout names each Area's View by a kind tag (`layout.tree.ViewKind`).
The layout package treats that tag as opaque. It checks the tag's syntax and
keeps it unchanged, but has no list of View kinds (`PL-R1WQ` Q1, project
owner, 2026-09-27, ratified). This module is the one list. The adapter,
`app/area_layout.py`, looks up each Area's tag here when it builds the widget
tree. When this build does not register an Area's tag, that Area shows only
the failure notice, and the model keeps the tag. So a layout saved under
another build loses nothing when it is saved again (`ROADMAP.md`
§ "Completed: v0.6.0 - the layout is the reader's", Required scope entry 4).

**A tag is a string literal written once, below, beside its entry** (`PL-R1WQ`
Q3). It is never derived from a class name, a module path or a title. So
renaming a class, moving a module or rewording a title changes nothing that a
saved file can see. Such a change also cannot trigger the failure notice that
is meant for a View that is really missing.

**Renaming or removing a tag is a change to the saved file's meaning.** The old
tag goes into `RETIRED_TAGS` with the version that retired it. Where the View
was renamed rather than removed, the entry also holds the tag that the View
now has. A layout that names a retired tag then gets a notice that says which
of the two happened. A retired tag is never registered again, for this View or
any other. Blender keeps its retired editor numbers reserved in `eSpace_Type`
for the same reason: a saved file's tag must never come to mean a different
View (`PL-R1WQ` Q3).

**Some kinds must stay reachable in every layout** (`PL-50PZ`). `docs/INTERFACE.md`
§ "Minimum displayed outputs" lets a Workspace leave the agent accounting out,
but says it "must stay reachable in every layout, and must not be removable
from the application". `REQUIRED_REACHABLE` is that requirement as data. Each
kind it names must be registered, and its entry must carry
`required_reachable`. `required_kinds` checks both when this module is
imported, so a build that drops one fails at once. The View chooser in each
Area's header lists every registered kind, whatever the Workspace names. So a
registered kind is reachable from every Workspace by construction.

**Each entry holds the factory that builds its View** (`PL-TH35`). The
adapter calls the factory with a `ViewContext` for every Area that shows the
kind. So any registered View can be built in any Area, any number of times.
Each shipped entry names a View class from `app/views.py`, and that class is
its own factory. So this module imports the GUI toolkit through
`app/views.py`.

**Each entry declares the least size its View is shown at** (`PL-K285` Q1,
project owner, 2026-09-27, ratified). The size is in logical pixels, and it
is a constraint. The layout keeps an Area at least that size where it can.
An Area that the layout cannot give that size shows the size it needs
instead of showing the View (`layout/sizing.py`). The declared height is the
least height in which the View is worth showing, and it may be less than the
View's content needs. In an Area shorter than the content, the user scrolls
the View up and down inside the Area (`area_layout.ViewScroll`, `PL-CBYS`).
An entry that sets `whole` needs the height of its whole content instead,
so its View never scrolls (`PL-D5J4`). The width a View needs is the larger
of the declared width and the least width of the View's widget, so no View is
scrolled sideways. The shipped sizes are placeholders.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from anesthesia_sim.app.dashboard_frame import (
    AGENT_COST_VIEW_TITLE,
    CONCENTRATION_VIEW_TITLE,
    FORK_HEADING,
    SCHEMATIC_VIEW_TITLE,
    WASH_IN_VIEW_TITLE,
)
from anesthesia_sim.app.theme import CHART_LEAST_HEIGHT
from anesthesia_sim.app.view_contract import ViewFactory
from anesthesia_sim.app.views import (
    AccountingView,
    AgentCostView,
    BookmarksView,
    BranchView,
    CompartmentSchematicView,
    ConcentrationView,
    ParameterControlsView,
    WashInView,
)
from anesthesia_sim.layout.sizing import PixelSize
from anesthesia_sim.layout.tree import ViewKind

__all__ = [
    "AGENT_ACCOUNTING",
    "AGENT_COST",
    "BOOKMARKS",
    "BRANCH",
    "CHOOSE_A_VIEW",
    "COMPARTMENT_SCHEMATIC",
    "NO_DECLARED_MINIMUM",
    "CONCENTRATION_CHART",
    "MISSING_VIEW_TITLE",
    "UNBUILT_VIEW_TITLE",
    "PARAMETER_CONTROLS",
    "REGISTERED",
    "REQUIRED_REACHABLE",
    "RETIRED_TAGS",
    "WASH_IN",
    "RegisteredView",
    "RetiredTag",
    "at_sentence_start",
    "missing_view_text",
    "registry",
    "rename_offer_text",
    "required_kinds",
    "retirements",
    "pinned_run_absent_text",
    "pinned_run_absent_title",
    "too_small_short_text",
    "too_small_text",
    "too_small_title",
    "unbuilt_view_text",
]

# The tags. Each is written here once and never changed. The module
# docstring says what renaming one involves.
CONCENTRATION_CHART: Final = ViewKind("concentration_chart")
WASH_IN: Final = ViewKind("wash_in")
PARAMETER_CONTROLS: Final = ViewKind("parameter_controls")
AGENT_ACCOUNTING: Final = ViewKind("agent_accounting")
COMPARTMENT_SCHEMATIC: Final = ViewKind("compartment_schematic")
AGENT_COST: Final = ViewKind("agent_cost")
BOOKMARKS: Final = ViewKind("bookmarks")
BRANCH: Final = ViewKind("branch")

#: The first line of the notice an Area shows in place of a View this build
#: does not have (`PL-DB5G` Q2, project owner, 2026-10-11, ratified).
MISSING_VIEW_TITLE: Final = "This Area's View is not in this build."

#: The first line of the notice an Area shows when building its View failed.
#: A placeholder.
UNBUILT_VIEW_TITLE: Final = "This Area's View could not be built."

#: What every Area notice tells the user to do: the View chooser is the
#: first control of the Area's header, above the notice (`PL-DB5G` Q2).
CHOOSE_A_VIEW: Final = "Choose a View from the menu above."

#: The minimum size of an entry that declares none. Its View then needs only
#: its widget's own minimum size hint.
NO_DECLARED_MINIMUM: Final = PixelSize(0, 0)

# regex: a release number as `pyproject.toml` writes it, three whole numbers
# with no leading zero, as Semantic Versioning 2.0.0 item 2 requires. The notice
# shows this number to the user, and "0.07.0" would name a release that was
# never made (`PL-3WFF`). `[0-9]` matches only ASCII digits, where `\d` matches
# any Unicode digit.
_VERSION: Final = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


@dataclass(frozen=True)
class RegisteredView:
    """One View kind this build can draw.

    Attributes:
        kind: The tag a saved layout names the View by.
        title: The View's name as a user sees it.
        factory: Builds the View from its context, for each Area that shows
            the kind (`PL-TH35`).
        required_reachable: Whether `docs/INTERFACE.md` § "Values that must stay
            reachable" requires the View to stay reachable in every layout.
            `required_kinds` checks this field
            against `REQUIRED_REACHABLE`.
        minimum: The least size the View is shown at, in logical pixels,
            below the Area's header. The adapter never shows the View in a
            shorter Area, and never in an Area narrower than the larger of
            this width and the least width of the View's widget (`PL-K285`,
            `PL-CBYS`).
        whole: Whether the adapter holds the View's Area at the least height
            of the View's whole content where that is more than `minimum`,
            so the View never scrolls up and down inside its Area. A View
            sets it where a part scrolled out of sight would mislead: the
            concentration chart's plot, the Parameters View's row of dials
            for each run, and the Branch View's control or the caption that
            replaces it (`PL-D5J4`).

    Raises:
        TypeError: `kind` is not a `ViewKind`, `title` is not a `str`,
            `factory` cannot be called, `required_reachable` or `whole` is
            not a `bool`, or `minimum` is not a `PixelSize`.
        ValueError: `title` is empty or only spaces.
    """

    kind: ViewKind
    title: str
    factory: ViewFactory
    required_reachable: bool = False
    minimum: PixelSize = NO_DECLARED_MINIMUM
    whole: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.kind, ViewKind):
            raise TypeError(f"a View's kind is a ViewKind, not {type(self.kind).__name__}")

        if not isinstance(self.title, str):
            raise TypeError(f"a View's title is a str, not {type(self.title).__name__}")

        if not self.title.strip():
            raise ValueError(f"the View of kind {self.kind!r} has no title")

        if not callable(self.factory):
            raise TypeError(
                f"the View of kind {self.kind!r} has a factory that cannot be called: "
                f"{type(self.factory).__name__}"
            )

        if not isinstance(self.required_reachable, bool):
            raise TypeError(
                "whether a View must stay reachable is a bool, not "
                f"{type(self.required_reachable).__name__}"
            )

        if not isinstance(self.minimum, PixelSize):
            raise TypeError(
                f"the View of kind {self.kind!r} declares a minimum that is not a PixelSize: "
                f"{type(self.minimum).__name__}"
            )

        if not isinstance(self.whole, bool):
            raise TypeError(
                "whether a View's Area holds its whole content is a bool, not "
                f"{type(self.whole).__name__}"
            )


@dataclass(frozen=True)
class RetiredTag:
    """A tag no View has any more, and what became of the View that had it.

    Attributes:
        kind: The retired tag.
        version: The release that retired it, such as "0.7.0".
        successor: The tag the View has now, where it was renamed, or None
            where it was removed.

    Raises:
        TypeError: `kind` or `successor` is not a `ViewKind`, or `version` is
            not a `str`.
        ValueError: `version` is not a release number of three dot-separated
            whole numbers, or `successor` is `kind` itself.
    """

    kind: ViewKind
    version: str
    successor: ViewKind | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.kind, ViewKind):
            raise TypeError(f"a retired tag is a ViewKind, not {type(self.kind).__name__}")

        if not isinstance(self.version, str):
            raise TypeError(f"a release number is a str, not {type(self.version).__name__}")

        if _VERSION.fullmatch(self.version) is None:
            raise ValueError(
                f"the tag {self.kind!r} was retired in a release written as three "
                f"dot-separated whole numbers with no leading zero, not {self.version!r}"
            )

        if self.successor is not None and not isinstance(self.successor, ViewKind):
            raise TypeError(
                f"a successor tag is a ViewKind or None, not {type(self.successor).__name__}"
            )

        if self.successor == self.kind:
            raise ValueError(f"the tag {self.kind!r} cannot be renamed to itself")


def registry(*views: RegisteredView) -> Mapping[str, RegisteredView]:
    """Return a read-only registry of `views`, keyed by each one's tag.

    Raises:
        TypeError: an entry is not a `RegisteredView`.
        ValueError: two entries share a tag.
    """

    entries: dict[str, RegisteredView] = {}

    for view in views:
        if not isinstance(view, RegisteredView):
            raise TypeError(f"a registry holds RegisteredView entries, not {type(view).__name__}")

        if view.kind in entries:
            raise ValueError(f"two Views are registered under the tag {view.kind!r}")

        entries[view.kind] = view

    return MappingProxyType(entries)


def retirements(
    registered: Mapping[str, RegisteredView], *retired: RetiredTag
) -> Mapping[str, RetiredTag]:
    """Return a read-only table of `retired`, keyed by tag and checked against `registered`.

    Raises:
        TypeError: an entry is not a `RetiredTag`.
        ValueError: a tag is retired twice; a retired tag is registered,
            which would let a saved file's tag mean a different View; or a
            successor is not registered, which would send a user to a View
            this build does not have.
    """

    entries: dict[str, RetiredTag] = {}

    for tag in retired:
        if not isinstance(tag, RetiredTag):
            raise TypeError(
                f"a retirement table holds RetiredTag entries, not {type(tag).__name__}"
            )

        if tag.kind in entries:
            raise ValueError(f"the tag {tag.kind!r} is retired twice")

        if tag.kind in registered:
            raise ValueError(
                f"the tag {tag.kind!r} is both retired and registered; a retired tag is never "
                "given to a View again"
            )

        if tag.successor is not None and tag.successor not in registered:
            raise ValueError(
                f"the tag {tag.kind!r} was renamed to {tag.successor!r}, which no View is "
                "registered under"
            )

        entries[tag.kind] = tag

    return MappingProxyType(entries)


def required_kinds(
    registered: Mapping[str, RegisteredView], *required: ViewKind
) -> tuple[ViewKind, ...]:
    """Return the kinds in `required`, once `registered` marks each as required to stay reachable.

    `docs/INTERFACE.md` § "Values that must stay reachable" requires some Views
    to stay reachable in every layout and not to be removable from the
    application. The chooser lists every
    registered kind, so what can make one unreachable is a build that no
    longer registers it. This check is run on the shipped registry when this
    module is imported, so such a build fails before it draws anything.

    Raises:
        TypeError: a kind is not a `ViewKind`.
        ValueError: a kind is named twice; a required kind is not registered,
            or its entry does not carry `required_reachable`; or an entry
            carries `required_reachable` and is not in `required`, so the
            flag and the requirement would disagree.
    """

    for kind in required:
        if not isinstance(kind, ViewKind):
            raise TypeError(f"a required View kind is a ViewKind, not {type(kind).__name__}")

    if len(set(required)) != len(required):
        raise ValueError("a View kind is required to stay reachable twice")

    for kind in required:
        if kind not in registered:
            raise ValueError(
                f"the View kind {kind!r} must stay reachable in every layout, and this build "
                "does not register it (docs/INTERFACE.md, Minimum displayed outputs)"
            )

        if not registered[kind].required_reachable:
            raise ValueError(
                f"the View kind {kind!r} must stay reachable in every layout, and its entry "
                "does not carry required_reachable"
            )

    flagged = [kind for kind, view in registered.items() if view.required_reachable]
    extra = [kind for kind in flagged if kind not in required]

    if extra:
        raise ValueError(
            f"the View kinds {extra!r} carry required_reachable, and no requirement names them"
        )

    return tuple(required)


# The least height at which most Views are shown, below the Area's header. It
# holds a View's heading and a few rows under it, and the user scrolls to
# the rest. It is a placeholder that `PL-CBYS` chose. A larger value makes the
# dashboard's page scroll in a larger window. At 120 px the shipped right-hand
# column, which holds Parameters over two such Views, needed 497 px, and a
# 1366 by 768 window gives the Areas 488 px, so the page scrolled 9 px. At
# 110 px the column needs 477 px.
_LEAST_HEIGHT_PX: Final = 110

# The concentration chart declares only its plot's least height. Its entry
# carries `whole`, so its Area is held at the least height of the View's whole
# content, read from the View's own layout: the heading, the key, every
# advisory shown above the plot and the plot (`PL-D5J4`). The chart's Area so
# keeps the plot whole, and a neighbor gives up the room (`PL-CBYS`, project
# owner, 2026-11-11: the long plot is kept). The Area grows while an advisory
# or a second run's notice is shown. Keeping room for every advisory all the
# time would leave the plot unmoved, but Induction at 1366 by 768 with two
# runs has no room to spare for it (`PL-S6CP`, project owner, 2026-11-22,
# ratified).

# The Parameters View's least height, which is one run's row of controls. The
# row was measured at 106 px with the offscreen font and rounded up (`PL-4JCC`).
# The View's entry carries `whole`, so its Area also grows to hold a second
# run's row. A shipped Workspace that gives the View a small share holds its
# Area at that height at every window size, and its neighbors take the rest.
_CONTROLS_LEAST_HEIGHT_PX: Final = 110

#: Every View kind this build can draw, in the order the View chooser lists
#: them. The titles and the minimum sizes are placeholders.
REGISTERED: Final = registry(
    RegisteredView(
        CONCENTRATION_CHART,
        CONCENTRATION_VIEW_TITLE,
        ConcentrationView,
        minimum=PixelSize(420, CHART_LEAST_HEIGHT),
        whole=True,
    ),
    RegisteredView(
        WASH_IN, WASH_IN_VIEW_TITLE, WashInView, minimum=PixelSize(300, _LEAST_HEIGHT_PX)
    ),
    RegisteredView(
        PARAMETER_CONTROLS,
        "Parameters",
        ParameterControlsView,
        minimum=PixelSize(220, _CONTROLS_LEAST_HEIGHT_PX),
        whole=True,
    ),
    RegisteredView(
        AGENT_ACCOUNTING,
        "Agent accounting",
        AccountingView,
        required_reachable=True,
        minimum=PixelSize(220, _LEAST_HEIGHT_PX),
    ),
    RegisteredView(
        COMPARTMENT_SCHEMATIC,
        SCHEMATIC_VIEW_TITLE,
        CompartmentSchematicView,
        minimum=PixelSize(480, _LEAST_HEIGHT_PX),
    ),
    RegisteredView(
        AGENT_COST, AGENT_COST_VIEW_TITLE, AgentCostView, minimum=PixelSize(320, _LEAST_HEIGHT_PX)
    ),
    RegisteredView(BOOKMARKS, "Bookmarks", BookmarksView, minimum=PixelSize(220, _LEAST_HEIGHT_PX)),
    RegisteredView(
        BRANCH, FORK_HEADING, BranchView, minimum=PixelSize(220, _LEAST_HEIGHT_PX), whole=True
    ),
)

#: The View kinds `docs/INTERFACE.md` § "Minimum displayed outputs" requires to
#: stay reachable in every layout: the agent accounting. Checked against
#: `REGISTERED` here, so a build that drops it fails on import.
REQUIRED_REACHABLE: Final = required_kinds(REGISTERED, AGENT_ACCOUNTING)

#: Every tag a View has had and no longer has. None has been retired yet.
RETIRED_TAGS: Final = retirements(REGISTERED)


def unbuilt_view_text(
    kind: ViewKind, error: Exception, registered: Mapping[str, RegisteredView] = REGISTERED
) -> str:
    """The body of the notice an Area shows when the factory for `kind` raised `error`.

    It names the View by its title and the error by its type and message, so
    the failure can be traced, and it tells the user to choose a View.

    Raises:
        KeyError: `kind` is not in `registered`.
    """

    title = registered[kind].title

    return f"Building '{title}' failed: {type(error).__name__}: {error}. {CHOOSE_A_VIEW}"


def at_sentence_start(text: str) -> str:
    """Return `text` with its first letter in upper case, as the start of a sentence is written."""

    return text[:1].upper() + text[1:]


def pinned_run_absent_title(run_name: str) -> str:
    """The title of the notice every Area of a Workspace shows while its pinned run is not open.

    `run_name` is the run's name as `dashboard_frame.pinned_run_label` renders
    it, which gives no number for a run of an earlier session (`PL-7H9X`).
    The wording is a placeholder, decided by `PL-2KXB`.
    """

    return at_sentence_start(f"{run_name} is not open.")


def pinned_run_absent_text(run_name: str) -> str:
    """The body of the pinned-run notice: why no run is shown, and how to show the open runs.

    No other run is shown in the pinned run's place (`PL-WV9K` Q6).
    """

    return (
        f"This Workspace is pinned to {run_name}, so its Views show no run. Unpin it "
        "from the Workspace's tab to show the runs that are open."
    )


def too_small_title(title: str) -> str:
    """The title of the notice an Area shows while it is too small for the View `title`.

    The wording was decided in `PL-DB5G` Q3.
    """

    return f"Too small for {title}."


def too_small_text(
    needed: PixelSize,
    available: PixelSize,
    *,
    border_can_enlarge: bool,
    run_details_shown: bool = False,
) -> str:
    """The body of the notice an Area shows while it is too small for its View.

    `needed` is the least size the View is drawn at, and `available` is the
    size the Area has below its header. Both are sizes on screen, in whole
    logical pixels, and neither is a value from a run. The wording was
    decided in `PL-DB5G` Q3.

    The body ends with what a user can do. Where no border can give the Area
    the room, as in a page that scrolls, the body says to make the window
    taller in place of dragging a border (`border_can_enlarge`, `PL-GWTR`).
    NUREG-0700 Rev. 3 guideline 2.7.3-1 asks a message to state the operations
    that can follow it (O'Hara, US Nuclear Regulatory Commission, 2020, p. 2-86),
    and a border drag that cannot enlarge the Area is not one of them.

    While a halted run's failure details are open above the Areas
    (`run_details_shown`), the body names hiding them first, because the open
    details take the room the Area lacks (`PL-95TL`). It describes the action
    rather than the button, as Microsoft's Writing Style Guide asks
    ("Formatting text in instructions": "Avoid talking about UI elements.
    Instead, describe what the customer needs to do.").

    Raises:
        TypeError: `needed` or `available` is not a `PixelSize`.
    """

    for size in (needed, available):
        if not isinstance(size, PixelSize):
            raise TypeError(f"a size on screen is a PixelSize, not {type(size).__name__}")

    remedy = "Drag a border to enlarge it" if border_can_enlarge else "Make the window taller"

    if run_details_shown:
        remedy = f"Hide the failure details, {remedy[0].lower()}{remedy[1:]}"

    return (
        f"It needs at least {needed.width_px} by {needed.height_px} px; this Area is "
        f"{available.width_px} by {available.height_px}. {remedy}, "
        "or choose a smaller View from the menu above."
    )


def too_small_short_text(needed: PixelSize, available: PixelSize) -> str:
    """Return the short body of the too-small notice, for an Area held at its floor.

    An Area held at its floor is too short to show the full text from `too_small_text`.
    So this short body states only the two sizes: the size the View needs and the size the
    Area has. It leaves out the advice to drag a border or choose a smaller View. `needed`
    and `available` mean what they mean in `too_small_text`. The wording is a placeholder
    that `PL-Y65Q` route B chose. The project owner ruled on 2026-10-18 that look and
    wording are placeholders while the structure is built.

    Raises:
        TypeError: `needed` or `available` is not a `PixelSize`.
    """

    for size in (needed, available):
        if not isinstance(size, PixelSize):
            raise TypeError(f"a size on screen is a PixelSize, not {type(size).__name__}")

    return (
        f"Needs {needed.width_px} by {needed.height_px} px; "
        f"has {available.width_px} by {available.height_px}."
    )


def missing_view_text(
    kind: ViewKind,
    registered: Mapping[str, RegisteredView] = REGISTERED,
    retired: Mapping[str, RetiredTag] = RETIRED_TAGS,
) -> str:
    """The body of the notice an Area shows when its View kind is not in `registered`.

    The body names the saved tag, says what became of it, tells the user
    to choose a View from the chooser above, and says that the tag is kept
    until they do. The wording was decided in `PL-DB5G` Q2.

    Raises:
        TypeError: `kind` is not a `ViewKind`.
        ValueError: `kind` is registered, so no notice is due.
    """

    if not isinstance(kind, ViewKind):
        raise TypeError(f"a View kind is a ViewKind, not {type(kind).__name__}")

    if kind in registered:
        raise ValueError(f"the View kind {kind!r} is registered, so its Area draws it")

    saved = f"It was saved as the View kind '{kind}'."
    tag = retired.get(kind)

    if tag is None:
        fate = "This build does not know it."
    elif tag.successor is None:
        fate = f"That View was removed in version {tag.version}."
    else:
        fate = (
            f"That View was renamed in version {tag.version}, and is now "
            f"'{registered[tag.successor].title}'."
        )

    return f"{saved} {fate} {CHOOSE_A_VIEW} The saved name is kept until you do."


def rename_offer_text(
    kind: ViewKind,
    registered: Mapping[str, RegisteredView] = REGISTERED,
    retired: Mapping[str, RetiredTag] = RETIRED_TAGS,
) -> str | None:
    """The label of the button that shows a renamed View under its new tag, or None.

    A saved tag whose View was renamed is offered the new tag explicitly and
    never mapped to it silently (`PL-R1WQ` Q3). A tag that was removed, or
    that this build does not know, has no offer. The wording is a placeholder.

    Raises:
        TypeError: `kind` is not a `ViewKind`.
        ValueError: `kind` is registered, so no notice is due.
    """

    if not isinstance(kind, ViewKind):
        raise TypeError(f"a View kind is a ViewKind, not {type(kind).__name__}")

    if kind in registered:
        raise ValueError(f"the View kind {kind!r} is registered, so its Area draws it")

    tag = retired.get(kind)

    if tag is None or tag.successor is None:
        return None

    return f"Show '{registered[tag.successor].title}'"

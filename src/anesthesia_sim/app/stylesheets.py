"""Every stylesheet a widget under `app/` is given, composed from `app/theme.py`'s values.

A visual decision is made once, here: how a panel's surface is drawn, what a
selector's popup looks like, which theme color each state of a control takes.
Each function returns the text that is passed to a `setStyleSheet` call.
Every such call under `app/` passes the result of one of these functions, and
`tests/unit/test_stylesheets.py` enforces that. Where a widget's role decides
its color, the widget still names the color, as a caption does with
`foreground_stylesheet(MUTED)`. So the method that `tools/contrast_check.py`
cites for a color pair is still the place where that pair is chosen.

**Nothing here imports a toolkit, and nothing needs one** (`PL-Y4YX`; project
owner, 2026-10-03, ratified, over composing these in `app/theme.py`, and over
that file importing the toolkit to become the styling layer). Each composer
takes the theme's values and returns a string, so it can be imported and
tested without a display, as the values can. This module sits beside
`theme.py` rather than inside it because the strings are written in Qt's
selector vocabulary, such as `QComboBox QAbstractItemView` and
`QSlider::handle:horizontal`. That vocabulary is the toolkit's styling
language even where nothing imports the toolkit, while `theme.py` is meant to
hold values alone. The few bare pixel spacings inside the strings are the
interim decision that D9 accepts. The interface pass, planned-milestone item
33 in `ROADMAP.md`, will decide the spacing rhythm that replaces them.
"""

from anesthesia_sim.app.theme import (
    ACCENT,
    BACKGROUND,
    CONTROL_BORDER_WIDTH,
    GRIDLINE,
    INK,
    MENU_ARROW_GAP,
    MENU_ARROW_ROOM,
    MENU_ARROW_SIZE,
    MUTED,
    NOTE_BUTTON_SIDE,
    PANEL,
    PANEL_RADIUS,
    PRIMARY,
    VIEW_CHOOSER_PADDING_LEFT,
    VIEW_CHOOSER_PADDING_Y,
    AgentColorScheme,
)


def foreground_stylesheet(color: str) -> str:
    """A widget's foreground in one theme color: a label's text, a check box's, a rule's line.

    Args:
        color: The value of a `theme.py` color name. The color reaches the
            widget through this string, never as a literal.

    Returns:
        The stylesheet.
    """

    return f"color: {color};"


def page_stylesheet(object_name: str) -> str:
    """The page behind the panels: BACKGROUND, scoped to one widget so its children keep theirs."""

    return f"QWidget#{object_name} {{ background-color: {BACKGROUND}; }}"


def scroll_area_stylesheet() -> str:
    """A scroll area in BACKGROUND, the page's own color."""

    return f"QScrollArea {{ background-color: {BACKGROUND}; }}"


def clear_scroll_area_stylesheet() -> str:
    """A scroll area that paints no surface, so the surface it sits on shows through it.

    The page's scroll area declares BACKGROUND, and Qt applies that rule to
    every scroll area inside the page. A scroll area that sits on a panel
    declares this rule, so that the panel's own surface shows behind its rows.
    """

    return "QScrollArea { background-color: transparent; }"


def heading_surface_stylesheet(object_name: str, *, drawn: bool = True) -> str:
    """The panel's color with square corners, scoped to one widget, for a heading drawn over rows.

    A heading that stays in view while its rows scroll under it covers those
    rows (`app/pinned_heading.py`). Square corners leave no gap through which
    a scrolled row could show. Where `drawn` is False the result is empty, for
    a heading whose own rows draw their surfaces while it covers no row, such
    as an Area's header and pinned row (`PL-DKQ5`).
    """

    return f"QWidget#{object_name} {{ background-color: {PANEL}; }}" if drawn else ""


def panel_stylesheet(object_name: str) -> str:
    """The panel surface: PANEL, rounded, scoped to one widget so its children keep their own."""

    return (
        f"QWidget#{object_name} {{ background-color: {PANEL}; border-radius: {PANEL_RADIUS}px; }}"
    )


def slider_stylesheet() -> str:
    """The slider's track and thumb in the theme's colors.

    The filled part of the track is `ACCENT`, the color that `PL-W8DQ`
    measures for it. Qt paints a styled sub-page only inside a groove that
    is itself styled, and a styled groove draws no thumb of its own. So
    this stylesheet styles all three parts: the unfilled track in
    `GRIDLINE`, the color of the chart's grid lines, and the thumb as a
    `PANEL` disc edged in `MUTED`.
    """

    return (
        f"QSlider::groove:horizontal {{ background: {GRIDLINE}; height: 4px; "
        f"border-radius: 2px; }} "
        f"QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }} "
        f"QSlider::handle:horizontal {{ background: {PANEL}; border: 1px solid {MUTED}; "
        f"width: 14px; margin: -6px 0; border-radius: 8px; }}"
    )


def popup_stylesheet() -> str:
    """The list a selector opens: PANEL fill, INK rows, a PRIMARY selection.

    A combo box declares its *closed* surface in a stylesheet. The two view
    controls use `selector_stylesheet`, and the agent selector uses the
    running agent's ISO 5360 pair, `agent_selector_stylesheet`. A stylesheet
    on a widget makes everything inside the widget take its colors from the
    application palette rather than from the widget. The popup is a child
    item view, so it drew the host appearance's surface however the selector
    itself was styled. That was the defect in `PL-0NVN`.

    **This is a stylesheet rule rather than a palette on the view, because a
    palette there does not survive the widget being laid out.** A palette set
    on `QComboBox.view()` where the selector is built reads back correctly
    until the selector is added to a layout. At that point the popup is
    reparented, its palette re-resolves from the application's palette, and
    the declaration silently disappears. This was measured, after first
    shipping that way. Reparenting cannot undo a rule, and a rule is Qt's own
    documented idiom for the popup.

    The rule does not change the color of each item. The three agent rows
    carry their ISO 5360 fill and foreground as `BackgroundRole` and
    `ForegroundRole`. The item delegate paints those colors from the model
    over whatever the view's own background is.
    """

    return (
        f"QComboBox QAbstractItemView {{ background-color: {PANEL}; color: {INK}; "
        f"selection-background-color: {PRIMARY}; selection-color: {PANEL}; }}"
    )


# A selector's padding leaves room on the right for the arrow that marks its
# list, as the View chooser's does (`view_chooser_stylesheet`).
_SELECTOR_PADDING = f"4px {MENU_ARROW_ROOM}px 4px 8px"


def _drop_down_stylesheet() -> str:
    """Return the rule that stops the platform style drawing a selector's arrow button.

    A style sheet that draws a combo box's frame must also draw its drop-down
    button, which Qt treats as a part with a rule of its own, `::drop-down`
    (Qt 6, "Qt Style Sheets Reference", the QComboBox entry). Without that
    rule Qt asks the platform style to draw its usual button inside the
    sheet's rounded frame. The button's edge and shadow then showed as a
    bracket in the frame's right corner, under Fusion and on the owner's Mac
    (`PL-9389`). This rule gives the button no border and no fill, so nothing
    is drawn there. `SelectorComboBox` draws the arrow in that space instead.
    """

    return (
        "QComboBox::drop-down { subcontrol-origin: padding; subcontrol-position: center right; "
        f"width: {MENU_ARROW_ROOM}px; border: none; "
        "background: transparent; } "
    )


def selector_stylesheet() -> str:
    """A combo box a user reads rather than merely operates: PANEL fill, MUTED edge, INK text.

    The playback-rate and time-base selectors name the rate at which the
    clock is advancing and how much of the run is on screen.
    `docs/INTERFACE.md` § "Minimum displayed outputs" requires both to be
    displayed (`PL-SN2C`), so their surface is set here
    rather than left to the platform style. `tools/contrast_check.py`
    measures INK on PANEL for the text, and MUTED against each selector's own
    surroundings for the border. Both measurements are valid only because
    the colors are these.
    """

    return (
        f"QComboBox {{ background-color: {PANEL}; color: {INK}; "
        f"border: {CONTROL_BORDER_WIDTH}px solid {MUTED}; "
        f"border-radius: {PANEL_RADIUS}px; padding: {_SELECTOR_PADDING}; }} "
        + _drop_down_stylesheet()
        + popup_stylesheet()
    )


def view_chooser_stylesheet() -> str:
    """Return the style sheet for the View chooser, a flat menu button in an Area's header.

    `PL-RBXL` Q1 decided its look. At rest it has no frame and no fill, so the
    title looks like the header's own text, INK on the header's PANEL. Under the
    pointer, and while its menu is open, it is filled in BACKGROUND, the
    page's color, with the title still in INK. While it has the keyboard
    focus, it has a 1px INK border. At rest the border is 1px and transparent,
    so the title does not move when the focus border appears.
    `tools/contrast_check.py` measures INK on both surfaces.

    The arrow that marks the menu sits in the right padding, centered on the
    title's line, as Blender's Editor Type selector draws its arrow after the
    icon. When the platform style placed the arrow, it sat at the bottom right
    corner, over the title's last letters (`PL-R5G4`). The arrow's size and gap
    are placeholders.
    """

    return (
        f"QToolButton {{ color: {INK}; background-color: transparent; "
        f"border: {CONTROL_BORDER_WIDTH}px solid transparent; border-radius: {PANEL_RADIUS}px; "
        f"padding: {VIEW_CHOOSER_PADDING_Y}px {MENU_ARROW_ROOM}px "
        f"{VIEW_CHOOSER_PADDING_Y}px {VIEW_CHOOSER_PADDING_LEFT}px; }} "
        f"QToolButton:hover, QToolButton:open {{ background-color: {BACKGROUND}; }} "
        f"QToolButton:focus {{ border-color: {INK}; }} "
        "QToolButton::menu-indicator { subcontrol-origin: padding; "
        f"subcontrol-position: center right; right: {MENU_ARROW_GAP}px; "
        f"width: {MENU_ARROW_SIZE}px; height: {MENU_ARROW_SIZE}px; }}"
    )


def workspace_tab_stylesheet() -> str:
    """Return the style of a Workspace tab, with the active tab in bold INK over a PRIMARY line.

    `PL-QW1Z` Q2 decided its look. A tab has no fill, so its label sits on the
    page's BACKGROUND. An inactive tab is MUTED and regular, and turns INK
    under the pointer. The active tab is INK and bold, with a 2px PRIMARY line
    along its lower edge, so weight and shape tell it apart as well as color.
    A tab with the keyboard focus has a 1px INK edge on its other three sides.
    At rest those sides have a transparent edge of the same width, so the
    label does not move when the focus arrives. `tools/contrast_check.py`
    measures each pair on BACKGROUND.
    """

    return (
        f"QToolButton {{ color: {MUTED}; background-color: transparent; font-weight: normal; "
        "border: 1px solid transparent; border-bottom: 2px solid transparent; "
        "padding: 2px 10px; } "
        f"QToolButton:hover {{ color: {INK}; }} "
        f"QToolButton:checked {{ color: {INK}; font-weight: bold; "
        f"border-bottom-color: {PRIMARY}; }} "
        f"QToolButton:focus {{ border-left-color: {INK}; border-top-color: {INK}; "
        f"border-right-color: {INK}; }}"
    )


def workspace_separator_stylesheet() -> str:
    """The rule between the shipped Workspaces' tabs and the user's own, in MUTED.

    `PL-QW1Z` Q4 asked for a GRIDLINE rule. But GRIDLINE's contrast on
    BACKGROUND is less than the 3:1 that WCAG SC 1.4.11 requires, and this rule
    is the one thing on screen that shows where the shipped tabs end. So it is
    drawn in MUTED, which `tools/contrast_check.py` measures on BACKGROUND
    (`PL-2KXB`).
    """

    return f"background-color: {MUTED};"


def entry_note_stylesheet(object_name: str) -> str:
    """The note below a setting's box: a PANEL surface edged in MUTED, as a menu draws (`PL-KCQX`).

    The note is drawn over whatever lies under the box, which is often another
    PANEL surface, so its edge is what shows where it ends.
    `tools/contrast_check.py` measures MUTED on PANEL for that edge, as for a
    menu's, and the note's text is INK on PANEL.
    """

    return (
        f"QFrame#{object_name} {{ background-color: {PANEL}; border: 1px solid {MUTED}; "
        f"border-radius: {PANEL_RADIUS}px; }}"
    )


def menu_stylesheet() -> str:
    """A menu a button opens: PANEL fill, INK entries, a PRIMARY selection, as a popup draws.

    An entry that is unavailable, such as a join the layout cannot make, is
    drawn in MUTED, so it looks unavailable rather than like an entry that
    does nothing (`PL-2KXB`). `tools/contrast_check.py` measures MUTED on
    PANEL at the full text minimum.
    """

    return (
        f"QMenu {{ background-color: {PANEL}; color: {INK}; border: 1px solid {MUTED}; }} "
        f"QMenu::item:selected {{ background-color: {PRIMARY}; color: {PANEL}; }} "
        f"QMenu::item:disabled {{ color: {MUTED}; }}"
    )


def transport_button_stylesheet() -> str:
    """Give Start, Pause and Reset a PANEL fill, MUTED edge and INK or MUTED label in both states.

    These colors are declared rather than left to the platform style, because
    under macOS Dark that style made the run controls unreadable (`PL-DHBX`). A
    button that sets no foreground takes one from the `ButtonText` role of Qt's
    palette, and that role holds the *host appearance's* value rather than this
    interface's. Under macOS Dark it is near-white, while every surface this
    interface draws around the button stays in the light theme. So the labels
    became white on white.

    **The disabled state is declared as well, because the project owner's
    screenshots showed the disabled button failing as the enabled one had.**
    The first fix declared `:enabled` only. It left the disabled button
    entirely to the platform, relying on a decision of 2026-09-16 (`PL-NGF7`)
    and on the exemption in WCAG 2.2 SC 1.4.3 for text in an inactive
    component. On `0.4.26+g22bc6d82` the disabled button was then the
    invisible one: Start while running, and Pause while paused. The reasoning
    behind the 2026-09-16 decision did not account for an invisible button.
    Under a dark host appearance, the platform's disabled gray is not merely
    low in contrast but absent. An exemption from a contrast *minimum* does not
    permit a control to disappear.

    So the disabled label is `MUTED`, which is **5.00:1 on PANEL**. That
    fully meets the 4.5:1 that SC 1.4.3 requires for normal text, so no
    exemption is claimed for it. SC 1.4.11 does exempt inactive components:
    its text reads "except for inactive components", and its Understanding
    document says that controls "not available for user interaction (e.g., a
    disabled control in HTML) are not required to meet contrast
    requirements". Both were read on 2026-11-09 in the W3C's own repository,
    https://github.com/w3c/wcag at commit `c9ea04d4`
    (`guidelines/sc/21/non-text-contrast.html` and
    `understanding/21/non-text-contrast.html`). That exemption, too, permits
    low contrast and not an invisible button, so the label meets the minimum
    outright.

    **The enabled and disabled states are not told apart by color alone.**
    The color rules in `.claude/rules/ui-color.md` ask for a second channel
    (judgment 2), and the row already carries one in text. The status text
    beside these three buttons (`_status_text`) says "Running" or "Paused",
    and that state decides which button is unavailable. Both the word and the
    unavailable button are derived from the same flag by
    `dashboard_frame.transport`. A user who cannot tell INK from MUTED can
    read the state from the word instead of from the buttons.

    The edge stays `MUTED` in both states, because the edge is what shows the
    control's boundary. The fill cannot show it, since `PANEL` on
    `BACKGROUND` is 1.07:1. A user-interface component needs the 3:1 that SC
    1.4.11 sets, and `MUTED` meets it at 4.65:1 against the row behind it.
    Softening the edge for the disabled state would have added a second
    visual channel but lost the boundary.

    **A pressed button is drawn in reverse, its label in `PANEL` on an `INK`
    fill** (`PL-CXYV`). A sheet that declares no pressed state draws none, so
    a user who clicked Start saw no response from the button. A
    `BACKGROUND` fill was tried first, but it differs from `PANEL` by only
    about 1.07:1, too little to see. `RunView` also
    gives each button a `FocusRing`, because the mark that Fusion draws for the
    keyboard focus is a pale fill behind the label that is hard to see.

    `tools/contrast_check.py` measures all three pairs. A check enforces this
    (`check_authored_disabled_colours_are_measured`), and accepts a
    `:disabled` rule only from a function that a requirement cites.
    """

    return (
        f"QPushButton {{ background-color: {PANEL}; "
        f"border: {CONTROL_BORDER_WIDTH}px solid {MUTED}; "
        f"border-radius: {PANEL_RADIUS}px; padding: 4px 12px; }} "
        f"QPushButton:enabled {{ color: {INK}; }} "
        f"QPushButton:pressed {{ background-color: {INK}; color: {PANEL}; border-color: {INK}; }} "
        f"QPushButton:disabled {{ color: {MUTED}; }}"
    )


def note_button_stylesheet() -> str:
    """Draw the round "i" button that shows a line: an INK letter on PANEL inside a MUTED ring.

    It takes the transport buttons' colors, because it sits in their row on
    the same page surface (`transport_button_stylesheet`). The MUTED edge is
    what shows the button's boundary against the row, and a press draws the
    button in reverse, as a transport button is drawn. The button is never
    disabled, so it declares no disabled state. Its radius is half its side,
    which makes it a circle.
    """

    return (
        f"QPushButton {{ color: {INK}; background-color: {PANEL}; "
        f"border: {CONTROL_BORDER_WIDTH}px solid {MUTED}; "
        f"border-radius: {NOTE_BUTTON_SIDE // 2}px; padding: 0px; font-weight: bold; }} "
        f"QPushButton:pressed {{ background-color: {INK}; color: {PANEL}; border-color: {INK}; }}"
    )


def outlined_button_stylesheet() -> str:
    """The secondary action: INK on PANEL inside an INK border.

    `NewCaseDialog`'s discard button is drawn in this style, and
    `tools/contrast_check.py` measures the style's colors on that button. So
    the other buttons drawn the same way declare no color of their own.
    """

    return (
        f"QPushButton {{ color: {INK}; background-color: {PANEL}; "
        f"border: 1px solid {INK}; border-radius: {PANEL_RADIUS}px; padding: 6px 12px; }}"
    )


def filled_button_stylesheet() -> str:
    """The primary action: PANEL on PRIMARY, as `NewCaseDialog`'s keep button draws."""

    return (
        f"QPushButton {{ color: {PANEL}; background-color: {PRIMARY}; "
        f"border: 1px solid {PRIMARY}; border-radius: {PANEL_RADIUS}px; padding: 6px 12px; }}"
    )


def agent_surface_stylesheet(object_name: str, scheme: AgentColorScheme) -> str:
    """A frame filled in the agent's color and edged in its foreground.

    The edge is what keeps a sevoflurane badge visible at all. The badge's
    fill is 1.27:1 against the page, so without a border the colored region
    that a user is meant to recognize loses its shape (`PL-GNN1`).
    """

    return (
        f"QFrame#{object_name} {{ background-color: {scheme.fill}; color: {scheme.foreground}; "
        f"border: 1px solid {scheme.foreground}; border-radius: {PANEL_RADIUS}px; }}"
    )


def agent_text_stylesheet(scheme: AgentColorScheme) -> str:
    """A label in the agent's foreground over its fill."""

    return f"color: {scheme.foreground}; background-color: {scheme.fill};"


def agent_selector_stylesheet(scheme: AgentColorScheme) -> str:
    """The agent selector in the running agent's pair, edged in its foreground.

    The popup that the selector opens is not in the agent's colors and does
    not change with the agent. It lists all three agents, and each row
    carries its own ISO 5360 fill as item data. So the list's own surface
    uses the interface's colors (`popup_stylesheet`). The popup rule is
    appended here, rather than set once at construction, so that it
    survives the selector being laid out (`PL-0NVN`).
    """

    return (
        f"QComboBox {{ background-color: {scheme.fill}; color: {scheme.foreground}; "
        f"border: {CONTROL_BORDER_WIDTH}px solid {scheme.foreground}; "
        f"border-radius: {PANEL_RADIUS}px; "
        f"padding: {_SELECTOR_PADDING}; font-weight: bold; }} "
        + _drop_down_stylesheet()
        + popup_stylesheet()
    )

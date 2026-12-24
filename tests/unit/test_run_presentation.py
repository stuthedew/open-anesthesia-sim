"""Unit tests for `app/run_presentation.py`: the one value a run's panel is written from.

No test here builds a widget. Each builds a real `SimulationController`,
advances it by the one-second step, and checks the `RunPresentation` that
`drawn_run` or `halted_run` returns. `RunView.show_presentation` writes that
value and decides nothing, so what a user sees on a frame and on a halt is
decided here.

The tests of a halt check the compartment values as one value. A halt either
keeps all of them or withholds all of them. The tests that walk the fields
of `RunValues` use `dataclasses.fields`, so a field added later is checked
without an edit to this file (`PL-RF2S`).
"""

import json
from collections.abc import Iterator
from dataclasses import fields, is_dataclass, replace
from importlib.resources import files
from pathlib import Path
from typing import NoReturn

import pytest

from anesthesia_sim.app import run_presentation
from anesthesia_sim.app.agent_cost import WITHHELD_DELIVERED
from anesthesia_sim.app.bookmarks import TimeBookmark
from anesthesia_sim.app.chart_frame import (
    ChartFrame,
    PreviewRequest,
    RunInput,
    assemble_chart_frame,
)
from anesthesia_sim.app.chart_time_base import TIME_BASE_LADDER, ChartWindow
from anesthesia_sim.app.compartment_schematic import WITHHELD_SCHEMATIC
from anesthesia_sim.app.compartment_selection import CompartmentSelection
from anesthesia_sim.app.control_record import ControlInput
from anesthesia_sim.app.control_timeline import group_adjustments
from anesthesia_sim.app.controller import SettingPreview, SimulationController
from anesthesia_sim.app.dashboard_frame import (
    READOUT_PANELS,
    WITHHELD_ACCOUNTING,
    WITHHELD_CONCENTRATION_TEXT,
    WITHHELD_ELAPSED_TIME_TEXT,
    WITHHELD_MAC_MULTIPLE_TEXT,
    new_case_question,
)
from anesthesia_sim.app.failures import FailureKind, open_failure_log
from anesthesia_sim.app.formatting import ChartCeiling
from anesthesia_sim.app.playback import PlaybackRate
from anesthesia_sim.app.run_presentation import (
    KeptValues,
    NotBuilt,
    RunPanelState,
    RunPresentation,
    RunValues,
    ShownFrame,
    ValuesStanding,
    drawn_run,
    drawn_values,
    halted_run,
    kept_frames,
    kept_frames_match,
    kept_on_a_halt,
    shown_drawn,
    shown_without_a_frame,
    withheld_values,
)
from anesthesia_sim.app.run_series import COMPARTMENT_QUANTITIES
from anesthesia_sim.app_metadata import APP_BUILD_VERSION
from anesthesia_sim.core import uptake_system
from anesthesia_sim.core.agent_amount import AgentAmount
from anesthesia_sim.core.agent_simulation_validation import AgentSimulationValidator
from anesthesia_sim.core.concentration import Percent
from anesthesia_sim.core.exceptions import (
    AgentSimulationValidationError,
    SimulationConfigurationError,
)
from anesthesia_sim.core.parameters import parse_breathing_circuit_parameters
from anesthesia_sim.core.simulation_step import SIMULATION_STEP_S
from anesthesia_sim.core.supported_ranges import CaseInstant
from anesthesia_sim.layout.run_identity import RunId, RunIdentities
from anesthesia_sim.layout.store import USER_DIRECTORY_VARIABLE

_IDENTITIES = RunIdentities()
_RUN_ID = _IDENTITIES.mint()
_SECOND_RUN_ID = _IDENTITIES.mint()
_THIRD_RUN_ID = _IDENTITIES.mint()
_AGENT_NAMES = ("sevoflurane", "desflurane", "isoflurane")
_CLOCK_INDEX = next(index for index, panel in enumerate(READOUT_PANELS) if panel.quantity is None)
#: The delivered line of a run whose dials cannot be built, written out by hand.
#: Both values are withheld and each keeps its unit (`PL-SV2Q`).
_WITHHELD_DELIVERED_LINE = "Vaporizer \u2014% (\u2014 \u00d7MAC)"


def _state(**changes: object) -> RunPanelState:
    """What a lone run's panel holds before anything has happened to it."""

    state = RunPanelState(
        run_id=_RUN_ID,
        name=None,
        case=0,
        playback_rate=PlaybackRate(1),
        is_branch=False,
        comparing=False,
        branch_offered=False,
        rejected_setting_notice=None,
        refused_preview_notice=None,
        refused_reset_notice=None,
        refused_reset_reason=None,
        pending_agent_name=None,
        reset_question=None,
        charts_withheld=False,
        chart_ceiling=ChartCeiling.STANDARD,
    )

    return replace(state, **changes)  # type: ignore[arg-type]


def _run_at(elapsed_s: int, *, agent_id: str = "sevoflurane") -> SimulationController:
    """A real run of `agent_id`, delivering 1.80%, advanced to `elapsed_s` and paused.

    1.80% is sevoflurane's MAC at age 40 (Mapleson 1996), where a sevoflurane
    run opens, so a sevoflurane run records no control change here.
    """

    controller = SimulationController()

    if agent_id != controller.snapshot().agent_id:
        controller.set_agent(agent_id)

    controller.set_delivered_concentration_percent(Percent(1.8))
    controller.start()

    for _ in range(elapsed_s // SIMULATION_STEP_S):
        controller.advance()

    controller.pause()

    return controller


def _run_with_a_control_change() -> SimulationController:
    """Return a run paused at 90 s, whose delivered concentration was then moved from 1.8% to 3%."""

    controller = _run_at(90)
    controller.set_delivered_concentration_percent(Percent(3.0))

    return controller


def _drawn(controller: SimulationController, state: RunPanelState) -> RunPresentation:
    snapshot = controller.snapshot()

    return drawn_run(snapshot, group_adjustments(snapshot.control_timeline), state)


def _halted(
    controller: SimulationController, state: RunPanelState, kept: KeptValues
) -> RunPresentation:
    record = controller.record()

    return halted_run(record, group_adjustments(record.control_timeline), state, kept)


def _strings(value: object) -> Iterator[str]:
    """Every string anywhere inside a value built from dataclasses, tuples and strings."""

    if isinstance(value, str):
        yield value
    elif isinstance(value, tuple):
        for item in value:
            yield from _strings(item)
    elif is_dataclass(value) and not isinstance(value, type):
        for field in fields(value):
            yield from _strings(getattr(value, field.name))


# --- a drawn frame ------------------------------------------------------------------


def test_a_drawn_run_states_the_snapshot_it_was_given_on_every_part() -> None:
    """A frame's values, 1 MAC line, dials and record all come from the one snapshot.

    The expected texts are worked out from the run, not from the builders. The run
    delivers 1.80% sevoflurane and has run for 90 s, and 1 MAC of sevoflurane at
    age 40 is 1.80% (Mapleson 1996, PMID 8777094, Abstract).
    """

    controller = _run_at(90)

    shown = _drawn(controller, _state(case=3))

    assert shown.standing is ValuesStanding.DRAWN
    assert shown.run_id == _RUN_ID
    assert shown.case == 3
    assert shown.record == controller.record()
    assert shown.values.readouts[_CLOCK_INDEX].value == "1m30s"
    assert shown.values.schematic.instant == "1m30s"
    assert shown.values.delivered.instant == "1m30s"
    assert shown.values.accounting.status.text == "Valid"
    assert shown.one_mac == "1 MAC sevoflurane (age 40) = 1.8%"
    assert shown.statement.agent_id == "sevoflurane"
    assert shown.delivered_line == "Vaporizer 1.80% (1.00 ×MAC)"
    assert not isinstance(shown.dials, NotBuilt)
    assert shown.new_case is None


def test_a_drawn_run_restates_an_open_new_case_question_from_its_snapshot() -> None:
    """The open question names the time the frame's own snapshot has run to (`PL-WM5P`)."""

    controller = _run_at(90)

    shown = _drawn(controller, _state(pending_agent_name="Desflurane"))

    assert shown.new_case is not None
    assert any("1m30s" in line for line in shown.new_case.body)


def test_a_drawn_run_lists_and_counts_the_control_changes_it_was_given() -> None:
    """The control-change panel and the new-case question state the run's one change."""

    controller = _run_with_a_control_change()

    shown = _drawn(controller, _state(pending_agent_name="Desflurane"))

    assert shown.statement.timeline.entries == "1m30s · Vaporizer 1.80% -> 3.00%"
    assert shown.new_case is not None
    assert any("1 recorded control change " in line for line in shown.new_case.body)


def test_a_drawn_run_that_a_mark_stopped_says_so() -> None:
    """A run stopped by the user's bookmark at 30 s is not described as a plain pause."""

    controller = SimulationController()
    controller.add_time_bookmark(TimeBookmark(CaseInstant(30)))
    controller.start()

    for _ in range(60 // SIMULATION_STEP_S):
        if not controller.snapshot().is_running:
            break

        controller.advance()

    shown = _drawn(controller, _state())

    assert shown.values.readouts[_CLOCK_INDEX].value == "30s"
    assert shown.statement.status.text == "Paused — stopped on your mark"


@pytest.mark.parametrize(
    ("changes", "lock_reason"),
    [({"is_branch": True}, "Locked to the case"), ({"comparing": True}, "Locked while comparing")],
)
def test_a_branch_and_a_compared_run_lock_the_agent_selector_on_a_frame_and_on_a_halt(
    changes: dict[str, object], lock_reason: str
) -> None:
    """The agent chip gives the same lock reason whether a frame was drawn or the run halted."""

    controller = _run_at(30)
    state = _state(**changes)
    lone = _drawn(controller, _state())
    frame = _drawn(controller, state)
    controller.fail("the frame could not be drawn", kind=FailureKind.UNEXPECTED)

    halt = _halted(controller, state, KeptValues(state.case, frame.values))

    assert lone.statement.transport.selector_locked is False
    assert frame.statement.transport.selector_lock_reason == lock_reason
    assert halt.statement.transport.selector_lock_reason == lock_reason


def test_a_stopped_run_s_banner_states_what_the_panel_refused_on_a_frame_and_on_a_halt() -> None:
    """A refused setting, an offered branch and a refused Reset each appear in the banner.

    The test marks the run as having reached the supported run length, because
    only the banner of such a run names a branch as the way to a new setting. A
    real run takes 24 hours of simulated time to reach that length.
    """

    controller = _run_at(30)
    reason = "this run has reached 86400 s of simulated time"
    snapshot = replace(controller.snapshot(), supported_limit_reason=reason)
    record = replace(controller.record(), supported_limit_reason=reason)
    adjustments = group_adjustments(snapshot.control_timeline)
    kept = KeptValues(0, drawn_values(snapshot, PlaybackRate(1), ChartCeiling.STANDARD))
    setting_refused = _state(rejected_setting_notice="Setting refused: too high.")
    states = {
        "plain": _state(),
        "setting": setting_refused,
        "branch": replace(setting_refused, branch_offered=True),
        "reset": _state(refused_reset_notice="Reset was refused: no run can be built."),
    }

    for banners in (
        {
            name: _banner_text(drawn_run(snapshot, adjustments, state))
            for name, state in states.items()
        },
        {
            name: _banner_text(halted_run(record, adjustments, state, kept))
            for name, state in states.items()
        },
    ):
        assert all(banner is not None for banner in banners.values())
        assert "Setting refused" not in str(banners["plain"])
        assert "Setting refused: too high." in str(banners["setting"])
        assert "branch at an earlier instant" not in str(banners["setting"])
        assert "Setting refused: too high." in str(banners["branch"])
        assert "branch at an earlier instant" in str(banners["branch"])
        assert "Reset was refused" not in str(banners["plain"])
        assert "Reset was refused: no run can be built." in str(banners["reset"])


def _banner_text(presentation: RunPresentation) -> str:
    """The banner's text. A presentation that shows no banner fails the test here."""

    if presentation.notice is None:
        raise AssertionError("the presentation shows no banner")

    return presentation.notice.text


def test_a_run_with_nothing_to_say_gets_no_banner_named_or_not() -> None:
    """A hidden banner stays hidden: an attribution is not a reason to show one (`PL-TSZM`)."""

    controller = _run_at(30)

    assert _drawn(controller, _state()).notice is None
    assert _drawn(controller, _state(name="Run 2")).notice is None


def test_a_refused_preview_reaches_the_banner_in_place_of_a_refused_setting() -> None:
    """The panel's notice for a refused preview is the banner while the dial is held (`PL-412F`).

    The banner is the preview's own, not a refused setting's, because the
    release of the dial still applies the held value.
    """

    controller = _run_at(30)
    preview = "Preview not drawn — a reason. Releasing the dial still applies the new setting."

    state = _state(
        rejected_setting_notice="Setting refused: too high.", refused_preview_notice=preview
    )
    held = _drawn(controller, state)

    assert _banner_text(held) == preview


def test_a_compared_run_s_banner_names_the_run() -> None:
    """While a second run is drawn, a run's banner says which run it speaks for (`PL-TSZM`)."""

    controller = _run_at(30)

    lone = _drawn(controller, _state(rejected_setting_notice="Setting refused: too high."))
    compared = _drawn(
        controller, _state(name="Run 2", rejected_setting_notice="Setting refused: too high.")
    )

    assert lone.notice is not None
    assert lone.notice.text.startswith("Setting refused: too high.")
    assert "Run 2" not in lone.notice.text
    assert compared.notice is not None
    assert compared.notice.text != lone.notice.text
    assert "Run 2" in compared.notice.text
    assert compared.notice.emphasis is lone.notice.emphasis
    assert compared.name == "Run 2"


# --- a halt -------------------------------------------------------------------------


def test_a_compared_run_s_halt_banner_names_the_run() -> None:
    """A halt stated with no frame says which of two compared runs stopped (`PL-TSZM`)."""

    controller = _run_at(30)
    state = _state()
    kept = KeptValues(state.case, _drawn(controller, state).values)
    controller.fail("the frame could not be drawn", kind=FailureKind.UNEXPECTED)

    lone = _halted(controller, state, kept)
    compared = _halted(controller, replace(state, name="Run 2"), kept)

    assert lone.notice is not None
    assert _banner_text(lone).startswith("Simulation stopped")
    assert _banner_text(compared) == f"Run 2: {_banner_text(lone)}"


def test_a_halt_lists_the_control_changes_of_the_run_it_stopped() -> None:
    """A halted run's control-change panel still lists the change made before the halt."""

    controller = _run_with_a_control_change()
    state = _state()
    frame = _drawn(controller, state)
    controller.fail("the frame could not be drawn", kind=FailureKind.UNEXPECTED)

    shown = _halted(controller, state, KeptValues(state.case, frame.values))

    assert shown.statement.timeline.entries == "1m30s · Vaporizer 1.80% -> 3.00%"


def test_a_halt_keeps_every_value_of_the_last_frame_while_the_run_is_the_one_it_drew() -> None:
    """A halt with no start-over since the last frame shows that frame's values, all of them."""

    controller = _run_at(90)
    state = _state()
    frame = _drawn(controller, state)
    controller.fail("the frame could not be drawn", kind=FailureKind.UNEXPECTED)

    shown = _halted(controller, state, KeptValues(state.case, frame.values))

    assert shown.standing is ValuesStanding.KEPT
    assert shown.values == frame.values
    assert shown.statement.status != frame.statement.status


def test_a_halt_after_a_start_over_withholds_every_value_of_the_discarded_run() -> None:
    """After a Reset or an agent change that no frame has drawn, a halt keeps no value at all.

    This is the scenario behind `PL-6RJ0`, `PL-J5GC`, `PL-RNYV`, `PL-B396` and
    `PL-B8DL`. Each of them found one more value that a halt had left on
    screen from the run before. The loop walks the fields of `RunValues`, so
    a value added to the frame later is checked here without being named.
    """

    controller = _run_at(90)
    state = _state()
    frame = _drawn(controller, state)
    controller.set_agent("desflurane")
    controller.fail("the frame could not be drawn", kind=FailureKind.UNEXPECTED)
    started_over = replace(state, case=state.case + 1)

    shown = _halted(controller, started_over, KeptValues(state.case, frame.values))

    assert shown.standing is ValuesStanding.WITHHELD

    for field in fields(RunValues):
        withheld = getattr(shown.values, field.name)
        assert withheld != getattr(frame.values, field.name), field.name
        assert withheld == getattr(withheld_values(state.playback_rate), field.name), field.name

    assert shown.one_mac == "1 MAC desflurane (age 40) = 6.6%"


def _naming_no_agent(text: str) -> str:
    """`text` with each shipped agent's name replaced by the word a withheld panel uses."""

    lowered = text.lower()

    for agent in _AGENT_NAMES:
        lowered = lowered.replace(agent, "agent")

    return lowered


def test_withheld_values_state_no_number_and_no_agent_of_any_run() -> None:
    """A withheld value holds no agent's name, and no number that belongs to a run.

    The expected property is worked out here, not read from the constants. A
    withheld value sits under the heading of the run that replaced the
    discarded one. So any number in it, and any agent it named, would be read
    as that run's. Some text reads the same on two frames of different agents
    at different instants, once the agent's name is taken out. Part of that
    text holds a digit: the playback rate, which is a setting of the view
    (`PL-P58M`), and a unit's caption, which states the temperature the unit
    is defined at. Every other digit on a frame belongs to its run.
    """

    rate = PlaybackRate(20)
    standing = {
        _naming_no_agent(text)
        for text in _strings(drawn_values(_run_at(90).snapshot(), rate, ChartCeiling.STANDARD))
    } & {
        _naming_no_agent(text)
        for text in _strings(
            drawn_values(_run_at(30, agent_id="desflurane").snapshot(), rate, ChartCeiling.STANDARD)
        )
    }

    texts = list(_strings(withheld_values(rate)))

    assert texts
    assert [text for text in texts if any(agent in text.lower() for agent in _AGENT_NAMES)] == []
    assert [
        text
        for text in texts
        if any(character.isdigit() for character in text) and _naming_no_agent(text) not in standing
    ] == []


def test_withheld_values_are_the_withheld_form_of_each_surface() -> None:
    """Each surface is given its own whole withheld value, with no field kept from a frame."""

    withheld = withheld_values(PlaybackRate(1))

    assert withheld.schematic == WITHHELD_SCHEMATIC
    assert withheld.delivered == WITHHELD_DELIVERED
    assert withheld.accounting == WITHHELD_ACCOUNTING
    assert [readout.value for readout in withheld.readouts] == [
        WITHHELD_ELAPSED_TIME_TEXT if panel.quantity is None else WITHHELD_CONCENTRATION_TEXT
        for panel in READOUT_PANELS
    ]
    assert [
        readout.secondary
        for panel, readout in zip(READOUT_PANELS, withheld.readouts, strict=True)
        if panel.quantity is not None
    ] == [WITHHELD_MAC_MULTIPLE_TEXT] * 6
    assert [readout.name for readout in withheld.readouts] == [
        panel.name for panel in READOUT_PANELS
    ]


def test_withheld_readouts_keep_each_panel_s_gloss_and_the_playback_rate() -> None:
    """Withheld readouts still say what each panel is, and how fast the run is played.

    The expected panel descriptions are those of a frame drawn from a real run.
    """

    drawn = drawn_values(_run_at(90).snapshot(), PlaybackRate(4), ChartCeiling.STANDARD).readouts

    withheld = withheld_values(PlaybackRate(4)).readouts

    assert [readout.qualifier for readout in withheld] == [readout.qualifier for readout in drawn]
    assert {"inspired", "end-tidal-equivalent"} < {readout.qualifier for readout in withheld}
    assert withheld[_CLOCK_INDEX].secondary == "4× real time"


def test_every_value_a_frame_draws_differs_from_its_withheld_form() -> None:
    """A drawn value never equals its withheld form, so the two tests above can tell them apart."""

    drawn = drawn_values(_run_at(90).snapshot(), PlaybackRate(1), ChartCeiling.STANDARD)
    withheld = withheld_values(PlaybackRate(1))

    for field in fields(RunValues):
        assert getattr(drawn, field.name) != getattr(withheld, field.name), field.name


def test_a_halt_s_banner_says_the_run_started_over_only_when_it_did() -> None:
    """The banner and the values agree on whether the last frame belongs to this run."""

    controller = _run_at(90)
    state = _state()
    frame = _drawn(controller, state)
    controller.fail("the frame could not be drawn", kind=FailureKind.UNEXPECTED)
    kept = KeptValues(state.case, frame.values)

    same_run = _halted(controller, state, kept)
    started_over = _halted(controller, replace(state, case=state.case + 1), kept)

    assert same_run.notice is not None
    assert started_over.notice is not None
    assert _banner_text(same_run) != _banner_text(started_over)
    assert "started over" in _banner_text(started_over)
    assert "started over" not in _banner_text(same_run)


def test_a_halt_s_banner_says_the_charts_are_withheld_only_when_they_are() -> None:
    """A run that has not started over names the withheld charts, and keeps its readouts.

    The expected sentences are written out by hand. A run that has started
    over says that the readouts and the charts are withheld whether or not
    the flag is set, because its readouts describe the discarded run (blind
    review of `PL-RF2S`'s third pull request, pass 1 F1).
    """

    controller = _run_at(90)
    state = _state()
    frame = _drawn(controller, state)
    controller.fail("the frame could not be drawn", kind=FailureKind.UNEXPECTED)
    kept = KeptValues(state.case, frame.values)

    charts_kept = _halted(controller, state, kept)
    charts_withheld = _halted(controller, replace(state, charts_withheld=True), kept)
    started_over = _halted(
        controller, replace(state, case=state.case + 1, charts_withheld=True), kept
    )

    assert charts_kept.notice is not None
    assert charts_withheld.notice is not None
    assert started_over.notice is not None
    assert "the readouts and every chart that still has a plot show the last frame" in (
        _banner_text(charts_kept)
    )
    assert (
        "the readouts show the last frame drawn before it stopped, the charts are withheld"
        in _banner_text(charts_withheld)
    )
    assert "the readouts and the charts are withheld" in _banner_text(started_over)
    assert charts_withheld.standing is ValuesStanding.KEPT
    assert charts_withheld.values == charts_kept.values


def test_a_halt_keeps_the_frames_only_while_none_shows_a_preview() -> None:
    """A halt drops every kept frame once one of them shows a held dial's preview.

    A halted run refuses every setting, so a preview drawn before the halt
    predicts a future the run cannot reach. With no preview the frames are
    kept as they are, and with nothing kept there is nothing to keep.
    """

    trunk = _run_at(90)
    selection = CompartmentSelection(COMPARTMENT_QUANTITIES[:2], 2)
    frame = _frame_of(trunk, "Run 1")
    kept = kept_frames({ChartWindow(None, None): frame}, (_drawn(trunk, _state()),), selection)
    previewing = _frame_of(trunk, "Run 1", preview=SettingPreview(ControlInput.DELIVERED, 3.0))
    kept_with_a_preview = replace(kept, frames={None: frame, TIME_BASE_LADDER[0]: previewing})

    assert previewing.runs[0].preview is not None

    assert kept_on_a_halt(kept) is kept
    assert kept_on_a_halt(kept_with_a_preview) is None
    assert kept_on_a_halt(None) is None


@pytest.mark.parametrize(
    ("cases", "match"),
    [
        pytest.param(((_RUN_ID, 0), (_SECOND_RUN_ID, 0)), True, id="the same runs"),
        pytest.param(((_RUN_ID, 1), (_SECOND_RUN_ID, 0)), False, id="a run started over"),
        pytest.param(((_SECOND_RUN_ID, 0), (_RUN_ID, 0)), False, id="another order"),
        pytest.param(((_RUN_ID, 0),), False, id="a run removed"),
        pytest.param(
            ((_RUN_ID, 0), (_SECOND_RUN_ID, 0), (_THIRD_RUN_ID, 0)), False, id="a run added"
        ),
    ],
)
def test_kept_frames_match_only_the_runs_they_were_drawn_from(
    cases: tuple[tuple[RunId, int], ...], match: bool
) -> None:
    """The one rule that keeps a chart's frame and words the banner compares runs and cases."""

    trunk = _run_at(90)
    branch = _run_at(60)
    selection = CompartmentSelection(COMPARTMENT_QUANTITIES[:2], 2)
    drawn = (_drawn(trunk, _state()), _drawn(branch, _state(run_id=_SECOND_RUN_ID)))
    kept = kept_frames({ChartWindow(None, None): _frame_of(trunk, "Run 1")}, drawn, selection)

    assert kept_frames_match(kept, cases) is match
    assert kept_frames_match(None, cases) is False


def test_a_playing_run_that_falls_behind_names_the_delivered_rate_on_its_clock() -> None:
    """At 80% of 300x the clock line reads "about 240x of 300x" (`PL-2NYN`).

    The expected line is worked out by hand: 0.8 x 300 = 240. Only the clock's
    second line changes, and with no fraction the line is the plain label.
    """

    controller = _run_at(90)
    state = _state(playback_rate=PlaybackRate(300))

    plain = _drawn(controller, state)
    behind = _drawn(controller, replace(state, delivered_fraction=0.8))

    assert plain.values.readouts[_CLOCK_INDEX].secondary == "300\u00d7 real time"
    assert behind.values.readouts[_CLOCK_INDEX].secondary == "about 240\u00d7 of 300\u00d7"
    assert behind.values.readouts[_CLOCK_INDEX].value == "1m30s"
    assert [
        readout for index, readout in enumerate(behind.values.readouts) if index != _CLOCK_INDEX
    ] == [readout for index, readout in enumerate(plain.values.readouts) if index != _CLOCK_INDEX]


def test_a_halt_restates_the_playback_rate_the_reader_chose_on_the_halted_run() -> None:
    """A rate chosen after the last frame reaches the clock's playback line (`PL-P58M`)."""

    controller = _run_at(90)
    state = _state()
    frame = _drawn(controller, state)
    controller.fail("the frame could not be drawn", kind=FailureKind.UNEXPECTED)

    shown = _halted(
        controller,
        replace(state, playback_rate=PlaybackRate(60)),
        KeptValues(state.case, frame.values),
    )

    assert frame.values.readouts[_CLOCK_INDEX].secondary == "1× real time"
    assert shown.values.readouts[_CLOCK_INDEX].secondary == "60× real time"
    assert shown.values.readouts[_CLOCK_INDEX].value == "1m30s"
    assert [
        readout for index, readout in enumerate(shown.values.readouts) if index != _CLOCK_INDEX
    ] == [readout for index, readout in enumerate(frame.values.readouts) if index != _CLOCK_INDEX]


def test_a_run_shown_with_no_frame_is_never_said_to_be_stopped_on_a_mark() -> None:
    """A run that the user paused, and that holds no mark, is stated as paused with no frame.

    `halted_run` builds no compartment state, so it cannot tell whether a mark
    stopped the run, and its docstring says that its status word never claims
    one did. It is given runs that have not stopped as well as halted ones:
    just after a dial is dragged, the dashboard hands every View the runs that
    have no frame. Saying "stopped on your mark" for this run would name a mark
    that does not exist.
    """

    controller = _run_at(90)
    state = _state()
    kept = KeptValues(state.case, _drawn(controller, state).values)

    shown = _halted(controller, state, kept)

    assert shown.statement.status.text == "Paused"


@pytest.mark.parametrize("started_over", [False, True])
def test_a_halt_after_a_rejected_accounting_step_shows_that_step_s_check(
    started_over: bool,
) -> None:
    """The accounting panel shows the rejected step, whether the other values are kept or not.

    40.0 L delivered, 20.0 L exhausted and 14.0 L stored leave 6.0 L
    unaccounted, which the panel prints as less than 1e+01 L.
    """

    validator = AgentSimulationValidator()
    validator.record_external_agent_transfer(delivered_agent_l=40.0, exhausted_agent_l=20.0)

    with pytest.raises(AgentSimulationValidationError) as raised:
        validator.require_valid_agent_accounting(currently_stored_agent_l=AgentAmount(14.0))

    controller = _run_at(90)
    state = _state()
    frame = _drawn(controller, state)
    controller.fail("the accounting check failed", kind=FailureKind.ACCOUNTING)
    record = replace(controller.record(), rejected_accounting=raised.value.check)

    shown = halted_run(
        record,
        group_adjustments(record.control_timeline),
        replace(state, case=state.case + int(started_over)),
        KeptValues(state.case, frame.values),
    )

    assert shown.values.accounting.amounts.splitlines()[3] == "Unaccounted: <10¹ L"
    assert shown.values.accounting != frame.values.accounting
    assert shown.values.accounting != WITHHELD_ACCOUNTING
    assert (shown.values.schematic == WITHHELD_SCHEMATIC) is started_over
    assert (shown.values.schematic == frame.values.schematic) is not started_over


# --- dials that cannot be built -----------------------------------------------------


def test_dials_that_cannot_be_built_are_carried_and_everything_else_is_still_stated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A run whose machine can offer no fresh gas flow still states its status and banner.

    The machine declares a deliverable range from 4.02 to 4.04 L/min, which
    holds no step of the dial's 0.1 L/min resolution. `setting_readouts`
    refuses it. The refusal is returned in `dials`, so that the status word,
    the transport and the banner reach the screen before it is raised
    (`PL-25KS`, `PL-7DJK`, `PL-85LJ`).
    """

    payload = json.loads(
        files("anesthesia_sim.data.machines")
        .joinpath("reference_circle_system.json")
        .read_text(encoding="utf-8")
    )
    payload["default_fresh_gas_flow_l_min"] = 4.03
    payload["deliverable_fresh_gas_flow_range"] = {"minimum_l_min": 4.02, "maximum_l_min": 4.04}
    machine = parse_breathing_circuit_parameters(payload)
    monkeypatch.setattr(uptake_system, "load_machine_parameters", lambda machine_id: machine)
    controller = SimulationController()
    controller.fail("no setting can be offered", kind=FailureKind.UNEXPECTED)
    state = _state()
    record = controller.record()
    opening = KeptValues(state.case, withheld_values(state.playback_rate))

    shown = halted_run(record, group_adjustments(record.control_timeline), state, opening)

    assert isinstance(shown.dials, NotBuilt)
    assert isinstance(shown.dials.error, ValueError)
    assert shown.delivered_line == _WITHHELD_DELIVERED_LINE
    assert shown.notice is not None
    assert shown.statement.transport.start_enabled is False
    assert shown.one_mac == "1 MAC sevoflurane (age 40) = 1.8%"


@pytest.mark.parametrize(
    ("malformed", "dials_error", "one_mac"),
    [
        pytest.param(
            {"agent_mac_percent": 1.8}, TypeError, TypeError, id="a MAC not built as MacPercent"
        ),
        pytest.param(
            {"delivered_concentration_percent": 150.0},
            TypeError,
            "1 MAC sevoflurane (age 40) = 1.8%",
            id="a delivered setting not built as Percent",
        ),
        pytest.param(
            {"fresh_gas_flow_l_min": 2.03},
            ValueError,
            "1 MAC sevoflurane (age 40) = 1.8%",
            id="a fresh gas flow between two steps of its dial",
        ),
    ],
)
def test_a_halt_is_stated_for_a_record_whose_dials_or_1_mac_line_cannot_be_built(
    malformed: dict[str, float], dials_error: type[Exception], one_mac: type[Exception] | str
) -> None:
    """A record that a dial or the 1 MAC line refuses still gives a halt its status and banner.

    Each record holds one value that the run's own setters would refuse: a
    MAC or a delivered concentration that is a bare number, or a fresh gas
    flow of 2.03 L/min on a dial of 0.1 L/min steps. Before this test, a
    `TypeError` left `halted_run`, so nothing of the halt was written
    (blind review of `PL-RF2S`). Each part that cannot be built now carries
    its exception, and every other part is built.
    """

    controller = SimulationController()
    controller.fail("a value was refused", kind=FailureKind.UNEXPECTED)
    state = _state()
    record = replace(controller.record(), **malformed)  # type: ignore[arg-type]
    opening = KeptValues(state.case, withheld_values(state.playback_rate))

    shown = halted_run(record, group_adjustments(record.control_timeline), state, opening)

    assert isinstance(shown.dials, NotBuilt)
    assert type(shown.dials.error) is dials_error
    assert shown.delivered_line == _WITHHELD_DELIVERED_LINE

    if isinstance(one_mac, str):
        assert shown.one_mac == one_mac
    else:
        assert isinstance(shown.one_mac, NotBuilt)
        assert type(shown.one_mac.error) is one_mac

    assert shown.notice is not None
    assert "a value was refused" not in _banner_text(shown)
    assert shown.failure_details is not None
    assert "What stopped the run: a value was refused" in shown.failure_details
    assert shown.statement.transport.start_enabled is False
    assert shown.statement.transport.pause_enabled is False
    assert shown.record == record.run_record()


def test_a_halt_s_details_name_the_run_a_later_refused_reset_and_the_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The details take the run's name, a later refused Reset and the log from the panel state.

    The expected text is written out, so a halt that dropped any of the
    three would fail here (`PL-XWCH`).
    """

    monkeypatch.setenv("HOME", str(tmp_path))
    open_failure_log("", {USER_DIRECTORY_VARIABLE: str(tmp_path / "data")})
    controller = SimulationController()
    controller.fail("TypeError: boom", kind=FailureKind.UNEXPECTED)
    state = _state(
        name="Run 2", comparing=True, refused_reset_reason="SimulationConfigurationError: stale"
    )
    record = controller.record()
    opening = KeptValues(state.case, withheld_values(state.playback_rate))

    shown = halted_run(record, group_adjustments(record.control_timeline), state, opening)

    assert shown.failure_details == (
        f"Open Anesthesia Simulator — Version {APP_BUILD_VERSION}\n"
        "Stopped run: Run 2\n"
        "What stopped the run: TypeError: boom\n"
        "Reset was then refused: SimulationConfigurationError: stale\n"
        "Failure log: ~/data/failures.log"
    )


def test_dials_refused_by_the_core_are_carried_like_any_other_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A dial whose words the core refuses is carried, though the refusal is no `ValueError`.

    `dashboard_frame._setting_words` documents a `SimulationConfigurationError`
    for a delivered concentration that is not a percent from 0 to 100. That
    class is neither a `TypeError` nor a `ValueError`.
    """

    def refused(settings: object) -> NoReturn:
        raise SimulationConfigurationError("percent of 150.0 is outside 0 to 100")

    monkeypatch.setattr(run_presentation, "setting_readouts", refused)
    controller = SimulationController()
    controller.fail("a value was refused", kind=FailureKind.UNEXPECTED)
    state = _state()
    opening = KeptValues(state.case, withheld_values(state.playback_rate))

    shown = _halted(controller, state, opening)

    assert isinstance(shown.dials, NotBuilt)
    assert type(shown.dials.error) is SimulationConfigurationError
    assert shown.delivered_line == _WITHHELD_DELIVERED_LINE
    assert shown.one_mac == "1 MAC sevoflurane (age 40) = 1.8%"
    assert shown.statement.transport.start_enabled is False


# --- the open Reset question ---------------------------------------------------------


def test_a_drawn_run_carries_the_open_reset_question_and_a_halt_carries_none() -> None:
    """The Reset question travels in the value of a drawn frame, as the new-case question does.

    Before, the panel asked the dashboard for the question again after it had
    written each drawn frame, on a path of its own (`PL-RF2S`). A halted run
    does not step, so the question shown at the last frame is still true.
    """

    controller = _run_at(90)
    question = new_case_question(controller.snapshot(), "Desflurane", 0)
    state = _state(reset_question=question)
    kept = KeptValues(
        0, drawn_values(controller.snapshot(), PlaybackRate(1), ChartCeiling.STANDARD)
    )

    assert _drawn(controller, state).reset_question is question
    assert _drawn(controller, _state()).reset_question is None
    assert _halted(controller, state, kept).reset_question is None


# --- a chart's frame on a tick that draws none ---------------------------------------


def _frame_of(
    controller: SimulationController, label: str, preview: SettingPreview | None = None
) -> ChartFrame:
    """Return the frame one tick would draw for one run, under "Fit run"."""

    snapshot = controller.snapshot()
    request = None if preview is None else PreviewRequest(preview, "3.0%")

    return assemble_chart_frame(
        (RunInput(label, controller, snapshot, (), preview=request),),
        None,
        COMPARTMENT_QUANTITIES,
        plot_width_px=400.0,
        held_start_s=None,
        ceiling=ChartCeiling.STANDARD,
    )


def test_a_frame_drawn_this_tick_is_shown_as_drawn_with_its_selection() -> None:
    frame = _frame_of(_run_at(90), "Run 1")
    selection = CompartmentSelection(COMPARTMENT_QUANTITIES, 1)

    assert shown_drawn(frame, selection) == ShownFrame(ValuesStanding.DRAWN, frame, selection)


def test_the_last_frame_is_kept_while_every_run_is_the_one_it_drew() -> None:
    """With the same runs in the same order, none started over, the frame and its selection stay."""

    controller = _run_at(90)
    frame = _frame_of(controller, "Run 1")
    drawn_with = CompartmentSelection(COMPARTMENT_QUANTITIES[:2], 1)
    in_force = CompartmentSelection(COMPARTMENT_QUANTITIES, 1)
    runs = (_drawn(controller, _state()),)
    kept = kept_frames({ChartWindow(None, None): frame}, runs, drawn_with)

    shown = shown_without_a_frame(
        kept, ChartWindow(None, None), (_halted(controller, _state(), _kept(runs)),), in_force
    )

    assert shown == ShownFrame(ValuesStanding.KEPT, frame, drawn_with)


def test_a_kept_window_with_no_frame_keeps_whatever_the_plot_shows() -> None:
    """A window the last tick drew no frame for is kept with no frame, so the plot is left alone."""

    controller = _run_at(90)
    selection = CompartmentSelection(COMPARTMENT_QUANTITIES, 1)
    runs = (_drawn(controller, _state()),)
    kept = kept_frames({ChartWindow(None, None): _frame_of(controller, "Run 1")}, runs, selection)

    shown = shown_without_a_frame(kept, ChartWindow(TIME_BASE_LADDER[0], None), runs, selection)

    assert shown == ShownFrame(ValuesStanding.KEPT, None, selection)


@pytest.mark.parametrize(
    "now",
    [
        pytest.param("started over", id="a run started over"),
        pytest.param("removed", id="a run was removed"),
        pytest.param("added", id="a run was added"),
        pytest.param("never drawn", id="no frame was ever drawn"),
    ],
)
def test_the_last_frame_is_withheld_once_the_runs_are_not_the_ones_it_drew(now: str) -> None:
    """A frame of a discarded run, a removed run or another run set never stays on the plot."""

    trunk = _run_at(90)
    branch = _run_at(60)
    selection = CompartmentSelection(COMPARTMENT_QUANTITIES[:2], 2)
    trunk_state = _state()
    branch_state = _state(run_id=_SECOND_RUN_ID)
    drawn = (_drawn(trunk, trunk_state), _drawn(branch, branch_state))
    kept = kept_frames({ChartWindow(None, None): _frame_of(trunk, "Run 1")}, drawn, selection)
    runs = {
        "started over": (_halted(trunk, replace(trunk_state, case=1), _kept(drawn)), drawn[1]),
        "removed": drawn[:1],
        "added": (*drawn, _drawn(_run_at(30), _state(run_id=_THIRD_RUN_ID))),
        "never drawn": drawn,
    }[now]

    shown = shown_without_a_frame(
        None if now == "never drawn" else kept, ChartWindow(None, None), runs, selection
    )

    assert shown == ShownFrame(ValuesStanding.WITHHELD, None, selection)


def _kept(runs: tuple[RunPresentation, ...]) -> KeptValues:
    """The values the first of `runs` drew, kept for its case 0."""

    return KeptValues(0, runs[0].values)

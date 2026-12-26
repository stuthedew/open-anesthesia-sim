"""Tests of what a run started over, branched or previewed takes from the run before it."""

from __future__ import annotations

from anesthesia_sim.app.control_record import ControlInput
from anesthesia_sim.app.controller import SettingPreview, SimulationController
from anesthesia_sim.core.concentration import Percent
from anesthesia_sim.core.supported_ranges import CaseInstant


def test_each_agent_change_and_each_reset_counts_one_discarded_run() -> None:
    """The interface compares the count before and after a call, so each call adds exactly one."""

    controller = SimulationController()
    counts = [controller.runs_discarded]

    for start_over in (
        lambda: controller.set_agent("desflurane"),
        lambda: controller.set_agent("isoflurane"),
        controller.reset,
        controller.reset,
    ):
        start_over()
        counts.append(controller.runs_discarded)

    assert counts == [1, 2, 3, 4, 5]


def test_an_agent_change_stops_a_playing_run() -> None:
    """The new agent's run waits for Start, as a new run does."""

    controller = SimulationController()
    controller.start()

    controller.set_agent("desflurane")

    assert not controller.snapshot().is_running


def test_a_branch_and_a_preview_simulate_the_agent_of_the_run_they_come_from() -> None:
    """Neither falls back to the agent that a controller opens with.

    With the wrong agent, both would be refused for values that the run does
    not hold, so the premise is that this agent is not the opening one.
    """

    run = SimulationController(agent_id="desflurane")
    assert run.snapshot().agent_id != SimulationController().snapshot().agent_id
    run.start()
    for _ in range(3):
        run.advance()
    run.pause()

    branch = run.resumed_at(CaseInstant(2))
    preview = run.preview_settings(SettingPreview(ControlInput.DELIVERED, 3.0))

    assert branch.snapshot().agent_id == "desflurane"
    assert preview.delivered_concentration_percent == Percent(3.0)

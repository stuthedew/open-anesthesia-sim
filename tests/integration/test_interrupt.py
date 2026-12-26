"""Ctrl-C in the terminal closes the application between two steps (`PL-TFLW`).

Python raises `KeyboardInterrupt` at whatever line is running, and Qt prints an
exception that a slot raises and carries on. So Ctrl-C once left the window
open and the run playing, from wherever the interrupted code had stopped. These
tests start the real application in a process of its own, because a signal
belongs to a whole process, and send it a real interrupt.
"""

import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

from anesthesia_sim.app.main import closing_on_interrupt
from anesthesia_sim.layout.store import USER_DIRECTORY_VARIABLE

_DEADLINE_S = 120


def _application() -> QApplication:
    existing = QApplication.instance()

    return existing if isinstance(existing, QApplication) else QApplication([])


#: Runs `main()`, plays the run once the event loop has started, and prints a
#: line when the run has taken a step. Given "asking", it also picks another
#: agent, so that the question about discarding the run is open. Given "stuck",
#: it never returns from the slot that printed the line. Given "launching", it
#: interrupts itself while Qt lays out the window for the first time. The first line
#: gives the process Python's own handler, because a test run started in the
#: background of a script would pass on ignored interrupts.
_LAUNCH = """
import signal, sys
signal.signal(signal.SIGINT, signal.default_int_handler)
from PySide6.QtCore import QTimer
from anesthesia_sim.app import main
from anesthesia_sim.app.simulation_view import SimulationView

start_timers = SimulationView.start_simulation_timer
resize = SimulationView.resizeEvent

def interrupt_and_resize(view, event):
    resize(view, event)
    if sys.argv[1] == "launching" and not hasattr(view, "interrupted"):
        view.interrupted = True
        print("ready", flush=True)
        signal.raise_signal(signal.SIGINT)

SimulationView.resizeEvent = interrupt_and_resize

def start_and_play(view):
    start_timers(view)
    run = view.runs[0]
    watch = QTimer(view)

    def report():
        if run.controller.snapshot().elapsed_s == 0:
            return
        watch.stop()
        if sys.argv[1] == "asking":
            dropdown = run._agent_dropdown
            dropdown.setCurrentIndex(dropdown.findData("desflurane"))
            if not run._new_case_dialog.isVisible():
                print("the question did not open", flush=True)
                return
        print("ready", flush=True)
        while sys.argv[1] == "stuck":
            pass

    watch.timeout.connect(report)
    watch.start(20)
    run.controller.start()

SimulationView.start_simulation_timer = start_and_play
main.main()
"""


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot send one process an interrupt")
@pytest.mark.parametrize("state", ["playing", "asking"])
def test_ctrl_c_closes_the_application_with_no_error(state: str, tmp_path: Path) -> None:
    """The process ends as one that Ctrl-C ended, and prints no traceback.

    A negative status is how Python reports a process that a signal ended. A
    shell script reads the same thing, and stops instead of running its next
    command.
    """

    launched = _launched(state, tmp_path)

    try:
        assert launched.stdout is not None
        assert launched.stdout.readline() == "ready\n"
        launched.send_signal(signal.SIGINT)
        _, errors = launched.communicate(timeout=_DEADLINE_S)
    finally:
        launched.kill()
        launched.wait()

    assert launched.returncode == -signal.SIGINT, errors
    assert "Traceback" not in errors
    assert "KeyboardInterrupt" not in errors


@pytest.mark.skipif(sys.platform == "win32", reason="Windows cannot send one process an interrupt")
def test_a_second_ctrl_c_closes_an_application_that_is_stuck_in_a_slot(tmp_path: Path) -> None:
    """The first press waits for the event loop, which a slot that never returns holds up."""

    launched = _launched("stuck", tmp_path)

    try:
        assert launched.stdout is not None
        assert launched.stdout.readline() == "ready\n"
        launched.send_signal(signal.SIGINT)

        with pytest.raises(subprocess.TimeoutExpired):
            launched.wait(timeout=1)

        launched.send_signal(signal.SIGINT)
        launched.communicate(timeout=_DEADLINE_S)
    finally:
        launched.kill()
        launched.wait()

    assert launched.returncode == -signal.SIGINT


@pytest.mark.skipif(sys.platform == "win32", reason="Windows ends the process another way")
def test_ctrl_c_during_the_launch_closes_the_application(tmp_path: Path) -> None:
    """The press arrives in a method that Qt calls, where Qt can drop an exception."""

    launched = _launched("launching", tmp_path)

    try:
        output, errors = launched.communicate(timeout=_DEADLINE_S)
    finally:
        launched.kill()
        launched.wait()

    assert output == "ready\n"
    assert launched.returncode == -signal.SIGINT, errors


#: Quits a small application by Ctrl-C, and prints a line when Qt destroys it.
_SHUT_DOWN = """
import signal
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from anesthesia_sim.app.main import closing_on_interrupt

signal.signal(signal.SIGINT, signal.default_int_handler)
application = QApplication([])
application.destroyed.connect(lambda: print("shut down", flush=True))
QTimer.singleShot(0, lambda: signal.raise_signal(signal.SIGINT))
with closing_on_interrupt(application):
    application.exec()
print("still running", flush=True)
"""


@pytest.mark.skipif(sys.platform == "win32", reason="Windows ends the process another way")
def test_an_interrupted_application_is_shut_down_before_the_process_ends() -> None:
    """Qt hands copied text to the clipboard manager only when the application is destroyed."""

    ended = subprocess.run(
        [sys.executable, "-c", _SHUT_DOWN],
        env={**os.environ, "QT_QPA_PLATFORM": "offscreen"},
        capture_output=True,
        text=True,
        timeout=_DEADLINE_S,
        check=False,
    )

    assert ended.stdout == "shut down\n"
    assert ended.returncode == -signal.SIGINT, ended.stderr


def _launched(state: str, user_directory: Path) -> subprocess.Popen[str]:
    """Start the application in a process of its own, which prints a line once it is ready."""

    return subprocess.Popen(
        [sys.executable, "-c", _LAUNCH, state],
        env={
            **os.environ,
            "QT_QPA_PLATFORM": "offscreen",
            USER_DIRECTORY_VARIABLE: str(user_directory),
        },
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def test_an_application_started_with_interrupts_ignored_goes_on_ignoring_them() -> None:
    """A shell script starts a background command this way, so that Ctrl-C spares it."""

    before = signal.signal(signal.SIGINT, signal.SIG_IGN)

    try:
        with closing_on_interrupt(_application()):
            assert signal.getsignal(signal.SIGINT) is signal.SIG_IGN
    finally:
        signal.signal(signal.SIGINT, before)


def test_a_handler_that_python_did_not_install_is_left_in_place(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Python reports such a handler as None, and could not put it back afterwards."""

    before = signal.getsignal(signal.SIGINT)

    with monkeypatch.context() as patched:
        patched.setattr(signal, "getsignal", lambda _number: None)

        with closing_on_interrupt(_application()):
            pass

    assert signal.getsignal(signal.SIGINT) is before


def test_python_s_own_interrupt_handling_returns_when_the_event_loop_ends() -> None:
    """After the window has closed, Ctrl-C stops the program at once again."""

    before = signal.signal(signal.SIGINT, signal.default_int_handler)

    try:
        with closing_on_interrupt(_application()):
            assert signal.getsignal(signal.SIGINT) is not signal.default_int_handler

        assert signal.getsignal(signal.SIGINT) is signal.default_int_handler
        # -1 means that no descriptor was set, so nothing is written to a closed socket.
        assert signal.set_wakeup_fd(-1) == -1
    finally:
        signal.signal(signal.SIGINT, before)

"""The application entry point: one case, one window, two timers.

`uv run anesthesia-sim` runs `main()` below. The window opens maximized
(`PL-Z4K6`). A maximized window lets the readout row use as many columns as
the screen allows. On a 1366 px laptop that is seven readouts across, which the
fraction of the screen described below missed by a few pixels. Behind the
maximized state, the window also has a normal geometry. That geometry is a
fraction of the screen's available area, centered on it (`PL-005`), and never a
fixed pixel size. `qt_widgets.initial_window_geometry` derives it from the
screen that the application is given, and the user gets it back when they
un-maximize the window. Maximized is not full screen. The title bar and window
controls stay, and on macOS a maximized window is the zoomed window. So
`PL-005`'s refusal of a full-screen start does not apply to it. Maximized is
also the reference's own default window state (`docs/interface-provenance.md`
§ "Adopted").

The first frame is drawn before the window is sized. A readout stays empty
until a frame fills it, and an empty label claims less width than its value
needs, so a window sized from the empty dashboard could open narrower than its
own minimum. The timers start after the window is shown, so the first thing a
user sees is a drawn, paused run. The charts' first frame is sampled before
their plots are laid out, and the platform applies the maximized size later
still. Each chart then needs a new frame at its new width on the next render
tick (`ConcentrationChart.owes_a_frame`).

**What is opened is a case, not a run** (`PL-VKJW`). `BranchedCase` makes two
runs on one axis into one patient under two managements, rather than two
unrelated sessions (`docs/ARCHITECTURE.md` § "What a branch is"). So the case
is built here, at the entry point, and the dashboard opens on the case's
trunk. The user adds the second run themselves, by taking a branch.

**The interface's colors are declared on the application before the first
widget exists** (`PL-KRZW`). Qt's palette follows the host's appearance, but
every color that this interface declares is a light-theme value. So, without
the declaration, the parts of the window that no stylesheet applies to, such as
the page's scroll bars, were drawn in a dark host's colors around a light
window. `qt_widgets.declare_application_colours` makes that declaration, and
its docstring explains why it is a palette rather than a color-scheme hint.
This module owns only the ordering, in `style_application`: a widget built
before the call would be laid out under the host's palette.
`qt_style.install_interface_style` is called first, so that no widget is
built in plain Fusion either. Where Qt's Fusion style is the platform's, the
installed style draws four control edges at 3:1 (`PL-NVT4`). A script that
draws the dashboard as it ships, such as the README's screenshot, calls
`style_application` too, so that its picture shows what a user sees.

**The user's saved Workspaces are loaded here, once** (`PL-DWHG`). `main()`
gives Qt the organization and application names. It then asks Qt for the
`QStandardPaths.AppDataLocation` directory, which the module docstring of
`layout/store.py` lists for each platform. `open_workspaces` applies the one
override, the `ANESTHESIA_SIM_USER_DIR` environment variable. It loads
`workspaces.json` from the resulting directory, or uses the shipped set when
there is no file. The dashboard receives the loaded set and two more things.
One is the store itself, so that the Layout menu's "Save as default" can
write to it. The other is the store's notice, which the tab strip shows.
Where the platform reports no directory, the session has no store, so
nothing is saved, and a notice tells the user why.

**The user's preferences are loaded here too, from the same directory**
(`PL-B396`). `open_preferences` loads `preferences.json` beside
`workspaces.json`, through `app/preferences.py`, which owns the file. The
dashboard receives what was loaded and the store, so that a change of
preference, such as the agent cost View's unit, is saved and survives a
restart. Where there is no directory, the session uses the default
preferences, and the agent cost View says that a change will not be kept.

**A failure that stops a run is also written to a file in the same directory**
(`PL-TWZY`). The halt banner words a failure for the user, and leaves out
the exception's own message, which is written for a developer. So
`failures.open_failure_log` sends the log records of `anesthesia_sim` to
`failures.log` beside `workspaces.json`, as well as to standard error, where
Python prints them when nothing else is set. A user who opened the
application from an icon has no terminal, and the file keeps the record for
whoever looks into the fault. The file is capped in size, and one older file
is kept.

**Ctrl-C in the terminal closes the application** (`PL-TFLW`). By default,
Python raises `KeyboardInterrupt` at whatever line is running. Qt prints an
exception that a slot raises and carries on, so the window stayed open, and
the interrupted code could be left half finished. `closing_on_interrupt`
passes the key press to the event loop instead, which closes the window
between two steps. It is in force from the moment the application object
exists. A press during the launch is read when the event loop starts, a
fraction of a second later. Raising an exception there instead is not
reliable, because Qt calls Python methods while it builds and shows the
window, and it drops an exception that some of them raise.
"""

import os
import signal
import socket
import sys
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from types import FrameType

from PySide6.QtCore import QCoreApplication, QSocketNotifier, QStandardPaths
from PySide6.QtWidgets import QApplication, QMainWindow

from anesthesia_sim.app.controller import BranchedCase, SimulationController
from anesthesia_sim.app.failures import open_failure_log
from anesthesia_sim.app.preferences import LoadedPreferences, Preferences, PreferencesStore
from anesthesia_sim.app.qt_style import install_interface_style
from anesthesia_sim.app.qt_widgets import (
    WINDOW_SCREEN_FRACTION,
    declare_application_colours,
    initial_window_geometry,
)
from anesthesia_sim.app.simulation_view import SimulationView
from anesthesia_sim.app_metadata import APP_DISPLAY_NAME, APP_ORGANIZATION_NAME
from anesthesia_sim.layout.exceptions import LayoutRefused
from anesthesia_sim.layout.shipped import shipped_workspaces
from anesthesia_sim.layout.store import WorkspaceStore, user_data_directory
from anesthesia_sim.layout.workspace import WorkspaceSet

_SIGNAL_READ_BYTES = 4096
"""The most signal numbers that one read takes from the socket, at one byte each."""


@dataclass(frozen=True, slots=True)
class LaunchWorkspaces:
    """The Workspaces a launch opens on, and where they can be saved.

    Attributes:
        workspaces: The set the dashboard opens on.
        store: The store the set was loaded from, which "Save as default"
            writes to, or `None` where there is no directory to save in.
        notice: What the user is told about the load, or `None` where
            nothing happened that they should know.
    """

    workspaces: WorkspaceSet
    store: WorkspaceStore | None
    notice: str | None


def open_workspaces(
    standard_location: str,
    environment: Mapping[str, str],
    shipped: Callable[[], WorkspaceSet] = shipped_workspaces,
) -> LaunchWorkspaces:
    """Load the user's Workspaces from their data directory, using `layout/store.py`'s policy.

    Args:
        standard_location: The directory Qt reports for
            `QStandardPaths.AppDataLocation`, or an empty string where the
            platform reports none.
        environment: The process environment, read for the override that
            `user_data_directory` applies.
        shipped: A function that returns the shipped set, which is shown when
            no file can be used.

    Returns:
        The loaded set with its store and notice. When neither the override
        nor the platform names a directory, the result contains the shipped set,
        no store, and a notice saying that nothing will be saved this session.

    Raises:
        ShippedWorkspaceError: The shipped set cannot be read. That is a
            defect of the build rather than anything the user did.
    """

    try:
        directory = user_data_directory(standard_location, environment)
    except LayoutRefused as refusal:
        return LaunchWorkspaces(
            shipped(),
            None,
            f"{refusal}. The shipped Workspaces are shown and nothing will be saved this session",
        )

    store = WorkspaceStore(directory)
    loaded = store.load(shipped())

    return LaunchWorkspaces(loaded.workspaces, store, loaded.notice)


@dataclass(frozen=True, slots=True)
class LaunchPreferences:
    """The preferences a launch opens with, and where they can be saved.

    Attributes:
        loaded: What the store loaded, or the default preferences with a
            notice where there is no directory to load from.
        store: The store a change of preference is saved to, or `None` where
            there is no directory to save in.
    """

    loaded: LoadedPreferences
    store: PreferencesStore | None


def open_preferences(standard_location: str, environment: Mapping[str, str]) -> LaunchPreferences:
    """Load the user's preferences from their data directory, the one Workspaces use.

    Args:
        standard_location: As `open_workspaces` takes it.
        environment: As `open_workspaces` takes it.

    Returns:
        What the store loaded, with the store. When neither the override nor
        the platform names a directory, the result holds the default
        preferences, no store, and a notice saying that no change of
        preference will be kept.
    """

    try:
        directory = user_data_directory(standard_location, environment)
    except LayoutRefused as refusal:
        return LaunchPreferences(
            LoadedPreferences(
                Preferences(),
                writable=False,
                notice=f"{refusal}. No change of preference will be kept after this session",
            ),
            None,
        )

    store = PreferencesStore(directory)

    return LaunchPreferences(store.load(), store)


def open_dashboard(
    case: BranchedCase, standard_location: str, environment: Mapping[str, str]
) -> SimulationView:
    """Build the dashboard over `case`'s trunk, with the user's Workspaces and preferences.

    `main()` calls this, and so do the tests of what survives a restart. So
    the wiring that saves the user's choices is the one under test.

    Args:
        case: The case the dashboard opens on.
        standard_location: As `open_workspaces` takes it.
        environment: As `open_workspaces` takes it.

    Raises:
        ShippedWorkspaceError: As `open_workspaces` raises it.
    """

    launch = open_workspaces(standard_location, environment)
    preferences = open_preferences(standard_location, environment)

    return SimulationView(
        (case.trunk,),
        case=case,
        workspaces=launch.workspaces,
        store=launch.store,
        notice=launch.notice,
        preferences=preferences.loaded,
        preferences_store=preferences.store,
    )


def style_application(application: QApplication) -> None:
    """Install this interface's style on `application`, then declare its colors.

    Call it before the first widget is built. The module docstring says why
    the order matters.
    """

    install_interface_style(application)
    declare_application_colours(application)


@contextmanager
def closing_on_interrupt(application: QCoreApplication) -> Iterator[None]:
    """Make Ctrl-C quit `application` through its event loop, inside a `with` block.

    Python's documentation advises an application like this one to install its
    own handler, because a `KeyboardInterrupt` can appear at any line and leave
    the program in an unexpected state
    (https://docs.python.org/3/library/signal.html, "Note on Signal Handlers
    and Exceptions"). The handler installed here does nothing on the first
    press. Python writes the signal's number to a socket
    (`signal.set_wakeup_fd`), and the event loop reads it from the other end
    when no slot is running. Qt describes the same route for a C++ application
    (https://doc.qt.io/qt-6/unix-signals.html).

    A second press raises `KeyboardInterrupt` as usual. It stops a slot that
    never returns, which would otherwise keep the event loop from reading the
    first press. The core rolls back a step that it cuts short
    (`AgentUptakeSystem.advance`), and the application then closes.

    Once the block has ended, a process that was interrupted ends itself with
    the same signal. A script that called it can then tell that the user
    pressed Ctrl-C, and stop too
    (https://www.cons.org/cracauer/sigint.html, "How to be a proper program").
    The signal ends the process at once, so the application is shut down
    first. On X11, that is when Qt hands copied text, such as failure details,
    to the clipboard manager.

    A program that was started with interrupts ignored, as a shell starts a
    command in the background of a script, goes on ignoring them. A handler
    that was not installed from Python is left in place too.

    Args:
        application: The application to quit. Its event loop runs inside the
            block. After an interrupt it is shut down, and cannot be used.
    """

    previous_handler = signal.getsignal(signal.SIGINT)

    if previous_handler is signal.SIG_IGN or previous_handler is None:
        yield
        return

    interrupted = False

    def note_or_raise(number: int, frame: FrameType | None) -> None:
        nonlocal interrupted

        if interrupted:
            signal.default_int_handler(number, frame)

        interrupted = True

    receiver, sender = socket.socketpair()

    with receiver, sender:
        receiver.setblocking(False)
        sender.setblocking(False)

        def quit_if_interrupted() -> None:
            # Python writes the number of every signal that it handles. The
            # numbers are taken out of the socket only after `quit()`, so a
            # second press that stops this function here loses nothing: the
            # event loop calls it again while there is something to read.
            if signal.SIGINT in receiver.recv(_SIGNAL_READ_BYTES, socket.MSG_PEEK):
                application.quit()

            receiver.recv(_SIGNAL_READ_BYTES)

        notifier = QSocketNotifier(receiver.fileno(), QSocketNotifier.Type.Read)
        notifier.activated.connect(quit_if_interrupted)
        previous_descriptor = signal.set_wakeup_fd(sender.fileno(), warn_on_full_buffer=False)

        try:
            signal.signal(signal.SIGINT, note_or_raise)
            yield
        finally:
            signal.set_wakeup_fd(previous_descriptor)
            signal.signal(signal.SIGINT, previous_handler)
            notifier.setEnabled(False)

    if interrupted:
        application.shutdown()
        signal.signal(signal.SIGINT, signal.SIG_DFL)
        signal.raise_signal(signal.SIGINT)


def main() -> None:
    """Launch the application and run its event loop until the window closes or Ctrl-C is pressed.

    Raises:
        RuntimeError: If the platform reports no primary screen. Without
            one there is nothing to size the window from, and a window opened
            at a guessed size could hide its own content.
    """

    app = QApplication(sys.argv[:1])

    with closing_on_interrupt(app):
        app.setOrganizationName(APP_ORGANIZATION_NAME)
        app.setApplicationName(APP_DISPLAY_NAME)
        style_application(app)
        data_location = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppDataLocation
        )
        open_failure_log(data_location, os.environ)
        view = open_dashboard(BranchedCase(SimulationController()), data_location, os.environ)
        window = QMainWindow()
        window.setWindowTitle(APP_DISPLAY_NAME)
        window.setCentralWidget(view)
        screen = app.primaryScreen()

        if screen is None:
            raise RuntimeError("no primary screen is available to open the window on")

        # The module docstring says why the first frame comes first.
        view.present(False)
        window.setGeometry(
            initial_window_geometry(
                screen.availableGeometry(), window.minimumSizeHint(), WINDOW_SCREEN_FRACTION
            )
        )
        window.showMaximized()
        view.start_simulation_timer()
        exit_status = app.exec()

    sys.exit(exit_status)


if __name__ == "__main__":
    main()

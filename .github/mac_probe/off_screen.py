"""Keep every window off the runner's 1024 by 768 screen, at the size a test asks for."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QWidget

_show = QWidget.show


def _show_off_screen(self: QWidget) -> None:
    if self.isWindow():
        self.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    _show(self)


QWidget.show = _show_off_screen

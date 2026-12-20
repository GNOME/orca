# Orca
#
# Copyright 2026 Igalia, S.L.
# Author: Joanmarie Diggs <jdiggs@igalia.com>
#
# This library is free software; you can redistribute it and/or
# modify it under the terms of the GNU Lesser General Public
# License as published by the Free Software Foundation; either
# version 2.1 of the License, or (at your option) any later version.
#
# This library is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the GNU
# Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public
# License along with this library; if not, write to the
# Free Software Foundation, Inc., Franklin Street, Fifth Floor,
# Boston MA  02110-1301 USA.

"""A Qt dialog with an initially hidden progress bar."""

from . import qt6

APP_TITLE = "OrcaProgress"


def main() -> int:
    """Shows the dialog and runs the Qt main loop."""

    app = qt6.application(APP_TITLE)
    from PySide6 import QtGui, QtWidgets  # pylint: disable=import-outside-toplevel

    window = QtWidgets.QDialog()
    layout = QtWidgets.QVBoxLayout(window)
    update_button = QtWidgets.QPushButton("Update")
    show_button = QtWidgets.QPushButton("Show")
    progress = QtWidgets.QProgressBar()
    progress.setValue(0)

    def update() -> None:
        progress.setValue(progress.value() + 25)
        if not progress.isVisible():
            # Qt only sends value changes for visible progress bars.
            event = QtGui.QAccessibleValueChangeEvent(progress, progress.value())
            QtGui.QAccessible.updateAccessibility(event)

    update_button.clicked.connect(update)
    show_button.clicked.connect(progress.show)
    for widget in (update_button, show_button, progress):
        layout.addWidget(widget)
    progress.hide()
    qt6.show(window, update_button)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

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

"""Two entries for text editing and focus navigation."""

import sys

from . import qt6

APP_TITLE = "OrcaTwoEntries"


def main() -> int:
    """Shows the entries and runs the Qt main loop."""

    app = qt6.application(APP_TITLE)
    from PySide6 import QtWidgets  # pylint: disable=import-outside-toplevel

    content = QtWidgets.QWidget()
    if "--plain-widget" in sys.argv:
        window = content
    else:
        window = QtWidgets.QMainWindow()
        window.setCentralWidget(content)
    window.setFixedSize(400, 120)
    layout = QtWidgets.QVBoxLayout(content)
    first = QtWidgets.QLineEdit("Apple pie recipe")
    second = QtWidgets.QLineEdit("Banana bread recipe")
    for widget in (first, second, QtWidgets.QPushButton("Apply")):
        layout.addWidget(widget)
    qt6.show(window, first)
    first.deselect()
    first.setCursorPosition(len(first.text()))
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

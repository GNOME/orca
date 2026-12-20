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

"""A toolbar with actions and an editable field."""

from . import qt5

APP_TITLE = "OrcaToolbar"


def main() -> int:
    """Shows the toolbar and runs the Qt main loop."""

    app = qt5.application(APP_TITLE)
    from PyQt5 import QtCore, QtWidgets  # pylint: disable=import-outside-toplevel

    window = QtWidgets.QMainWindow()
    window.setFixedSize(500, 200)
    toolbar = window.addToolBar("Editing")
    assert toolbar is not None
    buttons = []
    for label in ("New", "Open", "Save"):
        action = toolbar.addAction(label)
        button = toolbar.widgetForAction(action)
        assert button is not None
        button.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
        buttons.append(button)
    entry = QtWidgets.QLineEdit()
    entry.setAccessibleName("Search")
    toolbar.addWidget(entry)
    window.setCentralWidget(QtWidgets.QPushButton("After toolbar"))
    qt5.show(window, buttons[0])
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

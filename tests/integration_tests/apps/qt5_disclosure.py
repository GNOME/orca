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

"""A Qt dialog with a button that reveals text and controls."""

from typing import cast

from . import qt5

APP_TITLE = "OrcaDisclosure"


def main() -> int:
    """Shows the dialog and runs the Qt main loop."""

    app = qt5.application(APP_TITLE)
    from PyQt5 import QtCore, QtWidgets  # pylint: disable=import-outside-toplevel

    window = QtWidgets.QDialog()
    layout = QtWidgets.QVBoxLayout(window)
    start = QtWidgets.QPushButton("Start")
    details = QtWidgets.QPushButton("Details")
    details.setCheckable(True)
    panel = QtWidgets.QWidget()
    contents = QtWidgets.QVBoxLayout(panel)
    selectable = QtWidgets.QLabel("This label is selectable!")
    selection_flags = cast(
        "QtCore.Qt.TextInteractionFlags",
        QtCore.Qt.TextInteractionFlag.TextSelectableByKeyboard
        | QtCore.Qt.TextInteractionFlag.TextSelectableByMouse,
    )
    selectable.setTextInteractionFlags(selection_flags)
    selectable.setFocusPolicy(QtCore.Qt.FocusPolicy.StrongFocus)
    terms = QtWidgets.QTextEdit()
    terms.setReadOnly(True)
    terms.setTextInteractionFlags(selection_flags)
    terms.setTabChangesFocus(True)
    terms.setFixedHeight(48)
    terms.setPlainText(
        "Terms of service\n"
        "Please read these terms.\n"
        "Keep your account secure.\n"
        "Respect other users.\n"
        "Report any problems.\n"
        "End of terms."
    )
    for widget in (
        QtWidgets.QLabel("Hello world"),
        selectable,
        terms,
        QtWidgets.QCheckBox("I read and agreed to everything!"),
    ):
        contents.addWidget(widget)
    for widget in (start, details, panel, QtWidgets.QPushButton("Done")):
        layout.addWidget(widget)
    details.toggled.connect(panel.setVisible)
    panel.hide()
    qt5.show(window, start)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

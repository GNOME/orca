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

"""Tests control presentation and keyboard navigation."""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import qt
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _prepare(session: NativeAppSession, tabs: int = 0) -> None:
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", False)
    keyboard.tap_key(keyboard.KEYSYM_F12)
    helpers.capture(session)
    for _ in range(tabs):
        helpers.tab_and_swallow_presentation(session)


def _assert(session: NativeAppSession, spoken: list[str], braille: str, cursor: int = 1) -> None:
    actual, lines = helpers.capture(session)
    assert actual == spoken
    assert lines[-1] == helpers.BrailleLine(cursor, braille, braille, "\x00" * len(braille))


@pytest.mark.native_app
@pytest.mark.parametrize(
    "tabs, spoken, braille, cursor",
    [
        (1, ["Bold check box not checked"], "< > Bold check box", 1),
        (2, ["Enabled check box not checked"], "< > Enabled check box", 1),
        (4, ["Color Red combo box", "down"], "Color Red combo box down", 7),
        (6, ["Small selected radio button"], "&=y Small radio button", 1),
        pytest.param(
            7,
            ["Level horizontal slider 3 30 percent."],
            "Level 3 horizontal slider",
            1,
            marks=pytest.mark.xfail(
                qt.is_qt5(),
                reason="Qt5 omits the AT-SPI HORIZONTAL state on QSlider",
                strict=True,
                raises=AssertionError,
            ),
        ),
        (8, ["Bump Quantity in 1000 ms button"], "Bump Quantity in 1000 ms button", 1),
        (10, ["Include archived check box not checked"], "< > Include archived check box", 1),
        pytest.param(
            11,
            ["Widgets page tab"],
            "Widgets page tab",
            1,
            marks=pytest.mark.xfail(
                qt.is_qt5(),
                reason="Qt5's QTabBar lacks AT-SPI Selection and its tabs lack the SELECTED state",
                strict=True,
                raises=AssertionError,
            ),
        ),
    ],
)
def test_tab_navigation(
    qt_widget_notebook: NativeAppSession, tabs, spoken, braille, cursor
) -> None:
    """Announces each control reached with Tab."""

    session = qt_widget_notebook
    _prepare(session, tabs - 1)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _assert(session, spoken, braille, cursor)


@pytest.mark.native_app
@pytest.mark.parametrize("tabs", [1, 2], ids=["toggle", "check"])
def test_button_state_changes(qt_widget_notebook: NativeAppSession, tabs: int) -> None:
    """Presents both states when a button is toggled with Space."""

    session = qt_widget_notebook
    _prepare(session, tabs)
    states = (
        [("checked", "<x> Bold check box"), ("not checked", "< > Bold check box")]
        if tabs == 1
        else [("checked", "<x> Enabled check box"), ("not checked", "< > Enabled check box")]
    )
    for spoken, braille in states:
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        _assert(session, [spoken], braille)


@pytest.mark.native_app
def test_object_navigator_action(qt_widget_notebook: NativeAppSession) -> None:
    """Activating the check box with Ctrl+Orca+Enter presents each new state."""

    session = qt_widget_notebook
    _prepare(session, 2)
    for state, line in (
        ("checked", "<x> Enabled check box"),
        ("not checked", "< > Enabled check box"),
    ):
        session.orca.press_orca_key(keyboard.KEYSYM_RETURN, [keyboard.KEYSYM_CONTROL_L])
        _assert(session, [state], line)


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=(
        "Qt's AT-SPI adaptor omits indeterminate state-change events for QCheckBox: "
        "https://qt-project.atlassian.net/browse/QTBUG-152406"
    ),
    strict=True,
    raises=AssertionError,
)
def test_tri_state_checkbox(qt_widget_notebook: NativeAppSession) -> None:
    """Presents partially checked, checked, and unchecked states."""

    session = qt_widget_notebook
    _prepare(session, 10)
    for state, marker in (("partially checked", "<->"), ("checked", "<x>"), ("not checked", "< >")):
        keyboard.tap_key(keyboard.KEYSYM_SPACE)
        _assert(session, [state], f"{marker} Include archived check box")


@pytest.mark.native_app
def test_combo_box_collapsed(qt_widget_notebook: NativeAppSession) -> None:
    """Announces the value while arrowing a collapsed combo box."""

    session = qt_widget_notebook
    _prepare(session, 4)
    for key, value in (
        (keyboard.KEYSYM_DOWN, "Green"),
        (keyboard.KEYSYM_DOWN, "Blue"),
        (keyboard.KEYSYM_UP, "Green"),
    ):
        keyboard.tap_key(key)
        _assert(session, [value], f"Color {value} combo box down", 7)


@pytest.mark.native_app
def test_combo_box_popup(qt_widget_notebook: NativeAppSession) -> None:
    """Opens the choices, selects the next color, and closes the popup."""

    session = qt_widget_notebook
    _prepare(session, 4)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Green"]
    assert brailled[-1].visible == "Green"
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    _assert(session, ["Color Green combo box", "down"], "Color Green combo box down", 7)


@pytest.mark.native_app
def test_radio_buttons(qt_widget_notebook: NativeAppSession) -> None:
    """Announces the selected radio button in both directions."""

    session = qt_widget_notebook
    _prepare(session, 6)
    for key, label in (
        (keyboard.KEYSYM_DOWN, "Medium"),
        (keyboard.KEYSYM_DOWN, "Large"),
        (keyboard.KEYSYM_UP, "Medium"),
    ):
        keyboard.tap_key(key)
        _assert(session, [f"{label} selected radio button"], f"&=y {label} radio button")


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5 omits the AT-SPI HORIZONTAL state on QSlider",
    strict=True,
    raises=AssertionError,
)
def test_slider(qt_widget_notebook: NativeAppSession) -> None:
    """Announces slider values and endpoints."""

    session = qt_widget_notebook
    _prepare(session, 7)
    for key, value in (
        (keyboard.KEYSYM_RIGHT, 4),
        (keyboard.KEYSYM_LEFT, 3),
        (keyboard.KEYSYM_END, 10),
        (keyboard.KEYSYM_HOME, 0),
    ):
        keyboard.tap_key(key)
        _assert(session, [str(value)], f"Level {value} horizontal slider")


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5 omits the AT-SPI EDITABLE state on QSpinBox",
    strict=True,
    raises=AssertionError,
)
def test_spin_button(qt_widget_notebook: NativeAppSession) -> None:
    """Announces changes to a spin button's value."""

    session = qt_widget_notebook
    _prepare(session, 3)
    for key, value in ((keyboard.KEYSYM_UP, 76), (keyboard.KEYSYM_DOWN, 75)):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session)
        assert spoken == [str(value)]
        assert brailled[-1].visible == f"Quantity {value} $l"


@pytest.mark.native_app
def test_tab_bar(qt_widget_notebook: NativeAppSession) -> None:
    """Announces page tabs when moving forward and backward."""

    session = qt_widget_notebook
    _prepare(session, 11)
    for key, page in (
        (keyboard.KEYSYM_RIGHT, "Messages"),
        (keyboard.KEYSYM_RIGHT, "Labels"),
        (keyboard.KEYSYM_LEFT, "Messages"),
    ):
        keyboard.tap_key(key)
        _assert(session, [f"{page} page tab"], f"{page} page tab")


@pytest.mark.native_app
def test_description(qt_widget_notebook: NativeAppSession) -> None:
    """Presents the focused entry's description."""

    session = qt_widget_notebook
    _prepare(session, 11)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _assert(session, ["Filter text", "3 matches found"], "Filter  $l 3 matches found", cursor=8)


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5 omits the AT-SPI HORIZONTAL state on QSlider",
    strict=True,
    raises=AssertionError,
)
def test_label_for(qt_widget_notebook: NativeAppSession) -> None:
    """Uses the associated label as the slider's name."""

    session = qt_widget_notebook
    _prepare(session, 11)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    _assert(
        session,
        ["Volume horizontal slider 0 0 percent.", "Alt+V"],
        "Volume 0 horizontal slider Alt+V",
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="We present the scroll bar's numeric description as its name.",
    strict=True,
    raises=AssertionError,
)
def test_scroll_bar(qt_widget_notebook: NativeAppSession) -> None:
    """Tab and arrow keys present the scroll bar's current value."""

    session = qt_widget_notebook
    _prepare(session, 11)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    helpers.tab_and_swallow_presentation(session)
    role = "scroll bar" if qt.is_qt5() else "vertical scroll bar"
    for key, speech, value in (
        (keyboard.KEYSYM_TAB, f"{role} 3 30 percent.", 3),
        (keyboard.KEYSYM_DOWN, "4", 4),
        (keyboard.KEYSYM_UP, "3", 3),
    ):
        keyboard.tap_key(key)
        line = f"{value} {role}"
        assert helpers.capture(session) == (
            [speech],
            [helpers.BrailleLine(1, line, line, "\x00" * len(line))],
        )


@pytest.mark.native_app
def test_status_bar(qt_widget_notebook: NativeAppSession) -> None:
    """Reads the status bar on request."""

    session = qt_widget_notebook
    _prepare(session)
    session.orca.call("WhereAmIPresenter", "PresentStatusBar", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Ready. 3 items. status bar"]
    assert brailled[-1].visible == "Ready. 3 items. status bar"


@pytest.mark.native_app
@pytest.mark.xfail(
    qt.is_qt5(),
    reason="Qt5 omits the AT-SPI READ_ONLY state on QSpinBox",
    strict=True,
    raises=AssertionError,
)
def test_readonly_spin_button(qt_widget_notebook: NativeAppSession) -> None:
    """Identifies a read-only spin button when it receives focus."""

    session = qt_widget_notebook
    _prepare(session, 8)
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Readonly spin button 25"],
        [
            helpers.BrailleLine(
                10,
                "Readonly 25 rdonly",
                "Readonly 25 rdonly",
                "\x00" * 9 + "\xc0" * 2 + "\x00" * 7,
            )
        ],
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    not qt.is_qt5()
    and version_helpers.version_at_least(
        version_helpers.command_version(
            (sys.executable, "-c", "from PySide6.QtCore import qVersion; print(qVersion())")
        ),
        6,
        12,
    ),
    reason="Qt 6.12 exposes submenu openers as MENU_ITEM without HAS_POPUP or EXPANDED",
    strict=True,
    raises=AssertionError,
)
def test_menu_navigation(qt_widget_notebook: NativeAppSession) -> None:
    """Navigates menu items and a submenu using arrow keys."""

    session = qt_widget_notebook
    _prepare(session)
    # Let Qt process Alt before the shortcut opens the menu.
    keyboard.press_chord([keyboard.KEYSYM_ALT_L], ord("f"), modifier_delay=0.15)
    assert helpers.capture(session) == (
        ["File menu", "New", "Alt+N"],
        [helpers.BrailleLine(1, "New Alt+N", "New Alt+N", "\x00" * 9)],
    )
    for key, name, mnemonic in (
        (keyboard.KEYSYM_DOWN, "Open", "Alt+O"),
        (keyboard.KEYSYM_DOWN, "Recent menu", "Alt+R"),
        (keyboard.KEYSYM_RIGHT, "Report", "Alt+R"),
        (keyboard.KEYSYM_DOWN, "Summary", "Alt+S"),
        (keyboard.KEYSYM_UP, "Report", "Alt+R"),
    ):
        keyboard.tap_key(key)
        text = f"{name} {mnemonic}"
        assert helpers.capture(session) == (
            [name, mnemonic],
            [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
        )
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    assert helpers.capture(session) == (
        ["File menu", "Alt+F"],
        [helpers.BrailleLine(1, "File menu Alt+F", "File menu Alt+F", "\x00" * 15)],
    )
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    assert helpers.capture(session) == (
        ["Save button"],
        [helpers.BrailleLine(1, "Save button", "Save button", "\x00" * 11)],
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    reason=(
        "Qt emits window:activate for the frame after its context menu opens: "
        "https://qt-project.atlassian.net/browse/QTBUG-152455"
    ),
    strict=False,
    raises=AssertionError,
)
def test_context_menu_opening(qt_widget_notebook: NativeAppSession) -> None:
    """Announces the context menu once when it opens."""

    session = qt_widget_notebook
    _prepare(session, 5)
    keyboard.tap_key(keyboard.KEYSYM_MENU)
    text = "popup menu" if qt.is_qt5() else "OrcaWidgetNotebook popup menu"
    try:
        assert helpers.capture(session, quiescence=0.3) == (
            [text],
            [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
        )
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session)


@pytest.mark.native_app
def test_context_menu_navigation(qt_widget_notebook: NativeAppSession) -> None:
    """Announces each context-menu item once when arrowing down and up."""

    session = qt_widget_notebook
    _prepare(session, 5)
    keyboard.tap_key(keyboard.KEYSYM_MENU)
    helpers.capture(session)
    try:
        for key, name, mnemonic in (
            (keyboard.KEYSYM_DOWN, "Cut\tCtrl+X", "Alt+T"),
            (keyboard.KEYSYM_DOWN, "Copy\tCtrl+C", "Alt+C"),
            (keyboard.KEYSYM_UP, "Cut\tCtrl+X", "Alt+T"),
        ):
            keyboard.tap_key(key)
            text = f"{name} {mnemonic}"
            assert helpers.capture(session) == (
                [name, mnemonic],
                [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
            )
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session)


@pytest.mark.native_app
def test_context_menu_closing(qt_widget_notebook: NativeAppSession) -> None:
    """Announces the entry when Escape closes its context menu."""

    session = qt_widget_notebook
    _prepare(session, 5)
    keyboard.tap_key(keyboard.KEYSYM_MENU)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    assert helpers.capture(session) == (
        ["OrcaWidgetNotebook frame", "City text", "Madrid selected"],
        [
            helpers.BrailleLine(
                1, "OrcaWidgetNotebook frame", "OrcaWidgetNotebook frame", "\x00" * 24
            ),
            helpers.BrailleLine(
                12, "City Madrid $l", "City Madrid $l", "\x00" * 5 + "\xc0" * 6 + "\x00" * 3
            ),
        ],
    )

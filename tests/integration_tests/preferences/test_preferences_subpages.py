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

"""Tests opening and reviewing subpages of Orca preferences."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, preferences_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _frame(page: str) -> str:
    return f"orca application Screen Reader Preferences, {page}, Default frame viewport"


def _check_line(
    session: NativeAppSession, speech: list[str], full: str, visible: str, cursor: int = 1
) -> None:
    spoken, brailled = helpers.capture(session, quiescence=0.2)
    assert spoken == speech
    assert brailled[-1] == helpers.BrailleLine(cursor, full, visible, "\x00" * len(full))


def _check_row(session: NativeAppSession, key: int, page: str, row: str, count: int = 0) -> None:
    keyboard.tap_key(key)
    speech = [row, "button"]
    if count:
        speech.insert(0, f"List with {count} item" + ("s" if count != 1 else ""))
    text = f"{row} button"
    full = f"{_frame(page)} list box {text}"
    _check_line(session, speech, full, text)
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    _check_line(session, ["list item", row, "button"], full, text)


def _check_title(session: NativeAppSession, page: str) -> None:
    session.orca.press_orca_key(keyboard.KEYSYM_KP_ENTER)
    title = f"Screen Reader Preferences, {page}, Default"
    _check_line(session, [title], title, title[:32], 0)


def _check_sidebar(session: NativeAppSession, category: str, subpage: str) -> None:
    _check_title(session, subpage)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    full = f"{_frame(category)} Categories list box {category}"
    _check_line(session, ["Categories List with 17 items", category], full, category)
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    _check_line(session, ["list item", category], full, category)
    _check_title(session, category)


def _check_description(
    session: NativeAppSession,
    description: str,
    visible: str,
    *,
    sidebar: tuple[str, str] | None = None,
) -> None:
    def check(key: int) -> None:
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session, quiescence=0.2)
        assert spoken == [description]
        assert brailled[-1] == helpers.BrailleLine(len(visible), description + " ", visible)

    check(keyboard.KEYSYM_RIGHT)
    check(keyboard.KEYSYM_KP_ENTER)
    if sidebar:
        category, subpage = sidebar
        _check_sidebar(session, category, subpage)
        check(keyboard.KEYSYM_TAB)
        _check_title(session, category)


@pytest.mark.native_app
def test_document_subpages(preferences: NativeAppSession) -> None:
    """Right and Where Am I present the explanation at the top of each navigation page."""

    session = preferences
    preferences_helpers.go_to_page(session, "Documents")
    focus_mode = (
        "Automatic focus mode causes Orca to switch to focus mode when you navigate into a "
        "form field or other interactive widget."
    )
    has_math = helpers.mathcat_is_installed()
    _check_row(session, keyboard.KEYSYM_TAB, "Documents", "Caret navigation", 5 if has_math else 4)
    _check_description(
        session,
        "When enabled, Orca handles the arrow keys, Home, and End to move through content by "
        "character, word, or line. If 'Text selection' is enabled, Orca will also attempt to "
        "control text selection.\n\n"
        f"{focus_mode}\n\n"
        "If layout mode is enabled, Orca will present the full line as it appears on the "
        "screen. Otherwise, Orca will treat each object as if it were on a separate line.",
        "on a separate line. ",
        sidebar=("Documents", "Caret navigation"),
    )
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.drain(quiescence_timeout=0.2)
    _check_row(session, keyboard.KEYSYM_DOWN, "Documents", "Structural navigation")
    _check_description(
        session,
        "When enabled, alphanumeric keys can be used to quickly jump between elements. "
        "For example, H moves to the next heading, K to the next link. Add Shift to move "
        "backwards.\n\n"
        f"{focus_mode}\n\n"
        "Large object length defines the minimum number of characters an element must have "
        "to be included when using the large object navigation shortcuts.",
        "object navigation shortcuts. ",
    )
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    session.reader.drain(quiescence_timeout=0.2)
    if has_math:
        _check_row(session, keyboard.KEYSYM_END, "Documents", "Math presentation")
    _check_row(
        session,
        keyboard.KEYSYM_UP if has_math else keyboard.KEYSYM_END,
        "Documents",
        "Native navigation",
    )
    _check_description(
        session,
        "Native navigation refers to keyboard commands handled by the application, such as "
        "Tab, Page Up, Page Down, and Enter.\n\n"
        f"{focus_mode}\n\n"
        "Automatic sticky focus mode causes Orca to detect web applications and Electron "
        "apps and stay in focus mode until toggled off by command.",
        "toggled off by command. ",
    )


@pytest.mark.native_app
def test_global_voice_settings(preferences: NativeAppSession) -> None:
    """Opening Global Voice Settings presents the speech system. Escape returns to its row."""

    session = preferences
    preferences_helpers.go_to_page(session, "Speech")
    helpers.tab_and_swallow_presentation(session)
    _check_row(session, keyboard.KEYSYM_TAB, "Speech", "Global Voice Settings", 7)
    system = "Speech system: Speech Dispatcher combo box"
    full = f"{_frame('Global Voice Settings')} Global Voice Settings list box"
    visible = "Speech system: Speech Dispatcher"
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    _check_line(
        session,
        ["Global Voice Settings List with 8 items", system, "Alt+S"],
        f"{full}  {system} Alt+S",
        visible,
        16,
    )
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    _check_line(session, ["list item", system, "Alt+S"], f"{full} {system} Alt+S", visible)
    _check_row(session, keyboard.KEYSYM_ESCAPE, "Speech", "Global Voice Settings", 7)
    _check_row(session, keyboard.KEYSYM_DOWN, "Speech", "Voice Sets")


@pytest.mark.native_app
@pytest.mark.parametrize("category", ["Speech", "Braille"])
def test_on_screen_display(preferences: NativeAppSession, category: str) -> None:
    """End presents On-Screen Display. Tab from the sidebar returns to its description."""

    session = preferences
    preferences_helpers.go_to_page(session, category)
    helpers.tab_and_swallow_presentation(session)
    helpers.tab_and_swallow_presentation(session)
    _check_row(session, keyboard.KEYSYM_END, category, "On-Screen Display")
    if category == "Speech":
        description = (
            "The on-screen speech display is a window that shows what the screen reader is "
            "speaking. The default keybinding to show or hide it is Orca+Shift+d. This can "
            "be changed in Commands."
        )
        visible = "can be changed in Commands. "
    else:
        description = (
            "The on-screen braille display is a window intended for developers that shows "
            "what would be presented on a braille display. To show or hide it, assign a "
            "keybinding in Commands."
        )
        visible = "Commands. "
    _check_description(session, description, visible, sidebar=(category, "On-Screen Display"))


@pytest.mark.native_app
@pytest.mark.parametrize(
    "category, arrows, label, enabled",
    [
        ("Sound", 0, "Beep", False),
        ("Braille", 3, "Braille", False),
        ("Speech", 4, "Speak", True),
    ],
)
def test_progress_bars(
    preferences: NativeAppSession, category: str, arrows: int, label: str, enabled: bool
) -> None:
    """Entering Progress Bars presents the update switch for the selected category."""

    session = preferences
    preferences_helpers.go_to_page(session, category)
    for _ in range(2):
        helpers.tab_and_swallow_presentation(session)
    if arrows:
        for _ in range(arrows - 1):
            keyboard.tap_key(keyboard.KEYSYM_DOWN)
        session.reader.drain()
        _check_row(session, keyboard.KEYSYM_DOWN, category, "Progress Bars")
    else:
        _check_row(session, keyboard.KEYSYM_TAB, category, "Progress Bars", 1)

    state = "on" if enabled else "off"
    indicator = "&=y" if enabled else "& y"
    switch = f"{label} updates {state} switch"
    text = f"{indicator} {label} updates switch"
    full = f"{_frame('Progress Bars')} viewport Progress Bars list box  {text}"
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    _check_line(session, ["Progress Bars List with 3 items", switch], full, text)
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    _check_line(session, [switch], full, text)
    _check_sidebar(session, category, "Progress Bars")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    full = f"{_frame(category)} viewport Progress Bars list box  {text}"
    _check_line(session, ["Progress Bars List with 3 items", switch], full, text)
    _check_title(session, category)


@pytest.mark.native_app
def test_command_group_title(preferences: NativeAppSession) -> None:
    """Shift+Tab presents Commands. Tab returns to the first command in the open group."""

    session = preferences
    preferences_helpers.go_to_first_command(session)
    session.reader.drain(quiescence_timeout=0.2)
    _check_sidebar(session, "Commands", "Screen Reader Management")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    command = "Quit the screen reader application"
    full = f"{_frame('Commands')} viewport Screen Reader Management list box {command}"
    _check_line(
        session, ["Screen Reader Management List with 3 items", command], full, command[:32]
    )
    _check_title(session, "Commands")


@pytest.mark.native_app
def test_review_subpage_row(preferences: NativeAppSession) -> None:
    """Object navigation presents the label and button of the On-Screen Display row."""

    session = preferences
    preferences_helpers.go_to_global_voice_settings(session)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_END)
    session.reader.drain()
    label = "On-Screen Display"
    prefix = f"{_frame('Speech')} list box"
    for key, text, spoken in (
        (keyboard.KEYSYM_DOWN, label, f"{label} label"),
        (keyboard.KEYSYM_RIGHT, "button", "button"),
        (keyboard.KEYSYM_LEFT, label, f"{label} label"),
    ):
        session.orca.press_orca_key(key, [keyboard.KEYSYM_CONTROL_L])
        _check_line(session, [spoken], f"{prefix}  {text}", text)
    session.orca.press_orca_key(keyboard.KEYSYM_UP, [keyboard.KEYSYM_CONTROL_L])
    _check_line(
        session,
        ["list item", f"{label} label", "button"],
        f"{prefix} {label} button",
        f"{label} button",
    )


def _open_global_voice_settings(session: NativeAppSession) -> None:
    preferences_helpers.go_to_global_voice_settings(session)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    session.reader.wait_for_speech("Speech system")
    session.reader.drain()


@pytest.mark.native_app
def test_save_global_voice_settings(preferences: NativeAppSession) -> None:
    """Tests changing and saving the global voice settings."""

    session = preferences
    groups = {
        "Global Voice Settings": (
            ("Punctuation Level", "Most", "All"),
            ("Capitalization style", "Voice only", "Icon"),
            ("Speak numbers as digits", "off", "on"),
            ("Speak colors as names", "on", "off"),
            ("Insert pauses to break up speech", "on", "off"),
            ("Use pronunciation dictionary", "on", "off"),
        ),
        "Language Switching": (
            ("Document content", "on", "off"),
            ("UI elements", "off", "on"),
            ("Limit switching to configured voices", "off", "on"),
        ),
    }

    def check_control(speech: list[str], group: str, label: str, value: str) -> None:
        spoken, brailled = helpers.capture(session)
        assert spoken == speech
        indicator = {"on": "&=y", "off": "& y"}.get(value)
        text = f"{indicator} {label} switch" if indicator else f"{label} {value} combo box"
        assert brailled[-1].full == f"{_frame('Global Voice Settings')} {group} list box  {text}"

    def tab_to_control(group: str, label: str, value: str) -> str:
        keyboard.tap_key(keyboard.KEYSYM_TAB)
        role = "switch" if value in ("on", "off") else "combo box"
        speech = [f"{label} {value} {role}"]
        if label == "Document content":
            speech.insert(0, "Language Switching List with 3 items")
        check_control(speech, group, label, value)
        return role

    _open_global_voice_settings(session)
    for group, controls in groups.items():
        for label, old, new in controls:
            role = tab_to_control(group, label, old)
            is_switch = role == "switch"
            keyboard.tap_key(keyboard.KEYSYM_SPACE if is_switch else keyboard.KEYSYM_DOWN)
            check_control([new], group, label, new)

    preferences_helpers.save_and_reopen(session)
    _open_global_voice_settings(session)
    for group, controls in groups.items():
        for label, _old, new in controls:
            tab_to_control(group, label, new)

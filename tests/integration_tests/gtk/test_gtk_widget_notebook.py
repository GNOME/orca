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

# pylint: disable=too-many-lines
"""Tests GTK widget roles, notebook navigation, and static-text techniques.

One session-scoped notebook app covers it all: an F12 reset restores widget state and
focus between tests, and braille ancestors are disabled so the widget lines do not
carry the notebook scaffolding.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.apps import gtk
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _prepare(session: NativeAppSession) -> None:
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", False)
    keyboard.tap_key(keyboard.KEYSYM_F12)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()


def _tab_to(session: NativeAppSession, count: int) -> None:
    for _ in range(count):
        helpers.tab_and_swallow_presentation(session)


def _press(session: NativeAppSession, keysym: int) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.tap_key(keysym)
    return helpers.capture(session)


@pytest.mark.native_app
def test_flat_review_empty_named_entry_includes_role(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests that an empty named entry includes its role in flat review."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 5)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_A)
    keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
    helpers.capture(session)
    helpers.toggle_flat_review(session)
    try:
        assert _press(session, keyboard.KEYSYM_KP_UP) == (
            ["City text"],
            [helpers.BrailleLine(1, "City text $l", "City text $l", "\x00" * 12)],
        )
    finally:
        helpers.toggle_flat_review(session)
        _prepare(session)


@pytest.mark.native_app
@pytest.mark.parametrize(
    "count, expected",
    [
        pytest.param(
            1,
            (
                ["Bold toggle button not pressed"],
                [
                    helpers.BrailleLine(
                        1, "& y Bold toggle button", "& y Bold toggle button", "\x00" * 22
                    )
                ],
            ),
            id="toggle",
        ),
        pytest.param(
            2,
            (
                ["Enabled check box not checked"],
                [
                    helpers.BrailleLine(
                        1, "< > Enabled check box", "< > Enabled check box", "\x00" * 21
                    )
                ],
            ),
            id="check",
        ),
        pytest.param(
            3,
            (
                ["Quantity spin button", "75"],
                [
                    helpers.BrailleLine(
                        12, "Quantity 75 $l", "Quantity 75 $l", "\x00" * 9 + "\xc0\xc0" + "\x00" * 3
                    )
                ],
            ),
            id="spin",
        ),
        pytest.param(
            4,
            (
                helpers.expected_for_gtk(
                    ["Color combo box Red"], gtk4=["Color combo box Red", "opens popup"]
                ),
                [helpers.BrailleLine(7, "Color Red combo box", "Color Red combo box", "\x00" * 19)],
            ),
            id="color",
        ),
        pytest.param(
            5,
            helpers.expected_for_gtk(
                (
                    ["City text", "Madrid", "selected"],
                    [
                        helpers.BrailleLine(
                            12,
                            "City Madrid $l",
                            "City Madrid $l",
                            "\x00" * 5 + "\xc0" * 6 + "\x00" * 3,
                        )
                    ],
                ),
                gtk4=(
                    ["City text", "Madrid", "selected", "opens popup"],
                    [
                        helpers.BrailleLine(
                            12,
                            "City Madrid $l",
                            "City Madrid $l",
                            "\x00" * 5 + "\xc0" * 6 + "\x00" * 3,
                        )
                    ],
                ),
            ),
            id="entry",
        ),
        pytest.param(
            6,
            helpers.expected_for_gtk(
                (
                    ["Website button"],
                    [helpers.BrailleLine(1, "Website button", "Website button", "\x00" * 14)],
                ),
                gtk4=(["Website link"], [helpers.BrailleLine(1, "Website", "Website", "\xc0" * 7)]),
            ),
            id="link",
        ),
        pytest.param(
            7,
            helpers.expected_for_gtk(
                (
                    ["Small selected radio button"],
                    [
                        helpers.BrailleLine(
                            1, "&=y Small radio button", "&=y Small radio button", "\x00" * 22
                        )
                    ],
                ),
                gtk4=(
                    ["Widgets Page 1", "Small selected radio button"],
                    [
                        helpers.BrailleLine(
                            1,
                            "Widgets Page 1 &=y Small radio button",
                            "&=y Small radio button",
                            "\x00" * 37,
                        )
                    ],
                ),
            ),
            id="radio",
        ),
        pytest.param(
            8,
            (
                ["Level horizontal slider 3 30 percent."],
                [
                    helpers.BrailleLine(
                        1, "Level 3 horizontal slider", "Level 3 horizontal slider", "\x00" * 25
                    )
                ],
            ),
            id="scale",
        ),
        pytest.param(
            9,
            (
                ["Bump Quantity in 1000 ms button"],
                [
                    helpers.BrailleLine(
                        1,
                        "Bump Quantity in 1000 ms button",
                        "Bump Quantity in 1000 ms button",
                        "\x00" * 31,
                    )
                ],
            ),
            id="button",
        ),
        pytest.param(
            10,
            helpers.expected_for_gtk(
                (
                    ["Readonly spin button 25"],
                    [helpers.BrailleLine(10, "Readonly 25", "Readonly 25", "\x00" * 11)],
                ),
                gtk4=(
                    ["Readonly spin button", "25"],
                    [helpers.BrailleLine(10, "Readonly 25 $l", "Readonly 25 $l", "\x00" * 14)],
                ),
            ),
            id="readonly",
        ),
        pytest.param(
            11,
            (
                ["Widgets page tab"],
                [helpers.BrailleLine(1, "Widgets page tab", "Widgets page tab", "\x00" * 16)],
            ),
            id="page-tab",
            marks=pytest.mark.xfail(
                gtk.is_gtk4(),
                reason="GTK4 notebook focus reports the grouping instead of the active page tab",
                strict=True,
                raises=AssertionError,
            ),
        ),
        pytest.param(
            12,
            helpers.expected_for_gtk(
                (
                    ["Save button"],
                    [helpers.BrailleLine(1, "Save button", "Save button", "\x00" * 11)],
                ),
                gtk4=(
                    ["Widgets Page 1 panel", "Save button"],
                    [helpers.BrailleLine(1, "Save button", "Save button", "\x00" * 11)],
                ),
            ),
            id="wrap",
        ),
    ],
)
def test_tab_navigation_announces_each_widget_role(
    gtk_widget_notebook: NativeAppSession,
    count: int,
    expected: tuple[list[str], list[helpers.BrailleLine]],
) -> None:
    """Tests each Tab destination independently, including wrapping at the end."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, count - 1)
    assert _press(session, keyboard.KEYSYM_TAB) == expected


@pytest.mark.native_app
def test_only_displayed_text(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests moving through widgets when only displayed text is spoken."""

    session = gtk_widget_notebook
    _prepare(session)
    website = "Website" if gtk.is_gtk4() else "Website button"
    small = ["Widgets Page 1", "Small"] if gtk.is_gtk4() else ["Small"]
    session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", True)
    try:
        for key, expected, visible in (
            (keyboard.KEYSYM_TAB, ["Bold"], "& y Bold toggle button"),
            (keyboard.KEYSYM_TAB, ["Enabled"], "< > Enabled check box"),
            (keyboard.KEYSYM_TAB, ["Quantity", "75"], "Quantity 75 $l"),
            (keyboard.KEYSYM_TAB, ["Color Red"], "Color Red combo box"),
            (keyboard.KEYSYM_TAB, ["City", "Madrid"], "City Madrid $l"),
            (keyboard.KEYSYM_TAB, ["Website"], website),
            (keyboard.KEYSYM_TAB, small, "&=y Small radio button"),
            (keyboard.KEYSYM_TAB, ["Level 3"], "Level 3 horizontal slider"),
        ):
            keyboard.tap_key(key)
            spoken, brailled = helpers.capture(session)
            assert spoken == expected
            assert brailled[-1].visible == visible
    finally:
        session.orca.set("SpeechPresenter", "OnlySpeakDisplayedText", False)


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4()
    and not version_helpers.version_at_least(version_helpers.gtk_version("4.0"), 4, 23, 4),
    reason="F10 opens the first submenu: https://gitlab.gnome.org/GNOME/gtk/-/work_items/8359",
    strict=True,
    raises=AssertionError,
)
def test_menu_bar_navigation(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests opening the menu bar and arrowing into its submenu."""

    session = gtk_widget_notebook
    _prepare(session)
    expected = helpers.expected_for_gtk(
        [
            (["File menu", "Alt+F"], "File menu Alt+F"),
            (["New", "N"], "New N"),
            (["Open", "O"], "Open O"),
            (["Recent menu", "R"], "Recent menu R"),
            (["Report", "R"], "Report R"),
            (["Summary", "S"], "Summary S"),
        ],
        gtk4=[
            (["File", "Alt+F", "opens popup"], "File (Alt+F)"),
            (["menu", "New", "N", "Alt+N"], "New N (Alt+N)"),
            (["Open", "O", "Alt+O"], "Open O (Alt+O)"),
            (["Recent collapsed", "R", "Alt+R", "opens popup"], "Recent collapsed R (Alt+R)"),
            (["menu", "Report", "R", "Alt+R"], "Report R (Alt+R)"),
            (["Summary", "S", "Alt+S"], "Summary S (Alt+S)"),
        ],
    )
    keys = (
        keyboard.KEYSYM_F10,
        keyboard.KEYSYM_DOWN,
        keyboard.KEYSYM_DOWN,
        keyboard.KEYSYM_DOWN,
        keyboard.KEYSYM_RIGHT,
        keyboard.KEYSYM_DOWN,
    )
    try:
        for key, (speech, text) in zip(keys, expected, strict=True):
            spoken, brailled = _press(session, key)
            if gtk.is_gtk4() and text == "New N (Alt+N)":
                # The expanded event can arrive along with focus on the first item.
                assert spoken in (speech, ["expanded", *speech])
                brailled = brailled[-1:]
            else:
                assert spoken == speech
            assert brailled == [helpers.BrailleLine(1, text, text, "\x00" * len(text))]
    finally:
        _press(session, keyboard.KEYSYM_ESCAPE)
        _press(session, keyboard.KEYSYM_ESCAPE)


@pytest.mark.native_app
def test_context_menu_opening(gtk_widget_notebook: NativeAppSession) -> None:
    """Announces the first context-menu item once each time the menu opens."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 5)
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F10)
        try:
            spoken, brailled = helpers.capture(session, quiescence=0.3)
            assert spoken == helpers.expected_for_gtk(
                ["Cut", "T"], gtk4=["Context menu menu", "Cut", "T", "Alt+T"]
            )
            text = helpers.expected_for_gtk("Cut T", gtk4="Cut T (Alt+T)")
            assert brailled[-1] == helpers.BrailleLine(1, text, text, "\x00" * len(text))
        finally:
            keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
            helpers.capture(session)


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4(),
    reason=(
        "GTK4 exposes the context menu's parent with role INVALID: "
        "https://gitlab.gnome.org/GNOME/gtk/-/work_items/8565"
    ),
    strict=True,
    raises=AssertionError,
)
def test_context_menu_navigation(gtk_widget_notebook: NativeAppSession) -> None:
    """Announces each context-menu item once when arrowing down and up."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 5)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F10)
    helpers.capture(session)
    try:
        for key, name, mnemonic in (
            (keyboard.KEYSYM_DOWN, "Copy", "C"),
            (keyboard.KEYSYM_DOWN, "Delete", "D"),
            (keyboard.KEYSYM_UP, "Copy", "C"),
        ):
            spoken, brailled = _press(session, key)
            assert spoken == helpers.expected_for_gtk(
                [name, mnemonic], gtk4=[name, mnemonic, f"Alt+{mnemonic}"]
            )
            text = helpers.expected_for_gtk(
                f"{name} {mnemonic}", gtk4=f"{name} {mnemonic} (Alt+{mnemonic})"
            )
            assert brailled == [helpers.BrailleLine(1, text, text, "\x00" * len(text))]
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session)


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4(),
    reason=(
        "GTK4 exposes the context menu's parent with role INVALID: "
        "https://gitlab.gnome.org/GNOME/gtk/-/work_items/8565"
    ),
    strict=True,
    raises=AssertionError,
)
def test_context_menu_closing(gtk_widget_notebook: NativeAppSession) -> None:
    """Announces the entry when Escape closes its context menu."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 5)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F10)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    assert _press(session, keyboard.KEYSYM_ESCAPE) == (
        helpers.expected_for_gtk(
            ["Widgets page tab", "City text", "Madrid", "selected"],
            gtk4=["City text", "Madrid", "selected", "opens popup"],
        ),
        [
            helpers.BrailleLine(
                12, "City Madrid $l", "City Madrid $l", "\x00" * 5 + "\xc0" * 6 + "\x00" * 3
            ),
        ],
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    not gtk.is_gtk4(),
    reason="GTK3 omits CHECKED from a model button's state set: "
    "https://gitlab.gnome.org/GNOME/gtk/-/work_items/8637",
    strict=True,
    raises=AssertionError,
)
def test_context_menu_check_boxes(gtk_widget_notebook: NativeAppSession) -> None:
    """Announces the checked and unchecked options when arrowing through a popover."""

    session = gtk_widget_notebook
    _prepare(session)
    keyboard.tap_key(keyboard.KEYSYM_MENU)
    helpers.capture(session)
    try:
        role = helpers.expected_for_gtk(" check box", gtk4="")
        for key, label, state, indicator in (
            (keyboard.KEYSYM_DOWN, "Show Size Column", "checked", "<x>"),
            (keyboard.KEYSYM_UP, "Show Hidden Files", "not checked", "< >"),
        ):
            text = f"{indicator} {label}{role}"
            assert _press(session, key) == (
                [f"{label}{role} {state}"],
                [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
            )
    finally:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session)


@pytest.mark.native_app
def test_toggle_button_state_changes(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests that pressing Space on a toggle button announces the pressed state."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 1)

    assert _press(session, keyboard.KEYSYM_SPACE) == (
        ["pressed"],
        [helpers.BrailleLine(1, "&=y Bold toggle button", "&=y Bold toggle button", "\x00" * 22)],
    )
    assert _press(session, keyboard.KEYSYM_SPACE) == (
        ["not pressed"],
        [helpers.BrailleLine(1, "& y Bold toggle button", "& y Bold toggle button", "\x00" * 22)],
    )


@pytest.mark.native_app
def test_object_navigator_action(gtk_widget_notebook: NativeAppSession) -> None:
    """Activating the toggle button with Ctrl+Orca+Enter presents each new state."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 1)
    for state, line in (
        ("pressed", "&=y Bold toggle button"),
        ("not pressed", "& y Bold toggle button"),
    ):
        session.orca.press_orca_key(keyboard.KEYSYM_RETURN, [keyboard.KEYSYM_CONTROL_L])
        assert helpers.capture(session, wait_async=gtk.is_gtk4()) == (
            [state],
            [helpers.BrailleLine(1, line, line, "\x00" * len(line))],
        )


@pytest.mark.native_app
def test_check_button_state_changes(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests that pressing Space on a check box announces the checked state."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 2)

    assert _press(session, keyboard.KEYSYM_SPACE) == (
        ["checked"],
        [helpers.BrailleLine(1, "<x> Enabled check box", "<x> Enabled check box", "\x00" * 21)],
    )
    assert _press(session, keyboard.KEYSYM_SPACE) == (
        ["not checked"],
        [helpers.BrailleLine(1, "< > Enabled check box", "< > Enabled check box", "\x00" * 21)],
    )


@pytest.mark.native_app
@pytest.mark.skipif(
    gtk.is_gtk4(),
    reason="GTK4 ComboBox accessibility: https://gitlab.gnome.org/GNOME/gtk/-/work_items/4978",
)
def test_combo_box_open_navigate_select(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests opening a combo box, arrowing to a new item, and selecting it."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 4)

    keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Red"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "Red")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Green"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "Green")
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Color combo box Green"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (7, "Color Green combo box")


@pytest.mark.native_app
@pytest.mark.skipif(
    gtk.is_gtk4(),
    reason="GTK4 ComboBox accessibility: https://gitlab.gnome.org/GNOME/gtk/-/work_items/4978",
)
def test_combo_box_arrow_navigation_while_collapsed(
    gtk_widget_notebook: NativeAppSession,
) -> None:
    """Tests combo box arrow navigation while collapsed."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 4)

    assert _press(session, keyboard.KEYSYM_DOWN) == (
        ["Green"],
        [helpers.BrailleLine(7, "Color Green combo box", "Color Green combo box", "\x00" * 21)],
    )
    assert _press(session, keyboard.KEYSYM_DOWN) == (
        ["Blue"],
        [helpers.BrailleLine(7, "Color Blue combo box", "Color Blue combo box", "\x00" * 20)],
    )
    assert _press(session, keyboard.KEYSYM_UP) == (
        ["Green"],
        [helpers.BrailleLine(7, "Color Green combo box", "Color Green combo box", "\x00" * 21)],
    )
    assert _press(session, keyboard.KEYSYM_TAB) == (
        ["City text", "Madrid", "selected"],
        [
            helpers.BrailleLine(
                12, "City Madrid $l", "City Madrid $l", "\x00" * 5 + "\xc0" * 6 + "\x00" * 3
            )
        ],
    )


@pytest.mark.native_app
@pytest.mark.skipif(
    gtk.is_gtk4(),
    reason="GTK4 ComboBox accessibility: https://gitlab.gnome.org/GNOME/gtk/-/work_items/4978",
)
def test_position_in_set_when_arrowing_a_combo_box(
    gtk_widget_notebook: NativeAppSession,
) -> None:
    """Tests position in set when arrowing a combo box."""

    session = gtk_widget_notebook
    _prepare(session)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", True)
    _tab_to(session, 4)

    assert _press(session, keyboard.KEYSYM_DOWN) == (
        ["Green", "2 of 3"],
        [helpers.BrailleLine(7, "Color Green combo box", "Color Green combo box", "\x00" * 21)],
    )
    assert _press(session, keyboard.KEYSYM_DOWN) == (
        ["Blue", "3 of 3"],
        [helpers.BrailleLine(7, "Color Blue combo box", "Color Blue combo box", "\x00" * 20)],
    )


@pytest.mark.native_app
def test_position_in_set_when_arrowing_radio_buttons(
    gtk_widget_notebook: NativeAppSession,
) -> None:
    """Tests position in set when arrowing radio buttons."""

    session = gtk_widget_notebook
    _prepare(session)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", True)
    _tab_to(session, 7)

    assert _press(session, keyboard.KEYSYM_DOWN) == helpers.expected_for_gtk(
        (
            ["Medium selected radio button", "2 of 3"],
            [
                helpers.BrailleLine(
                    1, "&=y Medium radio button", "&=y Medium radio button", "\x00" * 23
                )
            ],
        ),
        gtk4=(
            ["Widgets Page 1", "Medium selected radio button", "2 of 3"],
            [
                helpers.BrailleLine(
                    1,
                    "Widgets Page 1 &=y Medium radio button",
                    "&=y Medium radio button",
                    "\x00" * 38,
                )
            ],
        ),
    )
    assert _press(session, keyboard.KEYSYM_UP) == helpers.expected_for_gtk(
        (
            ["Small selected radio button", "1 of 3"],
            [
                helpers.BrailleLine(
                    1, "&=y Small radio button", "&=y Small radio button", "\x00" * 22
                )
            ],
        ),
        gtk4=(
            ["Widgets Page 1", "Small selected radio button", "1 of 3"],
            [
                helpers.BrailleLine(
                    1,
                    "Widgets Page 1 &=y Small radio button",
                    "&=y Small radio button",
                    "\x00" * 37,
                )
            ],
        ),
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4(),
    reason="GTK4 notebook tab navigation omits position in set and braille",
    strict=True,
    raises=AssertionError,
)
def test_position_in_set_when_arrowing_page_tabs(
    gtk_widget_notebook: NativeAppSession,
) -> None:
    """Tests position in set when arrowing page tabs."""

    session = gtk_widget_notebook
    _prepare(session)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", True)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    assert _press(session, keyboard.KEYSYM_RIGHT) == (
        ["Messages page tab", "2 of 5"],
        [helpers.BrailleLine(1, "Messages page tab", "Messages page tab", "\x00" * 17)],
    )
    assert _press(session, keyboard.KEYSYM_RIGHT) == (
        ["Labels page tab", "3 of 5"],
        [helpers.BrailleLine(1, "Labels page tab", "Labels page tab", "\x00" * 15)],
    )


@pytest.mark.native_app
def test_position_in_set_when_arrowing_a_list(
    gtk_widget_notebook: NativeAppSession,
) -> None:
    """Tests position in set when arrowing a list."""

    session = gtk_widget_notebook
    _prepare(session)
    session.orca.set("SpeechPresenter", "SpeakPositionInSet", True)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    assert _press(session, keyboard.KEYSYM_TAB) == (
        helpers.expected_for_gtk(
            ["List with 3 items", "report.pdf", "shared", "1 of 3"],
            gtk4=["Files Page 4", "List with 3 items", "report.pdf", "shared", "1 of 3"],
        ),
        [helpers.BrailleLine(1, "report.pdf shared", "report.pdf shared", "\x00" * 17)],
    )
    assert _press(session, keyboard.KEYSYM_DOWN) == (
        ["notes.txt", "private", "2 of 3"],
        [helpers.BrailleLine(1, "notes.txt private", "notes.txt private", "\x00" * 17)],
    )
    assert _press(session, keyboard.KEYSYM_UP) == (
        ["report.pdf", "shared", "1 of 3"],
        [helpers.BrailleLine(1, "report.pdf shared", "report.pdf shared", "\x00" * 17)],
    )


@pytest.mark.native_app
def test_radio_button_selection_change(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests that arrowing within a radio group announces the newly selected button."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 7)

    assert _press(session, keyboard.KEYSYM_DOWN) == helpers.expected_for_gtk(
        (
            ["Medium selected radio button"],
            [
                helpers.BrailleLine(
                    1, "&=y Medium radio button", "&=y Medium radio button", "\x00" * 23
                )
            ],
        ),
        gtk4=(
            ["Widgets Page 1", "Medium selected radio button"],
            [
                helpers.BrailleLine(
                    1,
                    "Widgets Page 1 &=y Medium radio button",
                    "&=y Medium radio button",
                    "\x00" * 38,
                )
            ],
        ),
    )
    assert _press(session, keyboard.KEYSYM_UP) == helpers.expected_for_gtk(
        (
            ["Small selected radio button"],
            [
                helpers.BrailleLine(
                    1, "&=y Small radio button", "&=y Small radio button", "\x00" * 22
                )
            ],
        ),
        gtk4=(
            ["Widgets Page 1", "Small selected radio button"],
            [
                helpers.BrailleLine(
                    1,
                    "Widgets Page 1 &=y Small radio button",
                    "&=y Small radio button",
                    "\x00" * 37,
                )
            ],
        ),
    )


@pytest.mark.native_app
def test_scale_value_changes(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests that arrowing a horizontal slider announces the new value."""

    session = gtk_widget_notebook
    _prepare(session)
    _tab_to(session, 8)

    assert _press(session, keyboard.KEYSYM_RIGHT) == (
        ["3.125"],
        [
            helpers.BrailleLine(
                1, "Level 3.125 horizontal slider", "Level 3.125 horizontal slider", "\x00" * 29
            )
        ],
    )
    assert _press(session, keyboard.KEYSYM_LEFT) == (
        ["3"],
        [
            helpers.BrailleLine(
                1, "Level 3 horizontal slider", "Level 3 horizontal slider", "\x00" * 25
            )
        ],
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4(),
    reason="GTK4 notebook focus reports the grouping instead of the active page tab",
    strict=True,
    raises=AssertionError,
)
def test_tab_bar_arrow_navigation(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests that arrowing on the tab bar moves between page tabs."""

    session = gtk_widget_notebook
    _prepare(session)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Widgets page tab"],
        [helpers.BrailleLine(1, "Widgets page tab", "Widgets page tab", "\x00" * 16)],
    )
    assert _press(session, keyboard.KEYSYM_RIGHT) == (
        ["Messages page tab"],
        [helpers.BrailleLine(1, "Messages page tab", "Messages page tab", "\x00" * 17)],
    )
    assert _press(session, keyboard.KEYSYM_RIGHT) == (
        ["Labels page tab"],
        [helpers.BrailleLine(1, "Labels page tab", "Labels page tab", "\x00" * 15)],
    )
    assert _press(session, keyboard.KEYSYM_LEFT) == (
        ["Messages page tab"],
        [helpers.BrailleLine(1, "Messages page tab", "Messages page tab", "\x00" * 17)],
    )


@pytest.mark.native_app
def test_description_technique_presents_static_text(
    gtk_widget_notebook: NativeAppSession,
) -> None:
    """Tests that an accessible description is presented for a widget and for an ancestor."""

    session = gtk_widget_notebook
    _prepare(session)

    if gtk.is_gtk4():
        # GTK4's page-switch shortcut leaves focus on the notebook, not the entry.
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    else:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_PAGE_DOWN)
    page = helpers.expected_for_gtk("Messages page tab", gtk4="Messages Page 2 panel")
    field = helpers.expected_for_gtk(
        ["Filter text", "3 matches found"],
        gtk4=["Filter text", "required", "3 matches found", "opens popup"],
    )
    line = helpers.expected_for_gtk(
        "Filter  $l 3 matches found", gtk4="Filter  $l required 3 matches found"
    )
    spoken, brailled = helpers.capture(session)
    assert spoken == [page, *field]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (8, line)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == helpers.expected_for_gtk(
        ["Options Review before saving panel", "Agree check box not checked"],
        gtk4=["Review before saving grouping", "Options grouping", "Agree check box not checked"],
    )
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "< > Agree check box")

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == field
    assert brailled[-1].full == line


@pytest.mark.native_app
def test_description_from_a_label(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests an entry which is described by a label."""

    session = gtk_widget_notebook
    _prepare(session)
    if gtk.is_gtk4():
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        helpers.capture(session)
        _tab_to(session, 3)
    else:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_PAGE_DOWN)
        helpers.capture(session)
        _tab_to(session, 1)
    spoken, brailled = _press(session, keyboard.KEYSYM_TAB)
    assert spoken == helpers.expected_for_gtk(
        ["Port text", "Any number above 1024"],
        gtk4=["Port text", "Any number above 1024", "opens popup"],
    )
    assert brailled[-1].full == "Port  $l Any number above 1024"


@pytest.mark.native_app
@pytest.mark.skipif(
    not gtk.is_gtk4(), reason="The invalid field uses GTK4 accessibility properties"
)
def test_where_am_i_on_an_invalid_entry(gtk_widget_notebook: NativeAppSession) -> None:
    """Tab and Where Am I each present the invalid entry and its error message."""

    session = gtk_widget_notebook
    _prepare(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    helpers.capture(session)
    _tab_to(session, 2)
    field = [
        "Count text",
        "abc",
        "selected",
        "invalid entry: Enter a number.",
        "opens popup",
    ]
    spoken, brailled = _press(session, keyboard.KEYSYM_TAB)
    assert spoken == field
    assert [line.full for line in brailled] == ["Count abc $l invalid: Enter a number."]

    spoken, brailled = _press(session, keyboard.KEYSYM_KP_ENTER)
    assert spoken == field
    assert brailled[-1].full == "Count abc $l invalid: Enter a number."


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4(),
    reason="GTK4 notebook page context includes an unrelated static label",
    strict=True,
    raises=AssertionError,
)
def test_label_for_names_the_widget(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests that a label with a label-for relationship names its widget, not static text."""

    session = gtk_widget_notebook
    _prepare(session)

    if gtk.is_gtk4():
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()
        keyboard.tap_key(keyboard.KEYSYM_TAB)
    else:
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_PAGE_DOWN)
        keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_PAGE_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == helpers.expected_for_gtk(
        ["Labels page tab", "Volume horizontal slider 0 0 percent."],
        gtk4=["Labels Page 3 panel", "Volume horizontal slider 0 0 percent."],
    )
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "Volume 0 horizontal slider")


@pytest.mark.native_app
def test_focusable_list_item_presents_descendants(
    gtk_widget_notebook: NativeAppSession,
) -> None:
    """Tests that a focusable list item presents its labels, applying the redundancy filter."""

    session = gtk_widget_notebook
    _prepare(session)

    # Reach the Files page via the tab bar: a focused slider eats Control+Page Down.
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == helpers.expected_for_gtk(
        ["List with 3 items", "report.pdf", "shared"],
        gtk4=["Files Page 4", "List with 3 items", "report.pdf", "shared"],
    )
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "report.pdf shared")
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["notes.txt", "private"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "notes.txt private")

    # The "Budget" row is named "Budget" and also holds a "Budget" label; the redundant
    # label is filtered, so "Budget" is heard once.
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Budget", "2 MB"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "Budget 2 MB")


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4(),
    reason="GTK4 list presentation reports 3 items instead of 1 available item",
    strict=True,
    raises=AssertionError,
)
def test_list_count_distinguishes_available_items(
    gtk_widget_notebook: NativeAppSession,
) -> None:
    """Tests that a list count reflects the rows the user can reach with Tab."""

    session = gtk_widget_notebook
    _prepare(session)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    for _ in range(4):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["List with 1 available item", "Available"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "Available")
    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["After list button"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (1, "After list button")


@pytest.mark.native_app
def test_status_bar_presents_its_contents(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests that presenting the status bar speaks its contents."""

    session = gtk_widget_notebook
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    session.orca.call("WhereAmIPresenter", "PresentStatusBar", True)
    spoken, brailled = helpers.capture(session)
    assert spoken == helpers.expected_for_gtk(
        ["Ready. 3 items. status bar"], gtk4=["status bar", "Ready. 3 items."]
    )
    assert brailled[-1].full == helpers.expected_for_gtk(
        "Ready. 3 items. status bar", gtk4="status bar Ready. 3 items."
    )


@pytest.mark.native_app
@pytest.mark.skipif(gtk.is_gtk4(), reason="GTK4 uses a popover menu bar")
def test_panel_menu_bar(gtk_widget_notebook: NativeAppSession) -> None:
    """Announces the panel and its File menu each time the shortcut opens it."""

    session = gtk_widget_notebook
    _prepare(session)
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_F9)
        try:
            assert helpers.capture(session, quiescence=0.3) == (
                ["Shortcuts", "File menu", "Alt+F"],
                [
                    helpers.BrailleLine(1, "Shortcuts frame", "Shortcuts frame", "\x00" * 15),
                    helpers.BrailleLine(1, "File menu Alt+F", "File menu Alt+F", "\x00" * 15),
                ],
            )
        finally:
            keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
            helpers.capture(session, quiescence=0.3)


@pytest.mark.native_app
@pytest.mark.parametrize("view", ["list", "tree"] if gtk.is_gtk4() else ["list"])
def test_reopen_context_menu_in_files(gtk_widget_notebook: NativeAppSession, view: str) -> None:
    """Returns to the same file or folder after reopening and dismissing its menu."""

    session = gtk_widget_notebook
    _prepare(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    helpers.capture(session, quiescence=0.3)
    helpers.tab_and_swallow_presentation(session)
    _press(session, keyboard.KEYSYM_HOME)
    if view == "tree":
        _tab_to(session, 3)
        _press(session, keyboard.KEYSYM_HOME)
        text = "Reports button"
        expected = [text]
        assert _press(session, keyboard.KEYSYM_DOWN) == (
            expected,
            [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
        )
    else:
        text = "report.pdf shared"
        expected = helpers.expected_for_gtk(
            ["Files page tab", "List with 3 items", "report.pdf", "shared"],
            gtk4=["report.pdf", "shared"],
        )

    menu = helpers.expected_for_gtk(
        ["Show Hidden Files check box not checked"], gtk4=["menu", "Show Hidden Files not checked"]
    )
    item = helpers.expected_for_gtk("< > Show Hidden Files check box", gtk4="< > Show Hidden Files")
    assert helpers.check_context_menu_reopening(session, menu, item) == (
        expected,
        [helpers.BrailleLine(1, text, text, "\x00" * len(text))],
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    gtk.is_gtk4(),
    reason="Left closes the parent menu in GTK4: "
    "https://gitlab.gnome.org/GNOME/gtk/-/work_items/8615",
    strict=True,
    raises=AssertionError,
)
def test_return_from_submenu(gtk_widget_notebook: NativeAppSession) -> None:
    """Tests returning to the parent menu, moving to the next item, and closing the menu."""

    # GTK4 leaves focus in a hidden menu, so run this last in the shared window.
    session = gtk_widget_notebook
    _prepare(session)
    session.orca.set("SpeechPresenter", "SpeakWidgetMnemonic", True)
    session.orca.set("BraillePresenter", "PresentMnemonics", True)
    keyboard.tap_key(keyboard.KEYSYM_F10)
    if not gtk.is_gtk4() or version_helpers.version_at_least(
        version_helpers.gtk_version("4.0"), 4, 23, 4
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
    for key in (
        keyboard.KEYSYM_DOWN,
        keyboard.KEYSYM_DOWN,
        keyboard.KEYSYM_RIGHT,
        keyboard.KEYSYM_DOWN,
    ):
        keyboard.tap_key(key)
    helpers.capture(session)

    try:
        spoken, brailled = _press(session, keyboard.KEYSYM_LEFT)
        assert spoken == helpers.expected_for_gtk(
            ["Recent menu", "R"], gtk4=["Recent collapsed", "R", "Alt+R", "opens popup"]
        )
        text = helpers.expected_for_gtk("Recent menu R", gtk4="Recent collapsed R (Alt+R)")
        assert brailled == [helpers.BrailleLine(1, text, text, "\x00" * len(text))]

        spoken, brailled = _press(session, keyboard.KEYSYM_DOWN)
        assert spoken == helpers.expected_for_gtk(["Quit", "Q"], gtk4=["Quit", "Q", "Alt+Q"])
        text = helpers.expected_for_gtk("Quit Q", gtk4="Quit Q (Alt+Q)")
        assert brailled == [helpers.BrailleLine(1, text, text, "\x00" * len(text))]
    finally:
        spoken, brailled = _press(session, keyboard.KEYSYM_ESCAPE)
    assert spoken == helpers.expected_for_gtk(
        ["Widgets page tab", "Save button"], gtk4=["File collapsed", "Alt+F", "opens popup"]
    )
    text = helpers.expected_for_gtk("Save button", gtk4="File collapsed (Alt+F)")
    assert brailled == [helpers.BrailleLine(1, text, text, "\x00" * len(text))]

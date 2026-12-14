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

"""Integration tests for terminal-hosted pager and editor navigation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, terminal_helpers
from tests.integration_tests.apps import terminal
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = pytest.mark.xfail(
    terminal.selected_toolkit() == "konsole",
    reason=(
        "Konsole's TerminalDisplayAccessible::characterCount() and cursorPosition() use cell "
        "offsets inconsistent with inherited textAtOffset()"
        " (https://bugs.kde.org/show_bug.cgi?id=528946);"
        " TerminalDisplay::updateImage() reports repaints as insertions"
        " (https://bugs.kde.org/show_bug.cgi?id=528940)"
    ),
    raises=AssertionError,
    strict=True,
)


_NANO_LINE_COUNT = 30
_NANO_LINES = frozenset(f"line {number}" for number in range(1, _NANO_LINE_COUNT + 1))
_VIM_BOTTOM_LINES = (*(f"line {number:02d}" for number in range(1, 13)), "same", "same")
_ORCA_CONTROLS = "The screen reader is controlling the caret."
_APP_CONTROLS = "The application is controlling the caret."


def _spoken_lines(utterances: list[str]) -> list[str]:
    """Returns the spoken text as individual lines, ignoring how it was divided up."""

    lines = (line.strip() for utterance in utterances for line in utterance.split("\n"))
    return [line for line in lines if line]


def _assert_single_spoken_line(
    session: NativeAppSession,
    line_number: int,
    blank_in_previous: bool,
) -> bool:
    """Asserts that the expected line is spoken once, ignoring nano status cleanup."""

    actual, brailled = helpers.capture(session, quiescence=0.4, overall=3.0)
    # A repaint can redraw more than the current line, and whether that arrives as one
    # utterance or several is not something to assert on.
    spoken = _spoken_lines(actual)
    assert spoken.count(f"line {line_number}") == 1, actual
    assert brailled[-1].full == f"line {line_number}"
    assert all(line == "blank" or line in _NANO_LINES for line in spoken), actual
    blank_count = spoken.count("blank")
    assert blank_count <= 1, actual
    # nano blanks its status area from time to time. Announcing that is only a problem if it
    # happens on navigation after navigation, so reject consecutive blanks rather than any.
    assert not (blank_count and blank_in_previous), actual
    return bool(blank_count)


@pytest.mark.native_app
def test_nano_line_navigation_repaint_speaks_each_line_once(
    terminal_nano: NativeAppSession,
) -> None:
    """Tests line navigation through nano repaints speaks the current line exactly once."""

    session = terminal_nano
    terminal_helpers.settle(session)

    blank_in_previous = False
    for line_number in range(2, _NANO_LINE_COUNT + 1):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        blank_in_previous = _assert_single_spoken_line(session, line_number, blank_in_previous)

    for line_number in range(_NANO_LINE_COUNT - 1, 0, -1):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        blank_in_previous = _assert_single_spoken_line(session, line_number, blank_in_previous)


@pytest.mark.native_app
@pytest.mark.skipif(
    terminal.selected_toolkit() == "gtk4",
    reason="GTK4 VTE intermittently exposes stale text: "
    "https://gitlab.gnome.org/GNOME/vte/-/work_items/2972",
)
def test_vim_line_navigation_speaks_only_the_current_line(
    terminal_vim_scroll: NativeAppSession,
) -> None:
    """Tests that scrolling line navigation in Vim speaks the caret's line and nothing else."""

    session = terminal_vim_scroll
    terminal_helpers.settle(session)

    # Each arrow key repaints Vim's pending command area and ruler, and scrolls a row in.
    for line_number in range(2, 13):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        actual, brailled = helpers.capture(session, quiescence=0.4, overall=3.0)
        assert _spoken_lines(actual) == [f"line {line_number:02d}"], actual
        assert brailled[-1].full == f"line {line_number:02d}"

    for line_number in range(11, 1, -1):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        actual, brailled = helpers.capture(session, quiescence=0.4, overall=3.0)
        assert _spoken_lines(actual) == [f"line {line_number:02d}"], actual
        assert brailled[-1].full == f"line {line_number:02d}"


@pytest.mark.native_app
@pytest.mark.skipif(
    terminal.selected_toolkit() == "gtk4",
    reason="GTK4 VTE intermittently exposes stale text: "
    "https://gitlab.gnome.org/GNOME/vte/-/work_items/2972",
)
def test_vim_line_navigation_from_bottom_row_omits_the_ruler(
    terminal_vim_bottom: NativeAppSession,
) -> None:
    """Tests that a scroll which repaints the caret's line and the ruler speaks only the line."""

    session = terminal_vim_bottom
    terminal_helpers.settle(session)

    for line in _VIM_BOTTOM_LINES[1:]:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        actual, brailled = helpers.capture(session, quiescence=0.4, overall=3.0)
        assert _spoken_lines(actual) == [line], actual
        assert brailled[-1].full == line

    for line in reversed(_VIM_BOTTOM_LINES[:-1]):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        actual, brailled = helpers.capture(session, quiescence=0.4, overall=3.0)
        assert _spoken_lines(actual) == [line], actual
        assert brailled[-1].full == line


@pytest.mark.native_app
def test_return_caret_to_vim(terminal_vim_pages: NativeAppSession) -> None:
    """Up in Vim presents the line just read with Orca's caret navigation."""

    session = terminal_vim_pages
    terminal_helpers.settle(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["line 02\n"]
    assert brailled[-1] == helpers.BrailleLine(1, "line 02", "line 02", "\x00" * 7)

    for message in (_ORCA_CONTROLS, _APP_CONTROLS):
        session.orca.press_orca_key(keyboard.KEYSYM_F12)
        assert helpers.capture(session)[0] == [message]
        keyboard.tap_key(keyboard.KEYSYM_UP)
        spoken, brailled = helpers.capture(session)
        assert spoken == ["line 01\n"]
        assert brailled[-1] == helpers.BrailleLine(1, "line 01", "line 01", "\x00" * 7)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["line 02\n"]
    assert brailled[-1] == helpers.BrailleLine(1, "line 02", "line 02", "\x00" * 7)


@pytest.mark.native_app
def test_shell_history_recall_speaks_the_recalled_command(
    terminal_shell: NativeAppSession,
) -> None:
    """Tests that recalling a command from the shell's history speaks what was recalled."""

    session = terminal_shell
    terminal_helpers.settle(session)

    terminal_helpers.type_text("echo hi\n")
    session.reader.drain(quiescence_timeout=0.5, overall_timeout=3.0)
    session.reader.reset()

    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["echo hi"]
    assert (brailled[-1].cursor_cell, brailled[-1].full) == (10, "$ echo hi")


@pytest.mark.native_app
@pytest.mark.xfail(
    terminal.selected_toolkit() == "gtk4",
    reason="GTK4 VTE exposes stale text: https://gitlab.gnome.org/GNOME/vte/-/work_items/2972",
    raises=AssertionError,
    strict=True,
)
def test_pager_navigation_speaks_each_page(terminal_pager: NativeAppSession) -> None:
    """Tests that paging through Less forward and back speaks each newly shown page."""

    session = terminal_pager
    terminal_helpers.settle(session)

    # The first page-down leaves the initial filename-status paint behind; discard it
    # so the asserted pages start from a settled prompt-status state.
    keyboard.tap_key(keyboard.KEYSYM_PAGE_DOWN)
    session.reader.drain(quiescence_timeout=0.5, overall_timeout=3.0)
    session.reader.reset()

    # Less repaints the page and its status line together. Whether Orca sends the speech as
    # one utterance or several, and how many intermediate braille paints it makes on the way,
    # both vary with timing, so assert the text and the braille the display lands on.
    keyboard.tap_key(keyboard.KEYSYM_PAGE_DOWN)
    spoken, brailled = helpers.capture(session)
    assert _spoken_lines(spoken) == [
        "line 15",
        "line 16",
        "line 17",
        "line 18",
        "line 19",
        "line 20",
        "(END)",
    ]
    assert brailled[-1] == helpers.BrailleLine(6, "(END)", "(END)", "\x00" * 5)

    keyboard.tap_key(keyboard.KEYSYM_PAGE_UP)
    spoken, brailled = helpers.capture(session)
    assert _spoken_lines(spoken) == [
        "07",
        "line 08",
        "line 09",
        "line 10",
        "line 11",
        "line 12",
        "line 13",
        ":",
    ]
    assert brailled[-1] == helpers.BrailleLine(2, ":", ":", "\x00")


@pytest.mark.native_app
@pytest.mark.xfail(
    terminal.selected_toolkit() == "gtk4",
    reason="GTK4 VTE exposes stale text (https://gitlab.gnome.org/GNOME/vte/-/work_items/2972); "
    "Orca also mistakes the pager's combined content/status insertion for a repaint",
    raises=AssertionError,
    strict=True,
)
def test_caret_navigation_in_a_pager(terminal_pager: NativeAppSession) -> None:
    """Tests caret navigation in a pager when Orca controls the caret."""

    session = terminal_pager
    terminal_helpers.settle(session)

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session) == (
        [_ORCA_CONTROLS],
        [helpers.BrailleLine(0, _ORCA_CONTROLS, "The screen reader is controlling", "\x00" * 43)],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["line 07\n"]
    assert brailled[-1] == helpers.BrailleLine(1, "line 07", "line 07", "\x00" * 7)

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["line 06\n"],
        [helpers.BrailleLine(1, "line 06", "line 06", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["line 07\n"],
        [helpers.BrailleLine(1, "line 07", "line 07", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["i"],
        [helpers.BrailleLine(2, "line 07", "line 07", "\x00" * 7)],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["line"],
        [helpers.BrailleLine(5, "line 07", "line 07", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_END)
    assert helpers.capture(session) == (
        ["blank"],
        [helpers.BrailleLine(8, "line 07", "line 07", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        ["l"],
        [helpers.BrailleLine(1, "line 07", "line 07", "\x00" * 7)],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        ["line 01\n"],
        [helpers.BrailleLine(1, "line 01", "line 01", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["line 02\n"],
        [helpers.BrailleLine(1, "line 02", "line 02", "\x00" * 7)],
    )

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session) == (
        [_APP_CONTROLS],
        [helpers.BrailleLine(0, _APP_CONTROLS, "The application is controlling t", "\x00" * 41)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert _spoken_lines(spoken) in (["line 08", ":"], ["blank", "line 08", ":"])
    assert brailled[-1] == helpers.BrailleLine(2, ":", ":", "\x00")


@pytest.mark.native_app
@pytest.mark.xfail(
    terminal.selected_toolkit() == "gtk4",
    reason="GTK4 VTE returns multiple lines at the end offset: "
    "https://gitlab.gnome.org/GNOME/vte/-/work_items/2974",
    raises=AssertionError,
    strict=True,
)
def test_caret_navigation_at_the_start_and_end(terminal_pager: NativeAppSession) -> None:
    """Tests caret navigation at the start and end of a terminal."""

    session = terminal_pager
    terminal_helpers.settle(session)

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_ORCA_CONTROLS]

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["doc.txt\n"]
    assert brailled[-1] == helpers.BrailleLine(9, "doc.txt", "doc.txt", "\x00" * 7)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == ([], [])

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == (
        ["line 07\n"],
        [helpers.BrailleLine(1, "line 07", "line 07", "\x00" * 7)],
    )

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    assert helpers.capture(session) == (
        ["line 01\n"],
        [helpers.BrailleLine(1, "line 01", "line 01", "\x00" * 7)],
    )

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.capture(session) == ([], [])

    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    assert helpers.capture(session)[0] == [_APP_CONTROLS]

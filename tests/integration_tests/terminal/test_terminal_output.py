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

"""Integration tests for terminal command output presentation."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, terminal_helpers, version_helpers
from tests.integration_tests.apps import terminal
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


def _check_prompt_line(brailled: list[helpers.BrailleLine]) -> None:
    """Checks that braille shows the prompt after the output of a command."""

    if terminal.selected_toolkit() == "konsole" and brailled[-1].full == "":
        pytest.xfail(
            "Konsole returns an empty line at the caret after command output"
            " (https://bugs.kde.org/show_bug.cgi?id=528946)"
        )
    assert brailled[-1].full == "$ "


@pytest.mark.native_app
def test_command_output_is_spoken(terminal_shell: NativeAppSession) -> None:
    """Tests that the output of a command is spoken when the command completes."""

    session = terminal_shell
    terminal_helpers.settle(session)

    terminal_helpers.type_text("echo hi\n")
    spoken, brailled = helpers.capture(session)
    assert spoken in (["hi\n$ "], ["hi", "$ "], ["\nhi\n$ \n"])
    _check_prompt_line(brailled)
    terminal_helpers.type_text("echo hello world\n")
    spoken, brailled = helpers.capture(session)
    assert spoken in (
        ["hello world\n$ "],
        ["hello world", "$ "],
        ["\nhello world\n$ \n"],
    )
    _check_prompt_line(brailled)


@pytest.mark.native_app
def test_multiline_command_output_is_spoken(terminal_shell: NativeAppSession) -> None:
    """Tests that multi-line command output is spoken."""

    if shutil.which("seq") is None:
        pytest.skip("seq is not available")

    session = terminal_shell
    terminal_helpers.settle(session)

    terminal_helpers.type_text("seq 3\n")
    spoken, brailled = helpers.capture(session)
    assert spoken in (["1\n2\n3\n$ "], ["1\n2\n3", "$ "], ["\n1\n2\n3\n$ \n"])
    _check_prompt_line(brailled)


@pytest.mark.native_app
@version_helpers.requires_vte_version("3.91", 0, 85, 0, when=terminal.selected_toolkit() == "gtk4")
def test_scrolled_command_output_is_spoken(terminal_shell: NativeAppSession) -> None:
    """Tests that command output which scrolls the terminal is spoken."""

    if shutil.which("seq") is None:
        pytest.skip("seq is not available")

    session = terminal_shell
    terminal_helpers.settle(session)

    # GTK4 scrolling notifications are fixed in VTE commit 9d70a010761749a515876851b9e6c8bf578c2ac6.
    # The terminal is 8 rows, so seq 20 scrolls lines 1-13 off the top and only the
    # visible remainder is spoken.
    terminal_helpers.type_text("seq 20\n")
    spoken, brailled = helpers.capture(session)
    assert spoken == ["14\n15\n16\n17\n18\n19\n20\n$ \n"]
    _check_prompt_line(brailled)


@pytest.mark.native_app
@version_helpers.requires_vte_version("3.91", 0, 85, 0, when=terminal.selected_toolkit() == "gtk4")
@pytest.mark.xfail(
    terminal.selected_toolkit() == "konsole",
    reason=(
        "Konsole's TerminalDisplayAccessible::cursorPosition() uses cell offsets inconsistent "
        "with inherited textAtOffset()"
        " (https://bugs.kde.org/show_bug.cgi?id=528946)"
    ),
    raises=AssertionError,
    strict=True,
)
def test_output_after_several_commands(terminal_shell: NativeAppSession) -> None:
    """Tests that successive commands speak their own output as the terminal starts scrolling."""

    session = terminal_shell
    terminal_helpers.settle(session)

    for word in ("alpha", "bravo", "charlie", "delta"):
        terminal_helpers.type_text(f"echo {word}")
        terminal_helpers.settle(session)
        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        spoken, brailled = helpers.capture(session)
        lines = [line for chunk in spoken for line in chunk.splitlines() if line]
        assert lines == [word, "$ "]
        assert brailled[-1] == helpers.BrailleLine(3, "$ ", "$ ", "\x00" * 2)


@pytest.mark.native_app
@version_helpers.requires_vte_version("3.91", 0, 85, 0, when=terminal.selected_toolkit() == "gtk4")
@pytest.mark.xfail(
    terminal.selected_toolkit() == "konsole",
    reason=(
        "Konsole's TerminalDisplay::updateImage() reports repainted text as an insertion at "
        "offset 0 (https://bugs.kde.org/show_bug.cgi?id=528940)"
    ),
    raises=AssertionError,
    strict=True,
)
def test_new_output_after_long_command(terminal_shell: NativeAppSession) -> None:
    """Tests that new command output is complete and does not repeat previous output."""

    if shutil.which("seq") is None:
        pytest.skip("seq is not available")

    session = terminal_shell
    terminal_helpers.settle(session)
    # Unequal old and new line lengths expose incorrect scrolling insertion offsets.
    terminal_helpers.type_text("seq 100000000000000 100000000000020\n")
    terminal_helpers.settle(session)

    for word in ("fresh", "current"):
        terminal_helpers.type_text(f"echo {word}")
        terminal_helpers.settle(session)
        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        spoken, brailled = helpers.capture(session)
        lines = [line for chunk in spoken for line in chunk.splitlines() if line]
        assert lines == [word, "$ "]
        assert brailled[-1] == helpers.BrailleLine(3, "$ ", "$ ", "\x00" * 2)


@pytest.mark.native_app
@pytest.mark.parametrize("long_output", [False, True], ids=["several-commands", "long-output"])
@pytest.mark.xfail(
    terminal.selected_toolkit() == "konsole",
    reason=(
        "Konsole's TerminalDisplayAccessible::characterRect() uses cell offsets inconsistent "
        "with inherited textAtOffset()"
        " (https://bugs.kde.org/show_bug.cgi?id=528946)"
    ),
    raises=AssertionError,
    strict=True,
)
def test_flat_review_after_shell_output(
    terminal_shell: NativeAppSession, long_output: bool
) -> None:
    """Tests line boundaries in both directions after several commands or one long output."""

    commands: tuple[str, ...]
    if long_output:
        if shutil.which("seq") is None:
            pytest.skip("seq is not available")
        commands = ("seq 20",)
        lines = [str(n) for n in range(14, 21)] + ["$ "]
    else:
        commands = ("echo alpha", "echo bravo", "echo charlie", "echo delta")
        lines = [
            "alpha",
            "$ echo bravo",
            "bravo",
            "$ echo charlie",
            "charlie",
            "$ echo delta",
            "delta",
            "$ ",
        ]

    session = terminal_shell
    terminal_helpers.settle(session)
    for command in commands:
        terminal_helpers.type_text(command + "\n")
        terminal_helpers.settle(session)

    steps = [("GoHome", lines[0])]
    steps.extend(("GoNextLine", line) for line in lines[1:])
    steps.extend(("GoPreviousLine", line) for line in reversed(lines[:-1]))
    helpers.toggle_flat_review(session)
    try:
        for command, line in steps:
            if command == "GoHome":
                terminal_helpers.review_first_line(session)
            else:
                session.orca.call("FlatReviewPresenter", command, True)
            spoken, brailled = helpers.capture(session)
            assert spoken == [line + "\n"]
            full = line + " $l"
            assert brailled[-1] == helpers.BrailleLine(1, full, full, "\x00" * len(full))
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
@pytest.mark.parametrize("final_text", ["after1", "done"], ids=["overwrite", "shorten"])
@pytest.mark.xfail(
    terminal.selected_toolkit() == "konsole",
    reason=(
        "Konsole's TerminalDisplayAccessible::cursorPosition() uses cell offsets inconsistent "
        "with inherited textAtOffset()"
        " (https://bugs.kde.org/show_bug.cgi?id=528946)"
    ),
    raises=AssertionError,
    strict=True,
)
def test_braille_shows_final_output_after_a_burst(
    terminal_shell: NativeAppSession, final_text: str
) -> None:
    """Tests that braille gets the final overwrite even when no more output follows."""

    session = terminal_shell
    terminal_helpers.settle(session)
    terminal_helpers.type_text(
        f"sleep .3; printf before; sleep .05; printf '\\r{final_text}\\033[K'; read"
    )
    terminal_helpers.settle(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)

    # The command waits for input, so no later prompt can trigger another refresh.
    _spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.4, overall=2.0)
    assert brailled[-1] == helpers.BrailleLine(
        len(final_text) + 1, final_text, final_text, "\x00" * len(final_text)
    )


@pytest.mark.native_app
@pytest.mark.parametrize(
    "check_braille",
    [
        pytest.param(False, id="speech"),
        pytest.param(
            True,
            id="braille",
            marks=pytest.mark.xfail(
                terminal.selected_toolkit() == "konsole",
                reason=(
                    "Konsole's TerminalDisplayAccessible::cursorPosition() uses cell offsets "
                    "inconsistent with inherited textAtOffset()"
                    " (https://bugs.kde.org/show_bug.cgi?id=528946)"
                ),
                raises=AssertionError,
                strict=True,
            ),
        ),
    ],
)
def test_terminal_dimensions(terminal_shell: NativeAppSession, check_braille: bool) -> None:
    """Checks that the program sees the intended terminal grid."""

    session = terminal_shell
    terminal_helpers.settle(session)
    terminal_helpers.type_text("stty size")
    terminal_helpers.settle(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session)
    if check_braille:
        assert brailled[-1] == helpers.BrailleLine(3, "$ ", "$ ", "\x00" * 2)
    else:
        lines = [line for chunk in spoken for line in chunk.splitlines() if line]
        assert lines == ["8 40", "$ "]

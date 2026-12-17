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

"""Tests reading, navigating, and copying math expressions."""

from __future__ import annotations

import contextlib
import re
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tests.integration_tests.orca_fixtures import BrowserSession


pytestmark = pytest.mark.skipif(
    not helpers.mathcat_is_installed(), reason="MathCAT (libmathcat_py) is not installed"
)

_FRACTION = "the fraction with numerator; x plus 1; and denominator y minus 2"


def _fraction_braille(session: BrowserSession) -> tuple[str, str, str]:
    """Returns the braille for the fraction, its numerator, and its denominator."""

    # Nightly enables mathml.legacy_mathvariant_attribute.disabled: like Chromium,
    # it exposes italic 𝑥/𝑦, for which MathCAT adds English-letter indicators.
    # Release Firefox exposes plain x/y. Keep the MathCAT difference visible.
    indicator = (
        ""
        if session.browser == "firefox" and not version_helpers.firefox_is_nightly()
        else "\u2830"
    )
    numerator = f"{indicator}\u282d\u282c\u2802"
    denominator = f"{indicator}\u283d\u2824\u2806"
    return f"\u2839{numerator}\u280c{denominator}\u283c", numerator, denominator


def _line(cursor: int, text: str) -> helpers.BrailleLine:
    return helpers.BrailleLine(cursor, text, text, "\x00" * len(text))


def _move_to_fraction(session: BrowserSession) -> None:
    helpers.move_to_top(session)
    for _ in range(3):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.speech(session)


@pytest.mark.native_app
def test_line_navigation_over_inline_and_standalone_math(web_math: BrowserSession) -> None:
    """Tests inline and standalone math are presented correctly."""

    session = web_math
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    fraction, _, _ = _fraction_braille(session)
    line = f"A fraction surrounded by text: {fraction} is a lovely thing!"
    assert helpers.capture(session) == (
        ["A fraction surrounded by text: ", _FRACTION, " is a lovely thing!"],
        [helpers.BrailleLine(1, line, "A fraction surrounded by text: ⠹", "\x00" * len(line))],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["A fraction on its own line:"]

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == [_FRACTION]

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.speech(session) == ["Text after the math."]

    keyboard.tap_key(keyboard.KEYSYM_UP)
    assert helpers.speech(session) == [_FRACTION]


@pytest.mark.native_app
def test_standalone_math_voiced_by_character_and_word_navigation(
    web_math: BrowserSession,
) -> None:
    """Tests character and word navigation onto standalone math are not silent."""

    session = web_math
    helpers.move_to_top(session)
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.speech(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.speech(session)
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == [_FRACTION]

    helpers.move_to_top(session)
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.speech(session)
    keyboard.tap_key(keyboard.KEYSYM_END)
    helpers.speech(session)
    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_RIGHT)
    assert helpers.speech(session) == [_FRACTION]


@pytest.mark.native_app
def test_math_navigation_activation_and_restart(web_math: BrowserSession) -> None:
    """Tests Orca+Alt+M enters math navigation and, pressed again, restarts at the top."""

    session = web_math
    fraction, numerator, denominator = _fraction_braille(session)
    _move_to_fraction(session)

    # The caret is on the standalone fraction. Navigation already read it, so the command
    # only confirms the mode rather than repeating the whole expression.
    session.orca.press_orca_key(keyboard.KEYSYM_M, extra_modifiers=[keyboard.KEYSYM_ALT_L])
    assert helpers.capture(session) == (["MathCAT on."], [_line(0, "MathCAT on.")])

    # Move down into the fraction and across to its denominator.
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["in numerator; x plus 1"],
        [_line(1, fraction), _line(1, numerator)],
    )
    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    assert helpers.capture(session) == (
        ["in denominator; y minus 2"],
        [_line(1, denominator)],
    )

    # Pressing the command again restarts at the outermost element and re-presents the whole
    # expression; reading the current node then confirms we are back at the root.
    session.orca.press_orca_key(keyboard.KEYSYM_M, extra_modifiers=[keyboard.KEYSYM_ALT_L])
    assert helpers.capture(session) == ([_FRACTION], [_line(1, fraction)])
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert helpers.capture(session) == ([_FRACTION], [_line(1, fraction)])

    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    assert helpers.capture(session) == (["MathCAT off."], [_line(0, "MathCAT off.")])

    # Off the math, the command reports there is nothing to navigate.
    keyboard.tap_key(keyboard.KEYSYM_UP)
    label = "A fraction on its own line:"
    assert helpers.capture(session) == ([label], [_line(1, fraction), _line(1, label)])
    session.orca.press_orca_key(keyboard.KEYSYM_M, extra_modifiers=[keyboard.KEYSYM_ALT_L])
    assert helpers.capture(session) == (["Not in math."], [_line(0, "Not in math.")])


@contextlib.contextmanager
def _copy_from_fraction(session: BrowserSession) -> Iterator[str]:
    """Enters math navigation on the fraction and binds the Copy command."""

    _move_to_fraction(session)
    original = session.orca.get("MathPresenter", "CopyFormat")
    key, mods = session.orca.available_keybindings()[0]
    with session.orca.bound_command("math_copy", key, mods):
        session.orca.press_orca_key(keyboard.KEYSYM_M, extra_modifiers=[keyboard.KEYSYM_ALT_L])
        try:
            assert helpers.capture(session) == (["MathCAT on."], [_line(0, "MathCAT on.")])
            yield key
        finally:
            keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
            helpers.capture(session)
            session.orca.set("MathPresenter", "CopyFormat", original)


@pytest.mark.native_app
def test_copy_fraction(web_math: BrowserSession) -> None:
    """Copies a fraction as LaTeX, ASCIIMath, and speech, then a single operator as MathML."""

    session = web_math
    fraction, _, _ = _fraction_braille(session)
    asciimath = r"('\\y01d465'+1)/('\\y01d466'-2)"
    if session.browser == "firefox" and not version_helpers.firefox_is_nightly():
        asciimath = "(x+1)/(y-2)"

    with _copy_from_fraction(session) as key:
        for copy_format, expected in (
            ("latex", r"\frac{x +1}{y -2}"),
            ("asciimath", asciimath),
            ("speech", _FRACTION),
        ):
            session.orca.set("MathPresenter", "CopyFormat", copy_format)
            session.orca.press_bound_key(key)
            assert helpers.capture(session) == ([], [_line(1, fraction)])
            helpers.check_clipboard_contents(session, expected)

        for move in (keyboard.KEYSYM_DOWN, keyboard.KEYSYM_DOWN, keyboard.KEYSYM_RIGHT):
            keyboard.tap_key(move)
            helpers.capture(session)
        session.orca.set("MathPresenter", "CopyFormat", "mathml")
        session.orca.press_bound_key(key)
        assert helpers.capture(session) == ([], [])
        session.orca.call("ClipboardPresenter", "PresentClipboardContents", True)
        spoken, brailled = helpers.capture(session)
        # MathCAT assigns a new ID each time it processes the expression.
        (message,) = spoken
        assert re.fullmatch(
            r"Clipboard contains: <mo id='[\w-]+' data-id-added='true'>\+</mo>", message
        )
        assert brailled == [helpers.BrailleLine(0, message, message[:32], "\x00" * len(message))]


@pytest.mark.native_app
@pytest.mark.xfail(
    reason="Copy as speech copies the entire fraction when reviewing just the numerator.",
    raises=AssertionError,
    strict=True,
)
def test_copy_numerator_as_speech(web_math: BrowserSession) -> None:
    """Copies only the spoken text of the numerator after moving into a fraction."""

    session = web_math
    with _copy_from_fraction(session) as key:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        helpers.capture(session)
        session.orca.set("MathPresenter", "CopyFormat", "speech")
        session.orca.press_bound_key(key)
        helpers.capture(session)
        helpers.check_clipboard_contents(session, "x plus 1")


@pytest.mark.native_app
def test_math_navigation_without_braille(web_math: BrowserSession) -> None:
    """Tests that navigating a fraction with braille disabled presents only speech."""

    session = web_math
    _move_to_fraction(session)
    session.orca.set("BraillePresenter", "BrailleIsEnabled", False)
    try:
        session.orca.press_orca_key(keyboard.KEYSYM_M, extra_modifiers=[keyboard.KEYSYM_ALT_L])
        assert helpers.capture(session) == (["MathCAT on."], [])
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        assert helpers.capture(session) == (["in numerator; x plus 1"], [])
        keyboard.tap_key(keyboard.KEYSYM_RIGHT)
        assert helpers.capture(session) == (["in denominator; y minus 2"], [])
        session.orca.press_orca_key(keyboard.KEYSYM_M, extra_modifiers=[keyboard.KEYSYM_ALT_L])
        assert helpers.capture(session) == ([_FRACTION], [])
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        assert helpers.capture(session) == (["MathCAT off."], [])
    finally:
        session.orca.set("BraillePresenter", "BrailleIsEnabled", True)


@pytest.mark.native_app
def test_say_all_over_math(web_math: BrowserSession) -> None:
    """Tests Say All over math."""

    session = web_math
    helpers.move_to_top(session)
    helpers.speech(session)
    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    assert helpers.speech(session) == [
        "Text before the math.",
        "A fraction surrounded by text: ",
        _FRACTION,
        " is a lovely thing!",
        "A fraction on its own line:",
        _FRACTION,
        "Text after the math.",
        "A fraction in a live region: ",
        _FRACTION,
    ]

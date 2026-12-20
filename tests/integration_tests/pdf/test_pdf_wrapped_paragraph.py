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

# pylint: disable=too-many-boolean-expressions
"""Tests caret navigation and selection in a wrapped PDF paragraph."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, pdf_helpers, version_helpers
from tests.integration_tests.apps import pdf_viewer
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = pytest.mark.native_app

_FIRST = "The little red boat sailed"
_SECOND = "across the quiet lake and"
_THIRD = "returned to the shore."


@pytest.fixture(params=("application", "orca"), name="caret_control")
def _caret_control(wrapped_pdf: NativeAppSession, request: pytest.FixtureRequest) -> str:
    """Selects whether Orca or the viewer controls the caret."""

    session = wrapped_pdf
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("CaretNavigator", "SelectionEnabled", True)
    helpers.move_to_top(session)
    if request.param == "application":
        session.orca.press_orca_key(keyboard.KEYSYM_F12)
        assert helpers.capture(session)[0] == ["The application is controlling the caret."]
    return request.param


@pytest.mark.usefixtures("caret_control")
def test_read_wrapped_lines(wrapped_pdf: NativeAppSession) -> None:
    """Reads to the last line of the paragraph and back to the first."""

    session = wrapped_pdf
    for key, line in (
        (keyboard.KEYSYM_DOWN, _SECOND),
        (keyboard.KEYSYM_DOWN, _THIRD),
        (keyboard.KEYSYM_UP, _SECOND),
        (keyboard.KEYSYM_UP, _FIRST),
    ):
        keyboard.tap_key(key)
        spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.2)
        assert spoken == [line if line == _THIRD else line + "\n"]
        assert brailled[-1].full == line


@pytest.mark.parametrize(
    "caret_control",
    ["application", pytest.param("orca", marks=version_helpers.requires_atril_version(1, 28, 7))],
    indirect=True,
)
def test_select_wrapped_lines(wrapped_pdf: NativeAppSession, caret_control: str) -> None:
    """Selects two wrapped lines, reports the selection, and shrinks it to one line."""

    session = wrapped_pdf
    across_wrap = "\n" if caret_control == "application" else ""
    for key, delta, change, line, selected in (
        (keyboard.KEYSYM_DOWN, _FIRST, "selected", _SECOND, _FIRST),
        (keyboard.KEYSYM_DOWN, across_wrap + _SECOND, "selected", _THIRD, _FIRST + "\n" + _SECOND),
        (keyboard.KEYSYM_UP, across_wrap + _SECOND, "unselected", _SECOND, _FIRST),
    ):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], key)
        spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.2)
        selection = helpers.say_selection(session)
        if (
            pdf_viewer.is_papers()
            and caret_control == "orca"
            and delta == _FIRST
            and not spoken
            and not brailled
            and selection == ["No selected text."]
        ):
            pytest.xfail(pdf_helpers.PAPERS_CARET)
        assert selection == [f"Selected text is:  {selected}"]
        assert spoken == [delta, change]
        assert brailled[-1].full == line


class _NativeCaretPositionError(AssertionError):
    """Papers resumed from the line where its native caret started."""


@pytest.mark.parametrize(
    "first",
    [
        pytest.param(
            "orca",
            marks=pytest.mark.xfail(
                pdf_viewer.is_papers(),
                strict=True,
                raises=_NativeCaretPositionError,
                reason=pdf_helpers.PAPERS_CARET,
            ),
        ),
        "application",
    ],
)
def test_resume_after_switching_caret(wrapped_pdf: NativeAppSession, first: str) -> None:
    """Continues from the current line when switching who controls the caret."""

    session = wrapped_pdf
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(session)
    if first == "application":
        session.orca.press_orca_key(keyboard.KEYSYM_F12)
        assert helpers.capture(session)[0] == ["The application is controlling the caret."]
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == [_SECOND + "\n"]
    assert brailled[-1].full == _SECOND
    session.orca.press_orca_key(keyboard.KEYSYM_F12)
    controller = "application" if first == "orca" else "screen reader"
    assert helpers.capture(session)[0] == [f"The {controller} is controlling the caret."]
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.2)
    if (
        first == "orca"
        and pdf_viewer.is_papers()
        and spoken == [_SECOND + "\n"]
        and brailled[-1].full == _SECOND
    ):
        raise _NativeCaretPositionError
    assert spoken == [_THIRD]
    assert brailled[-1].full == _THIRD
    keyboard.tap_key(keyboard.KEYSYM_UP)
    spoken, brailled = helpers.capture(session, wait_async=True, quiescence=0.2)
    assert spoken == [_SECOND + "\n"]
    assert brailled[-1].full == _SECOND

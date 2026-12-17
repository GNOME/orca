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

"""Tests reading a two-page Writer document with a running header and numbered footer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = [
    pytest.mark.native_app,
    pytest.mark.parametrize("writer_for_file", ["field-notes.fodt"], indirect=True),
]

_FIRST = "Spring morning."
_WRAPPED = "The garden path follows the stone wall "
_CONTINUATION = "before turning toward the gate."
_BEFORE_BREAK = "End of the first page."
_AFTER_BREAK = "Start of the second page."
_LAST = "Last observation."


def _start(writer: NativeAppSession, *, browse: bool = False) -> None:
    writer.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(writer)
    if browse:
        writer.orca.press_orca_key(keyboard.KEYSYM_A)
        assert helpers.capture(writer)[0] == ["Browse mode"]


def _press(
    writer: NativeAppSession, key: int, *modifiers: int
) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.press_chord(list(modifiers), key)
    return helpers.capture(writer, wait_async=True, quiescence=0.2)


def _read_line(writer: NativeAppSession, key: int, text: str) -> None:
    spoken, brailled = _press(writer, key)
    assert spoken == [text or "blank"]
    assert brailled[-1].full == text + " $l"
    assert brailled[-1].cursor_cell == 1


def test_read_across_page_break_in_focus_mode(writer: NativeAppSession) -> None:
    """Reads directly between body paragraphs on successive pages with Writer's caret."""

    _start(writer)
    for line in (_WRAPPED, _CONTINUATION, "", _BEFORE_BREAK, _AFTER_BREAK):
        _read_line(writer, keyboard.KEYSYM_DOWN, line)
    _read_line(writer, keyboard.KEYSYM_UP, _BEFORE_BREAK)


def test_navigate_to_empty_paragraph(writer: NativeAppSession) -> None:
    """P and Shift+P announce a blank paragraph in both directions."""

    _start(writer, browse=True)
    _press(writer, keyboard.KEYSYM_P)
    blank = helpers.BrailleLine(1, " $l", " $l", None)
    assert _press(writer, keyboard.KEYSYM_P) == (["p", "blank"], [blank])
    line = _BEFORE_BREAK + " $l"
    assert _press(writer, keyboard.KEYSYM_P) == (
        ["p", _BEFORE_BREAK],
        [helpers.BrailleLine(1, line, line, "\x00" * len(line))],
    )
    assert _press(writer, keyboard.KEYSYM_P, keyboard.KEYSYM_SHIFT_L) == (["P", "blank"], [blank])


@pytest.mark.parametrize("forward", [True, False], ids=["down", "up"])
def test_browse_across_page_break(writer: NativeAppSession, forward: bool) -> None:
    """Reads the adjoining body paragraph when arrowing across a page break."""

    _start(writer)
    if forward:
        for line in (_WRAPPED, _CONTINUATION, "", _BEFORE_BREAK):
            _read_line(writer, keyboard.KEYSYM_DOWN, line)
        key = keyboard.KEYSYM_DOWN
        destination = _AFTER_BREAK
    else:
        spoken, brailled = _press(writer, keyboard.KEYSYM_PAGE_DOWN, keyboard.KEYSYM_ALT_L)
        assert spoken == [_AFTER_BREAK]
        assert brailled[-1].full == _AFTER_BREAK + " $l"
        key = keyboard.KEYSYM_UP
        destination = _BEFORE_BREAK
    writer.orca.press_orca_key(keyboard.KEYSYM_A)
    assert helpers.capture(writer)[0] == ["Browse mode"]
    # TODO - JD: When all documents share the logic currently used for web content, navigation
    # is expected to go into the first page's footer on Down and the second page's header on Up.
    _read_line(writer, key, destination)


@pytest.mark.parametrize("page", [1, 2])
def test_read_page_header(writer: NativeAppSession, page: int) -> None:
    """Announces the running header and reads the body when the user returns."""

    _start(writer)
    if page == 2:
        spoken, brailled = _press(writer, keyboard.KEYSYM_PAGE_DOWN, keyboard.KEYSYM_ALT_L)
        assert spoken == [_AFTER_BREAK]
        assert brailled[-1].full == _AFTER_BREAK + " $l"
    spoken, brailled = _press(writer, keyboard.KEYSYM_PAGE_UP, keyboard.KEYSYM_CONTROL_L)
    assert spoken == ["header", "Field notes"]
    assert brailled[-1].full == "Field notes $l"
    spoken, brailled = _press(writer, keyboard.KEYSYM_PAGE_UP, keyboard.KEYSYM_CONTROL_L)
    body = _FIRST if page == 1 else _AFTER_BREAK
    assert spoken == [body]
    assert brailled[-1].full == body + " $l"


def test_announce_footer_on_entry(writer: NativeAppSession) -> None:
    """Announces the footer and page number on entry."""

    _start(writer)
    spoken, brailled = _press(writer, keyboard.KEYSYM_PAGE_DOWN, keyboard.KEYSYM_CONTROL_L)
    if (spoken, brailled) == ([], []):
        pytest.xfail(
            "Writer omits focus and caret events from the first page's footer on entry "
            "(https://bugs.documentfoundation.org/show_bug.cgi?id=174745)"
        )
    assert spoken == ["footer", "Page 1"]
    assert brailled[-1].full == "Page 1 $l"


@pytest.mark.parametrize("page", [1, 2])
def test_read_numbered_footer(writer: NativeAppSession, page: int) -> None:
    """Reads the current page number in the footer and returns to that page's body."""

    _start(writer)
    if page == 2:
        spoken, brailled = _press(writer, keyboard.KEYSYM_END, keyboard.KEYSYM_CONTROL_L)
        assert spoken == [_LAST]
        assert brailled[-1].full == _LAST + " $l"
    entry, entry_braille = _press(writer, keyboard.KEYSYM_PAGE_DOWN, keyboard.KEYSYM_CONTROL_L)
    _press(writer, keyboard.KEYSYM_END)
    spoken, brailled = _press(writer, keyboard.KEYSYM_LEFT)
    body, body_braille = _press(writer, keyboard.KEYSYM_PAGE_DOWN, keyboard.KEYSYM_CONTROL_L)
    if (
        page == 2
        and spoken == ["1"]
        and brailled[-1].full == "Page 1 $l"
        and body == [_BEFORE_BREAK]
    ):
        pytest.xfail("Writer's footer shortcut on page two reaches the first page's footer")
    assert spoken == [str(page)]
    assert brailled[-1].full == f"Page {page} $l"
    expected_body = _BEFORE_BREAK if page == 1 else _LAST
    assert body == [expected_body]
    assert body_braille[-1].full == expected_body + " $l"
    if page == 2:
        assert entry == ["footer", "Page 2"]
        assert entry_braille[-1].full == "Page 2 $l"


def test_browse_to_document_start(writer: NativeAppSession) -> None:
    """Reads the first footer when jumping back from the end of the document."""

    _start(writer, browse=True)
    _press(writer, keyboard.KEYSYM_END, keyboard.KEYSYM_CONTROL_L)
    spoken, brailled = _press(writer, keyboard.KEYSYM_HOME, keyboard.KEYSYM_CONTROL_L)
    # TODO - JD: When all documents share the logic currently used for web content, navigation
    # is expected to go into the first header paragraph and announce its header ancestor.
    assert spoken == ["Page 1"]
    assert brailled[-1].full == "Page 1 $l"
    assert brailled[-1].cursor_cell == 1
    spoken, brailled = _press(writer, keyboard.KEYSYM_RIGHT)
    assert spoken == ["a"]
    assert brailled[-1].full == "Page 1 $l"
    assert brailled[-1].cursor_cell == 2


def test_browse_to_document_end(writer: NativeAppSession) -> None:
    """Reads the last body paragraph when jumping to the end of the document."""

    _start(writer, browse=True)
    spoken, brailled = _press(writer, keyboard.KEYSYM_END, keyboard.KEYSYM_CONTROL_L)
    # TODO - JD: When all documents share the logic currently used for web content, navigation
    # is expected to go into the last footer paragraph and announce its footer ancestor.
    assert spoken == [_LAST]
    assert brailled[-1].full == _LAST + " $l"
    assert brailled[-1].cursor_cell == len(_LAST) + 1


@pytest.mark.parametrize("style", ["line", "sentence"])
def test_say_all_across_pages(writer: NativeAppSession, style: str) -> None:
    """Reads the body through the page break, finishing on the last paragraph in braille."""

    _start(writer)
    writer.orca.set("SayAllPresenter", "Style", style)
    writer.orca.set("SayAllPresenter", "OnlySpeakDisplayedText", True)
    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    spoken, brailled = helpers.capture(writer, wait_async=True, quiescence=0.4, overall=10)
    paragraph = [_WRAPPED, _CONTINUATION] if style == "line" else [_WRAPPED + _CONTINUATION]
    # TODO - JD: When all documents share the logic currently used for web content, navigation
    # is expected to go into the footer and the next header when Say All crosses a page break.
    assert spoken == [_FIRST, *paragraph, _BEFORE_BREAK, _AFTER_BREAK, _LAST]
    assert brailled[-1].full == _LAST + " $l"


@pytest.mark.parametrize("style", ["line", "sentence"])
@pytest.mark.parametrize(
    "key", [keyboard.KEYSYM_UP, keyboard.KEYSYM_DOWN], ids=["rewind", "forward"]
)
def test_say_all_across_empty_paragraph(writer: NativeAppSession, style: str, key: int) -> None:
    """Up and Down resume Say All across an empty paragraph and continue to the end."""

    _start(writer)
    writer.orca.set("SayAllPresenter", "Style", style)
    writer.orca.set("SayAllPresenter", "OnlySpeakDisplayedText", True)
    before_blank = _CONTINUATION if style == "line" else _WRAPPED + _CONTINUATION
    expected = [_BEFORE_BREAK, _AFTER_BREAK, _LAST]
    if key == keyboard.KEYSYM_UP:
        utterance = _BEFORE_BREAK
        expected.insert(0, before_blank)
    else:
        utterance = before_blank
    spoken, brailled = helpers.navigate_during_say_all(writer, utterance, key)
    assert spoken == expected
    assert brailled[-1].full == _LAST + " $l"


def test_flat_review_body_text(writer: NativeAppSession) -> None:
    """Reviews a line, word, and character, then resumes at the original caret."""

    _start(writer)
    for key, text, cursor in (
        (keyboard.KEYSYM_KP_UP, _FIRST, 1),
        (keyboard.KEYSYM_KP_RIGHT, "morning.", 8),
        (keyboard.KEYSYM_KP_PAGE_DOWN, "o", 9),
    ):
        spoken, brailled = _press(writer, key)
        assert spoken == [text]
        assert brailled[-1].full == _FIRST + " $l"
        assert brailled[-1].cursor_cell == cursor
    helpers.toggle_flat_review(writer)
    spoken, brailled = _press(writer, keyboard.KEYSYM_RIGHT)
    assert spoken == ["p"]
    assert brailled[-1].cursor_cell == 2
    assert brailled[-1].full == _FIRST + " $l"


def test_pan_across_wrapped_line(writer: NativeAppSession) -> None:
    """Pans braille onto a wrapped continuation and back to the preceding line."""

    _start(writer)
    _read_line(writer, keyboard.KEYSYM_DOWN, _WRAPPED)
    with helpers.bound_pan_keys(writer) as (left, right):
        for key, line, visible in (
            (right, _WRAPPED, "stone wall  $l"),
            (right, _CONTINUATION, _CONTINUATION + " "),
            (left, _WRAPPED, "stone wall  $l"),
        ):
            writer.orca.press_bound_key(key)
            spoken, brailled = helpers.capture(writer)
            assert spoken == []
            assert brailled[-1].full == line + " $l"
            assert brailled[-1].visible == visible
    spoken, brailled = _press(writer, keyboard.KEYSYM_RIGHT)
    assert spoken == ["b"]
    assert brailled[-1].visible == _CONTINUATION + " "
    assert brailled[-1].cursor_cell == 1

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

"""Tests reading links and an inline image in Writer."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = [
    pytest.mark.native_app,
    pytest.mark.parametrize("writer_for_file", ["garden-guide.fodt"], indirect=True),
]


def _start(writer: NativeAppSession, browse: bool) -> None:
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


def _assert_link_mask(line: helpers.BrailleLine, link: str) -> None:
    start = line.full.index(link)
    assert line.mask == (
        "\x00" * start + "\xc0" * len(link) + "\x00" * (len(line.full) - start - len(link))
    )


@pytest.mark.parametrize("browse", [False, True], ids=["focus", "browse"])
def test_read_linked_lines_and_words(writer: NativeAppSession, browse: bool) -> None:
    """Reads linked text by line and word and marks the link in braille."""

    _start(writer, browse)
    spoken, brailled = _press(writer, keyboard.KEYSYM_DOWN)
    assert spoken == ["Read the seed list link today."]
    assert brailled[-1].full == "Read the seed list today. $l"
    _assert_link_mask(brailled[-1], "seed list")
    spoken, brailled = _press(writer, keyboard.KEYSYM_DOWN)
    assert spoken == ["By  see the pond link."]
    assert brailled[-1].full == "By   see the pond. $l"
    _assert_link_mask(brailled[-1], "pond")
    spoken, brailled = _press(writer, keyboard.KEYSYM_UP)
    assert spoken == ["Read the seed list link today."]
    assert brailled[-1].full == "Read the seed list today. $l"
    _press(writer, keyboard.KEYSYM_HOME)
    words = (
        [("Read", 5), ("the", 9), ("seed", 14), ("list link", 19)]
        if browse
        else [("the", 6), ("seed", 10), ("list link", 15)]
    )
    for word, cell in words:
        spoken, brailled = _press(writer, keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_CONTROL_L)
        assert spoken == [word]
        assert brailled[-1].full == "Read the seed list today. $l"
        assert brailled[-1].cursor_cell == cell
        _assert_link_mask(brailled[-1], "seed list")


@pytest.mark.parametrize("browse", [False, True], ids=["focus", "browse"])
def test_read_inline_image_by_character(writer: NativeAppSession, browse: bool) -> None:
    """Reads the inline image and surrounding characters in both directions."""

    _start(writer, browse)
    _press(writer, keyboard.KEYSYM_DOWN)
    _press(writer, keyboard.KEYSYM_DOWN)
    image_presentations = []
    for key, character, cell in (
        (keyboard.KEYSYM_RIGHT, "y", 2),
        (keyboard.KEYSYM_RIGHT, " ", 3),
        (keyboard.KEYSYM_RIGHT, None, 4),
        (keyboard.KEYSYM_RIGHT, " ", 5),
        (keyboard.KEYSYM_RIGHT, "s", 6),
        (keyboard.KEYSYM_LEFT, " ", 5),
        (keyboard.KEYSYM_LEFT, None, 4),
        (keyboard.KEYSYM_LEFT, " ", 3),
    ):
        spoken, brailled = _press(writer, key)
        if character is None:
            image_presentations.append((spoken, brailled[-1]))
        else:
            assert spoken == [character]
            assert brailled[-1].full == "By   see the pond. $l"
            assert brailled[-1].cursor_cell == cell
    if all(
        spoken == ["\ufffc"] and line.full == "By   see the pond. $l" and line.cursor_cell == 4
        for spoken, line in image_presentations
    ):
        pytest.xfail("Writer exposes the object replacement character (tdf#77679)")
    for spoken, line in image_presentations:
        assert spoken == ["Green leaf image"]
        assert line.full == "Green leaf image"


def test_jump_to_image(writer: NativeAppSession) -> None:
    """Reads the named image, then reports no more images when navigating backward."""

    _start(writer, browse=True)
    spoken, brailled = _press(writer, keyboard.KEYSYM_G)
    assert spoken == ["g", "By  see the pond link.", "Green leaf image"]
    assert brailled[-1].full == "Green leaf image"
    spoken, brailled = _press(writer, keyboard.KEYSYM_G, keyboard.KEYSYM_SHIFT_L)
    assert spoken == ["G", "No more images."]
    assert brailled[-1].full == "No more images."


@pytest.mark.parametrize("backward", [False, True], ids=["next", "previous"])
def test_jump_to_link(writer: NativeAppSession, backward: bool) -> None:
    """Announces the first or last link when navigating by link from the document start."""

    _start(writer, browse=True)
    modifiers = [keyboard.KEYSYM_SHIFT_L] if backward else []
    spoken, brailled = _press(writer, keyboard.KEYSYM_K, *modifiers)
    echo = "K" if backward else "k"
    if spoken == [echo, "No more links."] and brailled[-1].full == "No more links.":
        pytest.xfail("Writer does not expose the links for structural navigation (tdf#35107)")
    link = "pond" if backward else "seed list"
    assert spoken == [echo, f"{link} link"]
    assert brailled[-1].full == f"{link} link"

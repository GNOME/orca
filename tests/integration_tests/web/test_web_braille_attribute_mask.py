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

"""Tests the braille attribute mask for links and text formatting, including across translation."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession

# Links and text attributes use distinct indicators (dot 7 vs dot 8) so the mask shows which is
# which: "\x40" marks a link cell, "\x80" marks a cell with a brailled text attribute.
_LINK = "\x40"
_ATTR = "\x80"

_LINKS_SPEECH = ["knowledge", "link", " and ", "people", "link", " for ", "character", "link"]
_LINKS = "knowledge and people for character"
_LINKS_VISIBLE = "knowledge and people for charact"
_LINKS_MASK = _LINK * 9 + "\x00" * 5 + _LINK * 6 + "\x00" * 5 + _LINK * 9
_LINKS_CONTRACTED = 'k & p = "*'
_LINKS_CONTRACTED_MASK = _LINK + "\x00" * 3 + _LINK + "\x00" * 3 + _LINK * 2

_FORMAT_SPEECH = ["a knowledge and people here"]
_FORMAT = "a knowledge and people here"
_FORMAT_MASK = "\x00" * 2 + _ATTR * 9 + "\x00" * 5 + _ATTR * 6 + "\x00" * 5
_FORMAT_CONTRACTED = 'a k & p "h'
_FORMAT_CONTRACTED_MASK = "\x00" * 2 + _ATTR + "\x00" * 3 + _ATTR + "\x00" * 3


def _setup(session: BrowserSession, *, table: str | None, text_attrs: bool = False) -> None:
    """Resets state and configures braille (the given table plus distinct link/text-attr dots)."""

    helpers.reset_web_state(session)
    if table is None:
        session.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", False)
    else:
        session.orca.set("BraillePresenter", "ContractedBrailleIsEnabled", True)
        session.orca.set("BraillePresenter", "ContractionTable", table)
        session.orca.set("BraillePresenter", "ComputerBrailleAtCursorIsEnabled", False)
    session.orca.set("BraillePresenter", "LinkIndicator", "dot7")
    if text_attrs:
        session.orca.set("BraillePresenter", "TextAttributesIndicator", "dot8")
        session.orca.set("TextAttributeManager", "AttributesToBraille", ["weight", "style"])
    session.reader.drain(quiescence_timeout=0.4, overall_timeout=2.0)
    session.reader.reset()


def _down(session: BrowserSession, count: int) -> None:
    """Navigates down count lines, discarding the output of all but the last move."""

    for _ in range(count - 1):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
        session.reader.reset()
    keyboard.tap_key(keyboard.KEYSYM_DOWN)


@pytest.mark.native_app
def test_multiple_links_uncontracted(web_attribute_mask: BrowserSession) -> None:
    """Tests that each link in a line is underlined at its own cells (start, middle, end)."""

    session = web_attribute_mask
    _setup(session, table=None)
    _down(session, 1)
    spoken, brailled = helpers.capture(session)
    assert spoken == _LINKS_SPEECH
    assert brailled[-1] == helpers.BrailleLine(1, _LINKS, _LINKS_VISIBLE, _LINKS_MASK)


@pytest.mark.native_app
def test_select_and_unselect_links(web_attribute_mask: BrowserSession) -> None:
    """Announces selecting and unselecting a line of links twice and updates the braille dots."""

    session = web_attribute_mask
    _setup(session, table=None)
    _down(session, 1)
    helpers.capture(session)

    selected = _LINK * 9 + "\xc0" * 5 + _LINK * 6 + "\xc0" * 5 + _LINK * 9
    for _ in range(2):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == [_LINKS, "selected"]
        assert brailled[-1] == helpers.BrailleLine(1, _LINKS, "character", selected)

        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_HOME)
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == [_LINKS, "unselected"]
        assert brailled[-1] == helpers.BrailleLine(1, _LINKS, _LINKS_VISIBLE, _LINKS_MASK)


@pytest.mark.native_app
def test_select_words_across_links(web_attribute_mask: BrowserSession) -> None:
    """Announces words selected and unselected across links and updates the braille cursor."""

    session = web_attribute_mask
    _setup(session, table=None)
    _down(session, 1)
    helpers.capture(session)

    link_cursor = helpers.expected_for_browser(session, 1, firefox=10)
    people_cursor = helpers.expected_for_browser(session, 1, firefox=16)
    visible_at_people = helpers.expected_for_browser(
        session, "people for character", firefox="edge and people for character"
    )
    through_and = _LINK * 9 + "\xc0" * 4 + _LINKS_MASK[13:]
    through_space = _LINK * 9 + "\xc0" * 5 + _LINKS_MASK[14:]
    before_and = _LINK * 9 + "\xc0" + _LINKS_MASK[10:]
    for word, cursor, visible, mask in (
        ("knowledge", link_cursor, _LINKS_VISIBLE, _LINKS_MASK),
        ("and", 14, _LINKS_VISIBLE, through_and),
        ("people", people_cursor, visible_at_people, through_space),
    ):
        keyboard.press_chord(
            [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT
        )
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == [word, "selected"]
        assert brailled[-1] == helpers.BrailleLine(cursor, _LINKS, visible, mask)

    for word, cursor, visible, mask in (
        ("people", 1, "people for character", through_space),
        ("and", 11, _LINKS_VISIBLE, before_and),
        ("knowledge", 1, _LINKS_VISIBLE, _LINKS_MASK),
    ):
        keyboard.press_chord(
            [keyboard.KEYSYM_CONTROL_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_LEFT
        )
        spoken, brailled = helpers.capture(session, wait_async=True)
        assert spoken == [word, "unselected"]
        assert brailled[-1] == helpers.BrailleLine(cursor, _LINKS, visible, mask)


@pytest.mark.native_app
def test_multiple_links_contracted(web_attribute_mask: BrowserSession) -> None:
    """Tests that the per-link underlines collapse onto each link's contracted cells."""

    session = web_attribute_mask
    _setup(session, table="en-us-g2")
    _down(session, 1)
    spoken, brailled = helpers.capture(session)
    assert spoken == _LINKS_SPEECH
    assert brailled[-1] == helpers.BrailleLine(
        1, _LINKS_CONTRACTED, _LINKS_CONTRACTED, _LINKS_CONTRACTED_MASK
    )


@pytest.mark.native_app
def test_clear_line_selection(web_attribute_mask: BrowserSession) -> None:
    """Shift+Home clears the selection dots and returns the cursor to the start of the line."""

    session = web_attribute_mask
    _setup(session, table=None)
    _down(session, 2)
    helpers.capture(session)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_END)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [_FORMAT, "selected"]
    length = len(_FORMAT)
    assert brailled[-1] == helpers.BrailleLine(length + 1, _FORMAT, _FORMAT, "\xc0" * length)

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_HOME)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == [_FORMAT, "unselected"]
    assert brailled[-1] == helpers.BrailleLine(1, _FORMAT, _FORMAT, "\x00" * length)


@pytest.mark.native_app
def test_text_attributes_uncontracted(web_attribute_mask: BrowserSession) -> None:
    """Tests that bold and italic words are marked in the mask when brailling those attributes."""

    session = web_attribute_mask
    _setup(session, table=None, text_attrs=True)
    _down(session, 2)
    assert helpers.capture(session) == (
        _FORMAT_SPEECH,
        [helpers.BrailleLine(1, _FORMAT, _FORMAT, _FORMAT_MASK)],
    )


@pytest.mark.native_app
def test_text_attributes_contracted(web_attribute_mask: BrowserSession) -> None:
    """Tests that the bold and italic marks collapse onto the contracted cells."""

    session = web_attribute_mask
    _setup(session, table="en-us-g2", text_attrs=True)
    _down(session, 2)
    assert helpers.capture(session) == (
        _FORMAT_SPEECH,
        [helpers.BrailleLine(1, _FORMAT_CONTRACTED, _FORMAT_CONTRACTED, _FORMAT_CONTRACTED_MASK)],
    )


@pytest.mark.native_app
@pytest.mark.parametrize("attribute", ["underline", "text-underline-style"])
@pytest.mark.parametrize("table", [None, "en-us-g2"], ids=["uncontracted", "contracted"])
def test_underline_attribute_names(
    web_attribute_mask: BrowserSession, attribute: str, table: str | None
) -> None:
    """Tests single and double underline indicators using canonical and alias names."""

    session = web_attribute_mask
    _setup(session, table=table, text_attrs=True)
    session.orca.set("TextAttributeManager", "AttributesToBraille", [attribute])
    _down(session, 4)

    text = _FORMAT if table is None else _FORMAT_CONTRACTED
    mask = _FORMAT_MASK if table is None else _FORMAT_CONTRACTED_MASK
    spoken, brailled = helpers.capture(session)
    assert spoken == _FORMAT_SPEECH
    assert brailled[-1] == helpers.BrailleLine(1, text, text, mask)


@pytest.mark.native_app
@pytest.mark.parametrize("table", [None, "en-us-g2"], ids=["uncontracted", "contracted"])
def test_mask_without_end_of_line_indicator(
    web_attribute_mask: BrowserSession, table: str | None
) -> None:
    """Tests formatting on both sides of a link with the end-of-line indicator off."""

    session = web_attribute_mask
    _setup(session, table=table, text_attrs=True)
    session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", False)
    _down(session, 3)

    if table is None:
        text = "a knowledge and  people here "
        mask = "\x00" * 2 + _ATTR * 9 + "\x00" * 6 + _LINK * 6 + "\x00" + _ATTR * 4 + "\x00"
    else:
        text = 'a k &  p "h '
        mask = "\x00" * 2 + _ATTR + "\x00" * 4 + _LINK + "\x00" + _ATTR * 2 + "\x00"
    spoken, brailled = helpers.capture(session)
    assert spoken == ["a knowledge and ", "people", "link", " here"]
    assert brailled[-1] == helpers.BrailleLine(1, text, text, mask)


@pytest.mark.native_app
def test_mask_after_empty_entry(web_attribute_mask: BrowserSession) -> None:
    """Tests that an empty entry earlier in the line does not shift the link indicator."""

    session = web_attribute_mask
    _setup(session, table=None)
    session.orca.set("BraillePresenter", "EndOfLineIndicatorIsEnabled", True)
    _down(session, 5)

    text = "Name Name  $l or people here"
    mask = "\x00" * 17 + _LINK * 6 + "\x00" * 5
    _, brailled = helpers.capture(session)
    assert brailled[-1].full == text
    assert brailled[-1].mask == mask

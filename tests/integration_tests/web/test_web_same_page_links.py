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

"""Tests activating same-page links (anchors to a fragment in the same document)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


_LONG_LINE = (
    "The quick brown fox jumps over the lazy dog and then keeps running across the wide "
    "open field for a very "
)
_LONG_VISIBLE = "The quick brown fox jumps over t"
_SECOND_LINE = "Second paragraph line."


def _reset_to_top(session: BrowserSession) -> None:
    """Resets web state and moves to the top of the document."""

    helpers.reset_web_state(session)
    helpers.move_to_top(session)


def _next_link(session: BrowserSession) -> None:
    """Moves to the next link with structural navigation and discards the output."""

    keyboard.tap_key(keyboard.KEYSYM_K)
    session.reader.drain(quiescence_timeout=0.1, overall_timeout=2.0)
    session.reader.reset()


@pytest.mark.native_app
def test_activate_same_page_link_to_paragraph(web_long_line: BrowserSession) -> None:
    """Tests activating a same-page link whose target id is a paragraph."""

    session = web_long_line
    _reset_to_top(session)

    _next_link(session)  # The "link" anchored to #long.
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session, wait_async=True) == (
        [_LONG_LINE],
        [helpers.BrailleLine(1, _LONG_LINE, _LONG_VISIBLE, "\x00" * len(_LONG_LINE))],
    )


@pytest.mark.native_app
def test_activate_same_page_link_to_second_paragraph(web_long_line: BrowserSession) -> None:
    """Tests activating a same-page link whose target id is a different paragraph."""

    session = web_long_line
    _reset_to_top(session)

    _next_link(session)  # The "link" anchored to #long.
    _next_link(session)  # The "middle link" anchored to #second.
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session, wait_async=True) == (
        [_SECOND_LINE],
        [helpers.BrailleLine(1, _SECOND_LINE, _SECOND_LINE, "\x00" * len(_SECOND_LINE))],
    )


@pytest.mark.native_app
def test_activate_same_page_link_to_paragraph_with_link(web_long_line: BrowserSession) -> None:
    """Tests activating a same-page link whose target id is a paragraph with a link."""

    session = web_long_line
    _reset_to_top(session)

    for _ in range(3):
        _next_link(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    assert helpers.capture(session, wait_async=True) == (
        ["See ", "another page", "link", " too."],
        [
            helpers.BrailleLine(
                1,
                "See another page too.",
                "See another page too.",
                "\x00" * 4 + "\xc0" * 12 + "\x00" * 5,
            )
        ],
    )


@pytest.mark.native_app
def test_activate_same_page_link_to_empty_anchor(web_long_line: BrowserSession) -> None:
    """Tests activating a same-page link whose target is an empty anchor before a heading."""

    session = web_long_line
    _reset_to_top(session)

    for _ in range(6):
        _next_link(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Setup steps", "heading 2"]
    assert brailled == [helpers.BrailleLine(1, "Setup steps h2", "Setup steps h2", "\x00" * 14)]

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["First line of steps."]
    assert brailled[-1].full == "First line of steps."


@pytest.mark.native_app
def test_activate_same_page_link_to_empty_anchor_in_line(web_long_line: BrowserSession) -> None:
    """Tests activating a same-page link whose target is an empty anchor in a line of text."""

    session = web_long_line
    _reset_to_top(session)

    for _ in range(7):
        _next_link(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Text before. ", "Text after."]
    assert (brailled[-1].cursor_cell, brailled[-1].visible) == (1, "Text after.")

    keyboard.tap_key(keyboard.KEYSYM_RIGHT)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["e"]
    assert (brailled[-1].cursor_cell, brailled[-1].visible) == (2, "Text after.")


@pytest.mark.native_app
def test_activate_same_page_link_to_button(web_long_line: BrowserSession) -> None:
    """Tests activating a same-page link whose target is a button."""

    session = web_long_line
    _reset_to_top(session)

    for _ in range(8):
        _next_link(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    spoken, brailled = helpers.capture(session, wait_async=True)
    assert spoken == ["Submit", "button"]
    assert brailled == [helpers.BrailleLine(1, "Submit button", "Submit button", "\x00" * 13)]


@pytest.mark.native_app
def test_where_am_i_on_links(web_long_line: BrowserSession) -> None:
    """Tests Where Am I on links to the same page, another site, and an email address."""

    session = web_long_line
    _reset_to_top(session)

    for name, details in (
        ("link", ["file link to web_long_line.html", "same page"]),
        ("middle link", ["file link to web_long_line.html", "same page"]),
        ("Note", ["file link to web_long_line.html", "same page"]),
        ("another page", ["https link another page", "different site"]),
        ("Ana", ["mailto link Ana"]),
    ):
        _next_link(session)
        keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
        spoken, brailled = helpers.capture(session)
        assert spoken[:2] == details
        assert brailled == [helpers.BrailleLine(1, name, name, "\xc0" * len(name))]

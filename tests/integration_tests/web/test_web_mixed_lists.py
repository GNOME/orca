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

"""Tests navigation of lists containing non-list-item children."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, version_helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


_HAS_OLD_DESCRIPTION_LISTS = version_helpers.firefox_is_older_than_build(164, 20261221095020)


def _assert_line(session: BrowserSession, speech: list[str], text: str) -> None:
    spoken, brailled = helpers.capture(session)
    assert spoken == speech
    assert brailled[-1] == helpers.BrailleLine(1, text, text, "\x00" * len(text))


def _mixed_list_count(session: BrowserSession) -> str:
    # Known issue: Firefox counts the two div siblings of the first child,
    # rather than the three list items. Fix counting separately.
    return helpers.expected_for_browser(session, "List with 3 items", firefox="List with 2 items")


def _description_list() -> str:
    # Older versions of Firefox include the itemless outer list in the nesting level.
    if _HAS_OLD_DESCRIPTION_LISTS:
        return "Description list with 1 term Nesting level 1"
    return "Description list with 1 term"


def _itemless_list_entry() -> list[str]:
    if _HAS_OLD_DESCRIPTION_LISTS:
        return [_description_list()]
    # Known issue: The description list is counted as one list item.
    return ["List with 1 item", _description_list()]


def _leaving_description_list() -> list[str]:
    # The description list and its outer list are both presented on exit.
    if _HAS_OLD_DESCRIPTION_LISTS:
        return ["leaving list."]
    return ["leaving list.", "leaving list."]


@pytest.mark.native_app
@pytest.mark.parametrize("layout_mode", [True, False])
def test_caret_navigation(web_mixed_lists: BrowserSession, layout_mode: bool) -> None:
    """Reads mixed and itemless lists in both directions without losing their text."""

    session = web_mixed_lists
    helpers.reset_web_state(session)
    session.orca.set("CaretNavigator", "LayoutMode", layout_mode)
    # Firefox exposes trailing whitespace after the itemless list's text.
    tail = helpers.expected_for_browser(session, "Tail", firefox="Tail ")
    description_list = _description_list()
    down = (
        ([_mixed_list_count(session), "foo"], "foo"),
        (["\u2022 bar"], "\u2022 bar"),
        (["\u2022 baz"], "\u2022 baz"),
        (["\u2022 bla"], "\u2022 bla"),
        (["qux"], "qux"),
        (["leaving list.", "No list items", "heading 2"], "No list items h2"),
        ([*_itemless_list_entry(), "Term", "description term"], "Term"),
        (["Definition", "description value"], "Definition description value"),
        (["leaving list.", tail], tail),
        (["End"], "End"),
    )
    for speech, text in down:
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        _assert_line(session, speech, text)

    up = (
        ([tail], tail),
        ([description_list, "Definition", "description value"], "Definition description value"),
        (["Term", "description term"], "Term"),
        ([*_leaving_description_list(), "No list items", "heading 2"], "No list items h2"),
        ([_mixed_list_count(session), "qux"], "qux"),
        (["\u2022 bla"], "\u2022 bla"),
        (["\u2022 baz"], "\u2022 baz"),
        (["\u2022 bar"], "\u2022 bar"),
        (["foo"], "foo"),
        (["leaving list.", "Start", "heading 1"], "Start h1"),
    )
    for speech, text in up:
        keyboard.tap_key(keyboard.KEYSYM_UP)
        _assert_line(session, speech, text)


@pytest.mark.native_app
def test_term_in_paragraph(web_mixed_lists: BrowserSession) -> None:
    """Tests a term which is not in a description list."""

    session = web_mixed_lists
    helpers.reset_web_state(session)
    helpers.move_to_bottom(session)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _assert_line(session, ["A ", "sepal", " is a leaf."], "A sepal is a leaf.")


@pytest.mark.native_app
def test_structural_navigation(web_mixed_lists: BrowserSession) -> None:
    """Keeps list and item navigation available despite non-item children."""

    session = web_mixed_lists
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_L)
    _assert_line(session, ["l", _mixed_list_count(session), "foo"], "foo")

    for item in ("bar", "baz", "bla"):
        keyboard.tap_key(keyboard.KEYSYM_I)
        _assert_line(session, ["i", f"\u2022 {item}"], f"\u2022 {item}")
    for item in ("baz", "bar"):
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_I)
        _assert_line(session, ["I", f"\u2022 {item}"], f"\u2022 {item}")

    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_L)
    _assert_line(
        session,
        [
            "L",
            "Wrapping to bottom.",
            "leaving list.",
            *_itemless_list_entry(),
            "Term",
            "description term",
        ],
        "Term",
    )
    keyboard.tap_key(keyboard.KEYSYM_L)
    _assert_line(
        session,
        [
            "l",
            "Wrapping to top.",
            *_leaving_description_list(),
            _mixed_list_count(session),
            "foo",
        ],
        "foo",
    )


@pytest.mark.native_app
@pytest.mark.xfail(
    _HAS_OLD_DESCRIPTION_LISTS,
    reason="Firefox exposes description lists as lists: "
    "https://bugzilla.mozilla.org/show_bug.cgi?id=1868815",
    raises=AssertionError,
    strict=True,
)
def test_list_lists(web_mixed_lists: BrowserSession) -> None:
    """Tests the dialog which lists the lists on the page."""

    session = web_mixed_lists
    helpers.reset_web_state(session)
    keyboard.press_chord([keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_L)
    helpers.focus_window("Lists: 3 items found")
    session.reader.wait_for_speech("List with 3 items", consume=False)
    rows = [helpers.capture(session)]
    for _ in range(2):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        rows.append(helpers.capture(session))
    keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
    helpers.capture(session, wait_async=True)

    items = ["List with 3 items", "List with 0 items", "Description list with 1 term"]
    context = ["Lists: 3 items found dialog", "table with 3 rows 1 column"]
    assert [spoken for spoken, _brailled in rows] == [[*context, items[0]], [items[1]], [items[2]]]
    assert [brailled[-1].full for _spoken, brailled in rows] == [
        f" List column header {item}" for item in items
    ]

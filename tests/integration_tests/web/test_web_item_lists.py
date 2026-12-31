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

"""Tests the dialogs which list the headings, links, and other items on a web page."""

from __future__ import annotations

import contextlib
import re
from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from collections.abc import Iterator

    from tests.integration_tests.orca_fixtures import BrowserSession

_TITLE = "Trip planner"
_PAGE = "file:///web_item_lists.html"


_ItemList = tuple[int | str, str, str, list[list[str]]]

_BUTTONS: _ItemList = (keyboard.KEYSYM_B, "Buttons", "Button", [["Alerts"], ["Save"]])
_HEADINGS: _ItemList = (
    keyboard.KEYSYM_H,
    "Headings",
    "Heading",
    [
        [_TITLE, "1"],
        ["Packing", "2"],
        ["Notes", "3"],
        ["Costs", "4"],
        ["Choices", "5"],
        ["More", "6"],
    ],
)
_IMAGES: _ItemList = (keyboard.KEYSYM_G, "Images", "Image", [["Red square"]])
_LANDMARKS: _ItemList = (keyboard.KEYSYM_M, "Landmarks", "Landmark", [["Main", "navigation"]])
_TABLES: _ItemList = (
    keyboard.KEYSYM_T,
    "Tables",
    "Caption",
    [
        ["Prices in euros", "table with 2 rows 2 columns"],
        ["Find seats on the Map", "table with 2 rows 1 column"],
        ["", "table with 2 rows 1 column"],
    ],
)

_LISTS: list[_ItemList] = [
    (
        "list_annotations",
        "Annotations",
        "Annotation",
        [
            ["nine", "content deletion"],
            ["ten", "content insertion"],
            ["Monday", "content deletion"],
            ["Tuesday", "content insertion"],
        ],
    ),
    (keyboard.KEYSYM_Q, "Blockquotes", "Blockquote", [["Bring a coat."]]),
    _BUTTONS,
    (
        keyboard.KEYSYM_X,
        "Check Boxes",
        "Check Box",
        [["Meals", "partially checked"], ["Window seat", "checked"]],
    ),
    (keyboard.KEYSYM_C, "Combo Boxes", "Combo Box", [["Class"]]),
    (
        keyboard.KEYSYM_E,
        "Entries",
        "Label",
        [["City", "Oslo"], ["Comment", "Near the front."], ["Color", "Color"]],
    ),
    (
        keyboard.KEYSYM_F,
        "Form Fields",
        "Label",
        [
            ["Meals", "check box", ""],
            ["Window seat", "check box", ""],
            ["Alerts", "switch", ""],
            ["Bus", "radio button", ""],
            ["City", "entry", "Oslo"],
            ["Save", "button", ""],
            ["Comment", "entry", "Near the front."],
            ["Color", "entry", "Color"],
            ["Class", "combo box", "First"],
        ],
    ),
    _HEADINGS,
    (keyboard.KEYSYM_1, "Headings at Level 1", "Heading", [[_TITLE]]),
    (keyboard.KEYSYM_2, "Headings at Level 2", "Heading", [["Packing"]]),
    (keyboard.KEYSYM_3, "Headings at Level 3", "Heading", [["Notes"]]),
    (keyboard.KEYSYM_4, "Headings at Level 4", "Heading", [["Costs"]]),
    (keyboard.KEYSYM_5, "Headings at Level 5", "Heading", [["Choices"]]),
    (keyboard.KEYSYM_6, "Headings at Level 6", "Heading", [["More"]]),
    ("list_iframes", "Internal Frames", "Internal Frame", [["Weather"], ["Forecast"]]),
    _IMAGES,
    _LANDMARKS,
    (
        keyboard.KEYSYM_O,
        "Large Objects",
        "Object",
        [
            [_TITLE, "heading"],
            ["Packing", "heading"],
            ["List with 2 items", "list"],
            ["Notes", "heading"],
            ["Costs", "heading"],
            ["Prices in euros", "table"],
            ["Choices", "heading"],
            ["More", "heading"],
            ["Find seats on the Map", "table"],
            ["", "table"],
        ],
    ),
    (
        keyboard.KEYSYM_K,
        "Links",
        "Link",
        [
            ["Home", "visited", _PAGE],
            ["seats", "unvisited", "https://example.com/seats"],
            ["Map", "unvisited", "https://example.com/"],
        ],
    ),
    (keyboard.KEYSYM_I, "List Items", "List Item", [["• Socks"], ["• Shoes"]]),
    (
        keyboard.KEYSYM_R,
        "Radio Buttons",
        "Radio Button",
        [["Bus", "selected"]],
    ),
    _TABLES,
    (
        keyboard.KEYSYM_U,
        "Unvisited Links",
        "Link",
        [["seats", "https://example.com/seats"], ["Map", "https://example.com/"]],
    ),
    (keyboard.KEYSYM_V, "Visited Links", "Link", [["Home", _PAGE]]),
]


def _check_row(session: BrowserSession, header: str, row: list[str], *context: str) -> None:
    spoken, brailled = helpers.capture(session)
    text = brailled[-1].full
    if _PAGE in row:
        spoken = [re.sub(r"file://\S*/", "file:///", word) for word in spoken]
        text = re.sub(r"file://\S*/", "file:///", text)
    assert spoken == [*context, *filter(None, row)]
    assert text == f" {header} column header {' '.join(row)}"


@contextlib.contextmanager
def _open_list(
    session: BrowserSession, items: _ItemList, *, stop_at_row: int | None = None
) -> Iterator[None]:
    """Opens the list, reads its rows, and closes it on failure."""

    key, name, header, rows = items
    count, columns = len(rows), len(rows[0])
    title = f"{name}: {count} item{'s' if count > 1 else ''} found"
    if isinstance(key, str):
        binding, modifiers = session.orca.available_keybindings()[0]
        with session.orca.bound_command(key, binding, modifiers):
            session.orca.press_bound_key(binding)
            helpers.focus_window(title)
    else:
        keyboard.press_chord([keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L], key)
        helpers.focus_window(title)

    try:
        size = f"{count} row{'s' if count > 1 else ''} {columns} column{'s' if columns > 1 else ''}"
        session.reader.wait_for_speech(rows[0][0], consume=False)
        _check_row(session, header, rows[0], f"{title} dialog", f"table with {size}")
        for row in rows[1:stop_at_row]:
            keyboard.tap_key(keyboard.KEYSYM_DOWN)
            _check_row(session, header, row)
        yield
    except Exception:
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        helpers.capture(session, wait_async=True)
        raise


def _check_return(session: BrowserSession, expected: list[str], line: str) -> None:
    spoken, brailled = helpers.capture(session, wait_async=True)
    window = helpers.expected_for_browser(session, ["Orca Web Item Lists ready"], firefox=[])
    assert spoken == [*window, *expected, "Browse mode"]
    assert [item.full for item in brailled[-2:]] == [line, "Browse mode"]


def _check_list(session: BrowserSession, items: _ItemList) -> None:
    helpers.move_to_top(session)
    with _open_list(session, items):
        keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        _check_return(session, [_TITLE, "heading 1"], f"{_TITLE} h1")
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    spoken, brailled = helpers.capture(session)
    assert spoken == [_TITLE, "heading 1"]
    assert brailled[-1].full == f"{_TITLE} h1"


@pytest.mark.native_app
@pytest.mark.parametrize("items", _LISTS, ids=[name for _, name, _, _ in _LISTS])
def test_item_list(web_item_lists: BrowserSession, items: _ItemList) -> None:
    """Reads each row and returns to the first heading on Escape."""

    _check_list(web_item_lists, items)


@pytest.mark.native_app
def test_list_clickables(web_item_lists: BrowserSession) -> None:
    """Tests listing the clickables."""

    # Firefox exposes a click action on labels.
    rows = [["Show details", "section"]]
    labels = [[name, "label"] for name in ("Window seat", "Bus", "City", "Class")]
    rows = helpers.expected_for_browser(web_item_lists, rows, firefox=labels + rows)
    _check_list(web_item_lists, (keyboard.KEYSYM_A, "Clickables", "Clickable", rows))


@pytest.mark.native_app
@pytest.mark.skipif(
    not helpers.mathcat_is_installed(), reason="MathCAT (libmathcat_py) is not installed"
)
def test_list_math(web_item_lists: BrowserSession) -> None:
    """Lists the expression and returns to the first heading on Escape."""

    _check_list(
        web_item_lists, ("list_math", "Math Expressions", "Math Expression", [["x plus 1"]])
    )


@pytest.mark.native_app
@pytest.mark.parametrize(
    ("items", "row", "expected", "line"),
    [
        (_HEADINGS, 2, ["Packing", "heading 2"], "Packing h2"),
        (_LANDMARKS, 1, ["navigation", "Main", "Home", "visited link"], "Home"),
        (_IMAGES, 1, ["Red square", "image"], "Red square image"),
        (
            _TABLES,
            1,
            ["table with 2 rows 2 columns", "Prices\nin euros", "caption"],
            "Prices\nin euros caption",
        ),
        (
            _TABLES,
            2,
            [
                "table with 2 rows 1 column",
                "Find ",
                "seats",
                "link",
                " on the ",
                "Map",
                "link caption",
            ],
            "Find seats on the Map caption",
        ),
    ],
    ids=["heading", "landmark", "image", "table", "link in caption"],
)
def test_jump_to_item(
    web_item_lists: BrowserSession, items: _ItemList, row: int, expected: list[str], line: str
) -> None:
    """Alt+J reads the selected item in the document."""

    session = web_item_lists
    helpers.reset_web_state(session)
    with _open_list(session, items, stop_at_row=row):
        keyboard.press_chord([keyboard.KEYSYM_ALT_L], keyboard.KEYSYM_J)
        _check_return(session, expected, line)


@pytest.mark.native_app
def test_activate_button_in_list(web_item_lists: BrowserSession) -> None:
    """Enter activates Save and the last line confirms the change."""

    session = web_item_lists
    helpers.reset_web_state(session)
    with _open_list(session, _BUTTONS):
        keyboard.tap_key(keyboard.KEYSYM_RETURN)
        _check_return(session, ["form", "Save", "button"], "Save button")

    helpers.move_to_bottom(session)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == ["Saved."]
    assert brailled[-1].full == "Saved."


@pytest.mark.native_app
def test_suggested_edit(web_item_lists: BrowserSession) -> None:
    """Tests a suggestion to replace some text."""

    session = web_item_lists
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_3)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    spoken, brailled = helpers.capture(session)
    assert spoken == [
        *("Meet on ", "suggestion", "deletion start", "Monday", "deletion end"),
        *("insertion start", "Tuesday", "insertion end", "suggestion end", "."),
    ]
    assert brailled[-1].full == "Meet on Monday content deletion Tuesday content insertion."

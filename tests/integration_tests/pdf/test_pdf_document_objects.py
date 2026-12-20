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

"""Tests reading links, an image, and a table in a tagged PDF."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.apps import pdf_viewer
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession

pytestmark = pytest.mark.native_app


def _press(
    session: NativeAppSession, key: int, *modifiers: int
) -> tuple[list[str], list[helpers.BrailleLine]]:
    keyboard.press_chord(list(modifiers), key)
    return helpers.capture(session, wait_async=True, quiescence=0.2)


@pytest.mark.parametrize("native", [False, True], ids=["orca", "application"])
def test_read_through_links_image_and_table(garden_pdf: NativeAppSession, native: bool) -> None:
    """Reads links and table text when arrowing down and up."""

    session = garden_pdf
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(session)
    if native:
        session.orca.press_orca_key(keyboard.KEYSYM_F12)
        assert helpers.capture(session)[0] == ["The application is controlling the caret."]
    lines = (
        "Garden guide",
        "Read the seed list today.",
        "By",
        "see the pond.",
        "Planting dates",
        "Crop",
        "Month",
        "Beans April",
        "Peas",
        "March",
        "End of guide.",
    )
    for key, destinations in (
        (keyboard.KEYSYM_DOWN, lines[1:]),
        (keyboard.KEYSYM_UP, lines[-2::-1]),
    ):
        for line in destinations:
            spoken, brailled = _press(session, key)
            assert brailled[-1].full == line
            speech = line
            for link in ("seed list", "pond"):
                if link not in line:
                    continue
                start = line.index(link)
                mask = "\xc0" if not pdf_viewer.is_papers() else "\x00"
                assert brailled[-1].mask == (
                    "\x00" * start + mask * len(link) + "\x00" * (len(line) - start - len(link))
                )
                if not pdf_viewer.is_papers():
                    speech = line.replace(link, link + " link")
            assert spoken == [speech if line == lines[-1] else speech + "\n"]


@pytest.mark.parametrize("key", [keyboard.KEYSYM_K, keyboard.KEYSYM_G], ids=["link", "image"])
def test_jump_to_inline_objects(garden_pdf: NativeAppSession, key: int) -> None:
    """Reports the next and previous link or image in speech and braille."""

    session = garden_pdf
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(session)
    for modifiers, link in (([], "seed list"), ([keyboard.KEYSYM_SHIFT_L], "pond")):
        spoken, brailled = _press(session, key, *modifiers)
        echo = chr(key).upper() if modifiers else chr(key)
        if pdf_viewer.is_papers() or (key == keyboard.KEYSYM_G and modifiers):
            message = "No more links." if key == keyboard.KEYSYM_K else "No more images."
            assert spoken == [echo, message]
            assert brailled[-1].full == message
        elif key == keyboard.KEYSYM_K:
            wrap = "Wrapping to bottom." if modifiers else "Wrapping to top."
            assert spoken == [echo, wrap, f"{link} link"]
            assert brailled[-1].full == link
            assert brailled[-1].mask == "\xc0" * len(link)
        else:
            assert spoken == [echo, "Wrapping to top.", "image"]
            assert brailled[-1].full == "image"


def test_table_navigation(garden_pdf: NativeAppSession) -> None:
    """Announces that table and cell navigation cannot find a table."""

    session = garden_pdf
    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    helpers.move_to_top(session)
    for modifiers in ([], [keyboard.KEYSYM_SHIFT_L]):
        spoken, brailled = _press(session, keyboard.KEYSYM_T, *modifiers)
        assert spoken == ["T" if modifiers else "t", "No more tables."]
        assert brailled[-1].full == "No more tables."

    role = "" if pdf_viewer.is_papers() else " link"
    for speech, line in (
        (f"Read the seed list{role} today.", "Read the seed list today."),
        ("By", "By"),
        (f"see the pond{role}.", "see the pond."),
        ("Planting dates", "Planting dates"),
        ("Crop", "Crop"),
    ):
        spoken, brailled = _press(session, keyboard.KEYSYM_DOWN)
        assert spoken == [speech + "\n"]
        assert brailled[-1].full == line
    spoken, brailled = _press(
        session, keyboard.KEYSYM_RIGHT, keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L
    )
    assert spoken == ["Not in a table."]
    assert brailled[-1].full == "Not in a table."

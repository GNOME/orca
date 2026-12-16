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

"""Tests presentation and navigation of links that contain images."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _image_name(session: BrowserSession, line: helpers.BrailleLine) -> str:
    """Returns the expected name using braille for Chromium's version-dependent description."""

    if session.browser == "firefox":
        return "logo"
    name = line.full.removesuffix(" Unlabeled image")
    assert name
    return name


def _check_linked_image(session: BrowserSession, *, shortcut: bool = False) -> None:
    spoken, brailled = helpers.capture(session)
    name = _image_name(session, brailled[0])
    role = helpers.expected_for_browser(session, "Unlabeled image", firefox="image link")
    full = helpers.expected_for_browser(session, f"{name} {role}", firefox="logo image")
    speech = ["g", name, role] if shortcut else [name, role]
    assert spoken == speech
    assert brailled == [helpers.BrailleLine(1, full, full[:32], "\xc0" * len(full))]


@pytest.mark.native_app
def test_tab_presents_image_only_link_as_a_link(web_image_link: BrowserSession) -> None:
    """Tests that Tab reaches the image-only link and presents it as a link."""

    session = web_image_link
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    assert helpers.capture(session) == (
        ["Home page", "link"],
        [helpers.BrailleLine(1, "Home page", "Home page", "\xc0" * 9)],
    )

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    spoken, brailled = helpers.capture(session)
    name = _image_name(session, brailled[0])
    assert spoken == [name, "link"]
    assert brailled == [helpers.BrailleLine(1, name, name[:32], "\xc0" * len(name))]


@pytest.mark.native_app
def test_next_image_reaches_the_alt_less_image(web_image_link: BrowserSession) -> None:
    """Tests that G (next image) reaches the alt-less image, so it is not filtered as useless."""

    session = web_image_link
    helpers.move_to_top(session)

    keyboard.tap_key(keyboard.KEYSYM_G)
    _check_linked_image(session, shortcut=True)


@pytest.mark.native_app
def test_small_standalone_image_is_filtered_from_content(
    web_image_link: BrowserSession,
) -> None:
    """Tests that a tiny unlabeled image is dropped from content but a larger one is presented."""

    session = web_image_link
    helpers.move_to_top(session)

    # _is_useless_image filters the tiny image (under the 25px threshold) out of
    # presented content, so Down navigation never lands on it; the larger image is
    # presented as its own line.
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Intro paragraph."],
        [helpers.BrailleLine(1, "Intro paragraph.", "Intro paragraph.", "\x00" * 16)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Home page", "link"],
        [helpers.BrailleLine(1, "Home page", "Home page", "\xc0" * 9)],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_linked_image(session)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    image_role = helpers.expected_for_browser(session, "Unlabeled image", firefox="image")
    assert helpers.capture(session) == (
        [image_role],
        [helpers.BrailleLine(1, image_role, image_role, "\x00" * len(image_role))],
    )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    assert helpers.capture(session) == (
        ["Closing paragraph."],
        [helpers.BrailleLine(1, "Closing paragraph.", "Closing paragraph.", "\x00" * 18)],
    )


@pytest.mark.native_app
def test_named_icon_link_speaks_its_name(web_image_link: BrowserSession) -> None:
    """Tests a link wrapping a named icon section speaks its name in browse mode, not bare."""

    session = web_image_link
    helpers.move_to_top(session)
    captured = None
    for _ in range(6):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        captured = helpers.capture(session)

    assert captured == (
        ["Your shopping cart contains 0 items", "link"],
        [
            helpers.BrailleLine(
                1,
                "Your shopping cart contains 0 items",
                "Your shopping cart contains 0 it",
                "\xc0" * 35,
            )
        ],
    )


@pytest.mark.native_app
def test_say_all_skips_the_useless_image(web_image_link: BrowserSession) -> None:
    """Tests that Say All reads the navigable images but skips the useless small one."""

    helpers.move_to_top(web_image_link)
    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    spoken, brailled = helpers.capture(web_image_link)
    name = _image_name(web_image_link, brailled[4])
    image = helpers.expected_for_browser(web_image_link, "Unlabeled image", firefox="image")
    linked = helpers.expected_for_browser(
        web_image_link, [name, image], firefox=[name, "image", "link"]
    )
    cart = "Your shopping cart contains 0 items"
    assert spoken == [
        "Image link",
        "Intro paragraph.",
        "Home page",
        "link",
        *linked,
        image,
        "Closing paragraph.",
        cart,
        "link",
    ]
    linked_text = f"{name} {image}"
    assert [line.full for line in brailled] == [
        "Image link h1",
        "Intro paragraph.",
        "Home page",
        "Home page",
        *([linked_text] * len(linked)),
        image,
        "Closing paragraph.",
        cart,
        cart,
    ]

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

"""Tests Say All across PDF page boundaries."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers, pdf_helpers
from tests.integration_tests.apps import pdf_viewer
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import NativeAppSession


_LINES = [
    *pdf_helpers.FIRST_PAGE.splitlines(keepends=True),
    *pdf_helpers.SECOND_PAGE.splitlines(keepends=True),
]

# Atril and Papers do not end each sentence where the text does. Orca can only present what
# it is given.
_SENTENCES = [
    "Do headings work? ",
    "Hello world. I am a test. ",
    "Look, a link! ",
    "In a PDF. Another one! The end.",
    "More pages! ",
    "Here’s a new page. I really like pages.",
]


@pytest.mark.native_app
@pytest.mark.parametrize("style", ["line", "sentence"])
def test_say_all_across_pages(pdf: NativeAppSession, style: str) -> None:
    """Checks that Say All reads both pages once and finishes on the second page."""

    previous_style = pdf.orca.get("SayAllPresenter", "Style")
    try:
        with pdf_helpers.navigation_session(pdf, native=False):
            pdf.orca.set("SayAllPresenter", "Style", style)
            keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
            spoken, brailled = helpers.capture(pdf, quiescence=0.4, overall=10.0)

            # The page-change notification can arrive between utterances.
            if pdf_viewer.is_papers() and " ".join(" ".join(spoken).split()) == " ".join(
                pdf_helpers.FIRST_PAGE.split()
            ):
                pytest.xfail(pdf_helpers.PAPERS_PAGE)
            assert spoken.count("Page 2") == 1
            spoken.remove("Page 2")
            expected = _LINES if style == "line" else _SENTENCES
            if not pdf_viewer.is_papers():
                expected = [
                    utterance.replace("a link!", "a link link!").replace(
                        "Another one!", "Another one! link"
                    )
                    for utterance in expected
                ]
            assert spoken == expected

            last_line = pdf_helpers.SECOND_PAGE.splitlines()[-1 if style == "line" else -2]
            assert brailled[-1] == helpers.BrailleLine(
                1, last_line, last_line, "\x00" * len(last_line)
            )
    finally:
        pdf.orca.set("SayAllPresenter", "Style", previous_style)

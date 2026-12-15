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

"""Tests speech and braille for digital publishing roles."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _check_line(session: BrowserSession, speech: list[str], line: str) -> None:
    """Checks the speech and braille for the current line."""

    assert helpers.capture(session) == (
        speech,
        [helpers.BrailleLine(1, line, line, "\x00" * len(line))],
    )


@pytest.mark.native_app
def test_landmarks_and_sections(web_dpub: BrowserSession) -> None:
    """Tests that Down announces the specific role of each landmark and section."""

    session = web_dpub
    helpers.reset_web_state(session)
    for role, text in (
        ("acknowledgments", "Our thanks."),
        ("afterword", "Final thoughts."),
        ("appendix", "Extra data."),
        ("bibliography", "Sources."),
        ("chapter", "The first day."),
        ("conclusion", "Our findings."),
        ("credits", "Contributors."),
        ("endnotes", "Notes."),
        ("epilogue", "Years later."),
        ("errata", "Corrections."),
        ("foreword", "A few words."),
        ("glossary", "Terms."),
        ("index", "Topics."),
        ("introduction", "Our topic."),
        ("page list", "Pages."),
        ("part", "Part one."),
        ("preface", "Before we begin."),
        ("prologue", "Once upon a time."),
        ("table of contents", "Contents."),
        ("abstract", "A brief summary."),
        ("colophon", "Printed in Rome."),
        ("credit", "Photo by Lee."),
        ("dedication", "To my cats."),
        ("epigraph", "A quotation."),
        ("example", "For instance."),
        ("pullquote", "In their words."),
        ("QNA", "Ask us."),
    ):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        _check_line(session, [role, text], f"{text} {role}")

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_line(session, ["A second title.", "subtitle"], "A second title. subtitle")

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    line = helpers.expected_for_browser(session, "Page 5 5 page break", firefox="Page 5 page break")
    _check_line(session, ["page break", "Page 5"], line)

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_line(session, ["A green book", "cover"], "A green book cover")


@pytest.mark.native_app
def test_references_and_notes(web_dpub: BrowserSession) -> None:
    """Tests that Where Am I identifies the list items and Down reads the links and footnote."""

    session = web_dpub
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_I)
    count = helpers.expected_for_browser(session, "list", firefox="List with 2 items")
    _check_line(session, ["i", count, "1. The book."], "1. The book.")
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    _check_line(session, ["1. The book.", "bibliography entry"], "1. The book.")

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_line(session, ["2. A note."], "2. A note.")
    keyboard.tap_key(keyboard.KEYSYM_KP_ENTER)
    _check_line(session, ["2. A note.", "endnote"], "2. A note.")

    for text in ("The source", "Note one", "The term", "Return"):
        keyboard.tap_key(keyboard.KEYSYM_DOWN)
        prefix = ["leaving list."] if text == "The source" else []
        assert helpers.capture(session) == (
            [*prefix, text, "link"],
            [helpers.BrailleLine(1, text, text, "\xc0" * len(text))],
        )

    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    _check_line(session, ["footnote", "Further reading."], "Further reading. footnote")


@pytest.mark.native_app
@pytest.mark.parametrize("landmarks", [True, False])
@pytest.mark.parametrize("groupings", [True, False])
def test_chapter_and_abstract_context(
    web_dpub: BrowserSession, landmarks: bool, groupings: bool
) -> None:
    """Tests that Up announces entering and leaving a chapter and an abstract as configured."""

    session = web_dpub
    helpers.reset_web_state(session)
    session.orca.set("SpeechPresenter", "AnnounceLandmark", landmarks)
    session.orca.set("SpeechPresenter", "AnnounceGrouping", groupings)
    helpers.move_to_bottom(session)

    for context, text in (
        (["Details"], "Book details."),
        ([], "Outside the abstract."),
        (["abstract"] if groupings else [], "Summary text."),
        (["leaving abstract."] if groupings else [], "Outside the chapter."),
        (["One", "chapter"] if landmarks else [], "Chapter text."),
        (["leaving chapter."] if landmarks else [], "Before the chapter."),
    ):
        keyboard.tap_key(keyboard.KEYSYM_UP)
        _check_line(session, [*context, text], text)

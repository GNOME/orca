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

"""Tests flat review word/line review of web document content."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from orca.output_reader import BrailleRecord, SpeechRecord
from tests.integration_tests import helpers
from tests.integration_tests.harness import keyboard

if TYPE_CHECKING:
    from tests.integration_tests.orca_fixtures import BrowserSession


def _line(full: str, cursor_cell: int) -> helpers.BrailleLine:
    return helpers.BrailleLine(cursor_cell, full, full, "\x00" * len(full))


def _command(session: BrowserSession, name: str) -> tuple[list[str], list[helpers.BrailleLine]]:
    session.orca.call("FlatReviewPresenter", name, True)
    return helpers.capture(session)


@pytest.mark.native_app
def test_review_heading_word_by_word(web_flat_review: BrowserSession) -> None:
    """Tests word-by-word flat review of a web heading."""

    session = web_flat_review
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_2)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    helpers.toggle_flat_review(session)

    full = "Fruit list $l"
    try:
        assert _command(session, "PresentItem") == (["Fruit "], [_line(full, 1)])
        assert _command(session, "GoNextItem") == (["list"], [_line(full, 7)])
        assert _command(session, "PresentLine") == (["Fruit list"], [_line(full, 7)])
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_review_uppercase_and_repeated_word(web_flat_review: BrowserSession) -> None:
    """Tests flat review of a word that is an acronym and one with repeated letters."""

    session = web_flat_review
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    helpers.toggle_flat_review(session)

    full = "NASA AAAA done. $l"
    try:
        assert _command(session, "PresentItem") == (["NASA "], [_line(full, 1)])
        assert _command(session, "GoNextItem") == (["AAAA "], [_line(full, 6)])
        assert _command(session, "GoNextItem") == (["done."], [_line(full, 11)])
        assert _command(session, "PresentLine") == (["NASA AAAA done."], [_line(full, 11)])
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_review_hyphenated_word(web_flat_review: BrowserSession) -> None:
    """Tests that a hyphenated word is reviewed as a single word."""

    session = web_flat_review
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    helpers.toggle_flat_review(session)

    full = "a one-two b. $l"
    try:
        assert _command(session, "PresentItem") == (["a "], [_line(full, 1)])
        assert _command(session, "GoNextItem") == (["one-two "], [_line(full, 3)])
        assert _command(session, "GoNextItem") == (["b."], [_line(full, 11)])
        assert _command(session, "PresentLine") == (["a one-two b."], [_line(full, 11)])
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_spell_and_phonetic_word(web_flat_review: BrowserSession) -> None:
    """Tests spelling and phonetically spelling a reviewed web word."""

    session = web_flat_review
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    helpers.toggle_flat_review(session)

    full = "NASA AAAA done. $l"
    try:
        assert _command(session, "SpellItem") == (["N", "A", "S", "A", " "], [_line(full, 1)])
        assert _command(session, "PhoneticItem") == (
            ["november", "alpha", "sierra", "alpha", " "],
            [_line(full, 1)],
        )
    finally:
        helpers.toggle_flat_review(session)


@pytest.mark.native_app
def test_review_lines_in_nested_tables(web_flat_review: BrowserSession) -> None:
    """Tests line-by-line flat review of content in nested tables."""

    session = web_flat_review
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    tracking = session.orca.get("FlatReviewPresenter", "FocusTracking")
    session.orca.set("FlatReviewPresenter", "FocusTracking", 0)
    helpers.toggle_flat_review(session)

    try:
        assert _command(session, "PresentLine") == (
            ["a one-two b."],
            [_line("a one-two b. $l", 1)],
        )
        assert _command(session, "GoNextLine") == (["Hi there,"], [_line("Hi there, $l", 1)])
        assert _command(session, "GoNextLine") == (["Thank you,"], [_line("Thank you, $l", 1)])
    finally:
        helpers.toggle_flat_review(session)
        session.orca.set("FlatReviewPresenter", "FocusTracking", tracking)


@pytest.mark.native_app
def test_review_links_in_list_items(web_flat_review: BrowserSession) -> None:
    """Tests that flat review presents each list marker and link only once."""

    session = web_flat_review
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_3)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    tracking = session.orca.get("FlatReviewPresenter", "FocusTracking")
    session.orca.set("FlatReviewPresenter", "FocusTracking", 0)
    helpers.toggle_flat_review(session)

    try:
        for command, text in (
            ("GoNextLine", "\u2022  Get Involved"),
            ("GoNextLine", "\u2022  Source Code"),
            ("GoPreviousLine", "\u2022  Get Involved"),
        ):
            spoken, brailled = _command(session, command)
            assert spoken == [text]
            assert brailled[-1] == _line(f"{text} $l", 1)

        full = "\u2022  Get Involved $l"
        assert _command(session, "GoStartOfLine") == (["\u2022"], [_line(full, 1)])
        for command, word, cursor in (
            ("GoNextItem", "Get ", 1),
            ("GoNextItem", "Involved", 5),
            ("GoPreviousItem", "Get ", 1),
        ):
            spoken, brailled = _command(session, command)
            assert spoken == [word]
            assert brailled[-1] == helpers.BrailleLine(
                cursor, full, "Get Involved $l", "\x00" * len(full)
            )
    finally:
        helpers.toggle_flat_review(session)
        session.orca.set("FlatReviewPresenter", "FocusTracking", tracking)


@pytest.mark.native_app
def test_review_named_group(web_flat_review: BrowserSession) -> None:
    """Tests that reviewing a group's name does not speak its child text instead."""

    session = web_flat_review
    helpers.reset_web_state(session)
    keyboard.tap_key(keyboard.KEYSYM_4)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    tracking = session.orca.get("FlatReviewPresenter", "FocusTracking")
    session.orca.set("FlatReviewPresenter", "FocusTracking", 0)
    helpers.toggle_flat_review(session)
    try:
        for command, text in (
            ("GoNextLine", "Review group"),
            ("GoNextLine", "Group contents"),
            ("GoPreviousLine", "Review group"),
            ("GoPreviousLine", "Named region"),
        ):
            spoken, brailled = _command(session, command)
            assert spoken == [text]
            assert brailled[-1] == _line(f"{text} $l", 1)
    finally:
        helpers.toggle_flat_review(session)
        session.orca.set("FlatReviewPresenter", "FocusTracking", tracking)


@pytest.mark.native_app
def test_review_line_switches_languages(web_flat_review: BrowserSession) -> None:
    """Tests language switching within a single flat-review text line."""

    session = web_flat_review
    helpers.reset_web_state(session)
    switching = session.orca.get("SpeechManager", "AutoLanguageSwitching")
    session.orca.set("SpeechManager", "AutoLanguageSwitching", True)
    keyboard.tap_key(keyboard.KEYSYM_5)
    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()

    tracking = session.orca.get("FlatReviewPresenter", "FocusTracking")
    session.orca.set("FlatReviewPresenter", "FocusTracking", 0)
    helpers.toggle_flat_review(session)
    try:
        for command in ("GoNextLine", "PresentLine"):
            session.orca.call("FlatReviewPresenter", command, True)
            records = session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
            spoken = [(r.text, r.language) for r in records if isinstance(r, SpeechRecord)]
            assert spoken == [("Hello ", "en"), ("bonjour", "fr")]
            brailled = [r for r in records if isinstance(r, BrailleRecord)]
            assert brailled[-1].full == "Hello bonjour $l"
            assert brailled[-1].visible == "Hello bonjour $l"
            assert brailled[-1].cursor_cell == 1
            assert brailled[-1].mask == "\x00" * len("Hello bonjour $l")
    finally:
        helpers.toggle_flat_review(session)
        session.orca.set("FlatReviewPresenter", "FocusTracking", tracking)
        session.orca.set("SpeechManager", "AutoLanguageSwitching", switching)


@pytest.mark.native_app
def test_copy_and_append(web_flat_review: BrowserSession) -> None:
    """Copies and appends reviewed lines and characters from a web page."""

    session = web_flat_review
    helpers.reset_web_state(session)
    helpers.move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    helpers.capture(session)
    helpers.toggle_flat_review(session)
    try:
        helpers.check_flat_review_clipboard(session, "NASA AAAA done.", "a one-two b.", "one-two ")
    finally:
        helpers.toggle_flat_review(session)

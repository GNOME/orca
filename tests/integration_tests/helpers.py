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

# pylint: disable=too-many-locals
"""Shared helpers for Orca integration tests, both web and native-app."""

from __future__ import annotations

import contextlib
import glob
import os
import re
import shutil
import subprocess
import time
from typing import TYPE_CHECKING, NamedTuple, TypeVar

import pytest

from orca.output_reader import BrailleRecord, SpeechRecord

from . import version_helpers
from .apps import browser, gtk
from .apps.browser import BROWSERS
from .harness import keyboard, sandbox

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from .orca_fixtures import BrowserSession, NativeAppSession

_Expected = TypeVar("_Expected")
_FIREFOX_CARET_TAB_FIXED = (159, 20261002095017)
_FIREFOX_CARET_TAB_REASON = (
    "Firefox uses stale Tab position after AT-SPI caret movement: "
    "https://bugzilla.mozilla.org/show_bug.cgi?id=2076648"
)


def xfail_firefox_caret_tab() -> pytest.MarkDecorator:
    """Marks tests affected by Firefox's caret/Tab bug on older builds."""

    return pytest.mark.xfail(
        version_helpers.firefox_is_older_than_build(*_FIREFOX_CARET_TAB_FIXED),
        reason=_FIREFOX_CARET_TAB_REASON,
        raises=AssertionError,
        strict=True,
    )


def xfail_firefox_native_select() -> pytest.MarkDecorator:
    """Marks tests affected by Firefox's missing native select values and events."""

    return pytest.mark.xfail(
        browser.selected_browser() == "firefox"
        and not version_helpers.firefox_is_older_than_build(162, 20261110053316)
        and version_helpers.firefox_is_older_than_build(162, 20261116094510),
        reason="Firefox does not expose native select values or value-change events: "
        "https://bugzilla.mozilla.org/show_bug.cgi?id=2091657",
        raises=AssertionError,
        strict=True,
    )


def skip_firefox_caret_tab() -> pytest.MarkDecorator:
    """Skips tests whose setup needs Firefox's caret/Tab fix."""

    return pytest.mark.skipif(
        version_helpers.firefox_is_older_than_build(*_FIREFOX_CARET_TAB_FIXED),
        reason=_FIREFOX_CARET_TAB_REASON,
    )


def expected_for_browser(
    session: BrowserSession, common: _Expected, **overrides: _Expected
) -> _Expected:
    """Selects one expectation, defaulting to the common value for other browsers."""

    for name in overrides:
        if name not in BROWSERS:
            raise ValueError(f"Unknown browser expectation override: {name!r}")
    return overrides.get(session.browser, common)


def expected_for_gtk(common: _Expected, *, gtk4: _Expected) -> _Expected:
    """Selects the exact expectation for the toolkit chosen by Meson."""

    return gtk4 if gtk.is_gtk4() else common


def mathcat_is_installed() -> bool:
    """Returns whether the Orca under test was built with MathCAT."""

    binary = os.environ.get("ORCA_TEST_BINARY") or shutil.which("orca") or ""
    if not binary:
        return False
    prefix = os.path.dirname(os.path.dirname(os.path.realpath(binary)))
    pattern = os.path.join(prefix, "lib*", "python*", "*-packages", "orca", "libmathcat_py*")
    return bool(glob.glob(pattern))


PAN_LEFT_COMMAND = "panBrailleLeftHandler"
PAN_RIGHT_COMMAND = "panBrailleRightHandler"


class BrailleLine(NamedTuple):
    """A braille line: cursor cell, full logical line, visible window, and full-line mask."""

    cursor_cell: int
    full: str
    visible: str
    mask: str | None = None


_PROMPT_QUIESCENCE = 0.1
_ASYNC_QUIESCENCE = 0.5


def _drain(
    session: NativeAppSession, quiescence: float | None, overall: float, wait_async: bool
) -> list[SpeechRecord | BrailleRecord]:
    """Drains output, idle-gated for prompt output and patient for app-delayed output."""

    if wait_async:
        return session.reader.drain(
            quiescence_timeout=_ASYNC_QUIESCENCE if quiescence is None else quiescence,
            overall_timeout=overall,
            first_record_timeout=overall,
            idle_aware=False,
        )
    return session.reader.drain(
        quiescence_timeout=_PROMPT_QUIESCENCE if quiescence is None else quiescence,
        overall_timeout=overall,
    )


def speech(
    session: NativeAppSession,
    *,
    quiescence: float | None = None,
    overall: float = 2.0,
    wait_async: bool = False,
) -> list[str]:
    """Returns the speech captured until the output stream goes quiet."""

    records = _drain(session, quiescence, overall, wait_async)
    return [r.text for r in records if isinstance(r, SpeechRecord)]


def speech_records(
    session: NativeAppSession,
    *,
    quiescence: float | None = None,
    overall: float = 2.0,
    wait_async: bool = False,
) -> list[SpeechRecord]:
    """Returns the speech records captured until the output stream goes quiet."""

    records = _drain(session, quiescence, overall, wait_async)
    return [r for r in records if isinstance(r, SpeechRecord)]


def capture_records(
    session: NativeAppSession,
    *,
    quiescence: float | None = None,
    overall: float = 2.0,
    wait_async: bool = False,
) -> tuple[list[SpeechRecord], list[BrailleLine]]:
    """Returns the (speech records, braille) captured until the output stream goes quiet."""

    records = _drain(session, quiescence, overall, wait_async)
    spoken = [r for r in records if isinstance(r, SpeechRecord)]
    brailled = [
        BrailleLine(r.cursor_cell, r.full, r.visible, r.mask)
        for r in records
        if isinstance(r, BrailleRecord)
    ]
    return spoken, brailled


def capture(
    session: NativeAppSession,
    *,
    quiescence: float | None = None,
    overall: float = 2.0,
    wait_async: bool = False,
) -> tuple[list[str], list[BrailleLine]]:
    """Returns the (speech, braille) captured until the output stream goes quiet."""

    spoken, brailled = capture_records(
        session, quiescence=quiescence, overall=overall, wait_async=wait_async
    )
    return [r.text for r in spoken], brailled


def navigate_during_say_all(
    session: NativeAppSession, utterance: str, key: int
) -> tuple[list[str], list[BrailleLine]]:
    """Presses an arrow while Orca is speaking the given utterance."""

    session.orca.set("SayAllPresenter", "RewindAndFastForwardEnabled", True)
    session.orca.hold_say_all_at(utterance)
    keyboard.tap_key(keyboard.KEYSYM_KP_ADD)
    session.reader.wait_for_speech(utterance)
    session.reader.drain()
    keyboard.tap_key(key)
    return capture(session, wait_async=True)


def say_selection(session: NativeAppSession) -> list[str]:
    """Presents the selected text and returns the speech."""

    session.orca.press_orca_key(keyboard.KEYSYM_UP, extra_modifiers=[keyboard.KEYSYM_SHIFT_L])
    return speech(session)


def tab_and_swallow_presentation(session: NativeAppSession) -> None:
    """Tabs to the next control and throws away everything Orca presented about it."""

    keyboard.tap_key(keyboard.KEYSYM_TAB)
    session.reader.drain(quiescence_timeout=0.1, overall_timeout=2.0)
    session.reader.reset()


def move_to_top(
    session: NativeAppSession, *, quiescence: float = 0.1, overall: float = 2.0
) -> None:
    """Moves to the top of the document and discards the resulting output."""

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_HOME)
    session.reader.drain(quiescence_timeout=quiescence, overall_timeout=overall)
    session.reader.reset()


def focus_window(title_prefix: str | re.Pattern[str], *, dialog: bool = False) -> None:
    """Focuses a window by title prefix or pattern, or its dialog if requested."""

    # pylint: disable-next=import-outside-toplevel
    from Xlib import X, display, error  # type: ignore[import-untyped]

    if isinstance(title_prefix, str):
        title_prefix = re.compile(re.escape(title_prefix))
    connection = display.Display()
    try:
        name_atom = connection.intern_atom("_NET_WM_NAME")
        utf8 = connection.intern_atom("UTF8_STRING")
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            for window in connection.screen().root.query_tree().children:
                try:
                    target = window.get_wm_transient_for() if dialog else window
                    if not target:
                        continue
                    title = target.get_wm_name() or target.get_full_text_property(name_atom, utf8)
                    if not title or not title_prefix.match(title):
                        continue
                    if window.get_attributes().map_state != X.IsViewable:
                        continue
                except error.BadWindow:
                    # A dialog can close between listing the windows and reading its properties.
                    continue
                vanished = error.CatchError(error.BadWindow, error.BadMatch)
                window.configure(stack_mode=X.Above, onerror=vanished)
                window.set_input_focus(X.RevertToParent, X.CurrentTime, onerror=vanished)
                connection.sync()
                if vanished.get_error() is None:
                    return
            time.sleep(0.05)
        raise RuntimeError(f"Window {title_prefix!r} did not appear")
    finally:
        connection.close()


XTERM_TITLE = "Orca test terminal"


@contextlib.contextmanager
def xterm_window(tmp_path: Path) -> Iterator[None]:
    """Opens and focuses a window without an accessible application."""

    binary = shutil.which("xterm")
    if binary is None:
        pytest.skip("xterm is not installed")

    argv = [binary, "-ut", "-T", XTERM_TITLE, "-e", "sleep", "60"]
    with subprocess.Popen(argv, env=sandbox.build_sandbox_env(tmp_path)) as process:
        try:
            focus_window(XTERM_TITLE)
            yield
        finally:
            process.terminate()


def move_to_bottom(
    session: NativeAppSession, *, quiescence: float = 0.1, overall: float = 2.0
) -> None:
    """Moves to the bottom of the document and discards the resulting output."""

    keyboard.press_chord([keyboard.KEYSYM_CONTROL_L], keyboard.KEYSYM_END)
    session.reader.drain(quiescence_timeout=quiescence, overall_timeout=overall)
    session.reader.reset()


def toggle_flat_review(session: NativeAppSession) -> None:
    """Toggles flat review on or off and discards the announcement."""

    keyboard.tap_key(keyboard.KEYSYM_KP_SUBTRACT)
    session.reader.drain(quiescence_timeout=0.1, overall_timeout=2.0)
    session.reader.reset()


@contextlib.contextmanager
def bound_pan_keys(session: NativeAppSession) -> Iterator[tuple[str, str]]:
    """Binds pan-left/right to two free Orca keys for the block, yielding (left, right) keysyms."""

    (left_key, left_mods), (right_key, right_mods) = session.orca.available_keybindings(2)
    session.orca.bind_command(PAN_LEFT_COMMAND, left_key, left_mods)
    session.orca.bind_command(PAN_RIGHT_COMMAND, right_key, right_mods)
    session.orca.refresh_keybindings()
    try:
        yield left_key, right_key
    finally:
        session.orca.unbind_command(PAN_LEFT_COMMAND)
        session.orca.unbind_command(PAN_RIGHT_COMMAND)
        session.orca.refresh_keybindings()


def check_braille_line_navigation(session: NativeAppSession) -> None:
    """Reviews the lines above a final blank line and returns to it using braille."""

    move_to_bottom(session)
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    capture(session)
    try:
        for key, text in (
            ("LNUP", "Last line. $l"),
            ("LNUP", "boundary in the view. $l"),
            ("LNDN", "Last line. $l"),
            ("LNDN", " $l"),
        ):
            session.orca.press_braille_key(key)
            assert capture(session) == ([], [BrailleLine(1, text, text, "\x00" * len(text))])
    finally:
        session.orca.press_braille_key("HOME")
        keyboard.tap_key(keyboard.KEYSYM_BACKSPACE)
        capture(session)


def check_braille_copy(session: NativeAppSession, end: int) -> None:
    """Copies a word and checks that an empty selection leaves it on the clipboard."""

    session.orca.press_braille_key("CUTLINE", end)
    session.reader.drain()
    session.orca.press_orca_key(keyboard.KEYSYM_UP, [keyboard.KEYSYM_SHIFT_L])
    assert capture(session) == (["Selected text is:  pie"], [])
    check_clipboard_contents(session, "pie")

    keyboard.tap_key(keyboard.KEYSYM_HOME)
    capture(session)
    session.orca.press_braille_key("CUTBEGIN", 4)
    capture(session)
    session.orca.press_braille_key("CUTLINE", 4)
    capture(session)
    check_clipboard_contents(session, "pie")


def check_braille_translation(session: NativeAppSession, plain: str, contracted: str) -> None:
    """Turns contractions off and back on without moving the caret."""

    key, modifiers = session.orca.available_keybindings()[0]
    with session.orca.bound_command("contractedBrailleHandler", key, modifiers):
        for line in (plain, contracted):
            session.orca.press_bound_key(key)
            assert capture(session) == (
                [],
                [BrailleLine(1, line, line[:32], "\x00" * len(line))],
            )


def check_braille_home(session: NativeAppSession, line: str) -> None:
    """Pans past the caret and returns to it with the braille Home key."""

    move_to_top(session)
    keyboard.tap_key(keyboard.KEYSYM_DOWN)
    full = line + " $l"
    mask = "\x00" * len(full)
    initial = BrailleLine(1, full, full[:32], mask)
    assert capture(session) == ([line], [initial])

    session.orca.press_braille_key("FWINRT")
    visible = full.removeprefix("Line two has additional words ")[:32]
    assert capture(session) == ([], [BrailleLine(0, full, visible, mask)])

    session.orca.press_braille_key("HOME")
    assert capture(session) == ([], [initial])


def check_clipboard_contents(session: NativeAppSession, expected: str) -> None:
    """Checks what Orca presents when asked for the clipboard contents."""

    session.orca.call("ClipboardPresenter", "PresentClipboardContents", True)
    message = f"Clipboard contains: {expected}"
    line = message.replace("\n", " ")
    assert capture(session) == (
        [message],
        [BrailleLine(0, line, line[:32], "\x00" * len(line))],
    )


def check_flat_review_clipboard(
    session: NativeAppSession, first: str, second: str, word: str
) -> None:
    """Copies and appends reviewed lines, then copies a word and individual characters."""

    def line(text: str, cursor: int = 1) -> BrailleLine:
        full = text.rstrip("\n") + " $l"
        return BrailleLine(cursor, full, full[:32], "\x00" * len(full))

    def check_copy(contents: str, *, append: bool = False) -> None:
        session.orca.press_bound_key(append_key if append else copy_key)
        message = "Appended contents to clipboard." if append else "Copied contents to clipboard."
        assert capture(session) == (
            [message],
            [BrailleLine(0, message, message, "\x00" * len(message))],
        )
        check_clipboard_contents(session, contents)

    (copy_key, copy_mods), (append_key, append_mods) = session.orca.available_keybindings(2)
    with (
        session.orca.bound_command("flatReviewCopyHandler", copy_key, copy_mods),
        session.orca.bound_command("flatReviewAppendHandler", append_key, append_mods),
    ):
        keyboard.tap_key(keyboard.KEYSYM_KP_UP)
        assert capture(session) == ([first], [line(first)])
        check_copy(first.rstrip("\n"))

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
        assert capture(session) == ([second], [line(first), line(second)])
        check_copy(first.rstrip("\n") + "\n" + second.rstrip("\n"), append=True)

        cursor = second.index(word) + 1
        keyboard.tap_key(keyboard.KEYSYM_KP_RIGHT)
        assert capture(session) == ([word], [line(second), line(second, cursor)])
        check_copy(word.rstrip("\n"))

        keyboard.tap_key(keyboard.KEYSYM_KP_DOWN)
        assert capture(session) == ([word[0]], [line(second, cursor), line(second, cursor)])
        check_copy(word[0])

        keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_DOWN)
        assert capture(session) == ([word[1]], [line(second, cursor), line(second, cursor + 1)])
        check_copy(f"{word[0]}\n{word[1]}", append=True)


def check_flat_review_panning(
    session: NativeAppSession, line: str, continuation: str, last_word: str, end_cell: int
) -> None:
    """Pans across a wrapped line and reviews the current word after each pan."""

    move_to_top(session)
    full = line + " $l"
    start = full[:32]
    end = full.removeprefix("Line two has additional words ")[:32]
    wrapped = continuation + " $l"
    keyboard.tap_key(keyboard.KEYSYM_KP_PAGE_UP)
    try:
        assert capture(session) == (
            [line],
            [BrailleLine(1, full, start, "\x00" * len(full))],
        )
        for key, text, visible, cursor, word in (
            ("FWINRT", full, end, 0, "to "),
            ("FWINRT", wrapped, wrapped, 1, continuation.partition(" ")[0] + " "),
            ("FWINLT", full, end, end_cell, last_word),
            ("FWINLT", full, start, 0, "Line "),
        ):
            session.orca.press_braille_key(key)
            spoken, brailled = capture(session)
            assert spoken == []
            assert brailled[-1] == BrailleLine(cursor, text, visible, "\x00" * len(text))

            keyboard.tap_key(keyboard.KEYSYM_KP_BEGIN)
            assert capture(session) == (
                [word],
                [BrailleLine(cursor or 1, text, visible, "\x00" * len(text))],
            )
    finally:
        toggle_flat_review(session)


def check_flat_review_find(session: NativeAppSession, *, newline: str = "") -> None:
    """Searches for "one|three" and reviews both matches."""

    move_to_top(session)
    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE)
    focus_window("Find")
    session.reader.drain()
    keyboard.type_text("one")
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_BACKSLASH)
    keyboard.type_text("three")
    session.reader.drain()
    keyboard.tap_key(keyboard.KEYSYM_RETURN)
    session.reader.drain()
    focus_window("OrcaTextView")

    first = "Line one. $l"
    third = "Line three. $l"
    spoken, brailled = capture(session)
    assert spoken == ["one." + newline]
    assert brailled[-1] == BrailleLine(6, first, first, "\x00" * len(first))

    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE)
    assert capture(session) == (
        ["three." + newline],
        [BrailleLine(6, third, third, "\x00" * len(third))],
    )

    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE, [keyboard.KEYSYM_SHIFT_L])
    assert capture(session) == (
        ["one." + newline],
        [BrailleLine(9 + len(newline), first, first, "\x00" * len(first))],
    )

    session.orca.press_orca_key(keyboard.KEYSYM_KP_DELETE, [keyboard.KEYSYM_SHIFT_L])
    message = "string not found"
    assert capture(session) == (
        [message],
        [BrailleLine(0, message, message, "\x00" * len(message))],
    )
    toggle_flat_review(session)


def check_object_navigation(
    session: NativeAppSession, frame: str, second_cursor: int, entry_details: list[str]
) -> None:
    """Reviews two entries, their sibling button and their parent in both directions."""

    session.reader.drain(quiescence_timeout=0.3, overall_timeout=2.0)
    session.reader.reset()
    parent = f"OrcaTwoEntries application {frame}"

    def check(key: int, expected: list[str], visible: str, cursor: int = 0) -> None:
        session.orca.press_orca_key(key, [keyboard.KEYSYM_CONTROL_L])
        spoken, brailled = capture(session)
        assert spoken == expected
        full = visible
        if cursor:
            full = parent if visible == frame else f"{parent} {visible}"
        assert brailled[-1] == BrailleLine(cursor, full, visible, "\x00" * len(full))

    first = ["text", "Apple pie recipe", *entry_details]
    second = ["text", "Banana bread recipe", *entry_details]
    check(keyboard.KEYSYM_LEFT, ["No previous."], "No previous.")
    check(keyboard.KEYSYM_RIGHT, second, "Banana bread recipe $l", second_cursor)
    check(keyboard.KEYSYM_RIGHT, ["Apply button"], "Apply button", 1)
    check(keyboard.KEYSYM_RIGHT, ["No next."], "No next.")
    check(keyboard.KEYSYM_LEFT, second, "Banana bread recipe $l", second_cursor)
    check(keyboard.KEYSYM_LEFT, first, "Apple pie recipe $l", 17)
    check(keyboard.KEYSYM_DOWN, ["No children."], "No children.")
    check(keyboard.KEYSYM_UP, [frame], frame, 1)
    check(keyboard.KEYSYM_DOWN, first, "Apple pie recipe $l", 17)
    for state in ("disabled", "enabled"):
        message = f"Simplified navigation {state}."
        check(keyboard.KEYSYM_S, [message], message)


def check_progress_updates(session: NativeAppSession) -> None:
    """Ignores an update while the progress bar is hidden and presents the next one."""

    session.orca.set("SpeechPresenter", "ProgressBarSpeechInterval", 0)
    session.orca.set("BraillePresenter", "ProgressBarBrailleInterval", 0)
    session.orca.set("SpeechPresenter", "SpeakProgressBarUpdates", True)
    session.orca.set("BraillePresenter", "BrailleProgressBarUpdates", True)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    assert capture(session, wait_async=True) == ([], [])

    tab_and_swallow_presentation(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    capture(session)
    keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_TAB)
    capture(session)
    keyboard.tap_key(keyboard.KEYSYM_SPACE)
    text = "50% progress bar 1"
    assert capture(session, wait_async=True) == (
        ["Progress bar 1. 50 percent."],
        [BrailleLine(1, text, text, "\x00" * len(text))],
    )


def check_context_menu_reopening(
    session: NativeAppSession,
    speech: list[str],  # pylint: disable=redefined-outer-name
    text: str,
    *,
    shift_f10: bool = False,
    return_message: str | None = None,
) -> tuple[list[str], list[BrailleLine]]:
    """Checks both menu announcements and returns the presentation after the last Escape."""

    session.orca.set("BraillePresenter", "DisplayAncestors", False)
    session.orca.set("BraillePresenter", "PresentMnemonics", False)
    session.orca.set("SpeechPresenter", "SpeakWidgetMnemonic", False)
    for _ in range(2):
        if shift_f10:
            keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_F10)
        else:
            keyboard.tap_key(keyboard.KEYSYM_MENU)
        try:
            # If the menu is silent, let the assertion report what we received.
            with contextlib.suppress(TimeoutError):
                session.reader.wait_for_speech(speech[0], consume=False)
            spoken, brailled = capture(session, quiescence=0.3)
            assert spoken == speech, spoken
            assert brailled and brailled[-1] == BrailleLine(1, text, text, "\x00" * len(text))
        finally:
            keyboard.tap_key(keyboard.KEYSYM_ESCAPE)
        if return_message:
            session.reader.wait_for_speech(return_message, consume=False)
        closed = capture(session, quiescence=0.3)
    return closed


def check_window_information(session: NativeAppSession, title: str) -> None:
    """Checks the title and what Orca reports when there is no status bar or dialog."""

    for key, count, message in (
        (keyboard.KEYSYM_KP_ENTER, 1, title),
        (keyboard.KEYSYM_KP_ENTER, 2, "Status bar not found"),
        (keyboard.KEYSYM_E, 1, "Not in a dialog"),
    ):
        session.orca.press_orca_key(key, click_count=count)
        spoken, brailled = capture(session)
        assert spoken == [message]
        assert brailled[-1] == BrailleLine(0, message, message, "\x00" * len(message))


def check_table_navigation(
    session: NativeAppSession,
    key: int,
    speech: list[str],  # pylint: disable=redefined-outer-name
    braille: list[str],
) -> None:
    """Moves by cell and checks the contents and any coordinate or span messages."""

    keyboard.press_chord([keyboard.KEYSYM_ALT_L, keyboard.KEYSYM_SHIFT_L], key)
    spoken, lines = capture(session, wait_async=True, quiescence=0.25)
    assert spoken == speech
    assert [line.full.strip() for line in lines[-len(braille) :]] == braille


def check_dynamic_header_command(
    session: NativeAppSession, key: int, message: str, *, clear: bool = False
) -> None:
    """Checks the confirmation for setting or clearing a dynamic table header."""

    session.orca.press_orca_key(key, [keyboard.KEYSYM_SHIFT_L], click_count=2 if clear else 1)
    spoken, brailled = capture(session, wait_async=True)
    assert spoken[-1:] == [message], spoken
    assert brailled[-1].full == message, brailled


def pan_to_end_of_line(session: NativeAppSession, *, show_eol: bool) -> None:
    """Pans past the final b to the end-of-line cell."""

    move_to_bottom(session)
    keyboard.tap_key(keyboard.KEYSYM_UP)
    capture(session)
    keyboard.tap_key(keyboard.KEYSYM_HOME)
    capture(session)
    with bound_pan_keys(session) as (_, right):
        session.orca.press_bound_key(right)
        suffix = " $l" if show_eol else " "
        line = "a" * 31 + "b" + suffix
        assert capture(session) == (
            [],
            [BrailleLine(0, line, suffix, "\x00" * len(line))],
        )


def check_cursor_after_routing_to_end(session: NativeAppSession) -> None:
    """Moving left from the end of the line brings the b and its cursor back onto the display."""

    pan_to_end_of_line(session, show_eol=False)
    session.orca.press_routing_key(1)
    capture(session)
    keyboard.tap_key(keyboard.KEYSYM_LEFT)
    spoken, brailled = capture(session)
    assert spoken == ["b"]
    line = brailled[-1]
    assert line.cursor_cell > 0
    assert line.visible[line.cursor_cell - 1] == "b"


def check_routing_to_selection_endpoint(session: NativeAppSession) -> None:
    """Routing to the end of selected text removes its braille underline."""

    for _ in "Line":
        keyboard.press_chord([keyboard.KEYSYM_SHIFT_L], keyboard.KEYSYM_RIGHT)
        _, brailled = capture(session)
    before = brailled[-1]
    assert before.cursor_cell == 5
    assert before.mask == "\xc0" * 4 + "\x00" * (len(before.full) - 4)
    session.orca.press_routing_key(5)
    _, brailled = capture(session, wait_async=True)
    assert say_selection(session) == ["No selected text."]
    assert brailled and brailled[-1] == before._replace(mask="\x00" * len(before.full))


def reset_web_state(session: BrowserSession, *, web_app: bool = False) -> None:
    """Resets settings, focus mode, and caret position to give a web test a known baseline."""

    # Setting the active profile clears all runtime overrides back to their defaults.
    session.orca.set("ProfileManager", "ActiveProfile", "default")

    if not web_app:
        # Return to non-sticky browse mode. A user toggle only clears the sticky flag when
        # it actually changes mode, so sticky browse must round-trip through focus mode
        # rather than no-op on "set browse while already browsing".
        if not session.orca.get("DocumentPresenter", "InFocusMode") and session.orca.get(
            "DocumentPresenter", "BrowseModeIsSticky"
        ):
            session.orca.call("DocumentPresenter", "TogglePresentationMode", False)
        if session.orca.get("DocumentPresenter", "InFocusMode"):
            session.orca.call("DocumentPresenter", "TogglePresentationMode", False)

    move_to_top(session)

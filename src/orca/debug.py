# Orca
#
# Copyright 2005-2008 Sun Microsystems Inc.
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

"""Handles writing debugging messages to the debug file or stderr."""

import contextlib
import contextvars
import inspect
import os
import re
import sys
import threading
import traceback
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import TextIO

LEVEL_OFF = 10000
LEVEL_SEVERE = 1000
LEVEL_WARNING = 900
LEVEL_INFO = 800
LEVEL_ALL = 0

# Leave these as-is for now so as not to break debugging for anyone using orca-customizations.py
# pylint: disable=invalid-name
debugLevel: int = LEVEL_SEVERE
debugFile: TextIO | None = None
# pylint: enable=invalid-name


@dataclass(eq=False, repr=False)
class _PrintingState(threading.local):
    """Tracks nested debug output per thread."""

    active: bool = False


_printing = _PrintingState()


class _TokenFormatter:
    """Holds the function used to turn tokens into human-consumable strings."""

    def __init__(self) -> None:
        self._formatter: Callable[[object], str] = str

    def get_formatter(self) -> Callable[[object], str]:
        """Returns the function used to turn tokens into human-consumable strings."""

        return self._formatter

    def set_formatter(self, formatter: Callable[[object], str]) -> None:
        """Sets the function used to turn tokens into human-consumable strings."""

        self._formatter = formatter


_token_formatter = _TokenFormatter()


def set_token_formatter(formatter: Callable[[object], str]) -> None:
    """Sets the function used to turn tokens into human-consumable strings."""

    _token_formatter.set_formatter(formatter)


def token_as_string(token: object) -> str:
    """Returns token as a human-consumable string."""

    return _token_formatter.get_formatter()(token)


_obscure_output = contextvars.ContextVar("obscure_output", default=False)


@contextlib.contextmanager
def obscure_output() -> Iterator[None]:
    """Temporarily mask text passed to output_text()."""

    token = _obscure_output.set(True)
    try:
        yield
    finally:
        _obscure_output.reset(token)


def output_text(text: str) -> str:
    """Returns the text to include in debug output."""

    return "(obscured)" if _obscure_output.get() else text


def print_exception(level: int) -> None:
    """Prints out information regarding the current exception."""
    if level >= debugLevel:
        _print_text(level)
        traceback.print_exc(100, debugFile)
        _print_text(level)


def print_tokens(
    level: int,
    tokens: Sequence[object],
    *,
    timestamp: bool = False,
    stack: bool = False,
) -> None:
    """Prints out each token as a human-consumable string."""

    if level < debugLevel:
        return

    text = _join_tokens([token_as_string(token) for token in tokens])
    _print_text(level, text, timestamp=timestamp, stack=stack)


def _join_tokens(strings: list[str]) -> str:
    """Joins token strings, where nothing already separates them, with a space."""

    text = ""
    for i, string in enumerate(strings):
        already_apart = (
            text.endswith(("'", "=", "(", "["))
            or text[-1:].isspace()
            or string.startswith("'")
            or string[:1].isspace()
        )
        if i and not already_apart:
            text += " "
        text += string
    return re.sub(r" (?=[,.:)\]])(?![\n])", "", text)


def print_message(level: int, text: str, *, timestamp: bool = False, stack: bool = False) -> None:
    """Prints out text."""

    if level < debugLevel:
        return

    _print_text(level, text, timestamp=timestamp, stack=stack)


def shutdown() -> None:
    """Flushes debugFile and fsyncs it so no buffered writes are lost on exit."""

    if debugFile is None:
        return
    with contextlib.suppress(OSError):
        debugFile.flush()
        os.fsync(debugFile.fileno())


def _stack_as_string(max_frames: int = 4) -> str:
    callers = []
    current_module = inspect.getmodule(inspect.currentframe())
    stack = inspect.stack()
    for i in range(1, len(stack)):
        frame = stack[i]
        module = inspect.getmodule(frame[0])
        if module == current_module:
            continue
        if frame.function == "main":
            continue
        if module is None or module.__name__ is None:
            continue
        callers.append(frame)
        if len(callers) >= max_frames:
            break

    callers.reverse()
    return " > ".join(map(token_as_string, callers))


def _print_text(
    level: int, text: str = "", *, timestamp: bool = False, stack: bool = False
) -> None:
    if level < debugLevel:
        return

    # Prevent reentrancy.
    if _printing.active:
        return

    _printing.active = True

    try:
        if timestamp:
            text = text.replace("\n", f"\n{' ' * 18}")
            local_time = datetime.now(tz=UTC).astimezone()
            text = f"{local_time.strftime('%H:%M:%S.%f')} - {text}"
        if stack:
            text += f" {_stack_as_string()}"

        if debugFile:
            try:
                debugFile.write(f"{text}\n")
            except (AttributeError, OSError):
                return
            except (TypeError, ValueError, UnicodeEncodeError) as error:
                text = f"Exception trying to write text to file: {error}"
                with contextlib.suppress(
                    AttributeError, OSError, TypeError, ValueError, UnicodeEncodeError
                ):
                    debugFile.write(f"{text}\n")
            if level >= LEVEL_SEVERE:
                with contextlib.suppress(
                    AttributeError, OSError, TypeError, ValueError, UnicodeEncodeError
                ):
                    sys.stderr.write(f"{text}\n")
        else:
            try:
                sys.stderr.write(f"{text}\n")
            except (AttributeError, OSError):
                return
            except (TypeError, ValueError, UnicodeEncodeError) as error:
                text = f"Exception trying to write text to stderr: {error}"
                with contextlib.suppress(
                    AttributeError, OSError, TypeError, ValueError, UnicodeEncodeError
                ):
                    sys.stderr.write(f"{text}\n")
    finally:
        _printing.active = False

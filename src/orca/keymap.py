# Orca
#
# Copyright 2005-2008 Sun Microsystems Inc.
# Copyright 2026 Igalia, S.L.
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

"""Looks up keys in the keyboard's current keymap."""

from __future__ import annotations

import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk


class Keymap:
    """Answers questions about which keys produce what in the current keymap."""

    def __init__(self) -> None:
        self._keycodes: dict[str, tuple[int, int]] = {}

    def get_keycodes(self, keysym: str) -> tuple[int, int]:
        """Returns the keyval and keycode for the named key."""

        # The keycode is how a command still works when its key produces a different character,
        # such as h for next heading in a Russian layout.

        if not keysym:
            return (0, 0)

        if keysym not in self._keycodes:
            keymap = Gdk.Keymap.get_default()  # pylint: disable=no-value-for-parameter

            # TODO - JD: Can this ever happen? For a name it does not know, Gdk returns
            # Gdk.KEY_VoidSymbol, not 0.
            keyval = Gdk.keyval_from_name(keysym)
            if keyval == 0:
                return (0, 0)

            # More than one key can produce a keysym. Use the key in group 0, whatever its
            # shift level.
            self._keycodes[keysym] = (keyval, 0)
            _success, entries = keymap.get_entries_for_keyval(keyval)

            for entry in entries:
                if entry.group == 0:
                    self._keycodes[keysym] = (keyval, entry.keycode)
                    break
                # TODO - JD: This can never be true: the entry was just set to (keyval, 0) and
                # keyval is not 0. So a keysym with no key in group 0 gets keycode 0. That happens
                # when a non-Latin layout is first in the input sources: with Russian first, "h"
                # is only in the later groups. Before commit 04c386d31 the first key found was used.
                if self._keycodes[keysym] == (0, 0):
                    self._keycodes[keysym] = (keyval, entries[0].keycode)

        return self._keycodes[keysym]

    def get_key_name(self, keycode: int) -> str:
        """Returns the name of the key with this keycode, ignoring any modifiers."""

        keymap = Gdk.Keymap.get_default()  # pylint: disable=no-value-for-parameter
        _success, _keys, keyvals = keymap.get_entries_for_keycode(keycode)
        return Gdk.keyval_name(keyvals[0])


_keymap: Keymap = Keymap()


def get_keymap() -> Keymap:
    """Returns the keymap singleton."""

    return _keymap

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

# pylint: disable=too-many-instance-attributes
# pylint: disable=too-many-arguments

"""Provides support for defining keybindings and matching them to input events."""

from __future__ import annotations

import gi

gi.require_version("Atspi", "2.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Atspi, Gdk

from . import ax_device_manager, debug, keymap, keynames

MODIFIER_ORCA = 8
NO_MODIFIER_MASK = 0
ALT_MODIFIER_MASK = 1 << Atspi.ModifierType.ALT
CTRL_MODIFIER_MASK = 1 << Atspi.ModifierType.CONTROL
ORCA_MODIFIER_MASK = 1 << MODIFIER_ORCA
ORCA_ALT_MODIFIER_MASK = 1 << MODIFIER_ORCA | 1 << Atspi.ModifierType.ALT
ORCA_CTRL_MODIFIER_MASK = 1 << MODIFIER_ORCA | 1 << Atspi.ModifierType.CONTROL
ORCA_CTRL_ALT_MODIFIER_MASK = (
    1 << MODIFIER_ORCA | 1 << Atspi.ModifierType.CONTROL | 1 << Atspi.ModifierType.ALT
)
ORCA_SHIFT_MODIFIER_MASK = 1 << MODIFIER_ORCA | 1 << Atspi.ModifierType.SHIFT
ORCA_ALT_SHIFT_MODIFIER_MASK = (
    1 << MODIFIER_ORCA | 1 << Atspi.ModifierType.ALT | 1 << Atspi.ModifierType.SHIFT
)
SHIFT_MODIFIER_MASK = 1 << Atspi.ModifierType.SHIFT
SHIFT_ALT_MODIFIER_MASK = 1 << Atspi.ModifierType.SHIFT | 1 << Atspi.ModifierType.ALT
CTRL_SHIFT_MODIFIER_MASK = 1 << Atspi.ModifierType.CONTROL | 1 << Atspi.ModifierType.SHIFT
CTRL_ALT_MODIFIER_MASK = 1 << Atspi.ModifierType.CONTROL | 1 << Atspi.ModifierType.ALT
SHIFT_ALT_CTRL_MODIFIER_MASK = (
    1 << Atspi.ModifierType.SHIFT | 1 << Atspi.ModifierType.CONTROL | 1 << Atspi.ModifierType.ALT
)
ALTGR_MODIFIER_MASK = 1 << 7
NON_LOCKING_MODIFIER_MASK = (
    1 << Atspi.ModifierType.SHIFT
    | 1 << Atspi.ModifierType.ALT
    | 1 << Atspi.ModifierType.CONTROL
    | 1 << Atspi.ModifierType.META3
    | ALTGR_MODIFIER_MASK
    | 1 << MODIFIER_ORCA
)
DEFAULT_MODIFIER_MASK = NON_LOCKING_MODIFIER_MASK


def get_modifier_names(mods: int) -> str:
    """Returns the modifier names of a numeric modifier mask as a human-consumable string."""

    text = ""
    if mods & ORCA_MODIFIER_MASK:
        name = keynames.get_key_name("Orca")
        assert name
        text += name + "+"
    if mods & (1 << Atspi.ModifierType.META3):
        name = keynames.get_key_name("Super")
        assert name
        text += name + "+"
    if mods & ALT_MODIFIER_MASK:
        name = keynames.get_key_name("Alt")
        assert name
        text += name + "+"
    if mods & CTRL_MODIFIER_MASK:
        name = keynames.get_key_name("Control")
        assert name
        text += name + "+"
    if mods & ALTGR_MODIFIER_MASK:
        name = keynames.get_key_name("ISO_Level3_Shift")
        assert name
        text += name + "+"
    if mods & SHIFT_MODIFIER_MASK:
        name = keynames.get_key_name("Shift")
        assert name
        text += name + "+"
    return text


class KeyBinding:
    """A single key binding, consisting of a keysymstring, modifiers, and click count."""

    def __init__(self, keysymstring: str, modifiers: int, click_count: int = 1) -> None:
        self._keysymstring: str = keysymstring
        self._modifier_mask: int = DEFAULT_MODIFIER_MASK
        self._modifiers: int = modifiers
        self._click_count: int = click_count
        self._keycode: int = 0
        self._keyval: int = 0
        self._grab_ids: list[int] = []

    def __str__(self) -> str:
        return (
            f"BINDING: {self._keysymstring} mods={self._modifiers} "
            f"clicks={self._click_count} grab ids={self._grab_ids}"
        )

    @property
    def keysymstring(self) -> str:
        """Returns the bound keysym name."""

        return self._keysymstring

    @property
    def modifiers(self) -> int:
        """Returns the modifiers required by this binding."""

        return self._modifiers

    @property
    def modifier_mask(self) -> int:
        """Returns the modifiers to check when matching a key."""

        return self._modifier_mask

    @property
    def click_count(self) -> int:
        """Returns the number of presses required by this binding."""

        return self._click_count

    @property
    def keycode(self) -> int:
        """Returns the cached hardware keycode."""

        return self._keycode

    @property
    def keyval(self) -> int:
        """Returns the cached key value."""

        return self._keyval

    @staticmethod
    def _create_key_definitions(
        keyval: int,
        modifiers: int,
        orca_modifiers: list[str],
    ) -> list[Atspi.KeyDefinition]:
        """Returns a list of Atspi key definitions for the given keyval and modifiers."""

        ret = []
        if modifiers & ORCA_MODIFIER_MASK:
            modifier_list = []
            other_modifiers = modifiers & ~ORCA_MODIFIER_MASK
            device_manager = ax_device_manager.get_manager()
            for key in orca_modifiers:
                mod_keyval, mod_keycode = keymap.get_keymap().get_keycodes(key)
                if mod_keycode == 0 and key == "Shift_Lock":
                    mod_keyval, mod_keycode = keymap.get_keymap().get_keycodes("Caps_Lock")
                mod = device_manager.map_keysym_to_modifier(mod_keyval)
                if mod:
                    modifier_list.append(mod | other_modifiers)
        else:
            modifier_list = [modifiers]
        for mod in modifier_list:
            kd = Atspi.KeyDefinition()
            kd.keysym = keyval
            kd.modifiers = mod
            ret.append(kd)
        return ret

    def resolve_keycodes(self) -> None:
        """Looks up and stores the key value and hardware keycode for this binding."""

        self._keyval, self._keycode = keymap.get_keymap().get_keycodes(self._keysymstring)

    def matches(self, keyval: int, keycode: int, modifiers: int) -> bool:
        """Returns true if this key binding matches the given keycode and modifier state."""

        if not self._keycode:
            self.resolve_keycodes()

        # Prefer keyval matching (layout-correct for QWERTZ, AZERTY, Dvorak, etc.).
        # Fall back to keycode when a modifier changes the keyval (Shift: 'h' vs
        # 'H', AltGr: 'period' vs 'periodcentered'), when an Orca-modifier
        # command uses a key whose layout maps a different base character
        # (AZERTY: Orca+7/8/9 produce Orca+'è'/'_'/'ç'), when no non-locking
        # modifiers are present and the layout itself changed the keyval
        # (AZERTY: '&' on the '1' key), or for non-Latin layouts where the
        # keyval is outside the Latin range.
        if self._keyval == keyval or (
            self._keycode == keycode
            and (
                keyval > 0xFF
                or modifiers & (SHIFT_MODIFIER_MASK | ALTGR_MODIFIER_MASK | ORCA_MODIFIER_MASK)
                or not (modifiers & NON_LOCKING_MODIFIER_MASK)
            )
        ):
            result = modifiers & self._modifier_mask
            return result == self._modifiers

        return False

    def as_string(self) -> str:
        """Returns a more human-consumable string representing this binding."""

        mods = get_modifier_names(self._modifiers)
        click_count = keynames.get_click_count_string(self._click_count)
        keysym = self._keysymstring
        string = f"{mods}{keysym} {click_count}"
        return string.strip()

    def key_definitions(self, orca_modifiers: list[str]) -> list[Atspi.KeyDefinition]:
        """return a list of Atspi key definitions for the given binding."""

        ret = []
        if not self._keycode:
            self.resolve_keycodes()
        ret.extend(self._create_key_definitions(self._keyval, self._modifiers, orca_modifiers))
        # We need to bind the uppercase keysyms if requested, as well as the lowercase
        # ones, because keysyms represent characters, not key locations.
        if self._modifiers & SHIFT_MODIFIER_MASK:
            if (upper_keyval := Gdk.keyval_to_upper(self._keyval)) != self._keyval:
                ret.extend(
                    self._create_key_definitions(upper_keyval, self._modifiers, orca_modifiers),
                )
        return ret

    def get_grab_ids(self) -> list[int]:
        """Returns the grab IDs for this KeyBinding."""

        return self._grab_ids

    def set_grab_ids(self, grab_ids: list[int]) -> None:
        """Sets the grab IDs for this KeyBinding."""

        self._grab_ids = grab_ids

    def has_grabs(self) -> bool:
        """Returns True if there are existing grabs associated with this KeyBinding."""

        return bool(self._grab_ids)

    def add_grabs(self, orca_modifiers: list[str]) -> None:
        """Adds key grabs for this KeyBinding."""

        if self._grab_ids:
            tokens = ["KEYBINDINGS:", self, "already has grabs."]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return

        manager = ax_device_manager.get_manager()
        for kd in self.key_definitions(orca_modifiers):
            grab_id = manager.add_key_grab(kd, None)
            # When we have double/triple-click bindings, the single-click binding will be
            # registered first, and subsequent attempts to register what is externally the
            # same grab will fail. If we only have a double/triple-click, it succeeds.
            # A grab id of 0 indicates failure.
            if grab_id == 0:
                tokens = [
                    "KEYBINDINGS: AT-SPI returned grab id 0 for",
                    self,
                    "keysym=",
                    kd.keysym,
                    "keycode=",
                    kd.keycode,
                    "modifiers=",
                    kd.modifiers,
                ]
                debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
                continue
            self._grab_ids.append(grab_id)

    def remove_grabs(self) -> None:
        """Removes key grabs for this KeyBinding."""

        manager = ax_device_manager.get_manager()
        for grab_id in self._grab_ids:
            manager.remove_key_grab(grab_id)
        self._grab_ids = []

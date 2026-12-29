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

# pylint: disable=no-member

"""Two top-level windows for cross-window flat review tests."""

import sys

import gi

gi.require_version("Gdk", "4.0")
gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, GLib, Gtk

APP_TITLE = "OrcaTwoWindows"

TEXT_VIEW_LINES = "First line.\nSecond line.\nThird line."


def main() -> int:
    """Shows the first window and runs the GTK main loop."""

    Gtk.init()
    loop = GLib.MainLoop()
    GLib.set_prgname(APP_TITLE)

    second_window = Gtk.Window()
    second_window.set_title("Second")
    second_window.set_default_size(300, 100)
    second_window.set_decorated(False)
    second_entry = Gtk.Entry()
    second_entry.set_text("Second window entry")
    second_entry.update_property([Gtk.AccessibleProperty.LABEL], ["Sent"])
    second_window.set_child(second_entry)

    first_window = Gtk.Window()
    first_window.set_title("First")
    first_window.set_default_size(300, 100)
    first_window.set_decorated(False)
    text_view = Gtk.TextView()
    text_view.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    buffer = text_view.get_buffer()
    buffer.set_text(TEXT_VIEW_LINES)
    buffer.place_cursor(buffer.get_start_iter())
    first_window.set_child(text_view)

    dialog = Gtk.Dialog(title="Find")
    dialog.set_decorated(False)
    dialog_entry = Gtk.Entry()
    dialog_entry.set_text("Orange")
    dialog_entry.update_property([Gtk.AccessibleProperty.LABEL], ["Find"])
    dialog.get_content_area().append(dialog_entry)

    def on_key(
        _controller: Gtk.EventControllerKey, keyval: int, _keycode: int, _state: Gdk.ModifierType
    ) -> bool:
        if keyval == Gdk.KEY_F2:
            second_window.present()
            second_entry.grab_focus()
            return True
        if keyval == Gdk.KEY_F3:
            first_window.present()
            text_view.grab_focus()
            return True
        if keyval == Gdk.KEY_F4:
            dialog.present()
            return True
        if keyval == Gdk.KEY_F5:
            second_window.set_title("Draft: Second window entry")
            return True
        if keyval == Gdk.KEY_F6:
            is_draft = second_window.get_title() == "Draft: Second window entry"
            second_window.set_title("Draft: Second window" if is_draft else "Sent")
            return True
        return False

    for window in (first_window, second_window, dialog):
        controller = Gtk.EventControllerKey()
        controller.connect("key-pressed", on_key)
        window.add_controller(controller)
    first_window.connect("close-request", lambda _window: loop.quit())
    first_window.connect("map", lambda _widget: text_view.grab_focus())

    first_window.present()
    loop.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())

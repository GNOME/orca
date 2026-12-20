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
# pylint: disable=no-value-for-parameter

"""A GTK4 window whose buttons make an announcement and move focus."""

import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk

APP_TITLE = "OrcaAnnouncement"


def main() -> int:
    """Shows the window and runs the GTK main loop."""

    Gtk.init()
    loop = GLib.MainLoop()
    GLib.set_prgname(APP_TITLE)

    window = Gtk.Window()
    window.set_title("Notices")
    window.set_default_size(400, 200)
    window.set_resizable(False)
    window.set_decorated(False)
    window.connect("close-request", lambda _window: loop.quit())

    delete = Gtk.Button(label="Delete")
    undo = Gtk.Button(label="Undo")

    def on_delete_clicked(button: Gtk.Button) -> None:
        button.announce("Event deleted", Gtk.AccessibleAnnouncementPriority.HIGH)
        undo.grab_focus()

    delete.connect("clicked", on_delete_clicked)
    undo.connect("clicked", lambda _button: delete.grab_focus())
    shortcuts = Gtk.ShortcutController()
    shortcuts.set_scope(Gtk.ShortcutScope.GLOBAL)
    shortcuts.add_shortcut(
        Gtk.Shortcut.new(
            Gtk.ShortcutTrigger.parse_string("<Control>z"), Gtk.SignalAction.new("clicked")
        )
    )
    undo.add_controller(shortcuts)

    error = Gtk.Button(label="Show error")

    def on_error_clicked(_button: Gtk.Button) -> None:
        Gtk.AlertDialog(message="Could not save the file").show(window)

    error.connect("clicked", on_error_clicked)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    for button in (delete, undo, error):
        box.append(button)
    window.set_child(box)

    def on_map(_widget: Gtk.Widget) -> None:
        delete.grab_focus()

    window.connect("map", on_map)
    window.present()
    loop.run()
    return 0


if __name__ == "__main__":
    sys.exit(main())

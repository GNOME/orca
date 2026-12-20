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

"""A GTK3 window whose buttons make an announcement and move focus."""

import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Atk", "1.0")
from gi.repository import Atk, GLib, Gtk

APP_TITLE = "OrcaAnnouncement"


def _create_details_button() -> Gtk.Button:
    """Creates a button that opens a popover exposed as a dialog."""

    details = Gtk.Button(label="Details")
    popup = Gtk.Popover.new(details)
    popup.get_accessible().set_role(Atk.Role.DIALOG)
    popup.add(Gtk.Label(label="Working in offline mode"))
    popup.get_child().show()
    details.connect("clicked", lambda _button: popup.popup())
    return details


def main() -> int:
    """Shows the window and runs the GTK main loop."""

    GLib.set_prgname(APP_TITLE)

    window = Gtk.Window()
    window.set_title("Notices")
    window.set_default_size(400, 200)
    window.set_resizable(False)
    window.set_decorated(False)
    window.connect("destroy", Gtk.main_quit)

    delete = Gtk.Button(label="Delete")
    undo = Gtk.Button(label="Undo")

    def on_delete_clicked(button: Gtk.Button) -> None:
        button.get_accessible().emit("announcement", "Event deleted")
        undo.grab_focus()

    delete.connect("clicked", on_delete_clicked)
    undo.connect("clicked", lambda _button: delete.grab_focus())
    accelerators = Gtk.AccelGroup()
    window.add_accel_group(accelerators)
    key, modifiers = Gtk.accelerator_parse("<Control>z")
    undo.add_accelerator("clicked", accelerators, key, modifiers, Gtk.AccelFlags.VISIBLE)

    error = Gtk.Button(label="Show error")

    def on_error_clicked(_button: Gtk.Button) -> None:
        dialog = Gtk.MessageDialog(
            transient_for=window,
            modal=True,
            message_type=Gtk.MessageType.ERROR,
            buttons=Gtk.ButtonsType.CLOSE,
            text="Could not save the file",
        )
        dialog.connect("response", lambda widget, _response: widget.destroy())
        dialog.show()

    error.connect("clicked", on_error_clicked)
    info = Gtk.InfoBar()
    info.get_content_area().add(Gtk.Label(label="Check your connection"))
    info.set_no_show_all(True)
    info.get_content_area().show_all()
    toggle = Gtk.Button(label="Toggle info bar")
    toggle.connect("clicked", lambda _button: info.set_visible(not info.get_visible()))

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    for button in (delete, undo, error, toggle, info, _create_details_button()):
        box.pack_start(button, False, False, 0)
    window.add(box)

    def on_map(_widget: Gtk.Widget) -> None:
        delete.grab_focus()

    window.connect("map", on_map)
    window.show_all()
    window.present()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())

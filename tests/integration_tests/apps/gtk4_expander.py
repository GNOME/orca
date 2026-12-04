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

"""A GTK4 expander containing text and controls."""

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk

APP_TITLE = "OrcaExpander"


def main() -> int:
    """Shows the expander and runs the GTK main loop."""

    Gtk.init()
    loop = GLib.MainLoop()
    GLib.set_prgname(APP_TITLE)
    window = Gtk.Window()
    window.set_default_size(400, 200)
    window.set_resizable(False)
    window.set_decorated(False)
    window.connect("close-request", lambda _window: loop.quit())

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    start = Gtk.Button(label="Start")
    details = Gtk.Expander(label="Details")
    panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    selectable = Gtk.Label(label="This label is selectable!")
    selectable.set_selectable(True)
    terms = Gtk.TextView()
    terms.set_editable(False)
    terms.set_accepts_tab(False)
    buffer = terms.get_buffer()
    buffer.set_text(
        "Terms of service\n"
        "Please read these terms.\n"
        "Keep your account secure.\n"
        "Respect other users.\n"
        "Report any problems.\n"
        "End of terms."
    )
    buffer.place_cursor(buffer.get_start_iter())
    scroller = Gtk.ScrolledWindow()
    scroller.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroller.set_min_content_height(48)
    scroller.set_child(terms)
    for widget in (
        Gtk.Label(label="Hello world"),
        selectable,
        scroller,
        Gtk.CheckButton(label="I read and agreed to everything!"),
    ):
        panel.append(widget)
    details.set_child(panel)
    for widget in (start, details, Gtk.Button(label="Done")):
        box.append(widget)
    window.set_child(box)
    window.connect("map", lambda _widget: start.grab_focus())
    window.present()
    loop.run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

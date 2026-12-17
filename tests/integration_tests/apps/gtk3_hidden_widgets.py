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

"""A GTK3 window with controls to change and show or hide other widgets."""

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

APP_TITLE = "OrcaHiddenWidgets"


def main() -> int:
    """Shows the window and runs the GTK main loop."""

    GLib.set_prgname(APP_TITLE)
    window = Gtk.Window()
    window.set_default_size(400, 200)
    window.set_resizable(False)
    window.set_decorated(False)
    window.connect("destroy", Gtk.main_quit)

    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    update_button = Gtk.Button(label="Update")
    show_button = Gtk.Button(label="Show")
    progress = Gtk.ProgressBar()
    progress.set_no_show_all(True)
    update_button.connect(
        "clicked", lambda _: progress.set_fraction(progress.get_fraction() + 0.25)
    )
    show_button.connect("clicked", lambda _: progress.show())

    store = Gtk.TreeStore(str)
    team = store.append(None, ["Team"])
    store.append(team, ["Ada"])
    store.append(team, ["Grace"])
    tree = Gtk.TreeView(model=store)
    tree.append_column(Gtk.TreeViewColumn("People", Gtk.CellRendererText(), text=0))
    expand = Gtk.Button(label="Toggle expansion")
    toggle = Gtk.Button(label="Toggle tree visibility")

    def toggle_expansion(_button: Gtk.Button) -> None:
        path = Gtk.TreePath.new_first()
        if tree.row_expanded(path):
            tree.collapse_row(path)
        else:
            tree.expand_row(path, False)

    expand.connect("clicked", toggle_expansion)
    toggle.connect("clicked", lambda _: tree.set_visible(not tree.get_visible()))
    for widget in (update_button, show_button, progress, tree, expand, toggle):
        box.add(widget)
    window.add(box)
    window.connect("map", lambda _widget: update_button.grab_focus())
    window.show_all()
    window.present()
    Gtk.main()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

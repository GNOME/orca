# Orca
#
# Copyright 2005-2008 Sun Microsystems Inc.
# Copyright 2013 Igalia, S.L.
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

"""Custom script for Evolution."""

from __future__ import annotations

from typing import TYPE_CHECKING

from orca import debug, focus_manager
from orca.ax_object import AXObject
from orca.ax_utilities import AXUtilities
from orca.event_utilities import EventUtilities
from orca.scripts.toolkits import WebKitGTK

from .braille_generator import BrailleGenerator
from .script_utilities import Utilities
from .speech_generator import SpeechGenerator

if TYPE_CHECKING:
    import gi

    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi


class Script(WebKitGTK.Script):
    """Custom script for Evolution."""

    # For the no-such-function when the function is only in the subclass.
    utilities: Utilities

    def _create_braille_generator(self) -> BrailleGenerator:
        """Creates and returns the braille generator for this script."""

        return BrailleGenerator(self)

    def _create_speech_generator(self) -> SpeechGenerator:
        """Creates and returns the speech generator for this script."""

        return SpeechGenerator(self)

    def get_utilities(self) -> Utilities:
        """Returns the utilities for this script."""

        return Utilities(self)

    def _on_active_descendant_changed(self, event: Atspi.Event) -> bool:
        """Recovers the current cell when the message list reports a deleted message."""

        if event.any_data and AXUtilities.is_tree_table(event.source):
            child = AXObject.get_active_descendant_checked(event.source, event.any_data)
            if child is not None and child != event.any_data:
                if not EventUtilities.is_from_other_tree(event):
                    focus_manager.get_manager().set_locus_of_focus(event, child)
                return True

        return super()._on_active_descendant_changed(event)

    def _on_busy_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:busy accessibility events."""

        if self.utilities.is_ignorable_event_from_document_preview(event):
            msg = "EVOLUTION: Ignoring event from document preview"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        msg = "EVOLUTION: Passing event to super class for processing."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return super()._on_busy_changed(event)

    def _on_caret_moved(self, event: Atspi.Event) -> bool:
        """Callback for object:text-caret-moved accessibility events."""

        if self.utilities.is_ignorable_event_from_document_preview(event):
            msg = "EVOLUTION: Ignoring event from document preview"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        msg = "EVOLUTION: Passing event to super class for processing."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return super()._on_caret_moved(event)

    def _on_focused_changed(self, event: Atspi.Event) -> bool:
        """Callback for object:state-changed:focused accessibility events."""

        if self.utilities.is_ignorable_event_from_document_preview(event):
            msg = "EVOLUTION: Ignoring event from document preview"
            debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
            return True

        # TODO - JD: Figure out what's causing this in Evolution or WebKit and file a bug.
        # When the selected message changes and the preview panel is showing, a panel with the
        # `iframe` tag claims focus. We don't want to update our location in response.
        if AXUtilities.is_internal_frame(event.source):
            tokens = ["EVOLUTION: Ignoring event from internal frame", event.source]
            debug.print_tokens(debug.LEVEL_INFO, tokens, timestamp=True)
            return True

        msg = "EVOLUTION: Passing event to super class for processing."
        debug.print_message(debug.LEVEL_INFO, msg, timestamp=True)
        return super()._on_focused_changed(event)

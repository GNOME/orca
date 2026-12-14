# Unit tests for flat_review_presenter.py methods.
#
# Copyright 2025 Igalia, S.L.
# Author: Joanmarie Diggs <jdiggs@igalia.com>
#
# This program is free software; you can redistribute it and/or modify
# it under the terms of the GNU Lesser General Public License as published by
# the Free Software Foundation; either version 2.1 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU Lesser General Public License for more details.
#
# You should have received a copy of the GNU Lesser General Public License
# along with this program; if not, write to the Free Software Foundation,
# Inc., 51 Franklin Street, Fifth Floor, Boston, MA  02110-1301, USA.

# pylint: disable=import-outside-toplevel
# pylint: disable=protected-access

"""Unit tests for flat_review_presenter.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext


@pytest.mark.unit
class TestFlatReviewPresenter:
    """Test FlatReviewPresenter class methods."""

    @pytest.fixture(autouse=True)
    def _setup_dependencies(self, test_context: OrcaTestContext) -> None:
        """Isolate flat review from the desktop and input devices."""

        test_context.setup_shared_dependencies(
            [
                "orca.flat_review",
                "orca.input_event_manager",
                "orca.event_manager",
                "orca.braille_presenter",
                "orca.speech_presenter",
                "orca.presentation_manager",
                "orca.ax_utilities",
                "orca.event_utilities",
            ]
        )

    @pytest.mark.parametrize("event_kind", ["insertion", "caret"])
    def test_unpresentable_automatic_change_preserves_location(
        self,
        test_context: OrcaTestContext,
        event_kind: str,
    ) -> None:
        """Test an unpresentable automatic change does not move the review location."""

        from orca.enums import TextEventReason
        from orca.event_utilities import EventUtilities
        from orca.flat_review_presenter import FlatReviewPresenter, FocusTracking

        presenter = FlatReviewPresenter()
        presenter.get_focus_tracking = test_context.Mock(return_value=FocusTracking.ON.value)
        insertion = test_context.Mock() if event_kind == "insertion" else None
        caret = test_context.Mock() if event_kind == "caret" else None
        test_context.patch_object(
            EventUtilities,
            "get_text_event_reason",
            return_value=TextEventReason.AUTO_INSERTION_UNPRESENTABLE,
        )

        assert not presenter._change_invalidates_location(insertion, caret)

    @pytest.mark.parametrize("event_kind", ["insertion", "caret"])
    def test_typing_change_invalidates_location(
        self,
        test_context: OrcaTestContext,
        event_kind: str,
    ) -> None:
        """Test a change caused by typing moves flat review when tracking is on."""

        from orca.enums import TextEventReason
        from orca.event_utilities import EventUtilities
        from orca.flat_review_presenter import FlatReviewPresenter, FocusTracking

        presenter = FlatReviewPresenter()
        presenter.get_focus_tracking = test_context.Mock(return_value=FocusTracking.ON.value)
        insertion = test_context.Mock() if event_kind == "insertion" else None
        caret = test_context.Mock() if event_kind == "caret" else None
        test_context.patch_object(
            EventUtilities,
            "get_text_event_reason",
            return_value=TextEventReason.TYPING,
        )

        assert presenter._change_invalidates_location(insertion, caret)

    def test_context_caching_behavior(self, test_context: OrcaTestContext) -> None:
        """Reuse the context without checking for stale content during the same input event."""

        from orca import ax_utilities, flat_review, input_event_manager
        from orca.flat_review_presenter import FlatReviewPresenter

        create_context = test_context.patch_object(flat_review, "Context")
        ax_utilities.AXUtilities.get_application.return_value = None
        manager = input_event_manager.get_manager()
        manager.get_last_input_event.return_value = test_context.Mock()
        presenter = FlatReviewPresenter()
        script = test_context.Mock()
        context = presenter.get_or_create_context(script)
        assert presenter.get_or_create_context(script) is context
        context.is_stale.assert_not_called()
        create_context.assert_called_once_with(script)

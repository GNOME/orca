# Unit tests for live_region_presenter.py methods.
#
# Copyright 2025 Igalia, S.L.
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

# pylint: disable=import-outside-toplevel
# pylint: disable=protected-access
# pylint: disable=too-many-arguments,too-many-positional-arguments

"""Unit tests for live_region_presenter.py methods."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from .orca_test_context import OrcaTestContext


@pytest.fixture(autouse=True)
def _setup_dependencies(test_context: OrcaTestContext) -> None:
    """Isolate live region messages from speech and braille output."""

    test_context.setup_shared_dependencies(
        ["orca.command_manager", "orca.presentation_manager", "orca.ax_utilities"]
    )


@pytest.mark.unit
class TestLivePoliteness:
    """Test LivePoliteness class methods."""

    @pytest.mark.parametrize(
        "input_str,expected",
        [
            pytest.param("assertive", "ASSERTIVE", id="assertive"),
            pytest.param("polite", "POLITE", id="polite"),
            pytest.param("off", "OFF", id="off"),
            pytest.param("invalid", "OFF", id="invalid_defaults_to_off"),
            pytest.param(None, "OFF", id="none_defaults_to_off"),
        ],
    )
    def test_from_string(self, input_str: str | None, expected: str) -> None:
        """Test LivePoliteness.from_string conversion."""

        from orca.live_region_presenter import LivePoliteness

        result = LivePoliteness.OFF.from_string(input_str)
        assert result.name == expected


@pytest.mark.unit
class TestLiveRegionMessage:
    """Test LiveRegionMessage class methods."""

    def test_message_creation(self, test_context: OrcaTestContext) -> None:
        """Test LiveRegionMessage creation."""

        from orca.live_region_presenter import LivePoliteness, LiveRegionMessage

        mock_obj = test_context.Mock()
        test_context.patch("time.time", return_value=1234567890.0)

        message = LiveRegionMessage(
            text="Test message",
            politeness=LivePoliteness.POLITE,
            obj=mock_obj,
        )

        assert message.timestamp == 1234567890.0

    @pytest.mark.parametrize(
        "text1,text2,time_diff,expected_duplicate",
        [
            pytest.param("Same", "Same", 0.1, True, id="duplicate_within_window"),
            pytest.param("Same", "Same", 0.25, True, id="duplicate_at_boundary"),
            pytest.param("Same", "Same", 0.26, False, id="not_duplicate_outside_window"),
            pytest.param("Different", "Text", 0.1, False, id="different_text"),
        ],
    )
    def test_is_duplicate_of(
        self,
        test_context: OrcaTestContext,
        text1: str,
        text2: str,
        time_diff: float,
        expected_duplicate: bool,
    ) -> None:
        """Test LiveRegionMessage.is_duplicate_of."""

        from orca.live_region_presenter import LivePoliteness, LiveRegionMessage

        mock_obj = test_context.Mock()
        base_time = 1000.0

        msg1 = LiveRegionMessage(
            text=text1,
            politeness=LivePoliteness.POLITE,
            obj=mock_obj,
            timestamp=base_time,
        )
        msg2 = LiveRegionMessage(
            text=text2,
            politeness=LivePoliteness.POLITE,
            obj=mock_obj,
            timestamp=base_time + time_diff,
        )

        assert msg2.is_duplicate_of(msg1) == expected_duplicate


@pytest.mark.unit
class TestLiveRegionMessageQueue:
    """Test LiveRegionMessageQueue class methods."""

    def test_priority_ordering(self, test_context: OrcaTestContext) -> None:
        """Assertive messages come first, followed by polite messages in timestamp order."""

        from orca.live_region_presenter import (
            LivePoliteness,
            LiveRegionMessage,
            LiveRegionMessageQueue,
        )

        queue = LiveRegionMessageQueue(max_size=5)
        mock_obj = test_context.Mock()

        older = LiveRegionMessage("Older", LivePoliteness.POLITE, mock_obj, timestamp=100.0)
        newer = LiveRegionMessage("Newer", LivePoliteness.POLITE, mock_obj, timestamp=200.0)
        urgent = LiveRegionMessage("Urgent", LivePoliteness.ASSERTIVE, mock_obj, timestamp=300.0)

        queue.enqueue(newer)
        queue.enqueue(older)
        queue.enqueue(urgent)
        assert queue.dequeue() is urgent
        assert queue.dequeue() is older
        assert queue.dequeue() is newer
        assert queue.dequeue() is None

    def test_max_size_enforcement(self, test_context: OrcaTestContext) -> None:
        """Test queue enforces max size limit."""

        from orca.live_region_presenter import (
            LivePoliteness,
            LiveRegionMessage,
            LiveRegionMessageQueue,
        )

        queue = LiveRegionMessageQueue(max_size=3)
        mock_obj = test_context.Mock()

        for i in range(5):
            msg = LiveRegionMessage(
                f"Message {i}",
                LivePoliteness.POLITE,
                mock_obj,
                timestamp=float(i),
            )
            queue.enqueue(msg)

        assert len(queue) == 3

    def test_purge_by_keep_alive(self, test_context: OrcaTestContext) -> None:
        """Test purge_by_keep_alive removes old messages."""

        from orca.live_region_presenter import (
            LivePoliteness,
            LiveRegionMessage,
            LiveRegionMessageQueue,
        )

        queue = LiveRegionMessageQueue(max_size=10)
        mock_obj = test_context.Mock()

        current_time = 1000.0
        test_context.patch("time.time", return_value=current_time)

        # Add old message (older than MSG_KEEPALIVE_TIME)
        old_msg = LiveRegionMessage(
            "Old",
            LivePoliteness.POLITE,
            mock_obj,
            timestamp=current_time - 50,
        )
        queue.enqueue(old_msg)

        # Add recent message
        new_msg = LiveRegionMessage(
            "New",
            LivePoliteness.POLITE,
            mock_obj,
            timestamp=current_time - 10,
        )
        queue.enqueue(new_msg)

        assert len(queue) == 2
        queue.purge_by_keep_alive()
        assert len(queue) == 1

        remaining = queue.dequeue()
        assert remaining is not None
        assert remaining.text == "New"

    def test_purge_by_priority(self, test_context: OrcaTestContext) -> None:
        """Test purge_by_priority removes lower priority messages."""

        from orca.live_region_presenter import (
            LivePoliteness,
            LiveRegionMessage,
            LiveRegionMessageQueue,
        )

        queue = LiveRegionMessageQueue(max_size=10)
        mock_obj = test_context.Mock()

        assertive_msg = LiveRegionMessage(
            "Assertive",
            LivePoliteness.ASSERTIVE,
            mock_obj,
            timestamp=100.0,
        )
        polite_msg = LiveRegionMessage("Polite", LivePoliteness.POLITE, mock_obj, timestamp=200.0)
        off_msg = LiveRegionMessage("Off", LivePoliteness.OFF, mock_obj, timestamp=300.0)

        queue.enqueue(assertive_msg)
        queue.enqueue(polite_msg)
        queue.enqueue(off_msg)

        assert len(queue) == 3

        # Purge messages with priority >= POLITE (removes POLITE and OFF, keeps ASSERTIVE)
        queue.purge_by_priority(LivePoliteness.POLITE)
        assert len(queue) == 1

        remaining = queue.dequeue()
        assert remaining is not None
        assert remaining.text == "Assertive"


@pytest.mark.unit
class TestLiveRegionPresenter:
    """Test LiveRegionPresenter class methods."""

    def test_reset(self) -> None:
        """Test LiveRegionPresenter.reset."""

        from orca.live_region_presenter import LivePoliteness, LiveRegionPresenter

        presenter = LiveRegionPresenter()
        presenter._politeness_overrides = {123: LivePoliteness.POLITE}
        presenter.reset()
        assert not presenter._politeness_overrides

    def test_flush_messages(self, test_context: OrcaTestContext) -> None:
        """Test LiveRegionPresenter.flush_messages."""

        from orca.live_region_presenter import (
            LivePoliteness,
            LiveRegionMessage,
            LiveRegionPresenter,
        )

        presenter = LiveRegionPresenter()
        mock_obj = test_context.Mock()
        msg = LiveRegionMessage("Test", LivePoliteness.POLITE, mock_obj)
        presenter._msg_queue.enqueue(msg)

        assert len(presenter._msg_queue) > 0
        presenter.flush_messages()
        assert len(presenter._msg_queue) == 0

    def test_go_last_live_region_no_message(self, test_context: OrcaTestContext) -> None:
        """Test go_last_live_region with no last message."""

        from orca.live_region_presenter import LiveRegionPresenter

        presenter = LiveRegionPresenter()
        mock_script = test_context.Mock()

        result = presenter.go_last_live_region(mock_script, None)
        assert result is False

    def test_is_presentable_live_region_event(self, test_context: OrcaTestContext) -> None:
        """Only text insertions in live regions are presented when monitoring is enabled."""

        from orca.ax_utilities import AXUtilities
        from orca.live_region_presenter import LiveRegionPresenter

        presenter = LiveRegionPresenter()
        script = test_context.Mock()
        script.utilities.active_document.return_value = None
        event = test_context.Mock(type="object:text-changed:insert")
        AXUtilities.find_ancestor.return_value = None
        AXUtilities.is_live_region.return_value = True
        assert presenter.is_presentable_live_region_event(script, event)

        event.type = "object:state-changed:focused"
        assert not presenter.is_presentable_live_region_event(script, event)

        event.type = "object:text-changed:insert"
        AXUtilities.is_live_region.return_value = False
        assert not presenter.is_presentable_live_region_event(script, event)

        AXUtilities.is_live_region.return_value = True
        presenter.set_is_enabled(False)
        assert not presenter.is_presentable_live_region_event(script, event)

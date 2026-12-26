"""An answer without a position now and then keeps the last one; a lasting one clears it."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest

from custom_components.familylink.const import LOCATION_EMPTY_READS, LOCATION_EMPTY_SECONDS
from custom_components.familylink.exceptions import NetworkError

from test_transient_fetch_errors import HOME, _coordinator

SCHOOL = {"latitude": 3.0, "longitude": 4.0, "accuracy": 20}


class _Tracker:
    """A coordinator refreshed with chosen location answers at chosen times."""

    def __init__(self) -> None:
        self.coordinator = _coordinator()

    async def read(self, answer: Any, at: float) -> dict[str, Any] | None:
        self.coordinator.client.async_get_location.side_effect = [answer]
        with patch("custom_components.familylink.coordinator.time.monotonic", return_value=1000.0 + at):
            data = await self.coordinator._async_fetch_data()
        self.coordinator._last_known_data = data
        return data["children_data"][0]["location"]


async def test_one_empty_answer_keeps_the_position() -> None:
    tracker = _Tracker()

    assert await tracker.read(None, 0) == HOME
    assert (await tracker.read(dict(SCHOOL), 60))["latitude"] == SCHOOL["latitude"]


async def test_lasting_empty_answers_clear_the_position() -> None:
    """Sharing switched off: not a frozen position."""
    tracker = _Tracker()

    seen = [await tracker.read(None, at) for at in (0, 60, 120, 180)]

    assert seen == [HOME, HOME, None, None]


async def test_refreshes_in_quick_succession_do_not_clear_it() -> None:
    """The refreshes behind a series of actions come seconds apart."""
    tracker = _Tracker()

    for at in range(0, 5 * (LOCATION_EMPTY_READS + 3), 5):
        assert await tracker.read(None, at) == HOME
    assert await tracker.read(None, LOCATION_EMPTY_SECONDS) is None


async def test_few_reads_far_apart_do_not_clear_it() -> None:
    """A long refresh interval: two empty answers are still a hiccup."""
    tracker = _Tracker()

    assert [await tracker.read(None, at) for at in (0, 1800, 3600)] == [HOME, HOME, None]


async def test_a_position_starts_the_count_again() -> None:
    tracker = _Tracker()

    for at in (0, 60):
        await tracker.read(None, at)
    await tracker.read(dict(SCHOOL), 120)

    for at in (180, 240):
        assert (await tracker.read(None, at))["latitude"] == SCHOOL["latitude"]


async def test_a_failed_read_in_between_neither_clears_nor_forgives() -> None:
    tracker = _Tracker()

    assert await tracker.read(None, 0) == HOME
    assert await tracker.read(NetworkError("503"), 60) == HOME
    assert await tracker.read(None, 120) == HOME
    assert await tracker.read(None, 180) is None


@pytest.mark.parametrize("last", [None, {}])
async def test_no_position_yet_stays_none(last: dict[str, Any] | None) -> None:
    tracker = _Tracker()
    child = {**tracker.coordinator._last_known_data["children_data"][0], "location": last}
    tracker.coordinator._last_known_data = {"children_data": [child]}

    assert not await tracker.read(None, 0)

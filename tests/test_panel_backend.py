"""The panel's websocket commands and stats."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.treadmill_mgmt.const import STALE_AFTER
from custom_components.treadmill_mgmt.stats import daily_distance, period_starts, totals
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from .conftest import Send

if TYPE_CHECKING:
    from pytest_homeassistant_custom_component.common import MockConfigEntry
    from pytest_homeassistant_custom_component.typing import WebSocketGenerator


def session(start: str, km: float, seconds: int = 600, climb: float = 5.0) -> dict:
    return {
        "id": start,
        "start": start,
        "end": start,
        "duration_s": seconds,
        "distance_km": km,
        "avg_speed_kph": 6.0,
        "max_speed_kph": 7.0,
        "elevation_gain_m": climb,
        "samples": [[0, 6.0, 1.0, 0.0]],
    }


def test_period_starts_monday_month_year() -> None:
    now = datetime(
        2026, 11, 26, 15, 30, tzinfo=dt_util.get_default_time_zone()
    )  # a Thursday
    starts = period_starts(now)
    assert starts["week"].date() == date(2026, 11, 23)
    assert starts["month"].date() == date(2026, 11, 1)
    assert starts["year"].date() == date(2026, 1, 1)
    assert starts["all"] is None


def test_totals_and_daily() -> None:
    sessions = [
        session("2026-11-26T12:00:00+00:00", 2.0),
        session("2026-11-25T12:00:00+00:00", 1.5, climb=10),
        session("2026-10-01T12:00:00+00:00", 3.0),
    ]
    since = dt_util.as_local(dt_util.parse_datetime("2026-11-01T00:00:00+00:00"))
    month = totals(sessions, since)
    assert month == {
        "workouts": 2,
        "distance_km": 3.5,
        "duration_s": 1200,
        "elevation_gain_m": 15.0,
    }
    assert totals(sessions, None)["workouts"] == 3

    today = dt_util.as_local(dt_util.parse_datetime("2026-11-26T12:00:00+00:00")).date()
    days = daily_distance(sessions, today, days=7)
    assert len(days) == 7
    assert days[-1] == {"date": today.isoformat(), "distance_km": 2.0}
    assert days[-2]["distance_km"] == 1.5
    assert sum(d["distance_km"] for d in days) == 3.5


async def test_overview_and_session(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    send: Send,
) -> None:
    mock_config_entry.add_to_hass(hass)
    await hass.config_entries.async_setup(mock_config_entry.entry_id)
    for _ in range(180):  # three minutes at 6 km/h
        await send(speed_kph=6.0, incline_percent=2.0)
        freezer.tick(timedelta(seconds=1))
        async_fire_time_changed(hass)
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    await client.send_json_auto_id({"type": "treadmill_mgmt/overview"})
    result = (await client.receive_json())["result"]
    (treadmill,) = result["treadmills"]
    assert treadmill["receiving"] is True
    assert treadmill["active"]["distance_km"] > 0.25
    assert treadmill["entities"]["speed"] == "sensor.treadmill_speed"
    assert treadmill["totals"]["all"]["workouts"] == 0
    assert len(treadmill["daily"]) == 28

    freezer.tick(timedelta(seconds=STALE_AFTER + 2))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()

    await client.send_json_auto_id({"type": "treadmill_mgmt/overview"})
    (treadmill,) = (await client.receive_json())["result"]["treadmills"]
    assert treadmill["active"] is None
    assert treadmill["totals"]["all"]["workouts"] == 1
    assert treadmill["totals"]["week"]["workouts"] == 1
    (recent,) = treadmill["recent"]
    assert "samples" not in recent
    assert treadmill["daily"][-1]["distance_km"] > 0.25

    await client.send_json_auto_id(
        {
            "type": "treadmill_mgmt/session",
            "entry_id": mock_config_entry.entry_id,
            "session_id": recent["id"],
        }
    )
    detail = (await client.receive_json())["result"]
    assert detail["id"] == recent["id"]
    assert detail["samples"]

    await client.send_json_auto_id(
        {
            "type": "treadmill_mgmt/session",
            "entry_id": mock_config_entry.entry_id,
            "session_id": "nope",
        }
    )
    response = await client.receive_json()
    assert response["success"] is False
    assert response["error"]["code"] == "not_found"

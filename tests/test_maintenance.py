"""Odometer, lubrication reminder, daily totals, silence repair and app updates."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from freezegun.api import FrozenDateTimeFactory
import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)
from pytest_homeassistant_custom_component.test_util.aiohttp import AiohttpClientMocker

from custom_components.treadmill_mgmt.const import (
    CONF_LUBE_HOURS,
    CONF_LUBE_KM,
    CONF_SILENT_DAYS,
    CONSOLE_RELEASES_URL,
    DOMAIN,
)
from custom_components.treadmill_mgmt.coordinator import meter_store_key
from custom_components.treadmill_mgmt.meter import Meter
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.util import dt as dt_util

from .conftest import Send

ODOMETER = "sensor.treadmill_odometer"
BELT_HOURS = "sensor.treadmill_belt_hours"
SINCE_LUBE = "sensor.treadmill_distance_since_lubrication"
LAST_LUBED = "sensor.treadmill_last_lubricated"
LUBE_DUE = "binary_sensor.treadmill_belt_lubrication_due"
LUBED_BUTTON = "button.treadmill_mark_belt_lubricated"
TODAY = "sensor.treadmill_distance_today"
WEEK = "sensor.treadmill_distance_this_week"
UPDATE = "update.treadmill_treadlink_console"


@pytest.fixture(autouse=True)
def no_release(aioclient_mock: AiohttpClientMocker) -> AiohttpClientMocker:
    """GitHub knows no releases unless a test says otherwise."""
    aioclient_mock.get(CONSOLE_RELEASES_URL, status=404)
    return aioclient_mock


async def setup(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def walk(
    hass: HomeAssistant,
    send: Send,
    freezer: FrozenDateTimeFactory,
    seconds: int,
    speed: float = 12.0,
    **extra: Any,
) -> None:
    for _ in range(seconds):
        await send(speed_kph=speed, **extra)
        freezer.tick(timedelta(seconds=1))
        async_fire_time_changed(hass)
    await hass.async_block_till_done()


def value(hass: HomeAssistant, entity_id: str) -> float:
    return float(hass.states.get(entity_id).state)


def test_meter_ignores_bad_storage() -> None:
    meter = Meter.from_dict(
        {"odometer_km": "x", "belt_s": -5, "lube_odometer_km": True, "app_version": 2}
    )
    assert meter == Meter(belt_s=0.0)
    assert Meter.from_dict(None) == Meter()
    meter = Meter(odometer_km=300, belt_s=3600 * 10)
    assert meter.lubrication_due(250, 0)
    assert meter.lubrication_due(0, 10)
    assert not meter.lubrication_due(0, 0)
    meter.mark_lubricated(dt_util.utcnow())
    assert meter.km_since_lube == 0
    assert not meter.lubrication_due(250, 50)


async def test_totals_and_lubrication(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    send: Send,
    hass_storage: dict[str, Any],
) -> None:
    freezer.move_to("2026-12-02 18:00:00+00:00")  # a Wednesday
    await setup(hass, mock_config_entry)
    # Totals are there before the treadmill has sent anything.
    assert value(hass, ODOMETER) == 0
    assert hass.states.get(LUBE_DUE).state == STATE_OFF
    assert hass.states.get(LAST_LUBED).state == "unknown"

    await walk(hass, send, freezer, 60)  # 0.2 km at 12 km/h
    assert value(hass, ODOMETER) == pytest.approx(0.2, abs=0.01)
    assert value(hass, BELT_HOURS) == pytest.approx(60 / 3600, abs=0.001)
    assert value(hass, TODAY) == pytest.approx(0.2, abs=0.01)
    assert value(hass, WEEK) == pytest.approx(0.2, abs=0.01)
    today = hass.states.get(TODAY)
    assert today.attributes["state_class"] == "total"

    # Standing still on the belt doesn't count.
    await walk(hass, send, freezer, 30, speed=0.0)
    assert value(hass, BELT_HOURS) == pytest.approx(60 / 3600, abs=0.001)

    # Off: totals stay available, live readings don't.
    freezer.tick(timedelta(seconds=40))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.treadmill_speed").state == STATE_UNAVAILABLE
    assert value(hass, ODOMETER) == pytest.approx(0.2, abs=0.01)

    # A tiny interval makes the reminder due; the button resets it.
    hass.config_entries.async_update_entry(
        mock_config_entry,
        options={CONF_LUBE_KM: 0.1, CONF_LUBE_HOURS: 0, CONF_SILENT_DAYS: 7},
    )
    await hass.async_block_till_done()
    assert hass.states.get(LUBE_DUE).state == STATE_ON
    await hass.services.async_call(
        "button", "press", {"entity_id": LUBED_BUTTON}, blocking=True
    )
    assert hass.states.get(LUBE_DUE).state == STATE_OFF
    assert value(hass, SINCE_LUBE) == 0
    assert hass.states.get(LAST_LUBED).state != "unknown"

    # Kept across a restart of the integration.
    assert await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()
    stored = hass_storage[meter_store_key(mock_config_entry.entry_id)]["data"]
    assert stored["odometer_km"] == pytest.approx(0.2, abs=0.01)
    assert value(hass, ODOMETER) == pytest.approx(0.2, abs=0.01)
    assert hass.states.get(LAST_LUBED).state != "unknown"


async def test_period_totals_start_again(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
    send: Send,
) -> None:
    await hass.config.async_set_time_zone("UTC")
    freezer.move_to("2026-12-06 23:58:00+00:00")  # Sunday
    await setup(hass, mock_config_entry)
    await walk(hass, send, freezer, 60)
    assert value(hass, WEEK) == pytest.approx(0.2, abs=0.01)
    # Let the workout end, then go past midnight into Monday.
    freezer.tick(timedelta(minutes=10))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert value(hass, TODAY) == 0
    assert value(hass, WEEK) == 0
    assert value(hass, ODOMETER) == pytest.approx(0.2, abs=0.01)


async def test_silent_console_repair(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    send: Send,
    hass_storage: dict[str, Any],
) -> None:
    key = meter_store_key(mock_config_entry.entry_id)
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"last_seen": (dt_util.utcnow() - timedelta(days=10)).isoformat()},
    }
    await setup(hass, mock_config_entry)
    issue_id = f"console_silent_{mock_config_entry.entry_id}"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    assert issue is not None
    assert issue.translation_placeholders == {"name": "Treadmill", "days": "10"}

    # Data clears it.
    await send(speed_kph=0.0)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None


async def test_silence_warning_can_be_off(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    hass_storage: dict[str, Any],
) -> None:
    key = meter_store_key(mock_config_entry.entry_id)
    hass_storage[key] = {
        "version": 1,
        "minor_version": 1,
        "key": key,
        "data": {"last_seen": (dt_util.utcnow() - timedelta(days=30)).isoformat()},
    }
    mock_config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        mock_config_entry, options={CONF_SILENT_DAYS: 0}
    )
    await setup(hass, mock_config_entry)
    assert not ir.async_get(hass).issues


async def test_new_entry_starts_counting_silence(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    freezer: FrozenDateTimeFactory,
) -> None:
    await setup(hass, mock_config_entry)
    assert not ir.async_get(hass).issues
    freezer.tick(timedelta(days=8))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(
        DOMAIN, f"console_silent_{mock_config_entry.entry_id}"
    )


async def test_console_update(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    send: Send,
) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(
        CONSOLE_RELEASES_URL,
        json={
            "tag_name": "v0.2.0",
            "body": "Notes",
            "html_url": "https://github.com/bisman-automations/treadlink-console/releases/tag/v0.2.0",
        },
    )
    await setup(hass, mock_config_entry)
    # Until the console reports its version (TreadLink Console 0.2.0+).
    assert hass.states.get(UPDATE).state == STATE_UNAVAILABLE

    await send(speed_kph=0.0, app_version="0.1.5")
    state = hass.states.get(UPDATE)
    assert state.state == STATE_ON
    assert state.attributes["installed_version"] == "0.1.5"
    assert state.attributes["latest_version"] == "0.2.0"
    assert state.attributes["release_url"].endswith("/v0.2.0")

    await send(speed_kph=0.0, app_version="0.2.0")
    assert hass.states.get(UPDATE).state == STATE_OFF


async def test_update_check_failure_is_quiet(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    send: Send,
) -> None:
    aioclient_mock.clear_requests()
    aioclient_mock.get(CONSOLE_RELEASES_URL, exc=TimeoutError)
    await setup(hass, mock_config_entry)
    await send(speed_kph=0.0, app_version="0.2.0")
    state = hass.states.get(UPDATE)
    assert state.state == STATE_OFF
    assert state.attributes["latest_version"] == "0.2.0"


async def test_options_flow(
    hass: HomeAssistant, mock_config_entry: MockConfigEntry
) -> None:
    await setup(hass, mock_config_entry)
    result = await hass.config_entries.options.async_init(mock_config_entry.entry_id)
    assert result["step_id"] == "init"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_LUBE_KM: 400, CONF_LUBE_HOURS: 0, CONF_SILENT_DAYS: 14},
    )
    assert result["type"] == "create_entry"
    assert mock_config_entry.options == {
        CONF_LUBE_KM: 400,
        CONF_LUBE_HOURS: 0,
        CONF_SILENT_DAYS: 14,
    }

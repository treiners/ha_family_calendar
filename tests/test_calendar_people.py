"""Tests for persisted affected-people assignments."""

from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
from pytest_homeassistant_custom_component.typing import MockHAClientWebSocket, WebSocketGenerator

from custom_components.kdev_family_calendar.const import (
    CONF_CALENDAR_COLOR,
    CONF_CALENDAR_NAME,
    CONF_CALENDAR_SETTINGS,
    CONF_CALENDARS,
    DOMAIN,
)
from homeassistant.core import HomeAssistant

pytestmark = pytest.mark.filterwarnings(
    "ignore:It is recommended to use web.RequestKey instances for keys.:UserWarning"
)


async def _call(
    ws: MockHAClientWebSocket,
    entry: MockConfigEntry,
    endpoint: str,
    **fields: Any,
) -> dict[str, Any]:
    await ws.send_json_auto_id({"type": f"{DOMAIN}/calendar_people/{endpoint}", "entry_id": entry.entry_id, **fields})
    return await ws.receive_json()


async def _setup_two_calendars(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    entry.add_to_hass(hass)
    settings = dict(entry.options[CONF_CALENDAR_SETTINGS])
    settings["calendar.secondary"] = {
        CONF_CALENDAR_NAME: "Alex",
        CONF_CALENDAR_COLOR: "#4caf50",
    }
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_CALENDARS: ["calendar.mock_calendar", "calendar.secondary"],
            CONF_CALENDAR_SETTINGS: settings,
        },
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


async def test_assignments_are_shared_persisted_and_revision_checked(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Keep series assignments shared, durable, and safe against stale edits."""
    await _setup_two_calendars(hass, config_entry)
    writer = await hass_ws_client()
    result = await _call(
        writer,
        config_entry,
        "set",
        calendar_entity="calendar.mock_calendar",
        event_uid="family-event-1",
        people=["calendar.mock_calendar", "calendar.secondary"],
        revision=0,
    )
    assert result["success"]
    state = result["result"]["data"]
    assert state["revision"] == 1
    assert state["assignments"] == [
        {
            "calendar_entity": "calendar.mock_calendar",
            "event_uid": "family-event-1",
            "people": ["calendar.mock_calendar", "calendar.secondary"],
        }
    ]

    subscriber = await hass_ws_client()
    await subscriber.send_json_auto_id(
        {"type": f"{DOMAIN}/calendar_people/subscribe", "entry_id": config_entry.entry_id}
    )
    subscribed = await subscriber.receive_json()
    assert subscribed["success"]
    initial = (await subscriber.receive_json())["event"]
    assert initial["data"] == state
    assert initial["selectable_people"] == ["calendar.mock_calendar", "calendar.secondary"]

    updated = await _call(
        writer,
        config_entry,
        "set",
        calendar_entity="calendar.mock_calendar",
        event_uid="family-event-1",
        people=["calendar.secondary"],
        revision=1,
    )
    assert updated["success"]
    assert len(updated["result"]["data"]["assignments"]) == 1
    pushed = await subscriber.receive_json()
    assert pushed["event"]["data"] == updated["result"]["data"]

    stale = await _call(
        writer,
        config_entry,
        "set",
        calendar_entity="calendar.mock_calendar",
        event_uid="family-event-1",
        people=[],
        revision=1,
    )
    assert not stale["success"]
    assert stale["error"]["code"] == "calendar_people_conflict"

    await subscriber.send_json_auto_id({"type": "unsubscribe_events", "subscription": subscribed["id"]})
    assert (await subscriber.receive_json())["success"]
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    reloaded = await hass_ws_client()
    await reloaded.send_json_auto_id({"type": f"{DOMAIN}/calendar_people/subscribe", "entry_id": config_entry.entry_id})
    reloaded_subscription = await reloaded.receive_json()
    assert reloaded_subscription["success"]
    persisted = (await reloaded.receive_json())["event"]["data"]
    assert persisted == updated["result"]["data"]

    removed = await _call(
        writer,
        config_entry,
        "set",
        calendar_entity="calendar.mock_calendar",
        event_uid="family-event-1",
        people=[],
        revision=persisted["revision"],
    )
    assert removed["success"]
    assert removed["result"]["data"]["assignments"] == []
    assert (await reloaded.receive_json())["event"]["data"] == removed["result"]["data"]
    await reloaded.send_json_auto_id({"type": "unsubscribe_events", "subscription": reloaded_subscription["id"]})
    assert (await reloaded.receive_json())["success"]
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    reloaded_again = await hass_ws_client()
    await reloaded_again.send_json_auto_id(
        {"type": f"{DOMAIN}/calendar_people/subscribe", "entry_id": config_entry.entry_id}
    )
    assert (await reloaded_again.receive_json())["success"]
    assert (await reloaded_again.receive_json())["event"]["data"]["assignments"] == []


async def test_calendar_people_writes_require_calendar_permissions(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    """Require control of the event calendar and reject calendars outside the entry."""
    await _setup_two_calendars(hass, config_entry)
    readonly = await hass_ws_client(access_token=hass_read_only_access_token)
    denied = await _call(
        readonly,
        config_entry,
        "set",
        calendar_entity="calendar.mock_calendar",
        event_uid="family-event-2",
        people=["calendar.secondary"],
        revision=0,
    )
    assert not denied["success"]
    assert denied["error"]["code"] == "unauthorized"

    admin = await hass_ws_client()
    invalid = await _call(
        admin,
        config_entry,
        "set",
        calendar_entity="calendar.mock_calendar",
        event_uid="family-event-2",
        people=["calendar.not_selected"],
        revision=0,
    )
    assert not invalid["success"]
    assert invalid["error"]["code"] == "invalid_format"

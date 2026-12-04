"""WebSocket commands for shared event-to-person assignments."""

from typing import TYPE_CHECKING, Any, cast

import voluptuous as vol

from custom_components.kdev_family_calendar.const import CONF_CALENDARS, DOMAIN
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import websocket_api
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.const import ERR_INVALID_FORMAT, ERR_NOT_FOUND, ERR_UNAUTHORIZED
from homeassistant.components.websocket_api.decorators import async_response, websocket_command
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, callback

if TYPE_CHECKING:
    from custom_components.kdev_family_calendar.data import KdevFamilyCalendarConfigEntry

_BASE = {vol.Required("entry_id"): str}


@callback
def async_register_calendar_people_commands(hass: HomeAssistant) -> None:
    """Register event people commands once when the integration is set up."""
    websocket_api.async_register_command(hass, _subscribe)
    websocket_api.async_register_command(hass, _set_assignment)


@callback
def _entry(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> KdevFamilyCalendarConfigEntry | None:
    entry = hass.config_entries.async_get_entry(msg["entry_id"])
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        connection.send_error(msg["id"], ERR_NOT_FOUND, "Family Calendar is not loaded.")
        return None
    family_entry = cast("KdevFamilyCalendarConfigEntry", entry)
    store = family_entry.runtime_data.calendar_people
    if store is None or not store.available:
        connection.send_error(
            msg["id"], "calendar_people_storage_error", "Calendar people storage is unavailable; check the logs."
        )
        return None
    return family_entry


@callback
def _payload(
    connection: ActiveConnection,
    entry: KdevFamilyCalendarConfigEntry,
    state: dict[str, Any],
) -> dict[str, Any]:
    calendars = entry.options.get(CONF_CALENDARS, [])
    readable = {calendar for calendar in calendars if connection.user.permissions.check_entity(calendar, POLICY_READ)}
    assignments = [
        {
            **item,
            "people": [person for person in item["people"] if person in readable],
        }
        for item in state["assignments"]
        if item["calendar_entity"] in readable
    ]
    return {
        "data": {"revision": state["revision"], "assignments": assignments},
        "selectable_people": [calendar for calendar in calendars if calendar in readable],
        "can_assign": [
            calendar
            for calendar in calendars
            if calendar in readable and connection.user.permissions.check_entity(calendar, POLICY_CONTROL)
        ],
    }


@websocket_command({vol.Required("type"): f"{DOMAIN}/calendar_people/subscribe", **_BASE})
@callback
def _subscribe(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Subscribe to visible assignments and receive an initial snapshot."""
    if not (entry := _entry(hass, connection, msg)):
        return
    store = entry.runtime_data.calendar_people
    if store is None:
        return

    @callback
    def update(state: dict[str, Any] | None) -> None:
        if msg["id"] not in connection.subscriptions:
            return
        if state is None:
            connection.send_event(
                msg["id"],
                {"available": False, "error": "calendar_people_storage_error"},
            )
            return
        connection.send_event(msg["id"], {"available": True, **_payload(connection, entry, state)})

    connection.subscriptions[msg["id"]] = store.async_subscribe(update)
    connection.send_result(msg["id"])
    update(store.async_snapshot())


@websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/calendar_people/set",
        **_BASE,
        vol.Required("calendar_entity"): vol.All(str, vol.Length(min=1)),
        vol.Required("event_uid"): vol.All(str, vol.Length(min=1)),
        vol.Required("people"): [vol.All(str, vol.Length(min=1))],
        vol.Required("revision"): vol.All(int, vol.Range(min=0)),
    }
)
@async_response
async def _set_assignment(hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]) -> None:
    """Set affected people for one event after checking calendar permissions."""
    if not (entry := _entry(hass, connection, msg)):
        return
    calendars = entry.options.get(CONF_CALENDARS, [])
    calendar = msg["calendar_entity"]
    people = msg["people"]
    if calendar not in calendars or any(person not in calendars for person in people):
        connection.send_error(msg["id"], ERR_INVALID_FORMAT, "Only selected Family Calendar calendars can be assigned.")
        return
    if not connection.user.permissions.check_entity(
        calendar, POLICY_READ
    ) or not connection.user.permissions.check_entity(calendar, POLICY_CONTROL):
        connection.send_error(msg["id"], ERR_UNAUTHORIZED, "Not allowed to assign people to this calendar's events.")
        return
    if any(not connection.user.permissions.check_entity(person, POLICY_READ) for person in people):
        connection.send_error(msg["id"], ERR_UNAUTHORIZED, "Not allowed to view one or more selected calendars.")
        return

    store = entry.runtime_data.calendar_people
    if store is None:
        connection.send_error(
            msg["id"], "calendar_people_storage_error", "Calendar people storage is unavailable; check the logs."
        )
        return
    try:
        state = await store.async_set_assignment(
            calendar,
            msg["event_uid"],
            people,
            msg["revision"],
        )
    except ValueError as err:
        connection.send_error(msg["id"], "calendar_people_conflict", str(err))
        return
    except RuntimeError as err:
        connection.send_error(msg["id"], "calendar_people_storage_error", str(err))
        return
    connection.send_result(msg["id"], _payload(connection, entry, state))

"""Persistent shared assignments of calendar events to family members."""

import asyncio
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import voluptuous as vol

from custom_components.kdev_family_calendar.const import DOMAIN
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store

_ASSIGNMENT_SCHEMA = vol.Schema(
    {
        vol.Required("calendar_entity"): vol.All(str, vol.Length(min=1)),
        vol.Required("event_uid"): vol.All(str, vol.Length(min=1)),
        vol.Required("people"): [vol.All(str, vol.Length(min=1))],
    }
)
_STATE_SCHEMA = vol.Schema(
    {
        vol.Required("revision"): vol.All(int, vol.Range(min=0)),
        vol.Optional("assignments", default=list): [_ASSIGNMENT_SCHEMA],
    }
)


class KdevFamilyCalendarCalendarPeopleStore:
    """Keep event-to-person assignments consistent across connected cards."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Create an entry-scoped, atomically written store."""
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.calendar_people.{entry_id}", private=True, atomic_writes=True
        )
        self._lock = asyncio.Lock()
        self._state: dict[str, Any] = {"revision": 0, "assignments": []}
        self._listeners: set[Callable[[dict[str, Any] | None], None]] = set()
        self._closed = False

    async def async_load(self) -> None:
        """Load and validate persisted assignments without overwriting corrupt data."""
        existed = await self._hass.async_add_executor_job(lambda: Path(self._store.path).exists())
        data = await self._store.async_load()
        if data is None:
            if existed:
                raise ValueError("Calendar people storage could not be loaded; restore it from a backup.")
            return

        self._state = cast("dict[str, Any]", _STATE_SCHEMA(data))
        assignments = self._state["assignments"]
        keys = {(item["calendar_entity"], item["event_uid"]) for item in assignments}
        if len(keys) != len(assignments):
            raise ValueError("Calendar people storage contains duplicate event assignments.")
        if any(len(set(item["people"])) != len(item["people"]) for item in assignments):
            raise ValueError("Calendar people storage contains duplicate people.")

    @callback
    def async_snapshot(self) -> dict[str, Any]:
        """Return a copy of the current data."""
        return deepcopy(self._state)

    @property
    def available(self) -> bool:
        """Report whether stored state can be safely accessed."""
        return not self._closed

    @callback
    def async_subscribe(self, listener: Callable[[dict[str, Any] | None], None]) -> Callable[[], None]:
        """Subscribe to updates until disconnected or unloaded."""
        self._listeners.add(listener)
        return lambda: self._listeners.discard(listener)

    async def async_set_assignment(
        self,
        calendar_entity: str,
        event_uid: str,
        people: list[str],
        expected_revision: int,
    ) -> dict[str, Any]:
        """Create, update, or remove one event assignment atomically."""
        async with self._lock:
            if self._closed or self._hass.state is CoreState.stopping:
                raise RuntimeError("Calendar people storage is unavailable.")
            if expected_revision != self._state["revision"]:
                raise ValueError("Calendar people data changed; reload it and retry.")
            if len(set(people)) != len(people):
                raise ValueError("A person can only be selected once.")

            state = self.async_snapshot()
            assignments = state["assignments"]
            index = next(
                (
                    index
                    for index, item in enumerate(assignments)
                    if item["calendar_entity"] == calendar_entity and item["event_uid"] == event_uid
                ),
                None,
            )
            updated = {"calendar_entity": calendar_entity, "event_uid": event_uid, "people": people}
            if index is None and not people:
                return self.async_snapshot()
            if index is not None and assignments[index] == updated:
                return self.async_snapshot()
            if not people:
                assignments.pop(index)
            elif index is None:
                assignments.append(updated)
            else:
                assignments[index] = updated
            return await self._async_commit(state)

    async def _async_commit(self, state: dict[str, Any]) -> dict[str, Any]:
        state["revision"] += 1
        try:
            await self._store.async_save(state)
            if self._hass.state is CoreState.stopping:
                raise RuntimeError("Home Assistant is stopping; the save could not be confirmed.")
            saved = await self._store.async_load()
        except (HomeAssistantError, OSError) as err:
            self._mark_unavailable()
            raise RuntimeError("Calendar people save could not be verified; reload the integration.") from err
        if saved != state:
            self._mark_unavailable()
            raise RuntimeError("Calendar people data could not be saved; check Home Assistant logs.")

        self._state = state
        for listener in tuple(self._listeners):
            listener(self.async_snapshot())
        return self.async_snapshot()

    @callback
    def _mark_unavailable(self) -> None:
        self._closed = True
        for listener in tuple(self._listeners):
            listener(None)

    async def async_close(self) -> None:
        """Wait for writes and notify subscribers before unloading."""
        async with self._lock:
            self._closed = True
            for listener in tuple(self._listeners):
                listener(None)
            self._listeners.clear()

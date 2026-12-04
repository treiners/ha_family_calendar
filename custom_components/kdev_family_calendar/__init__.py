"""Set up the Family Calendar integration."""

from pathlib import Path
from typing import TYPE_CHECKING

import voluptuous as vol

from homeassistant.components import frontend
from homeassistant.components.http.server import StaticPathConfig
from homeassistant.const import Platform
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .const import DOMAIN, LOGGER
from .coordinator import KdevFamilyCalendarDataUpdateCoordinator
from .data import KdevFamilyCalendarData
from .utils.calendar_people_store import KdevFamilyCalendarCalendarPeopleStore
from .utils.calendar_people_websocket import async_register_calendar_people_commands
from .utils.errands_store import KdevFamilyCalendarErrandsStore
from .utils.errands_websocket import async_register_commands

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant

    from .data import KdevFamilyCalendarConfigEntry

PLATFORMS: list[Platform] = [Platform.SENSOR]
CARD_URL = f"/{DOMAIN}/family-calendar-card.js"
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, config: dict[str, object]) -> bool:
    """Register and load the bundled Lovelace card."""
    card_path = Path(__file__).parent / "www" / "family-calendar-card.js"
    await hass.http.async_register_static_paths([StaticPathConfig(CARD_URL, str(card_path), cache_headers=False)])
    frontend.add_extra_js_url(hass, CARD_URL)
    async_register_commands(hass)
    async_register_calendar_people_commands(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KdevFamilyCalendarConfigEntry,
) -> bool:
    """Set up the selected calendars and configuration sensor."""
    coordinator = KdevFamilyCalendarDataUpdateCoordinator(
        hass=hass,
        logger=LOGGER,
        name=DOMAIN,
        config_entry=entry,
        update_interval=None,
        always_update=False,
    )
    errands = KdevFamilyCalendarErrandsStore(hass, entry.entry_id)
    try:
        await errands.async_load()
        await errands.async_start()
    except (HomeAssistantError, OSError, ValueError, RuntimeError, vol.Invalid) as err:
        LOGGER.error("Errands storage is unavailable; restore it from a backup: %s", err)
        errands = None
    calendar_people = KdevFamilyCalendarCalendarPeopleStore(hass, entry.entry_id)
    try:
        await calendar_people.async_load()
    except (HomeAssistantError, OSError, ValueError, RuntimeError, vol.Invalid) as err:
        LOGGER.error("Calendar people storage is unavailable; restore it from a backup: %s", err)
        calendar_people = None
    entry.runtime_data = KdevFamilyCalendarData(
        coordinator=coordinator,
        errands=errands,
        calendar_people=calendar_people,
    )

    await coordinator.async_config_entry_first_refresh()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant,
    entry: KdevFamilyCalendarConfigEntry,
) -> bool:
    """Unload the sensor platform."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    if entry.runtime_data.errands:
        await entry.runtime_data.errands.async_close()
    if entry.runtime_data.calendar_people:
        await entry.runtime_data.calendar_people.async_close()
    return True

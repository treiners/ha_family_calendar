"""Tests for Family Calendar setup and options."""

from typing import Any

from pytest_homeassistant_custom_component.common import MockConfigEntry, MockUser

from custom_components.kdev_family_calendar.const import (
    CONF_CALENDAR_COLOR,
    CONF_CALENDAR_NAME,
    CONF_CALENDAR_PERSON_ENTITY,
    CONF_CALENDAR_SETTINGS,
    CONF_CALENDAR_TEXT_COLOR,
    CONF_CALENDAR_TO_EDIT,
    CONF_CALENDARS,
    CONF_DAY_MARKERS,
    CONF_END_HOUR,
    CONF_ERRAND_MANAGERS,
    CONF_ICON_KEYWORDS,
    CONF_START_HOUR,
    CONF_WEEKDAY_FONT_SIZE,
    DEFAULT_SETTINGS,
    DOMAIN,
)
from homeassistant.core import HomeAssistant


async def test_setup_flow_collects_calendar_settings(hass: HomeAssistant) -> None:
    """The setup flow stores selected calendars and display defaults."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == "form"
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_CALENDARS: ["calendar.mock_calendar", "calendar.other_calendar"]},
    )
    assert result["type"] == "menu"
    assert result["step_id"] == "calendar_settings_menu"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"next_step_id": "edit_calendar"},
    )
    assert result["step_id"] == "edit_calendar"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_CALENDAR_TO_EDIT: "calendar.mock_calendar"},
    )
    assert result["step_id"] == "calendar_settings"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_CALENDAR_NAME: "Home",
            CONF_CALENDAR_COLOR: "#123456",
            CONF_CALENDAR_PERSON_ENTITY: "person.parent",
        },
    )
    assert result["type"] == "menu"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"next_step_id": "finish_calendar_settings"},
    )
    assert result["step_id"] == "defaults"

    result = await hass.config_entries.flow.async_configure(result["flow_id"], dict(DEFAULT_SETTINGS))

    assert result["type"] == "create_entry"
    assert result["title"] == "Family Calendar"
    assert result["data"] == {}
    assert result["options"][CONF_CALENDARS] == ["calendar.mock_calendar", "calendar.other_calendar"]
    assert result["options"][CONF_CALENDAR_SETTINGS]["calendar.mock_calendar"] == {
        CONF_CALENDAR_NAME: "Home",
        CONF_CALENDAR_COLOR: "#123456",
        CONF_CALENDAR_TEXT_COLOR: "#000000",
        CONF_CALENDAR_PERSON_ENTITY: "person.parent",
    }
    assert result["options"][CONF_CALENDAR_SETTINGS]["calendar.other_calendar"] == {
        CONF_CALENDAR_NAME: "Other Calendar",
        CONF_CALENDAR_COLOR: "#309bbf",
        CONF_CALENDAR_TEXT_COLOR: "#000000",
        CONF_CALENDAR_PERSON_ENTITY: "",
    }


async def test_setup_flow_rejects_end_hour_before_start(hass: HomeAssistant) -> None:
    """The display defaults cannot define a backwards time range."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_CALENDARS: ["calendar.mock_calendar"]},
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"next_step_id": "finish_calendar_settings"},
    )
    defaults: dict[str, Any] = {
        **DEFAULT_SETTINGS,
        "start_hour": 20,
        "end_hour": 19,
    }

    result = await hass.config_entries.flow.async_configure(result["flow_id"], defaults)

    assert result["type"] == "form"
    assert result["step_id"] == "defaults"
    assert result["errors"] == {"base": "invalid_hours"}


async def test_options_flow_updates_calendar_settings(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
) -> None:
    """The calendar section updates only calendar options."""
    user = MockUser(name="Parent").add_to_hass(hass)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            CONF_DAY_MARKERS: [{"keyword": "redbin", "icon": "mdi:recycle"}],
            CONF_ERRAND_MANAGERS: [user.id],
        },
    )
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    assert result["type"] == "menu"
    assert result["menu_options"] == ["calendars", "display_defaults", "markers", "errand_access"]

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"next_step_id": "calendars"},
    )
    assert result["step_id"] == "calendars"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_CALENDARS: []},
    )
    assert result["type"] == "form"
    assert result["step_id"] == "calendars"
    assert result["errors"] == {"base": "invalid_calendars"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_CALENDARS: ["calendar.mock_calendar"]},
    )
    assert result["step_id"] == "calendar_settings_menu"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"next_step_id": "edit_calendar"},
    )
    assert result["step_id"] == "edit_calendar"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_CALENDAR_TO_EDIT: "calendar.mock_calendar"},
    )
    assert result["step_id"] == "calendar_settings"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_CALENDAR_NAME: "Updated",
            CONF_CALENDAR_COLOR: "#654321",
            CONF_CALENDAR_PERSON_ENTITY: "person.parent",
        },
    )

    assert result["type"] == "menu"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"next_step_id": "finish_calendar_settings"},
    )
    assert result["type"] == "create_entry"
    assert result["data"][CONF_CALENDAR_SETTINGS]["calendar.mock_calendar"] == {
        CONF_CALENDAR_NAME: "Updated",
        CONF_CALENDAR_COLOR: "#654321",
        CONF_CALENDAR_TEXT_COLOR: "#000000",
        CONF_CALENDAR_PERSON_ENTITY: "person.parent",
    }
    assert result["data"][CONF_DAY_MARKERS][0]["keyword"] == "redbin"
    assert result["data"][CONF_ERRAND_MANAGERS] == [user.id]


async def test_options_flow_can_keep_new_calendar_defaults(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
) -> None:
    """Calendar selection can be saved without editing every calendar."""
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"next_step_id": "calendars"},
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_CALENDARS: ["calendar.mock_calendar", "calendar.other_calendar"]},
    )
    assert result["step_id"] == "calendar_settings_menu"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"next_step_id": "finish_calendar_settings"},
    )

    assert result["type"] == "create_entry"
    assert result["data"][CONF_CALENDAR_SETTINGS]["calendar.mock_calendar"][CONF_CALENDAR_NAME] == "Home"
    assert result["data"][CONF_CALENDAR_SETTINGS]["calendar.other_calendar"] == {
        CONF_CALENDAR_NAME: "Other Calendar",
        CONF_CALENDAR_COLOR: "#309bbf",
        CONF_CALENDAR_TEXT_COLOR: "#000000",
        CONF_CALENDAR_PERSON_ENTITY: "",
    }


async def test_options_flow_updates_only_display_defaults(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """Display defaults can be changed without replacing other option sections."""
    user = MockUser(name="Parent").add_to_hass(hass)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            CONF_DAY_MARKERS: [{"keyword": "redbin", "icon": "mdi:recycle"}],
            CONF_ERRAND_MANAGERS: [user.id],
        },
    )
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"next_step_id": "display_defaults"},
    )
    assert result["step_id"] == "display_defaults"

    invalid_defaults = {**DEFAULT_SETTINGS, CONF_START_HOUR: 20, CONF_END_HOUR: 19}
    result = await hass.config_entries.options.async_configure(result["flow_id"], invalid_defaults)
    assert result["type"] == "form"
    assert result["errors"] == {"base": "invalid_hours"}

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {**DEFAULT_SETTINGS, CONF_WEEKDAY_FONT_SIZE: 20},
    )
    assert result["type"] == "create_entry"
    assert result["data"][CONF_WEEKDAY_FONT_SIZE] == 20
    assert result["data"][CONF_CALENDARS] == ["calendar.mock_calendar"]
    assert result["data"][CONF_CALENDAR_SETTINGS]["calendar.mock_calendar"][CONF_CALENDAR_NAME] == "Home"
    assert result["data"][CONF_DAY_MARKERS][0]["keyword"] == "redbin"
    assert result["data"][CONF_ERRAND_MANAGERS] == [user.id]


async def test_options_flow_updates_markers_without_replacing_errand_access(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
) -> None:
    """The markers section leaves errand access and calendar settings untouched."""
    user = MockUser(name="Parent").add_to_hass(hass)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={**config_entry.options, CONF_ERRAND_MANAGERS: [user.id]},
    )
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {"next_step_id": "markers"})
    assert result["step_id"] == "markers"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_DAY_MARKERS: [{"keyword": "redbin", "icon": "mdi:recycle", "color": "#ff0000"}]},
    )

    assert result["type"] == "create_entry"
    assert result["data"][CONF_DAY_MARKERS][0]["keyword"] == "redbin"
    assert result["data"][CONF_ICON_KEYWORDS] == []
    assert result["data"][CONF_ERRAND_MANAGERS] == [user.id]
    assert result["data"][CONF_CALENDARS] == ["calendar.mock_calendar"]


async def test_options_flow_selects_errand_managers(hass: HomeAssistant, config_entry: MockConfigEntry) -> None:
    """The errand access section keeps selected Home Assistant user IDs."""
    user = MockUser(name="Parent").add_to_hass(hass)
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {"next_step_id": "errand_access"},
    )
    assert result["step_id"] == "errand_access"
    result = await hass.config_entries.options.async_configure(result["flow_id"], {CONF_ERRAND_MANAGERS: [user.id]})

    assert result["type"] == "create_entry"
    assert result["data"][CONF_ERRAND_MANAGERS] == [user.id]
    assert result["data"][CONF_CALENDARS] == ["calendar.mock_calendar"]

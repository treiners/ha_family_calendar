"""Config flow for selecting calendars and configuring the card defaults."""

from typing import Any

from custom_components.kdev_family_calendar.const import (
    CONF_CALENDAR_COLOR,
    CONF_CALENDAR_NAME,
    CONF_CALENDAR_PERSON_ENTITY,
    CONF_CALENDAR_SETTINGS,
    CONF_CALENDAR_TEXT_COLOR,
    CONF_CALENDAR_TO_EDIT,
    CONF_CALENDARS,
    DEFAULT_CALENDAR_COLORS,
    DEFAULT_CALENDAR_TEXT_COLOR,
    DEFAULT_SETTINGS,
    DOMAIN,
)
from homeassistant import config_entries
from homeassistant.helpers.selector import SelectOptionDict

from .options_flow import KdevFamilyCalendarOptionsFlow
from .schemas import get_calendar_picker_schema, get_calendar_settings_schema, get_defaults_schema, get_user_schema


class KdevFamilyCalendarConfigFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle Family Calendar setup."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize the flow state."""
        self._calendars: list[str] = []
        self._calendar_settings: dict[str, dict[str, str]] = {}
        self._calendar_to_edit: str | None = None

    @staticmethod
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the options flow."""
        return KdevFamilyCalendarOptionsFlow()

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Select the calendar entities to display."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        if user_input is not None:
            calendars = user_input[CONF_CALENDARS]
            if not calendars:
                return self.async_show_form(
                    step_id="user",
                    data_schema=get_user_schema(),
                    errors={"base": "invalid_calendars"},
                )
            self._calendars = calendars
            self._calendar_settings = {
                entity_id: {
                    CONF_CALENDAR_NAME: self._calendar_name(entity_id),
                    CONF_CALENDAR_COLOR: DEFAULT_CALENDAR_COLORS[index % len(DEFAULT_CALENDAR_COLORS)],
                    CONF_CALENDAR_TEXT_COLOR: DEFAULT_CALENDAR_TEXT_COLOR,
                    CONF_CALENDAR_PERSON_ENTITY: "",
                }
                for index, entity_id in enumerate(self._calendars)
            }
            return await self.async_step_calendar_settings_menu()

        return self.async_show_form(step_id="user", data_schema=get_user_schema())

    async def async_step_calendar_settings_menu(
        self,
        _user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Offer optional calendar display customization."""
        return self.async_show_menu(
            step_id="calendar_settings_menu",
            menu_options=["edit_calendar", "finish_calendar_settings"],
        )

    async def async_step_edit_calendar(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Choose which selected calendar to customize."""
        if user_input is not None:
            self._calendar_to_edit = user_input[CONF_CALENDAR_TO_EDIT]
            return await self.async_step_calendar_settings()

        return self.async_show_form(
            step_id="edit_calendar",
            data_schema=get_calendar_picker_schema(self._calendar_picker_options()),
        )

    async def async_step_calendar_settings(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Update the display name and colors for the selected calendar."""
        if user_input is not None:
            assert self._calendar_to_edit is not None
            self._calendar_settings[self._calendar_to_edit] = {
                CONF_CALENDAR_NAME: user_input[CONF_CALENDAR_NAME].strip()
                or self._calendar_name(self._calendar_to_edit),
                CONF_CALENDAR_COLOR: user_input[CONF_CALENDAR_COLOR],
                CONF_CALENDAR_TEXT_COLOR: user_input[CONF_CALENDAR_TEXT_COLOR],
                CONF_CALENDAR_PERSON_ENTITY: user_input.get(CONF_CALENDAR_PERSON_ENTITY, ""),
            }
            return await self.async_step_calendar_settings_menu()

        assert self._calendar_to_edit is not None
        existing = self._calendar_settings[self._calendar_to_edit]
        return self.async_show_form(
            step_id="calendar_settings",
            data_schema=get_calendar_settings_schema(
                existing[CONF_CALENDAR_NAME],
                existing[CONF_CALENDAR_COLOR],
                existing[CONF_CALENDAR_TEXT_COLOR],
                existing.get(CONF_CALENDAR_PERSON_ENTITY, ""),
            ),
            description_placeholders={"calendar": self._calendar_name(self._calendar_to_edit)},
        )

    async def async_step_finish_calendar_settings(
        self,
        _user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Continue setup without editing more calendar settings."""
        return await self.async_step_defaults()

    async def async_step_defaults(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Collect global view, layout, time-window, and palette defaults."""
        errors: dict[str, str] = {}
        if user_input is not None:
            errors = _validate_hours(user_input)
            if not errors:
                options = {
                    **user_input,
                    CONF_CALENDARS: self._calendars,
                    CONF_CALENDAR_SETTINGS: self._calendar_settings,
                }
                return self.async_create_entry(title="Family Calendar", data={}, options=options)

        return self.async_show_form(
            step_id="defaults",
            data_schema=get_defaults_schema(DEFAULT_SETTINGS),
            errors=errors,
        )

    def _calendar_name(self, entity_id: str) -> str:
        """Return the current friendly name or a readable entity ID."""
        state = self.hass.states.get(entity_id)
        if state is not None:
            return str(state.attributes.get("friendly_name", entity_id))
        return entity_id.split(".", maxsplit=1)[-1].replace("_", " ").title()

    def _calendar_picker_options(self) -> list[SelectOptionDict]:
        """Return selected calendars with readable labels."""
        return [
            {"value": entity_id, "label": f"{self._calendar_name(entity_id)} ({entity_id})"}
            for entity_id in self._calendars
        ]


def _validate_hours(user_input: dict[str, Any]) -> dict[str, str]:
    """Ensure the visible time window ends after it starts."""
    if user_input["start_hour"] >= user_input["end_hour"]:
        return {"base": "invalid_hours"}
    return {}


__all__ = ["KdevFamilyCalendarConfigFlowHandler"]

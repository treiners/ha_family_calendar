"""Options flow for changing calendars and display defaults."""

from typing import Any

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
    DEFAULT_CALENDAR_COLORS,
    DEFAULT_CALENDAR_TEXT_COLOR,
    DEFAULT_SETTINGS,
)
from homeassistant import config_entries
from homeassistant.helpers.selector import SelectOptionDict

from .schemas import get_calendar_picker_schema, get_calendar_settings_schema, get_defaults_schema, get_markers_schema
from .schemas.options import get_calendar_selection_schema, get_errand_access_schema


class KdevFamilyCalendarOptionsFlow(config_entries.OptionsFlowWithReload):
    """Let the user change calendars and card defaults after setup."""

    def __init__(self) -> None:
        """Initialize the flow state."""
        self._calendars: list[str] = []
        self._calendar_settings: dict[str, dict[str, str]] = {}
        self._calendar_to_edit: str | None = None

    async def async_step_init(
        self,
        _user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Show the options sections."""
        return self.async_show_menu(
            step_id="init",
            menu_options=["calendars", "display_defaults", "markers", "errand_access"],
        )

    async def async_step_calendars(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Select calendars and update their display names and colors."""
        if user_input is not None:
            if not user_input[CONF_CALENDARS]:
                return self.async_show_form(
                    step_id="calendars",
                    data_schema=get_calendar_selection_schema(self.config_entry.options.get(CONF_CALENDARS, [])),
                    errors={"base": "invalid_calendars"},
                )

            self._calendars = user_input[CONF_CALENDARS]
            current_settings = self.config_entry.options.get(CONF_CALENDAR_SETTINGS, {})
            self._calendar_settings = {}
            for index, entity_id in enumerate(self._calendars):
                existing = current_settings.get(entity_id, {})
                self._calendar_settings[entity_id] = {
                    CONF_CALENDAR_NAME: existing.get(CONF_CALENDAR_NAME) or self._calendar_name(entity_id),
                    CONF_CALENDAR_COLOR: existing.get(CONF_CALENDAR_COLOR)
                    or DEFAULT_CALENDAR_COLORS[index % len(DEFAULT_CALENDAR_COLORS)],
                    CONF_CALENDAR_TEXT_COLOR: existing.get(CONF_CALENDAR_TEXT_COLOR) or DEFAULT_CALENDAR_TEXT_COLOR,
                    CONF_CALENDAR_PERSON_ENTITY: existing.get(CONF_CALENDAR_PERSON_ENTITY, ""),
                }
            return await self.async_step_calendar_settings_menu()

        return self.async_show_form(
            step_id="calendars",
            data_schema=get_calendar_selection_schema(self.config_entry.options.get(CONF_CALENDARS, [])),
        )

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
        """Save the calendar selection and any display customizations."""
        return self.async_create_entry(
            title="",
            data={
                **self.config_entry.options,
                CONF_CALENDARS: self._calendars,
                CONF_CALENDAR_SETTINGS: self._calendar_settings,
            },
        )

    async def async_step_display_defaults(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Update only the global display defaults."""
        defaults = {**DEFAULT_SETTINGS, **self.config_entry.options}
        errors: dict[str, str] = {}
        if user_input is not None:
            if user_input[CONF_START_HOUR] >= user_input[CONF_END_HOUR]:
                errors["base"] = "invalid_hours"
            else:
                return self.async_create_entry(
                    title="",
                    data={**self.config_entry.options, **user_input},
                )

        return self.async_show_form(
            step_id="display_defaults",
            data_schema=get_defaults_schema(defaults),
            errors=errors,
        )

    async def async_step_markers(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Edit the default day markers and icon keywords."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    **self.config_entry.options,
                    CONF_DAY_MARKERS: user_input.get(
                        CONF_DAY_MARKERS,
                        self.config_entry.options.get(CONF_DAY_MARKERS, []),
                    ),
                    CONF_ICON_KEYWORDS: user_input.get(
                        CONF_ICON_KEYWORDS,
                        self.config_entry.options.get(CONF_ICON_KEYWORDS, []),
                    ),
                },
            )
        return self.async_show_form(
            step_id="markers",
            data_schema=get_markers_schema(
                self.config_entry.options.get(CONF_DAY_MARKERS, []),
                self.config_entry.options.get(CONF_ICON_KEYWORDS, []),
            ),
        )

    async def async_step_errand_access(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> config_entries.ConfigFlowResult:
        """Choose the additional Home Assistant users who can manage errands."""
        users: list[SelectOptionDict] = [
            {"value": user.id, "label": user.name or user.id}
            for user in await self.hass.auth.async_get_users()
            if not user.system_generated
        ]
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={**self.config_entry.options, **user_input},
            )

        return self.async_show_form(
            step_id="errand_access",
            data_schema=get_errand_access_schema(
                self.config_entry.options.get(CONF_ERRAND_MANAGERS, []),
                users,
            ),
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


__all__ = ["KdevFamilyCalendarOptionsFlow"]

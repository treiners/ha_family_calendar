"""Schemas for the Family Calendar setup flow."""

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from custom_components.kdev_family_calendar.const import (
    CONF_CALENDAR_COLOR,
    CONF_CALENDAR_NAME,
    CONF_CALENDAR_PERSON_ENTITY,
    CONF_CALENDAR_TEXT_COLOR,
    CONF_CALENDAR_TO_EDIT,
    CONF_CALENDARS,
    CONF_DARK_CARD_COLOR,
    CONF_DARK_DAY_COLOR,
    CONF_DARK_HEADER_COLOR,
    CONF_DARK_TODAY_COLOR,
    CONF_END_HOUR,
    CONF_HOUR_HEIGHT,
    CONF_LAYOUT,
    CONF_LIGHT_CARD_COLOR,
    CONF_LIGHT_DAY_COLOR,
    CONF_LIGHT_HEADER_COLOR,
    CONF_LIGHT_TODAY_COLOR,
    CONF_START_HOUR,
    CONF_THEME,
    CONF_VIEW,
    CONF_WEEKDAY_FONT_SIZE,
)
from homeassistant.helpers import selector
from homeassistant.helpers.selector import SelectOptionDict


def get_user_schema() -> vol.Schema:
    """Build the calendar-selection form."""
    return vol.Schema(
        {
            vol.Required(CONF_CALENDARS): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="calendar", multiple=True),
            ),
        },
    )


def get_calendar_settings_schema(
    name: str,
    color: str,
    text_color: str,
    person_entity: str = "",
) -> vol.Schema:
    """Build one calendar's display and optional profile form."""
    person_entity_field = (
        vol.Optional(CONF_CALENDAR_PERSON_ENTITY, description={"suggested_value": person_entity})
        if person_entity
        else vol.Optional(CONF_CALENDAR_PERSON_ENTITY)
    )
    return vol.Schema(
        {
            vol.Required(CONF_CALENDAR_NAME, default=name): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT),
            ),
            vol.Required(CONF_CALENDAR_COLOR, default=color): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR),
            ),
            vol.Required(CONF_CALENDAR_TEXT_COLOR, default=text_color): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR),
            ),
            person_entity_field: selector.EntitySelector(selector.EntitySelectorConfig(domain="person")),
        },
    )


def get_calendar_picker_schema(calendars: list[SelectOptionDict]) -> vol.Schema:
    """Build the form schema for choosing a calendar to customize."""
    return vol.Schema(
        {
            vol.Required(CONF_CALENDAR_TO_EDIT, default=calendars[0]["value"]): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=calendars,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                ),
            ),
        },
    )


def get_defaults_schema(defaults: Mapping[str, Any]) -> vol.Schema:
    """Build the global display-defaults form."""
    return vol.Schema(
        {
            vol.Required(CONF_VIEW, default=defaults[CONF_VIEW]): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["day", "three_day", "week", "month"],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                    translation_key=CONF_VIEW,
                ),
            ),
            vol.Required(CONF_LAYOUT, default=defaults[CONF_LAYOUT]): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["condensed", "timeline"],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                    translation_key=CONF_LAYOUT,
                ),
            ),
            vol.Required(CONF_START_HOUR, default=defaults[CONF_START_HOUR]): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0,
                    max=22,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                ),
            ),
            vol.Required(CONF_END_HOUR, default=defaults[CONF_END_HOUR]): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=1,
                    max=23,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                ),
            ),
            vol.Required(CONF_HOUR_HEIGHT, default=defaults[CONF_HOUR_HEIGHT]): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=24,
                    max=120,
                    step=1,
                    unit_of_measurement="px",
                    mode=selector.NumberSelectorMode.BOX,
                ),
            ),
            vol.Required(CONF_WEEKDAY_FONT_SIZE, default=defaults[CONF_WEEKDAY_FONT_SIZE]): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=12,
                    max=24,
                    step=1,
                    unit_of_measurement="px",
                    mode=selector.NumberSelectorMode.BOX,
                ),
            ),
            vol.Required(CONF_THEME, default=defaults[CONF_THEME]): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["system", "light", "dark"],
                    mode=selector.SelectSelectorMode.DROPDOWN,
                    translation_key=CONF_THEME,
                ),
            ),
            vol.Required(
                CONF_LIGHT_DAY_COLOR,
                default=defaults[CONF_LIGHT_DAY_COLOR],
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR)),
            vol.Optional(
                CONF_LIGHT_HEADER_COLOR, description={"suggested_value": defaults[CONF_LIGHT_HEADER_COLOR]}
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR)),
            vol.Required(
                CONF_LIGHT_TODAY_COLOR,
                default=defaults[CONF_LIGHT_TODAY_COLOR],
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR)),
            vol.Required(
                CONF_LIGHT_CARD_COLOR,
                default=defaults[CONF_LIGHT_CARD_COLOR],
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR)),
            vol.Required(
                CONF_DARK_DAY_COLOR,
                default=defaults[CONF_DARK_DAY_COLOR],
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR)),
            vol.Optional(
                CONF_DARK_HEADER_COLOR, description={"suggested_value": defaults[CONF_DARK_HEADER_COLOR]}
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR)),
            vol.Required(
                CONF_DARK_TODAY_COLOR,
                default=defaults[CONF_DARK_TODAY_COLOR],
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR)),
            vol.Required(
                CONF_DARK_CARD_COLOR,
                default=defaults[CONF_DARK_CARD_COLOR],
            ): selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR)),
        },
    )


__all__ = ["get_calendar_picker_schema", "get_calendar_settings_schema", "get_defaults_schema", "get_user_schema"]

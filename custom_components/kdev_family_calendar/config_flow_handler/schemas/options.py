"""Schemas for the integration options flow."""

from typing import Any, cast

import voluptuous as vol

from custom_components.kdev_family_calendar.const import (
    CONF_CALENDARS,
    CONF_DAY_MARKERS,
    CONF_ERRAND_MANAGERS,
    CONF_ICON_KEYWORDS,
)
from homeassistant.helpers import selector


def get_markers_schema(day_markers: list[dict[str, Any]], icon_keywords: list[dict[str, Any]]) -> vol.Schema:
    """Build the form schema for day markers and icon keywords."""
    keyword = {"selector": selector.TextSelector(), "required": True}
    icon = {"selector": selector.IconSelector(), "required": True}
    color = {"selector": selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.COLOR))}
    return vol.Schema(
        {
            vol.Optional(CONF_DAY_MARKERS, default=day_markers): selector.ObjectSelector(
                selector.ObjectSelectorConfig(
                    multiple=True,
                    label_field="keyword",
                    description_field="icon",
                    fields=cast("Any", {"keyword": keyword, "icon": icon, "color": color}),
                )
            ),
            vol.Optional(CONF_ICON_KEYWORDS, default=icon_keywords): selector.ObjectSelector(
                selector.ObjectSelectorConfig(
                    multiple=True,
                    label_field="keyword",
                    description_field="icon",
                    fields=cast("Any", {"keyword": keyword, "icon": icon}),
                )
            ),
        }
    )


def get_calendar_selection_schema(calendars: list[str]) -> vol.Schema:
    """Build the form schema for selecting calendars."""
    return vol.Schema(
        {
            vol.Required(CONF_CALENDARS, default=calendars): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="calendar", multiple=True),
            ),
        },
    )


def get_errand_access_schema(
    managers: list[str],
    users: list[selector.SelectOptionDict],
) -> vol.Schema:
    """Build the form schema for choosing additional errand managers."""
    available_users = {user["value"] for user in users}
    selected_managers = [user_id for user_id in managers if user_id in available_users]
    return vol.Schema(
        {
            vol.Optional(CONF_ERRAND_MANAGERS, default=selected_managers): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=users,
                    multiple=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                ),
            ),
        },
    )


__all__ = ["get_calendar_selection_schema", "get_errand_access_schema", "get_markers_schema"]

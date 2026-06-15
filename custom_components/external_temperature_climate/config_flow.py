"""Config flow for External Temperature Climate."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components.climate import DOMAIN as CLIMATE_DOMAIN
from homeassistant.components.sensor import (
    DOMAIN as SENSOR_DOMAIN,
    SensorDeviceClass,
)
from homeassistant.const import CONF_NAME
from homeassistant.helpers import selector

from .const import (
    CONF_PRESERVE_MODE,
    CONF_SOURCE_ENTITY,
    CONF_TEMPERATURE_SENSOR,
    DEFAULT_PRESERVE_MODE,
    DOMAIN,
)


def _configuration_unique_id(data: dict[str, Any]) -> str:
    """Build the identity used to reject duplicate proxy configurations."""
    return f"{data[CONF_SOURCE_ENTITY]}|{data[CONF_TEMPERATURE_SENSOR]}"


def _required_entity_field(
    key: str,
    defaults: dict[str, Any],
) -> vol.Required:
    """Create an entity field without an invalid null default on first setup."""
    if key in defaults:
        return vol.Required(key, default=defaults[key])
    return vol.Required(key)


def _schema(defaults: dict[str, Any] | None = None) -> vol.Schema:
    """Build the add and reconfigure form schema."""
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                CONF_NAME,
                default=defaults.get(CONF_NAME, "External Temperature Climate"),
            ): selector.TextSelector(),
            _required_entity_field(
                CONF_SOURCE_ENTITY,
                defaults,
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(domain=CLIMATE_DOMAIN)
            ),
            _required_entity_field(
                CONF_TEMPERATURE_SENSOR,
                defaults,
            ): selector.EntitySelector(
                selector.EntitySelectorConfig(
                    domain=SENSOR_DOMAIN,
                    device_class=SensorDeviceClass.TEMPERATURE,
                )
            ),
            vol.Optional(
                CONF_PRESERVE_MODE,
                default=defaults.get(
                    CONF_PRESERVE_MODE,
                    DEFAULT_PRESERVE_MODE,
                ),
            ): selector.BooleanSelector(),
        }
    )


class ExternalTemperatureClimateConfigFlow(
    config_entries.ConfigFlow,
    domain=DOMAIN,
):
    """Handle graphical configuration for the integration."""

    VERSION = 1

    def _validate_entities(self, data: dict[str, Any]) -> dict[str, str]:
        """Validate submitted entity IDs against current Home Assistant state."""
        errors: dict[str, str] = {}
        source_entity = data[CONF_SOURCE_ENTITY]
        temperature_sensor = data[CONF_TEMPERATURE_SENSOR]

        if (
            not source_entity.startswith(f"{CLIMATE_DOMAIN}.")
            or self.hass.states.get(source_entity) is None
        ):
            errors[CONF_SOURCE_ENTITY] = "invalid_source"

        if (
            not temperature_sensor.startswith(f"{SENSOR_DOMAIN}.")
            or self.hass.states.get(temperature_sensor) is None
        ):
            errors[CONF_TEMPERATURE_SENSOR] = "invalid_sensor"

        return errors

    def _is_duplicate(
        self,
        unique_id: str,
        *,
        exclude_entry_id: str | None = None,
    ) -> bool:
        """Return whether another config entry uses the same two entities."""
        return any(
            entry.entry_id != exclude_entry_id and entry.unique_id == unique_id
            for entry in self._async_current_entries()
        )

    async def async_step_user(self, user_input=None):
        """Create a proxy climate from the graphical integration picker."""
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = self._validate_entities(user_input)
            unique_id = _configuration_unique_id(user_input)
            if not errors and self._is_duplicate(unique_id):
                errors["base"] = "already_configured"

            if not errors:
                await self.async_set_unique_id(unique_id)
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=_schema(user_input),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input=None):
        """Update an existing graphical configuration."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}

        if user_input is not None:
            errors = self._validate_entities(user_input)
            unique_id = _configuration_unique_id(user_input)
            if not errors and self._is_duplicate(
                unique_id,
                exclude_entry_id=entry.entry_id,
            ):
                errors["base"] = "already_configured"

            if not errors:
                return self.async_update_reload_and_abort(
                    entry,
                    title=user_input[CONF_NAME],
                    data=user_input,
                    unique_id=unique_id,
                )

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_schema(user_input or dict(entry.data)),
            errors=errors,
        )

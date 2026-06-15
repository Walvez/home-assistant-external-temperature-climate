"""Climate proxy that reads room temperature from a separate sensor."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components.climate import ClimateEntity, ClimateEntityFeature
from homeassistant.components.climate.const import HVACMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    ATTR_ENTITY_ID,
    CONF_NAME,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
)
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.entity_component import DATA_INSTANCES
from homeassistant.helpers.event import async_track_state_change_event

from .coordinator import PendingModeChange, temperature_only_payload
from .const import (
    CONF_PRESERVE_MODE,
    CONF_SOURCE_ENTITY,
    CONF_TEMPERATURE_SENSOR,
    DEFAULT_PRESERVE_MODE,
    MODE_CHANGE_DELAY,
)
from .forwarding import async_forward_entity_call, schedule_service_call
from .model import build_proxy_snapshot

CLIMATE_DOMAIN = "climate"

PLATFORM_SCHEMA = cv.PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_NAME): cv.string,
        vol.Required(CONF_SOURCE_ENTITY): cv.entity_id,
        vol.Required(CONF_TEMPERATURE_SENSOR): cv.entity_id,
        vol.Optional(
            CONF_PRESERVE_MODE,
            default=DEFAULT_PRESERVE_MODE,
        ): cv.boolean,
    }
)


async def async_setup_platform(
    hass: HomeAssistant,
    config: dict[str, Any],
    async_add_entities,
    discovery_info=None,
) -> None:
    """Set up External Temperature Climate from YAML."""
    async_add_entities([_entity_from_config(config)])


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities,
) -> None:
    """Set up External Temperature Climate from a config entry."""
    async_add_entities(
        [
            _entity_from_config(
                entry.data,
                unique_id=entry.entry_id,
            )
        ]
    )


def _entity_from_config(
    config: dict[str, Any],
    *,
    unique_id: str | None = None,
) -> ExternalTemperatureClimate:
    """Create a proxy climate entity from either setup path."""
    return ExternalTemperatureClimate(
        name=config[CONF_NAME],
        source_entity=config[CONF_SOURCE_ENTITY],
        temperature_sensor=config[CONF_TEMPERATURE_SENSOR],
        preserve_mode_on_temperature=config.get(
            CONF_PRESERVE_MODE,
            DEFAULT_PRESERVE_MODE,
        ),
        unique_id=unique_id,
    )


class ExternalTemperatureClimate(ClimateEntity):
    """Mirror an AC and replace its current temperature with a sensor."""

    _attr_should_poll = False
    _attr_supported_features = (
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.FAN_MODE
        | ClimateEntityFeature.SWING_MODE
        | ClimateEntityFeature.TURN_ON
        | ClimateEntityFeature.TURN_OFF
    )

    def __init__(
        self,
        *,
        name: str,
        source_entity: str,
        temperature_sensor: str,
        preserve_mode_on_temperature: bool = DEFAULT_PRESERVE_MODE,
        unique_id: str | None = None,
    ) -> None:
        self._attr_name = name
        self._attr_unique_id = unique_id or (
            f"external_temperature_climate_{source_entity}_{temperature_sensor}"
        )
        self._source_entity = source_entity
        self._temperature_sensor = temperature_sensor
        self._preserve_mode_on_temperature = preserve_mode_on_temperature
        self._mode_change = PendingModeChange(
            forward=self._async_forward_hvac_mode,
            delay=MODE_CHANGE_DELAY,
            create_task=self._create_mode_task,
        )

    def _create_mode_task(self, coroutine):
        """Create a Home Assistant-owned task for a pending mode command."""
        return self.hass.async_create_task(
            coroutine,
            name=f"{self.entity_id or self._attr_unique_id} pending HVAC mode",
            eager_start=False,
        )

    async def _async_forward_hvac_mode(self, hvac_mode: HVACMode) -> None:
        """Forward a mode after the HomeKit temperature-command window."""
        self._forward("set_hvac_mode", {"hvac_mode": hvac_mode})

    async def async_added_to_hass(self) -> None:
        """Subscribe to both source entities."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_track_state_change_event(
                self.hass,
                [self._source_entity, self._temperature_sensor],
                self._async_source_changed,
            )
        )

    async def _async_source_changed(self, event: Event) -> None:
        self.async_write_ha_state()

    async def async_will_remove_from_hass(self) -> None:
        """Cancel delayed work before the entity is unloaded."""
        self._mode_change.cancel()
        await super().async_will_remove_from_hass()

    @property
    def available(self) -> bool:
        source = self.hass.states.get(self._source_entity)
        return source is not None and source.state not in {"unavailable", "unknown"}

    def _snapshot(self) -> dict[str, Any]:
        source = self.hass.states.get(self._source_entity)
        sensor = self.hass.states.get(self._temperature_sensor)
        return build_proxy_snapshot(
            source_state=source.state if source else HVACMode.OFF,
            source_attributes=dict(source.attributes) if source else {},
            sensor_state=sensor.state if sensor else "unavailable",
            sensor_unit=(
                sensor.attributes.get("unit_of_measurement") if sensor else None
            ),
            target_unit=self.temperature_unit,
        )

    @property
    def temperature_unit(self) -> str:
        return self.hass.config.units.temperature_unit

    @property
    def hvac_mode(self) -> HVACMode:
        mode = self._snapshot()["hvac_mode"]
        try:
            return HVACMode(mode)
        except ValueError:
            return HVACMode.OFF

    @property
    def hvac_modes(self) -> list[HVACMode]:
        modes = []
        for mode in self._snapshot()["hvac_modes"]:
            try:
                modes.append(HVACMode(mode))
            except ValueError:
                continue
        return modes or [HVACMode.OFF]

    @property
    def current_temperature(self) -> float | None:
        return self._snapshot()["current_temperature"]

    @property
    def target_temperature(self) -> float | None:
        return self._snapshot()["target_temperature"]

    @property
    def min_temp(self) -> float:
        return self._snapshot()["min_temp"] or 16

    @property
    def max_temp(self) -> float:
        return self._snapshot()["max_temp"] or 30

    @property
    def target_temperature_step(self) -> float | None:
        return self._snapshot()["target_temperature_step"]

    @property
    def fan_mode(self) -> str | None:
        return self._snapshot()["fan_mode"]

    @property
    def fan_modes(self) -> list[str] | None:
        return self._snapshot()["fan_modes"]

    @property
    def swing_mode(self) -> str | None:
        return self._snapshot()["swing_mode"]

    @property
    def swing_modes(self) -> list[str] | None:
        return self._snapshot()["swing_modes"]

    def _forward(self, service: str, data: dict[str, Any] | None = None) -> None:
        payload = {ATTR_ENTITY_ID: self._source_entity}
        if data:
            payload.update(data)
        schedule_service_call(
            create_task=self.hass.async_create_task,
            service_call=self.hass.services.async_call,
            domain=CLIMATE_DOMAIN,
            service=service,
            payload=payload,
        )

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set the physical AC target without recursively calling this proxy."""
        self._mode_change.note_temperature_change()
        component = self.hass.data[DATA_INSTANCES][CLIMATE_DOMAIN]
        await async_forward_entity_call(
            get_entity=component.get_entity,
            source_entity_id=self._source_entity,
            method="async_set_temperature",
            data=temperature_only_payload(kwargs),
            context=self._context,
        )

    async def async_set_hvac_mode(self, hvac_mode: HVACMode) -> None:
        if (
            self._preserve_mode_on_temperature
            and hvac_mode == HVACMode.AUTO
        ):
            self._mode_change.schedule(hvac_mode)
            return
        self._forward("set_hvac_mode", {"hvac_mode": hvac_mode})

    async def async_set_fan_mode(self, fan_mode: str) -> None:
        self._forward("set_fan_mode", {"fan_mode": fan_mode})

    async def async_set_swing_mode(self, swing_mode: str) -> None:
        self._forward("set_swing_mode", {"swing_mode": swing_mode})

    async def async_turn_on(self) -> None:
        self._forward(SERVICE_TURN_ON)

    async def async_turn_off(self) -> None:
        self._forward(SERVICE_TURN_OFF)

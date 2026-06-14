"""Pure state mapping for an external-temperature climate proxy."""

from __future__ import annotations

from typing import Any


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _convert_temperature(
    value: float | None,
    from_unit: str | None,
    to_unit: str | None,
) -> float | None:
    if value is None or not from_unit or not to_unit or from_unit == to_unit:
        return value
    if from_unit in {"°F", "F"} and to_unit in {"°C", "C"}:
        return (value - 32) * 5 / 9
    if from_unit in {"°C", "C"} and to_unit in {"°F", "F"}:
        return value * 9 / 5 + 32
    return value


def build_proxy_snapshot(
    *,
    source_state: str,
    source_attributes: dict[str, Any],
    sensor_state: str,
    sensor_unit: str | None = None,
    target_unit: str | None = None,
) -> dict[str, Any]:
    """Combine source AC controls with an external current temperature."""
    return {
        "hvac_mode": source_state,
        "hvac_modes": source_attributes.get("hvac_modes", []),
        "current_temperature": _convert_temperature(
            _as_float(sensor_state),
            sensor_unit,
            target_unit,
        ),
        "target_temperature": source_attributes.get("temperature"),
        "min_temp": source_attributes.get("min_temp"),
        "max_temp": source_attributes.get("max_temp"),
        "target_temperature_step": source_attributes.get("target_temp_step"),
        "fan_mode": source_attributes.get("fan_mode"),
        "fan_modes": source_attributes.get("fan_modes"),
        "swing_mode": source_attributes.get("swing_mode"),
        "swing_modes": source_attributes.get("swing_modes"),
    }

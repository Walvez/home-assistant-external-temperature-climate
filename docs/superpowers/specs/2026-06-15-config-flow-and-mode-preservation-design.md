# Config Flow and Mode Preservation Design

## Goal

Upgrade External Temperature Climate with:

1. A Home Assistant graphical configuration flow.
2. A reconfiguration flow for changing the name, source climate entity, or
   external temperature sensor.
3. Protection against Siri temperature adjustments unexpectedly changing the
   physical air conditioner from cooling or heating to automatic mode.
4. Continued compatibility with existing YAML installations.

## User Experience

### Add Integration

The user opens:

`Settings -> Devices & services -> Add integration -> External Temperature Climate`

The form contains three required fields:

- Name
- Source climate entity
- External temperature sensor

It also contains one optional switch:

- Preserve the current HVAC mode when adjusting temperature, enabled by
  default.

The entity selectors restrict choices to:

- `climate` entities for the source.
- `sensor` entities whose device class is temperature for the external sensor.

Submitting the form creates one config entry and one proxy climate entity.
Creating a second entry with the same source climate and temperature sensor is
rejected.

### Reconfigure

The integration entry exposes Home Assistant's reconfigure action. The same
three values can be changed without deleting and recreating the entry.

After reconfiguration, Home Assistant reloads the entry and preserves the
entity registry identity. The graphical entity uses the stable config entry ID
for its entity unique ID, while the config entry's duplicate-detection unique
ID is derived from the source climate entity and external temperature sensor.
When those selections change, the duplicate-detection unique ID is updated
after conflict validation.

### YAML Compatibility

The existing YAML platform remains supported:

```yaml
climate:
  - platform: external_temperature_climate
    name: Bedroom AC
    source_entity: climate.source
    temperature_sensor: sensor.room_temperature
    preserve_mode_on_temperature: true
```

YAML configuration and config entries use the same entity implementation but
remain separate setup paths. This release does not automatically import YAML
into a config entry, avoiding duplicate entities and unexpected migrations.

`preserve_mode_on_temperature` is optional and defaults to `true`.

The documentation recommends that existing users either keep YAML or remove
the YAML block before creating the equivalent graphical entry.

## Architecture

### Config Flow

Add `config_flow.py` containing:

- `ExternalTemperatureClimateConfigFlow`
- `async_step_user`
- `async_step_reconfigure`
- Shared schema construction and validation helpers

Add Home Assistant translation resources:

- `strings.json`
- `translations/en.json`
- `translations/zh-Hans.json`

Set `"config_flow": true` in `manifest.json`.

### Config Entry Setup

The integration `__init__.py` implements:

- `async_setup_entry`
- `async_unload_entry`

Config entries forward setup to the climate platform. The climate platform
implements `async_setup_entry` and creates the same
`ExternalTemperatureClimate` entity used by YAML setup.

Configuration keys are moved to a small constants module so the YAML schema,
config flow, setup code, and tests share one definition.

## Siri Mode Preservation

### Observed Behavior

When Siri receives a relative command such as "raise the temperature by one
degree," HomeKit can issue two commands:

1. Change the thermostat mode to `auto`.
2. Set a new target temperature.

Forwarding both commands immediately changes a cooling or heating air
conditioner to automatic mode. This is undesirable because the user's intent
was only to adjust the temperature.

### Required Behavior

- A standalone mode command must still work.
- A temperature command must change only the target temperature.
- If a mode command is immediately followed by a temperature command, the
  pending mode command is cancelled.
- Cooling, heating, and automatic modes remain available for explicit mode
  changes.

### Implementation

`async_set_hvac_mode` no longer forwards immediately. It schedules a delayed
mode change for 0.5 seconds.

`async_set_temperature`:

1. Cancels any pending mode change.
2. Removes any mode-related fields from the temperature payload.
3. Calls the source entity's `async_set_temperature` directly with only
   temperature-related data.

The delay is long enough to combine HomeKit's paired commands while remaining
short enough that an explicit mode change still feels immediate.

Each entity owns its pending task. The task is cancelled when the entity is
removed or Home Assistant reloads the config entry.

Mode preservation is enabled by default for both YAML and graphical
configuration. Users can disable it in YAML or through the graphical
reconfiguration flow if their HomeKit setup does not emit the paired command
sequence or they prefer the original pass-through behavior.

## Error Handling

- Missing source climate entities make the proxy unavailable.
- Invalid or unavailable temperature sensors do not block AC controls.
- Config flow validation reports missing or wrong-domain entities before
  creating the entry.
- Duplicate graphical configurations display an already-configured error.
- Reconfiguration rejects values that conflict with another existing entry.
- A cancelled pending mode task exits silently and is not logged as an error.

## Testing

Add tests before implementation for:

1. The manifest declaring config-flow support.
2. User-flow schema and config-entry creation.
3. Duplicate entry rejection.
4. Reconfiguration and entry reload.
5. Stable entity identity after reconfiguration.
6. Config-entry platform setup.
7. A standalone HVAC mode command being forwarded after the delay.
8. A temperature command cancelling a pending mode change.
9. Temperature forwarding dropping an unexpected `hvac_mode`.
10. Disabling mode preservation restores immediate mode forwarding.
11. Existing YAML setup remaining supported.
12. Required English and Simplified Chinese translation resources.

All existing state-combination, temperature-conversion, forwarding, packaging,
and privacy tests remain required.

## Release

Publish as a new minor release because the update adds a graphical setup path
and changes command coordination while preserving the existing YAML interface.
The README and release notes must explain:

- How to add and reconfigure the integration graphically.
- How existing YAML users avoid duplicate entities.
- Why Siri could change the mode to automatic.
- How the new mode-preservation behavior works.

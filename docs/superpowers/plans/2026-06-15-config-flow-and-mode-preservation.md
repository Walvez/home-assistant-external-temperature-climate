# Config Flow and Mode Preservation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add graphical setup and reconfiguration while preventing Siri relative-temperature commands from unexpectedly changing the air conditioner's HVAC mode.

**Architecture:** Keep one `ExternalTemperatureClimate` entity implementation for YAML and config entries. Add a standard Home Assistant config flow and config-entry forwarding, then isolate Siri/HomeKit command coordination in a small, independently tested helper that delays mode changes and cancels them when a temperature command immediately follows.

**Tech Stack:** Python 3.13+, Home Assistant custom integration APIs, voluptuous schemas, Home Assistant entity selectors, `asyncio`, `unittest`, JSON translation resources.

---

## File Structure

- Create `custom_components/external_temperature_climate/const.py`: shared domain and configuration keys.
- Create `custom_components/external_temperature_climate/config_flow.py`: graphical add and reconfigure flows.
- Create `custom_components/external_temperature_climate/coordinator.py`: pending HVAC-mode command lifecycle.
- Create `custom_components/external_temperature_climate/strings.json`: canonical UI strings.
- Create `custom_components/external_temperature_climate/translations/en.json`: English UI translation.
- Create `custom_components/external_temperature_climate/translations/zh-Hans.json`: Simplified Chinese UI translation.
- Modify `custom_components/external_temperature_climate/__init__.py`: config-entry setup and unload.
- Modify `custom_components/external_temperature_climate/climate.py`: config-entry platform setup and mode preservation.
- Modify `custom_components/external_temperature_climate/manifest.json`: enable config flow and bump version.
- Modify `tests/test_forwarding.py`: mode coordination regression tests.
- Create `tests/test_config_flow_package.py`: config-flow and translation package tests.
- Modify `tests/test_package.py`: config-entry setup and release metadata tests.
- Modify `README.md`: graphical setup, YAML compatibility, Siri behavior, reconfiguration.

### Task 1: Shared Configuration Contract

**Files:**
- Create: `custom_components/external_temperature_climate/const.py`
- Modify: `custom_components/external_temperature_climate/climate.py`
- Modify: `tests/test_package.py`

- [ ] **Step 1: Write the failing test**

Add a package test that imports or inspects `const.py` and asserts these values:

```python
DOMAIN = "external_temperature_climate"
CONF_SOURCE_ENTITY = "source_entity"
CONF_TEMPERATURE_SENSOR = "temperature_sensor"
CONF_PRESERVE_MODE = "preserve_mode_on_temperature"
DEFAULT_PRESERVE_MODE = True
MODE_CHANGE_DELAY = 0.5
```

Also assert the YAML schema contains optional
`preserve_mode_on_temperature` with a default of `True`.

- [ ] **Step 2: Run the test to verify it fails**

Run:

```bash
python3 -m unittest tests.test_package -v
```

Expected: failure because `const.py` and the YAML option do not exist.

- [ ] **Step 3: Add the shared constants and YAML option**

Create `const.py` with the exact constants above. Import them from
`climate.py`, remove the duplicate local constants, and extend
`PLATFORM_SCHEMA` with:

```python
vol.Optional(CONF_PRESERVE_MODE, default=DEFAULT_PRESERVE_MODE): cv.boolean
```

Pass the resulting Boolean into `ExternalTemperatureClimate`.

- [ ] **Step 4: Run the package tests**

Run:

```bash
python3 -m unittest tests.test_package -v
```

Expected: all package tests pass.

- [ ] **Step 5: Commit**

```bash
git add custom_components/external_temperature_climate/const.py \
  custom_components/external_temperature_climate/climate.py \
  tests/test_package.py
git commit -m "refactor: centralize integration configuration"
```

### Task 2: Graphical Add and Reconfigure Flow

**Files:**
- Create: `custom_components/external_temperature_climate/config_flow.py`
- Create: `custom_components/external_temperature_climate/strings.json`
- Create: `custom_components/external_temperature_climate/translations/en.json`
- Create: `custom_components/external_temperature_climate/translations/zh-Hans.json`
- Modify: `custom_components/external_temperature_climate/manifest.json`
- Create: `tests/test_config_flow_package.py`

- [ ] **Step 1: Write failing package tests**

Assert:

- `manifest.json` contains `"config_flow": true`.
- `config_flow.py` defines `ExternalTemperatureClimateConfigFlow`,
  `async_step_user`, and `async_step_reconfigure`.
- The user schema uses an entity selector for domain `climate`.
- The temperature schema uses an entity selector for domain `sensor` and
  device class `temperature`.
- The preserve-mode field is a Boolean selector with default `true`.
- `strings.json`, `translations/en.json`, and
  `translations/zh-Hans.json` contain labels and descriptions for every field,
  plus `already_configured`, `invalid_source`, and `invalid_sensor` errors.

- [ ] **Step 2: Run the test to verify it fails**

Run:

```bash
python3 -m unittest tests.test_config_flow_package -v
```

Expected: failure because config-flow files are absent.

- [ ] **Step 3: Implement the config flow**

Use:

```python
class ExternalTemperatureClimateConfigFlow(
    config_entries.ConfigFlow,
    domain=DOMAIN,
):
    VERSION = 1
```

Build the schema with:

```python
selector.EntitySelector(
    selector.EntitySelectorConfig(domain=CLIMATE_DOMAIN)
)
```

and:

```python
selector.EntitySelector(
    selector.EntitySelectorConfig(
        domain=SENSOR_DOMAIN,
        device_class=SensorDeviceClass.TEMPERATURE,
    )
)
```

Validate that selected entity IDs currently exist and have the correct domain.
Set the duplicate-detection unique ID to:

```python
f"{source_entity}|{temperature_sensor}"
```

For reconfiguration, use `self._get_reconfigure_entry()`, reject conflicts with
other entries, call `async_update_reload_and_abort`, and update the unique ID,
title, and data.

- [ ] **Step 4: Add translation resources and manifest flag**

Provide English and Simplified Chinese titles, field names, descriptions, and
errors. Add `"config_flow": true` and bump the manifest version to `1.1.0`.

- [ ] **Step 5: Run config-flow package tests**

Run:

```bash
python3 -m unittest tests.test_config_flow_package -v
```

Expected: all config-flow package tests pass.

- [ ] **Step 6: Commit**

```bash
git add custom_components/external_temperature_climate/config_flow.py \
  custom_components/external_temperature_climate/strings.json \
  custom_components/external_temperature_climate/translations \
  custom_components/external_temperature_climate/manifest.json \
  tests/test_config_flow_package.py
git commit -m "feat: add graphical configuration flow"
```

### Task 3: Config Entry Platform Setup

**Files:**
- Modify: `custom_components/external_temperature_climate/__init__.py`
- Modify: `custom_components/external_temperature_climate/climate.py`
- Modify: `tests/test_package.py`

- [ ] **Step 1: Write failing setup tests**

Assert source structure and signatures for:

```python
async def async_setup_entry(hass, entry)
async def async_unload_entry(hass, entry)
```

in `__init__.py`, and:

```python
async def async_setup_entry(hass, entry, async_add_entities)
```

in `climate.py`.

Assert the integration forwards only the `Platform.CLIMATE` platform and that
the config-entry entity unique ID uses `entry.entry_id`.

- [ ] **Step 2: Run the setup tests to verify they fail**

Run:

```bash
python3 -m unittest tests.test_package -v
```

Expected: failure because config-entry setup is missing.

- [ ] **Step 3: Implement config-entry setup and unload**

In `__init__.py`:

```python
PLATFORMS = [Platform.CLIMATE]

async def async_setup_entry(hass, entry):
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True

async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
```

In `climate.py`, create a shared `_add_entity` helper used by YAML and config
entry setup. Pass `entry.entry_id` as the graphical entity's stable unique ID,
while preserving the existing derived unique ID for YAML entities.

- [ ] **Step 4: Run setup and full tests**

Run:

```bash
python3 -m unittest discover -s tests -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```bash
git add custom_components/external_temperature_climate/__init__.py \
  custom_components/external_temperature_climate/climate.py \
  tests/test_package.py
git commit -m "feat: load proxy climate from config entries"
```

### Task 4: Preserve HVAC Mode During Siri Temperature Changes

**Files:**
- Create: `custom_components/external_temperature_climate/coordinator.py`
- Modify: `custom_components/external_temperature_climate/climate.py`
- Modify: `tests/test_forwarding.py`

- [ ] **Step 1: Write a failing standalone-mode test**

Create a test around `PendingModeChange` using a short injected delay. Schedule
`cool`, wait past the delay, and assert exactly one callback receives `cool`.

- [ ] **Step 2: Run the test and verify it fails**

Run:

```bash
python3 -m unittest tests.test_forwarding -v
```

Expected: import failure because `coordinator.py` does not exist.

- [ ] **Step 3: Implement minimal delayed forwarding**

Implement `PendingModeChange` with:

```python
def schedule(self, mode: str) -> None
def cancel(self) -> None
async def _async_forward_after_delay(self, mode: str) -> None
```

Use `asyncio.create_task`, catch `asyncio.CancelledError`, and clear the owned
task only when the completing task is still current.

- [ ] **Step 4: Run the standalone-mode test**

Expected: PASS.

- [ ] **Step 5: Write failing cancellation and sanitization tests**

Test that:

- Scheduling `cool`, immediately cancelling, and waiting produces no callback.
- `temperature_only_payload({"temperature": 25, "hvac_mode": "auto"})`
  returns only `{"temperature": 25}`.
- Disabling preservation bypasses delayed coordination and keeps immediate
  mode forwarding.

- [ ] **Step 6: Run tests to verify the new tests fail**

Run:

```bash
python3 -m unittest tests.test_forwarding -v
```

Expected: failures for missing cancellation integration and payload sanitizer.

- [ ] **Step 7: Integrate coordination into the climate entity**

On entity construction, create a coordinator when preservation is enabled.

In `async_set_hvac_mode`:

- Schedule the delayed mode when preservation is enabled.
- Forward immediately when disabled.

In `async_set_temperature`:

- Cancel the pending mode.
- Remove `hvac_mode` and mode-related keys from the payload.
- Directly call the source entity with the sanitized payload.

In `async_will_remove_from_hass`, cancel the pending task before calling the
parent method.

- [ ] **Step 8: Run forwarding and full tests**

Run:

```bash
python3 -m unittest tests.test_forwarding -v
python3 -m unittest discover -s tests -v
```

Expected: all tests pass with no task warnings.

- [ ] **Step 9: Commit**

```bash
git add custom_components/external_temperature_climate/coordinator.py \
  custom_components/external_temperature_climate/climate.py \
  tests/test_forwarding.py
git commit -m "fix: preserve HVAC mode during Siri temperature changes"
```

### Task 5: Documentation, Validation, and Release

**Files:**
- Modify: `README.md`
- Modify: `tests/test_package.py`

- [ ] **Step 1: Write failing documentation assertions**

Require README coverage of:

- Graphical add-integration steps.
- Reconfiguration.
- YAML compatibility and duplicate warning.
- Preserve-mode switch.
- Siri relative temperature commands.
- Version `1.1.0`.

- [ ] **Step 2: Run the documentation test to verify it fails**

Run:

```bash
python3 -m unittest tests.test_package -v
```

Expected: failure because README still says graphical setup is unsupported.

- [ ] **Step 3: Update README**

Make graphical setup the recommended path. Keep YAML instructions in a
compatibility section, document the new Boolean option, and explain that
existing YAML users must remove their YAML block before creating an equivalent
graphical entry.

Add a Siri troubleshooting section explaining the paired `auto` plus
temperature command and the 0.5-second cancellation behavior.

- [ ] **Step 4: Run complete verification**

Run:

```bash
python3 -m unittest discover -s tests -v
python3 -m compileall -q custom_components
python3 -m json.tool custom_components/external_temperature_climate/manifest.json >/dev/null
python3 -m json.tool custom_components/external_temperature_climate/strings.json >/dev/null
python3 -m json.tool custom_components/external_temperature_climate/translations/en.json >/dev/null
python3 -m json.tool custom_components/external_temperature_climate/translations/zh-Hans.json >/dev/null
git diff --check
```

Expected: zero failures and zero command errors.

- [ ] **Step 5: Commit documentation**

```bash
git add README.md tests/test_package.py
git commit -m "docs: explain graphical setup and Siri mode handling"
```

- [ ] **Step 6: Publish**

Push `main`, create tag `v1.1.0`, and publish a GitHub release summarizing the
graphical setup and Siri mode-preservation fix.

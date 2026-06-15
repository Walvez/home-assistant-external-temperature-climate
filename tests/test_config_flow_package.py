import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "external_temperature_climate"


class ConfigFlowPackageTests(unittest.TestCase):
    def test_manifest_enables_config_flow(self):
        manifest = json.loads((COMPONENT / "manifest.json").read_text())

        self.assertTrue(manifest["config_flow"])
        self.assertEqual(manifest["version"], "1.1.0")

    def test_config_flow_defines_add_and_reconfigure_steps(self):
        source = (COMPONENT / "config_flow.py").read_text()

        required_fragments = (
            "class ExternalTemperatureClimateConfigFlow(",
            "async_step_user(",
            "async_step_reconfigure(",
            "EntitySelectorConfig(domain=CLIMATE_DOMAIN)",
            "domain=SENSOR_DOMAIN",
            "device_class=SensorDeviceClass.TEMPERATURE",
            "BooleanSelector(",
            "async_update_reload_and_abort(",
            "already_configured",
            "invalid_source",
            "invalid_sensor",
        )
        for fragment in required_fragments:
            self.assertIn(fragment, source)

    def test_fresh_entity_selectors_do_not_receive_null_defaults(self):
        source = (COMPONENT / "config_flow.py").read_text()

        self.assertIn("def _required_entity_field(", source)
        self.assertNotIn(
            "default=defaults.get(CONF_SOURCE_ENTITY)",
            source,
        )
        self.assertNotIn(
            "default=defaults.get(CONF_TEMPERATURE_SENSOR)",
            source,
        )

    def test_ui_resources_cover_all_fields_and_errors(self):
        resources = (
            COMPONENT / "strings.json",
            COMPONENT / "translations" / "en.json",
            COMPONENT / "translations" / "zh-Hans.json",
        )

        for resource in resources:
            content = json.loads(resource.read_text())
            config = content["config"]
            user = config["step"]["user"]
            reconfigure = config["step"]["reconfigure"]

            for field in (
                "name",
                "source_entity",
                "temperature_sensor",
                "preserve_mode_on_temperature",
            ):
                self.assertIn(field, user["data"])
                self.assertIn(field, user["data_description"])
                self.assertIn(field, reconfigure["data"])
                self.assertIn(field, reconfigure["data_description"])

            for error in (
                "already_configured",
                "invalid_source",
                "invalid_sensor",
            ):
                self.assertIn(error, config["error"])


if __name__ == "__main__":
    unittest.main()

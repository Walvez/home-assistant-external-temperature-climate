import importlib.util
from pathlib import Path
import unittest


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "external_temperature_climate"
    / "model.py"
)
SPEC = importlib.util.spec_from_file_location("external_temperature_model", MODULE_PATH)
model = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(model)

build_proxy_snapshot = model.build_proxy_snapshot


class ProxySnapshotTests(unittest.TestCase):
    def test_external_sensor_replaces_source_current_temperature(self):
        snapshot = build_proxy_snapshot(
            source_state="cool",
            source_attributes={
                "temperature": 27,
                "current_temperature": 21,
                "hvac_modes": ["off", "cool", "heat"],
            },
            sensor_state="25.4",
        )

        self.assertEqual(snapshot["current_temperature"], 25.4)
        self.assertEqual(snapshot["target_temperature"], 27)
        self.assertEqual(snapshot["hvac_modes"], ["off", "cool", "heat"])

    def test_invalid_sensor_does_not_break_source_controls(self):
        snapshot = build_proxy_snapshot(
            source_state="heat",
            source_attributes={
                "temperature": 24,
                "hvac_modes": ["off", "cool", "heat"],
                "fan_mode": "auto",
                "fan_modes": ["auto", "low", "high"],
            },
            sensor_state="unavailable",
        )

        self.assertIsNone(snapshot["current_temperature"])
        self.assertEqual(snapshot["hvac_mode"], "heat")
        self.assertEqual(snapshot["target_temperature"], 24)
        self.assertEqual(snapshot["fan_mode"], "auto")

    def test_fahrenheit_sensor_is_converted_to_celsius(self):
        snapshot = build_proxy_snapshot(
            source_state="cool",
            source_attributes={"temperature": 27},
            sensor_state="80.96",
            sensor_unit="°F",
            target_unit="°C",
        )

        self.assertAlmostEqual(snapshot["current_temperature"], 27.2)


if __name__ == "__main__":
    unittest.main()

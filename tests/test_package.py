import json
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components" / "external_temperature_climate"


class IntegrationPackageTests(unittest.TestCase):
    def test_shared_configuration_contract(self):
        constants = (COMPONENT / "const.py").read_text()
        platform = (COMPONENT / "climate.py").read_text()

        required_constants = (
            'DOMAIN = "external_temperature_climate"',
            'CONF_SOURCE_ENTITY = "source_entity"',
            'CONF_TEMPERATURE_SENSOR = "temperature_sensor"',
            'CONF_PRESERVE_MODE = "preserve_mode_on_temperature"',
            "DEFAULT_PRESERVE_MODE = True",
            "MODE_CHANGE_DELAY = 0.5",
        )
        for constant in required_constants:
            self.assertIn(constant, constants)

        self.assertIn("vol.Optional(", platform)
        self.assertIn("CONF_PRESERVE_MODE", platform)
        self.assertIn("default=DEFAULT_PRESERVE_MODE", platform)
        self.assertIn("cv.boolean", platform)

    def test_config_entry_setup_forwards_climate_platform(self):
        integration = (COMPONENT / "__init__.py").read_text()
        platform = (COMPONENT / "climate.py").read_text()

        self.assertIn("PLATFORMS = [Platform.CLIMATE]", integration)
        self.assertIn("async def async_setup_entry(", integration)
        self.assertIn("async_forward_entry_setups(", integration)
        self.assertIn("async def async_unload_entry(", integration)
        self.assertIn("async_unload_platforms(", integration)

        self.assertIn("async def async_setup_entry(", platform)
        self.assertIn("entry.entry_id", platform)
        self.assertIn("unique_id=entry.entry_id", platform)

    def test_manifest_identifies_public_integration(self):
        manifest = json.loads((COMPONENT / "manifest.json").read_text())

        self.assertEqual(manifest["domain"], "external_temperature_climate")
        self.assertEqual(manifest["name"], "External Temperature Climate")
        self.assertEqual(manifest["version"], "1.1.1")
        self.assertEqual(manifest["iot_class"], "local_push")

    def test_platform_declares_required_entity_options(self):
        source = (COMPONENT / "climate.py").read_text()
        constants = (COMPONENT / "const.py").read_text()

        self.assertIn('CONF_SOURCE_ENTITY = "source_entity"', constants)
        self.assertIn('CONF_TEMPERATURE_SENSOR = "temperature_sensor"', constants)
        self.assertIn("CONF_SOURCE_ENTITY,", source)
        self.assertIn("CONF_TEMPERATURE_SENSOR,", source)
        self.assertIn("async_forward_entity_call(", source)
        self.assertNotIn("bedroom_ac_proxy", source)

    def test_public_files_contain_no_private_installation_values(self):
        forbidden_patterns = (
            r"192\.168\.\d{1,3}\.\d{1,3}",
            r"/Users/[A-Za-z0-9._-]+",
            r"(?i)(password|access_token)\s*[:=]\s*['\"]?[^'\"\s]+",
            r"(lumi|miaomiaoc)_cn_[0-9]+",
        )
        files = [
            path
            for path in ROOT.rglob("*")
            if path.is_file()
            and ".git" not in path.parts
            and "__pycache__" not in path.parts
            and "docs" not in path.parts
            and "tests" not in path.parts
        ]

        for path in files:
            content = path.read_text(errors="ignore")
            for pattern in forbidden_patterns:
                self.assertIsNone(
                    re.search(pattern, content),
                    f"Private-looking value matching {pattern!r} found in {path}",
                )

    def test_readme_documents_installation_and_homekit_workflow(self):
        readme = (ROOT / "README.md").read_text()

        required_topics = (
            "21°C",
            "米家空调伴侣 2",
            "蓝牙温湿度计",
            "source_entity",
            "temperature_sensor",
            "HomeKit Bridge",
            "排除原始空调实体",
            "界面温度变化",
            "摄氏度",
            "华氏度",
            "HACS",
        )
        for topic in required_topics:
            self.assertIn(topic, readme)

    def test_readme_documents_graphical_setup_and_siri_mode_protection(self):
        readme = (ROOT / "README.md").read_text()

        required_topics = (
            "v1.1.1",
            "添加集成",
            "重新配置",
            "图形化配置",
            "preserve_mode_on_temperature",
            "相对调温",
            "自动模式",
            "0.5 秒",
            "除湿和送风",
            "HomeKit 恒温器",
            "删除 YAML",
            "重复实体",
        )
        for topic in required_topics:
            self.assertIn(topic, readme)

        self.assertNotIn(
            "第一版仅支持 YAML 配置，暂不提供图形化配置流程",
            readme,
        )

    def test_release_metadata_exists(self):
        hacs = json.loads((ROOT / "hacs.json").read_text())

        self.assertEqual(hacs["name"], "External Temperature Climate")
        self.assertTrue((ROOT / "LICENSE").is_file())
        self.assertTrue((ROOT / ".gitignore").is_file())


if __name__ == "__main__":
    unittest.main()

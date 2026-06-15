import asyncio
import importlib.util
from pathlib import Path
import unittest


MODULE_PATH = (
    Path(__file__).resolve().parents[1]
    / "custom_components"
    / "external_temperature_climate"
    / "forwarding.py"
)
SPEC = importlib.util.spec_from_file_location("external_temperature_forwarding", MODULE_PATH)
forwarding = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(forwarding)

async_forward_entity_call = forwarding.async_forward_entity_call
schedule_service_call = forwarding.schedule_service_call

COORDINATOR_PATH = MODULE_PATH.with_name("coordinator.py")
COORDINATOR_SPEC = importlib.util.spec_from_file_location(
    "external_temperature_coordinator",
    COORDINATOR_PATH,
)
coordinator = importlib.util.module_from_spec(COORDINATOR_SPEC)
assert COORDINATOR_SPEC.loader is not None
COORDINATOR_SPEC.loader.exec_module(coordinator)

PendingModeChange = coordinator.PendingModeChange
temperature_only_payload = coordinator.temperature_only_payload


class DirectEntityForwardingTests(unittest.TestCase):
    def test_target_temperature_calls_source_entity_directly(self):
        calls = []

        class FakeSource:
            def async_set_context(self, context):
                calls.append(("context", context))

            async def async_set_temperature(self, **kwargs):
                calls.append(("temperature", kwargs))

            async def async_request_call(self, coroutine):
                calls.append(("request", None))
                await coroutine

        source = FakeSource()

        async def run_test():
            await async_forward_entity_call(
                get_entity=lambda entity_id: (
                    source if entity_id == "climate.source" else None
                ),
                source_entity_id="climate.source",
                method="async_set_temperature",
                data={"temperature": 26},
                context="test-context",
            )

        asyncio.run(run_test())

        self.assertEqual(
            calls,
            [
                ("request", None),
                ("context", "test-context"),
                ("temperature", {"temperature": 26}),
            ],
        )

    def test_missing_source_entity_raises_clear_error(self):
        async def run_test():
            await async_forward_entity_call(
                get_entity=lambda entity_id: None,
                source_entity_id="climate.missing",
                method="async_set_temperature",
                data={"temperature": 26},
                context=None,
            )

        with self.assertRaisesRegex(
            RuntimeError,
            "Source entity is unavailable: climate.missing",
        ):
            asyncio.run(run_test())


class DeferredServiceForwardingTests(unittest.TestCase):
    def test_same_domain_service_call_disables_eager_start(self):
        scheduled = {}

        async def service_call(domain, service, payload, *, blocking):
            return None

        def create_task(coroutine, *, name, eager_start):
            scheduled.update(
                coroutine=coroutine,
                name=name,
                eager_start=eager_start,
            )
            return "task"

        result = schedule_service_call(
            create_task=create_task,
            service_call=service_call,
            domain="climate",
            service="set_hvac_mode",
            payload={"entity_id": "climate.source", "hvac_mode": "cool"},
        )

        self.assertEqual(result, "task")
        self.assertFalse(scheduled["eager_start"])
        self.assertEqual(
            scheduled["name"],
            "external_temperature_climate climate.set_hvac_mode",
        )
        scheduled["coroutine"].close()


class PendingModeChangeTests(unittest.TestCase):
    def test_standalone_mode_is_forwarded_after_delay(self):
        forwarded = []

        async def run_test():
            async def forward(mode):
                forwarded.append(mode)

            pending = PendingModeChange(
                forward=forward,
                delay=0.01,
            )
            pending.schedule("cool")
            await asyncio.sleep(0.03)

        asyncio.run(run_test())

        self.assertEqual(forwarded, ["cool"])

    def test_temperature_command_cancels_pending_mode(self):
        forwarded = []

        async def run_test():
            async def forward(mode):
                forwarded.append(mode)

            pending = PendingModeChange(
                forward=forward,
                delay=0.02,
            )
            pending.schedule("auto")
            pending.note_temperature_change()
            await asyncio.sleep(0.04)

        asyncio.run(run_test())

        self.assertEqual(forwarded, [])

    def test_mode_after_temperature_is_suppressed(self):
        forwarded = []

        async def run_test():
            async def forward(mode):
                forwarded.append(mode)

            pending = PendingModeChange(
                forward=forward,
                delay=0.02,
            )
            pending.note_temperature_change()
            pending.schedule("auto")
            await asyncio.sleep(0.04)

        asyncio.run(run_test())

        self.assertEqual(forwarded, [])

    def test_temperature_payload_drops_hvac_mode(self):
        self.assertEqual(
            temperature_only_payload(
                {
                    "temperature": 25,
                    "hvac_mode": "auto",
                }
            ),
            {"temperature": 25},
        )


class ClimateModeIntegrationTests(unittest.TestCase):
    def test_only_auto_mode_uses_the_temperature_guard(self):
        climate_source = MODULE_PATH.with_name("climate.py").read_text()

        self.assertIn(
            "if (\n"
            "            self._preserve_mode_on_temperature\n"
            "            and hvac_mode == HVACMode.AUTO\n"
            "        ):",
            climate_source,
        )
        self.assertIn("self._mode_change.schedule(hvac_mode)", climate_source)
        self.assertIn(
            "self._mode_change.note_temperature_change()",
            climate_source,
        )
        self.assertIn(
            'self._forward("set_hvac_mode", {"hvac_mode": hvac_mode})',
            climate_source,
        )


if __name__ == "__main__":
    unittest.main()

"""Focused tests for the extracted SMLIGHT integration module."""

import logging
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from test_reliability import RT, app, kuma_monitor, registry  # noqa: F401


class FakeHAWebSocket:
    responses = {}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def call(self, command):
        return self.responses[command["type"]]


class SMLIGHTIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.original_websocket = RT.ha_websocket
        self.original_storage = RT.config_entries_path
        RT.ha_websocket = FakeHAWebSocket
        self.addCleanup(setattr, RT, "ha_websocket", self.original_websocket)
        self.addCleanup(setattr, RT, "config_entries_path", self.original_storage)

    def test_absent_integration_is_a_clean_noop(self):
        FakeHAWebSocket.responses = {"config_entries/get": []}
        RT.config_entries_path = Path("missing-synthetic-storage")
        with self.assertNoLogs(app.LOG, level="WARNING"):
            self.assertEqual(registry.discover_smlight_devices(RT), [])

    def test_discovers_hosts_and_deduplicates_case_insensitively(self):
        FakeHAWebSocket.responses = {
            "config_entries/get": [
                {
                    "entry_id": "entry-2",
                    "title": "Upstairs",
                    "data": {"host": "coordinator.example.test"},
                },
                {
                    "entry_id": "entry-1",
                    "title": "Downstairs",
                    "data": {"host": "COORDINATOR.EXAMPLE.TEST"},
                },
                {"entry_id": "entry-3", "title": "Garage"},
            ]
        }

        with patch.object(RT, "config_entry_hosts",
            return_value={"entry-3": "garage.example.test"},
        ):
            devices = registry.discover_smlight_devices(RT)

        self.assertEqual([d["name"] for d in devices], ["Garage", "Upstairs"])
        self.assertEqual(devices[0]["host"], "garage.example.test")
        self.assertEqual(devices[1]["entry_id"], "entry-2")

    def test_sync_preserves_monitor_identity_and_saved_inventory(self):
        device = {
            "entry_id": "entry-1",
            "name": "Coordinator",
            "host": "coordinator.example.test",
        }
        ensure = Mock()
        state = {}
        opts = {
            "smlight_monitor_prefix": "SMLIGHT: ",
            "smlight_ping_interval": 60,
            "smlight_max_retries": 2,
        }

        registry.integration_smlight.sync_smlight_devices(
            opts, Mock(), [], [7], state,
            lambda: [device], ensure, logging.getLogger("test-smlight"),
        )

        self.assertEqual(ensure.call_args.kwargs["identity"], "smlight:entry-1")
        self.assertEqual(state["smlight"]["entry-1"]["host"], "coordinator.example.test")


if __name__ == "__main__":
    unittest.main()

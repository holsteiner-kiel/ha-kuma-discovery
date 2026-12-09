"""Focused tests for the extracted UniFi integration module."""

import logging
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from test_reliability import RT, app, kuma_monitor, registry  # noqa: F401


class FakeHAWebSocket:
    responses = {}

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        return False

    def call(self, command):
        return self.responses[command["type"]]


class UniFiIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.original_websocket = RT.ha_websocket
        self.original_storage = RT.config_entries_path
        RT.ha_websocket = FakeHAWebSocket
        self.addCleanup(setattr, RT, "ha_websocket", self.original_websocket)
        self.addCleanup(setattr, RT, "config_entries_path", self.original_storage)

    def test_absent_integration_is_a_clean_noop(self):
        FakeHAWebSocket.responses = {
            "config_entries/get": [],
            "config/device_registry/list": [],
            "config/entity_registry/list": [],
            "get_states": [],
        }
        RT.config_entries_path = Path("missing-synthetic-storage")
        with self.assertNoLogs(app.LOG, level="WARNING"):
            self.assertEqual(registry.discover_unifi_network_devices(RT), [])

    def test_discovers_infrastructure_from_matching_tracker(self):
        FakeHAWebSocket.responses = {
            "config_entries/get": [{"entry_id": "entry-1"}],
            "config/device_registry/list": [{
                "id": "device-1",
                "config_entry_id": "entry-1",
                "connections": [["mac", "02:00:00:00:00:01"]],
                "name": "Workshop Switch",
                "model": "Synthetic Switch",
            }],
            "config/entity_registry/list": [
                {
                    "entity_id": "update.workshop_switch",
                    "device_id": "device-1",
                    "config_entry_id": "entry-1",
                },
                {
                    "entity_id": "device_tracker.workshop_switch",
                    "device_id": None,
                    "config_entry_id": "entry-1",
                    "unique_id": "02:00:00:00:00:01",
                },
            ],
            "get_states": [{
                "entity_id": "device_tracker.workshop_switch",
                "state": "home",
                "attributes": {"ip": "switch.example.test"},
            }],
        }
        with tempfile.TemporaryDirectory() as temp:
            RT.config_entries_path = Path(temp) / "core.config_entries"
            RT.config_entries_path.write_text('{"data":{"entries":[]}}')
            devices = registry.discover_unifi_network_devices(RT)

        self.assertEqual(len(devices), 1)
        self.assertEqual(devices[0]["device_id"], "device-1")
        self.assertEqual(devices[0]["name"], "Workshop Switch")
        self.assertEqual(devices[0]["host"], "switch.example.test")

    def test_sync_preserves_monitor_identity_and_state(self):
        device = {
            "device_id": "device-1",
            "name": "Workshop Switch",
            "host": "switch.example.test",
            "model": "Synthetic Switch",
            "ip_source": "device_tracker.workshop_switch",
        }
        ensure = Mock()
        state = {}
        opts = {
            "unifi_monitor_prefix": "UniFi: ",
            "unifi_ping_interval": 60,
            "unifi_max_retries": 2,
        }

        registry.integration_unifi.sync_unifi_network_devices(
            opts, Mock(), [], [7], state,
            lambda: [device], ensure, logging.getLogger("test-unifi"),
        )

        self.assertEqual(ensure.call_args.kwargs["identity"], "unifi:device-1")
        self.assertEqual(state["known_unifi_device_ids"], ["device-1"])
        self.assertEqual(state["unifi_devices"]["device-1"]["host"], "switch.example.test")


if __name__ == "__main__":
    unittest.main()

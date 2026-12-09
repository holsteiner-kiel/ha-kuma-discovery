"""Focused tests for the extracted Fully Kiosk integration module."""

import json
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


class FullyKioskIntegrationTests(unittest.TestCase):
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
            "config/area_registry/list": [],
        }
        RT.config_entries_path = Path("missing-synthetic-storage")
        with self.assertNoLogs(app.LOG, level="WARNING"):
            self.assertEqual(registry.discover_fully_kiosk_devices(RT), [])

    def test_discovers_one_monitor_per_host_with_area_names(self):
        FakeHAWebSocket.responses = {
            "config_entries/get": [
                {"entry_id": "entry-1", "title": "Fire_Tablet"},
                {"entry_id": "entry-2", "title": "Fire_Tablet"},
            ],
            "config/device_registry/list": [
                {
                    "id": "tablet-1", "config_entry_id": "entry-1",
                    "name": "Fire Tablet", "model": "Synthetic Tablet", "area_id": "area-1",
                },
                {
                    "id": "tablet-2", "config_entry_id": "entry-2",
                    "name": "Fire Tablet", "model": "Synthetic Tablet", "area_id": "area-2",
                },
            ],
            "config/area_registry/list": [
                {"area_id": "area-1", "name": "Kitchen"},
                {"area_id": "area-2", "name": "Hall"},
            ],
        }

        with tempfile.TemporaryDirectory() as temp:
            RT.config_entries_path = Path(temp) / "core.config_entries"
            RT.config_entries_path.write_text(json.dumps({
                "data": {"entries": [
                    {"domain": "fully_kiosk", "entry_id": "entry-1",
                     "data": {"host": "tablet-one.example.test"}},
                    {"domain": "fully_kiosk", "entry_id": "entry-2",
                     "data": {"host": "tablet-two.example.test"}},
                ]},
            }))
            devices = registry.discover_fully_kiosk_devices(RT)

        self.assertEqual(len(devices), 2)
        self.assertEqual(
            {(item["name"], item["host"]) for item in devices},
            {
                ("Fire Tablet Kitchen", "tablet-one.example.test"),
                ("Fire Tablet Hall", "tablet-two.example.test"),
            },
        )

    def test_sync_preserves_monitor_identity_and_state(self):
        device = {
            "device_id": "tablet-1",
            "name": "Fire Tablet Kitchen",
            "host": "tablet-one.example.test",
            "model": "Synthetic Tablet",
            "area": "Kitchen",
        }
        ensure = Mock()
        state = {}
        opts = {
            "fully_kiosk_monitor_prefix": "Fully Kiosk: ",
            "fully_kiosk_ping_interval": 60,
            "fully_kiosk_max_retries": 2,
        }

        registry.integration_fully_kiosk.sync_fully_kiosk_devices(
            opts, Mock(), [], [7], state,
            lambda: [device], ensure, logging.getLogger("test-fully-kiosk"),
        )

        self.assertEqual(ensure.call_args.kwargs["identity"], "fully_kiosk:tablet-1")
        self.assertEqual(state["known_fully_kiosk_device_ids"], ["tablet-1"])
        self.assertEqual(
            state["fully_kiosk_devices"]["tablet-1"]["host"],
            "tablet-one.example.test",
        )


if __name__ == "__main__":
    unittest.main()

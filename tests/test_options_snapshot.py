"""The 2.5.x options snapshot feeds the 3.0.0 migration; it must never leak credentials."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from test_reliability import app  # noqa: F401  (sets sys.path)
import options_snapshot


class OptionsSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "options_snapshot.json"

    def test_records_tuning_options_without_credentials(self):
        opts = {
            "kuma_url": "http://kuma", "kuma_username": "user", "kuma_password": "secret",
            "shelly_ping_interval": 120, "shelly_max_retries": 3,
            "shelly_monitor_prefix": "Shelly: ", "monitor_prefix": "HA Add-on: ",
            "discover_shelly": True, "sync_interval": 300,
        }
        options_snapshot.save_snapshot(opts, Mock(), self.path)
        self.assertEqual(json.loads(self.path.read_text()), {
            "shelly_ping_interval": 120, "shelly_max_retries": 3,
            "shelly_monitor_prefix": "Shelly: ", "monitor_prefix": "HA Add-on: ",
        })
        self.assertNotIn("secret", self.path.read_text())

    def test_unchanged_snapshot_is_not_rewritten(self):
        options_snapshot.save_snapshot({"shelly_max_retries": 2}, Mock(), self.path)
        with patch.object(options_snapshot.state_store, "_atomic_write") as write:
            options_snapshot.save_snapshot({"shelly_max_retries": 2}, Mock(), self.path)
        write.assert_not_called()

    def test_write_failure_only_warns(self):
        log = Mock()
        with patch.object(options_snapshot.state_store, "_atomic_write", side_effect=OSError):
            options_snapshot.save_snapshot({"shelly_max_retries": 2}, log, self.path)
        log.warning.assert_called_once()


if __name__ == "__main__":
    unittest.main()

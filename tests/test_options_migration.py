"""3.0 option layout and the one-time migration from the 2.5 snapshot."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

from test_reliability import app  # noqa: F401  (sets sys.path)
import option_loader
import options_migration

CREDENTIALS = {"kuma_url": "http://kuma.example.test", "kuma_username": "u", "kuma_password": "p"}


def old_defaults():
    snapshot = {}
    for name in option_loader.PING_INTEGRATIONS:
        snapshot[f"{name}_ping_interval"] = 60
        snapshot[f"{name}_max_retries"] = 2
    for key, default in option_loader.MONITOR_PREFIXES.values():
        snapshot[key] = default
    return snapshot


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.dir = Path(self.temp.name)

    def write(self, name, payload):
        path = self.dir / name
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path


class OptionLayoutTests(TempDirTest):
    def load(self, **options):
        return option_loader.load_options(self.write("options.json", {**CREDENTIALS, **options}))

    def test_globals_apply_to_every_ping_integration(self):
        opts = self.load(ping_interval=90, max_retries=4)
        for name in option_loader.PING_INTEGRATIONS:
            self.assertEqual(opts[f"{name}_ping_interval"], 90)
            self.assertEqual(opts[f"{name}_max_retries"], 4)

    def test_override_wins_and_bounds_apply(self):
        opts = self.load(integration_overrides=[
            {"integration": "shelly", "ping_interval": 5, "max_retries": -1, "monitor_prefix": "S: "},
        ])
        self.assertEqual(opts["shelly_ping_interval"], 20)
        self.assertEqual(opts["shelly_max_retries"], 0)
        self.assertEqual(opts["shelly_monitor_prefix"], "S: ")
        self.assertEqual(opts["unifi_ping_interval"], 60)
        self.assertEqual(opts["monitor_prefix"], "HA Add-on: ")

    def test_addon_prefix_override(self):
        opts = self.load(integration_overrides=[{"integration": "addons", "monitor_prefix": "App: "}])
        self.assertEqual(opts["monitor_prefix"], "App: ")

    def test_invalid_overrides_fail_loudly(self):
        cases = [
            [{"integration": "unknown"}],
            [{"integration": "shelly"}, {"integration": "shelly"}],
            [{"integration": "matter", "ping_interval": 30}],
        ]
        for overrides in cases:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                self.load(integration_overrides=overrides)

    def test_schema_offers_exactly_the_known_integrations(self):
        import yaml
        config = yaml.safe_load((Path(option_loader.__file__).parent / "config.yaml").read_text())
        choice = config["schema"]["integration_overrides"][0]["integration"]
        self.assertEqual(choice, "list(" + "|".join(option_loader.INTEGRATION_NAMES) + ")")
        self.assertFalse([k for k in config["options"] if k.endswith(("_ping_interval", "_max_retries", "_monitor_prefix"))])


class MigrationPlanTests(unittest.TestCase):
    def test_old_defaults_produce_new_defaults(self):
        self.assertEqual(options_migration.plan(old_defaults()),
                         {"ping_interval": 60, "max_retries": 2, "integration_overrides": []})

    def test_uniform_change_becomes_global_value(self):
        snapshot = old_defaults()
        for name in option_loader.PING_INTEGRATIONS:
            snapshot[f"{name}_ping_interval"] = 120
        self.assertEqual(options_migration.plan(snapshot)["ping_interval"], 120)
        self.assertEqual(options_migration.plan(snapshot)["integration_overrides"], [])

    def test_individual_changes_become_overrides(self):
        snapshot = old_defaults()
        snapshot["shelly_max_retries"] = 5
        snapshot["hue_ping_interval"] = 30
        snapshot["mqtt_monitor_prefix"] = "Zigbee: "
        snapshot["monitor_prefix"] = "Add-on: "
        self.assertEqual(options_migration.plan(snapshot), {
            "ping_interval": 60, "max_retries": 2,
            "integration_overrides": [
                {"integration": "addons", "monitor_prefix": "Add-on: "},
                {"integration": "hue", "ping_interval": 30},
                {"integration": "mqtt", "monitor_prefix": "Zigbee: "},
                {"integration": "shelly", "max_retries": 5},
            ],
        })

    def test_plan_round_trips_through_option_loader(self):
        snapshot = old_defaults()
        snapshot.update({"shelly_max_retries": 5, "e3dc_ping_interval": 300, "hue_monitor_prefix": "Licht: "})
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "options.json"
            path.write_text(json.dumps({**CREDENTIALS, **options_migration.plan(snapshot)}))
            opts = option_loader.load_options(path)
        for key, value in snapshot.items():
            self.assertEqual(opts[key], value, key)


class MigrationTests(TempDirTest):
    def run_migration(self, snapshot, current=None):
        self.snapshot = self.write("options_snapshot.json", snapshot)
        self.migrated = self.dir / "options_snapshot.migrated.json"
        options = self.write("options.json", current or {**CREDENTIALS, "ping_interval": 60,
                                                         "max_retries": 2, "integration_overrides": []})
        rt, log = Mock(), Mock()
        restarted = options_migration.migrate(rt, options, log, self.snapshot, self.migrated)
        return restarted, rt

    def test_without_snapshot_nothing_happens(self):
        rt = Mock()
        options = self.write("options.json", CREDENTIALS)
        self.assertFalse(options_migration.migrate(rt, options, Mock(), self.dir / "missing.json"))
        rt.supervisor_post.assert_not_called()

    def test_default_snapshot_is_archived_without_supervisor_calls(self):
        restarted, rt = self.run_migration(old_defaults())
        self.assertFalse(restarted)
        rt.supervisor_post.assert_not_called()
        self.assertFalse(self.snapshot.exists())
        self.assertTrue(self.migrated.exists())

    def test_custom_values_are_saved_then_app_restarts_once(self):
        snapshot = old_defaults()
        snapshot["shelly_max_retries"] = 5
        restarted, rt = self.run_migration(snapshot)
        self.assertTrue(restarted)
        (path, payload), (restart_path, _) = [c.args for c in rt.supervisor_post.call_args_list]
        self.assertEqual(path, "/addons/self/options")
        self.assertEqual(payload["options"]["kuma_password"], "p")  # existing options are kept
        self.assertEqual(payload["options"]["integration_overrides"],
                         [{"integration": "shelly", "max_retries": 5}])
        self.assertEqual(restart_path, "/addons/self/restart")
        self.assertFalse(self.snapshot.exists())

    def test_manual_3x_configuration_is_never_overwritten(self):
        snapshot = old_defaults()
        snapshot["shelly_max_retries"] = 5
        restarted, rt = self.run_migration(snapshot, {**CREDENTIALS, "ping_interval": 45})
        self.assertFalse(restarted)
        rt.supervisor_post.assert_not_called()
        self.assertTrue(self.migrated.exists())

    def test_supervisor_failure_keeps_snapshot_for_retry(self):
        snapshot = old_defaults()
        snapshot["shelly_max_retries"] = 5
        self.snapshot = self.write("options_snapshot.json", snapshot)
        options = self.write("options.json", CREDENTIALS)
        rt = Mock()
        rt.supervisor_post.side_effect = RuntimeError("rejected")
        with self.assertRaises(RuntimeError):
            options_migration.migrate(rt, options, Mock(), self.snapshot, self.dir / "m.json")
        self.assertTrue(self.snapshot.exists())


if __name__ == "__main__":
    unittest.main()

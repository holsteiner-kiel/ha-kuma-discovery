# HA Kuma Discovery

![HA Kuma Discovery](ha_kuma_discovery/logo.png)

Home Assistant devices and infrastructure mirrored to Uptime Kuma.

Supports amd64 and aarch64. The current version and its changes are listed in the [changelog](ha_kuma_discovery/CHANGELOG.md).

## Installation

Add this repository in the Home Assistant app/add-on store:

```text
https://github.com/holsteiner-kiel/ha-kuma-discovery
```

Install **HA Kuma Discovery**, set `kuma_url`, `kuma_username` and `kuma_password` in its configuration, then start it and check its logs. Home Assistant Supervisor is required.

[Add repository to Home Assistant](https://my.home-assistant.io/redirect/supervisor_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fholsteiner-kiel%2Fha-kuma-discovery)

## Existing local installation

Keep a backup of the existing add-on configuration and data. A repository installation has a different add-on identity from a local installation; settings and `/data/state.json` are not migrated automatically. Stop the local copy before starting the repository copy, and verify the resulting Kuma monitors before removing the old installation.

## Documentation

- [Configuration and operation](ha_kuma_discovery/DOCS.md)
- [Changelog](ha_kuma_discovery/CHANGELOG.md)

## Adding an integration

1. Create `ha_kuma_discovery/integration_<name>.py` with a `discover_…` and a `sync_…` function. Pass all I/O in as arguments.
2. Add the adapters `discover_<name>(rt)` and `sync_<name>(rt, opts, api, monitors, default_notification_ids, state)` to `registry.py`, plus one entry in `INTEGRATIONS` with the option(s) that enable it.
3. Add the options to `config.yaml` (`options` and `schema`) and `option_loader.py`, and tests in `tests/test_<name>.py`.

## Validation

GitHub Actions runs the automated test suite (`tests/`) plus Python compilation,
workflow linting, shell syntax, YAML metadata and native amd64/aarch64
container builds. These checks do not
replace testing inside Home Assistant with a running Uptime Kuma instance.

## License

Licensed under the [MIT License](LICENSE).

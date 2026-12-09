"""Load and normalize HA Kuma Discovery add-on options."""

import json
from pathlib import Path
from typing import Any, Dict


DEFAULT_PING_INTERVAL = 60
DEFAULT_MAX_RETRIES = 2

# Integrations whose devices are monitored with Kuma Ping monitors.
PING_INTEGRATIONS = (
    "shelly", "unifi", "fritz", "fully_kiosk", "homematic_ip", "e3dc",
    "overkiz", "hue", "smlight", "stiebel_eltron", "synology",
    "airgradient", "homeconnect_local", "ecovacs", "esphome",
)

# Override name -> (internal option key, default Kuma monitor name prefix).
MONITOR_PREFIXES = {
    "addons": ("monitor_prefix", "HA Add-on: "),
    "airgradient": ("airgradient_monitor_prefix", "AirGradient: "),
    "aquael_heater": ("aquael_heater_monitor_prefix", "Aquael Heater: "),
    "e3dc": ("e3dc_monitor_prefix", "E3DC: "),
    "ecovacs": ("ecovacs_monitor_prefix", "Ecovacs: "),
    "esphome": ("esphome_monitor_prefix", "ESPHome: "),
    "fritz": ("fritz_monitor_prefix", "FRITZ!: "),
    "fully_kiosk": ("fully_kiosk_monitor_prefix", "Fully Kiosk: "),
    "homeconnect": ("homeconnect_monitor_prefix", "Home Connect: "),
    "homeconnect_local": ("homeconnect_local_monitor_prefix", "Home Connect Local: "),
    "homematic_ip": ("homematic_ip_monitor_prefix", "Homematic IP: "),
    "hue": ("hue_monitor_prefix", "Hue: "),
    "matter": ("matter_monitor_prefix", "Matter: "),
    "mqtt": ("mqtt_monitor_prefix", "MQTT: "),
    "overkiz": ("overkiz_monitor_prefix", "Somfy: "),
    "shelly": ("shelly_monitor_prefix", "Shelly: "),
    "smlight": ("smlight_monitor_prefix", "SMLIGHT: "),
    "stiebel_eltron": ("stiebel_eltron_monitor_prefix", "Stiebel Eltron: "),
    "synology": ("synology_monitor_prefix", "Synology: "),
    "unifi": ("unifi_monitor_prefix", "UniFi: "),
    "zigbee2mqtt": ("zigbee2mqtt_monitor_prefix", "Zigbee2MQTT: "),
}

INTEGRATION_NAMES = tuple(sorted(MONITOR_PREFIXES))


def _load_overrides(raw) -> Dict[str, Dict[str, Any]]:
    """Validate ``integration_overrides`` and index it by integration name."""
    if not isinstance(raw, list):
        raise ValueError("integration_overrides must be a list")
    overrides: Dict[str, Dict[str, Any]] = {}
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("integration_overrides entries must be objects")
        name = str(item.get("integration") or "").strip()
        if name not in MONITOR_PREFIXES:
            raise ValueError(f"integration_overrides: unknown integration {name!r}")
        if name in overrides:
            raise ValueError(f"integration_overrides: {name!r} is listed twice")
        if name not in PING_INTEGRATIONS and (
            "ping_interval" in item or "max_retries" in item
        ):
            raise ValueError(
                f"integration_overrides: {name!r} uses Push monitors; "
                "only monitor_prefix can be overridden"
            )
        overrides[name] = {
            key: item[key]
            for key in ("ping_interval", "max_retries", "monitor_prefix")
            if item.get(key) is not None
        }
    return overrides


def load_options(options_path: Path) -> Dict[str, Any]:
    with options_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    required = ("kuma_url", "kuma_username", "kuma_password")
    missing = [key for key in required if not str(data.get(key, "")).strip()]
    if missing:
        raise RuntimeError("Missing required option(s): " + ", ".join(missing))

    data["kuma_url"] = str(data["kuma_url"]).rstrip("/")
    level = str(data.get("log_level", "info")).strip().lower()
    if level not in {"debug", "info", "warning", "error"}:
        raise ValueError("log_level must be debug, info, warning, or error")
    data["log_level"] = level
    data["sync_interval"] = max(20, int(data.get("sync_interval", 60)))
    data["heartbeat_interval"] = max(
        data["sync_interval"] + 30,
        int(data.get("heartbeat_interval", 180)),
    )

    data["ping_interval"] = max(20, int(data.get("ping_interval", DEFAULT_PING_INTERVAL)))
    data["max_retries"] = max(0, int(data.get("max_retries", DEFAULT_MAX_RETRIES)))
    overrides = _load_overrides(data.get("integration_overrides") or [])

    # Expand into the per-integration keys the integration modules read.
    for name in PING_INTEGRATIONS:
        override = overrides.get(name, {})
        data[f"{name}_ping_interval"] = max(
            20, int(override.get("ping_interval", data["ping_interval"]))
        )
        data[f"{name}_max_retries"] = max(
            0, int(override.get("max_retries", data["max_retries"]))
        )
    for name, (key, default) in MONITOR_PREFIXES.items():
        data[key] = str(overrides.get(name, {}).get("monitor_prefix", default))

    data["push_down_grace_cycles"] = max(
        1, int(data.get("push_down_grace_cycles", 3))
    )

    defaults = {
        "verify_ssl": True,
        "discover_addons": True,
        "discover_shelly": True,
        "discover_unifi_network_devices": True,
        "discover_fritz_network_devices": True,
        "discover_fully_kiosk_devices": True,
        "discover_homematic_ip_infrastructure": True,
        "discover_matter_devices": True,
        "discover_e3dc_devices": True,
        "discover_overkiz_devices": True,
        "discover_hue_bridge": True,
        "discover_hue_devices": False,
        "discover_smlight_devices": True,
        "discover_stiebel_eltron": True,
        "discover_synology_dsm": True,
        "discover_esphome_devices": True,
        "discover_airgradient_devices": True,
        "discover_aquael_heater_devices": True,
        "discover_homeconnect_local_devices": True,
        "discover_homeconnect_cloud_devices": True,
        "discover_ecovacs_devices": True,
        "discover_zigbee2mqtt_devices": True,
        "discover_mqtt_devices": True,
    }
    for name, default in defaults.items():
        data[name] = bool(data.get(name, default))

    data["ecovacs_ignore_set"] = {
        value.strip().lower()
        for value in str(data.get("ecovacs_ignore", "")).split(",")
        if value.strip()
    }

    data["ignore_slugs_set"] = {
        value.strip()
        for value in str(data.get("ignore_slugs", "")).split(",")
        if value.strip()
    }
    return data

"""Integration registry: adapters between the shared runtime and each integration module.

Every adapter receives the :class:`runtime.Runtime` explicitly instead of
reading module-level globals. ``INTEGRATIONS`` is the single list the sync
loop iterates; adding an integration means adding a module and one entry.
"""

from functools import partial
from typing import Any, Callable, Dict, NamedTuple

import ha_client
import integration_addons
import integration_airgradient
import integration_aquael_heater
import integration_e3dc
import integration_ecovacs
import integration_esphome
import integration_fritz
import integration_fully_kiosk
import integration_home_connect
import integration_homematic
import integration_hue
import integration_matter
import integration_mqtt
import integration_overkiz
import integration_shelly
import integration_smlight
import integration_stiebel_eltron
import integration_synology
import integration_unifi
import push_state


def discover_shelly_devices(rt) -> list[Dict[str, str]]:
    return integration_shelly.discover_shelly_devices(rt.ha_websocket, rt.log)


def sync_addons(rt, opts, api, monitors, default_notification_ids, state):
    integration_addons.sync(
        opts,
        api,
        monitors,
        default_notification_ids,
        state,
        rt.supervisor_get,
        rt.ensure_push_monitor,
        rt.push_status_if_needed,
        rt.log,
    )


def sync_shelly(rt, opts, api, monitors, default_notification_ids, state):
    integration_shelly.sync_shelly(
        opts,
        api,
        monitors,
        default_notification_ids,
        state,
        partial(discover_shelly_devices, rt),
        rt.ensure_ping_monitor,
        rt.log,
    )


def discover_unifi_network_devices(rt) -> list[Dict[str, str]]:
    return integration_unifi.discover_unifi_network_devices(
        rt.ha_websocket, rt.config_entries_path, rt.log,
    )


def sync_unifi_network_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_unifi.sync_unifi_network_devices(
        opts,
        api,
        monitors,
        default_notification_ids,
        state,
        partial(discover_unifi_network_devices, rt),
        rt.ensure_ping_monitor,
        rt.log,
    )


def discover_fritz_network_devices(rt) -> list[Dict[str, str]]:
    return integration_fritz.discover_fritz_network_devices(
        rt.ha_websocket,
        rt.config_entry_hosts,
        ha_client.device_has_identifier,
        ha_client.is_private_or_local_host,
        ha_client.device_mac_from_registry,
        rt.log,
    )


def sync_fritz_network_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_fritz.sync_fritz_network_devices(
        opts,
        api,
        monitors,
        default_notification_ids,
        state,
        partial(discover_fritz_network_devices, rt),
        rt.ensure_ping_monitor,
        rt.log,
    )


def discover_fully_kiosk_devices(rt) -> list[Dict[str, str]]:
    return integration_fully_kiosk.discover_fully_kiosk_devices(
        rt.ha_websocket, rt.config_entry_hosts, rt.log,
    )


def sync_fully_kiosk_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_fully_kiosk.sync_fully_kiosk_devices(
        opts,
        api,
        monitors,
        default_notification_ids,
        state,
        partial(discover_fully_kiosk_devices, rt),
        rt.ensure_ping_monitor,
        rt.log,
    )


def discover_homematic_ip_infrastructure(rt) -> Dict[str, Any]:
    return integration_homematic.discover_homematic_ip_infrastructure(
        rt.ha_websocket,
        rt.config_entry_hosts,
        ha_client.device_has_identifier,
        ha_client.is_private_or_local_host,
        rt.log,
    )


def sync_homematic_ip_infrastructure(rt, opts, api, monitors, default_notification_ids, state):
    integration_homematic.sync_homematic_ip_infrastructure(
        opts,
        api,
        monitors,
        default_notification_ids,
        state,
        partial(discover_homematic_ip_infrastructure, rt),
        rt.ensure_ping_monitor,
        rt.ensure_push_monitor,
        push_state.push_effective_up,
        rt.push_status_if_needed,
        rt.log,
    )


def discover_matter_devices(rt) -> list[Dict[str, Any]]:
    return integration_matter.discover_matter_devices(
        rt.ha_websocket, ha_client.entity_domain, rt.log,
    )


def sync_matter_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_matter.sync_matter_devices(
        opts,
        api,
        monitors,
        default_notification_ids,
        state,
        partial(discover_matter_devices, rt),
        rt.ensure_push_monitor,
        push_state.push_effective_up,
        rt.push_status_if_needed,
        rt.log,
    )


def discover_e3dc_devices(rt) -> list[Dict[str, str]]:
    return integration_e3dc.discover_e3dc_devices(
        rt.ha_websocket,
        rt.config_entry_hosts,
        ha_client.is_private_or_local_host,
        rt.log,
    )


def sync_e3dc_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_e3dc.sync_e3dc_devices(
        opts,
        api,
        monitors,
        default_notification_ids,
        state,
        partial(discover_e3dc_devices, rt),
        rt.ensure_ping_monitor,
        rt.log,
    )


def discover_overkiz_devices(rt) -> Dict[str, Any]:
    return integration_overkiz.discover_overkiz_devices(
        rt.ha_websocket, rt.config_entry_hosts, ha_client.entity_domain, rt.log,
    )


def sync_overkiz_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_overkiz.sync_overkiz_devices(
        opts,
        api,
        monitors,
        default_notification_ids,
        state,
        partial(discover_overkiz_devices, rt),
        rt.ensure_ping_monitor,
        rt.ensure_push_monitor,
        push_state.push_effective_up,
        rt.push_status_if_needed,
        rt.log,
    )


def discover_hue(rt, include_devices: bool = True) -> Dict[str, Any]:
    return integration_hue.discover_hue(
        include_devices, rt.ha_websocket, rt.config_entry_hosts,
        ha_client.entity_domain, rt.log,
    )


def sync_hue(rt, opts, api, monitors, default_notification_ids, state):
    integration_hue.sync_hue(
        opts, api, monitors, default_notification_ids, state, partial(discover_hue, rt),
        rt.ensure_ping_monitor, rt.ensure_push_monitor, push_state.push_effective_up,
        rt.push_status_if_needed, rt.log,
    )


def discover_smlight_devices(rt) -> list[Dict[str, Any]]:
    return integration_smlight.discover_smlight_devices(
        rt.ha_websocket, rt.config_entry_hosts, rt.log,
    )


def sync_smlight_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_smlight.sync_smlight_devices(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_smlight_devices, rt), rt.ensure_ping_monitor, rt.log,
    )


def discover_stiebel_eltron(rt) -> list[Dict[str, Any]]:
    return integration_stiebel_eltron.discover_stiebel_eltron(
        rt.ha_websocket, rt.config_entry_hosts, rt.log,
    )


def sync_stiebel_eltron(rt, opts, api, monitors, default_notification_ids, state):
    integration_stiebel_eltron.sync_stiebel_eltron(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_stiebel_eltron, rt), rt.ensure_ping_monitor, rt.log,
    )


def discover_synology_dsm(rt) -> list[Dict[str, Any]]:
    return integration_synology.discover_synology_dsm(
        rt.ha_websocket, rt.config_entry_hosts, rt.log,
    )


def sync_synology_dsm(rt, opts, api, monitors, default_notification_ids, state):
    integration_synology.sync_synology_dsm(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_synology_dsm, rt), rt.ensure_ping_monitor, rt.log,
    )


def discover_esphome_devices(rt) -> list[Dict[str, Any]]:
    return integration_esphome.discover_esphome_devices(
        rt.ha_websocket, rt.config_entry_hosts, rt.log,
    )


def sync_esphome_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_esphome.sync_esphome_devices(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_esphome_devices, rt), rt.ensure_ping_monitor, rt.log,
    )


def discover_aquael_heater_devices(rt) -> list[Dict[str, Any]]:
    return integration_aquael_heater.discover_aquael_heater_devices(rt.ha_websocket, rt.log)


def sync_aquael_heater_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_aquael_heater.sync_aquael_heater_devices(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_aquael_heater_devices, rt), rt.ensure_push_monitor, push_state.push_effective_up,
        rt.push_status_if_needed, rt.log,
    )


def discover_airgradient_devices(rt) -> list[Dict[str, Any]]:
    return integration_airgradient.discover_airgradient_devices(
        rt.ha_websocket, rt.config_entry_hosts, rt.log,
    )


def sync_airgradient_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_airgradient.sync_airgradient_devices(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_airgradient_devices, rt), rt.ensure_ping_monitor, rt.log,
    )


def discover_home_connect_local(rt):
    return integration_home_connect.discover_home_connect_local(
        rt.ha_websocket, rt.config_entry_hosts, rt.log,
    )


def sync_home_connect_local(rt, opts, api, monitors, default_notification_ids, state):
    integration_home_connect.sync_home_connect_local(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_home_connect_local, rt), rt.ensure_ping_monitor, rt.ensure_push_monitor,
        push_state.push_effective_up, rt.push_status_if_needed, rt.log,
    )


def discover_home_connect_cloud(rt):
    local = discover_home_connect_local(rt)
    return integration_home_connect.discover_home_connect_cloud(
        rt.ha_websocket, rt.log, local.get("appliance_ids") or set(),
    )


def sync_home_connect_cloud(rt, opts, api, monitors, default_notification_ids, state):
    integration_home_connect.sync_home_connect_cloud(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_home_connect_cloud, rt), rt.ensure_push_monitor, push_state.push_effective_up,
        rt.push_status_if_needed, rt.log,
    )


def discover_ecovacs_devices(rt):
    return integration_ecovacs.discover_ecovacs_devices(rt.ha_websocket, rt.log)


def sync_ecovacs_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_ecovacs.sync_ecovacs_devices(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_ecovacs_devices, rt), rt.ensure_ping_monitor, rt.log,
    )






def discover_mqtt_physical_devices(rt) -> Dict[str, list[Dict[str, Any]]]:
    return integration_mqtt.discover_mqtt_physical_devices(
        rt.ha_websocket, ha_client.entity_domain, rt.log,
    )


def _sync_mqtt_device_list(rt, opts, api, monitors, default_notification_ids, state,
    devices, prefix, state_key,):
    integration_mqtt._sync_mqtt_device_list(
        opts, api, monitors, default_notification_ids, state,
        devices, prefix, state_key, rt.ensure_push_monitor,
        push_state.push_effective_up, rt.push_status_if_needed, rt.log,
    )


def sync_mqtt_devices(rt, opts, api, monitors, default_notification_ids, state):
    integration_mqtt.sync_mqtt_devices(
        opts, api, monitors, default_notification_ids, state,
        partial(discover_mqtt_physical_devices, rt), partial(_sync_mqtt_device_list, rt),
    )


class Integration(NamedTuple):
    name: str
    options: tuple[str, ...]  # enabled when any of these options is true
    sync: Callable[..., None]

    def enabled(self, opts: Dict[str, Any]) -> bool:
        return any(opts[key] for key in self.options)


# Order matters only for log readability; integrations are independent.
INTEGRATIONS: tuple[Integration, ...] = tuple(
    Integration(sync.__name__, keys, sync)
    for keys, sync in (
        (("discover_addons",), sync_addons),
        (("discover_shelly",), sync_shelly),
        (("discover_unifi_network_devices",), sync_unifi_network_devices),
        (("discover_fritz_network_devices",), sync_fritz_network_devices),
        (("discover_fully_kiosk_devices",), sync_fully_kiosk_devices),
        (("discover_homematic_ip_infrastructure",), sync_homematic_ip_infrastructure),
        (("discover_matter_devices",), sync_matter_devices),
        (("discover_e3dc_devices",), sync_e3dc_devices),
        (("discover_overkiz_devices",), sync_overkiz_devices),
        (("discover_hue_bridge", "discover_hue_devices"), sync_hue),
        (("discover_smlight_devices",), sync_smlight_devices),
        (("discover_stiebel_eltron",), sync_stiebel_eltron),
        (("discover_synology_dsm",), sync_synology_dsm),
        (("discover_esphome_devices",), sync_esphome_devices),
        (("discover_airgradient_devices",), sync_airgradient_devices),
        (("discover_aquael_heater_devices",), sync_aquael_heater_devices),
        (("discover_homeconnect_local_devices",), sync_home_connect_local),
        (("discover_homeconnect_cloud_devices",), sync_home_connect_cloud),
        (("discover_ecovacs_devices",), sync_ecovacs_devices),
        (("discover_zigbee2mqtt_devices", "discover_mqtt_devices"), sync_mqtt_devices),
    )
)

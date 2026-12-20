"""Shared runtime dependencies for one HA Kuma Discovery process.

All side-effecting collaborators (HA WebSocket, config-entry storage, HTTP
session, clock, Kuma monitor helpers) live on one object that is passed to
the integration adapters. Tests construct a ``Runtime`` with fakes instead of
patching module globals.
"""

import logging
import time
from pathlib import Path
from typing import Any, Callable, Dict

import requests

import ha_client
import kuma_monitor
import push_state

LOG = logging.getLogger("ha-kuma-discovery")
HA_CONFIG_ENTRIES = Path("/homeassistant/.storage/core.config_entries")

_INACTIVE_VALUES = (0, False, "0", "false", "False")


def monitor_is_inactive(monitor: Dict[str, Any]) -> bool:
    """Kuma reports paused monitors with several falsy spellings."""
    return monitor.get("active", 1) in _INACTIVE_VALUES


class Runtime:
    def __init__(
        self,
        *,
        log: logging.Logger = LOG,
        ha_websocket=ha_client.HAWebSocket,
        config_entries_path: Path = HA_CONFIG_ENTRIES,
        http: requests.Session | None = None,
        supervisor_url: str = ha_client.SUPERVISOR,
        clock: Callable[[], float] | None = None,
        kuma_connection=None,
    ) -> None:
        self.log = log
        self.ha_websocket = ha_websocket
        self.config_entries_path = config_entries_path
        # Headers (especially SUPERVISOR_TOKEN) remain request-local.
        self.http = http or requests.Session()
        self.supervisor_url = supervisor_url
        # Resolve time.time at call time so it stays patchable in tests.
        self.clock = clock or (lambda: time.time())
        # Instance attributes so tests can replace them per runtime.
        self.ensure_push_monitor = kuma_monitor.ensure_push_monitor
        self.ensure_ping_monitor = kuma_monitor.ensure_ping_monitor
        # Logged-in Uptime Kuma session shared by consecutive sync cycles.
        self.kuma = kuma_connection or kuma_monitor.KumaConnection()

    def close(self) -> None:
        try:
            self.kuma.close()
        finally:
            self.http.close()

    def supervisor_get(self, path: str) -> Any:
        return ha_client.supervisor_get(path, self.http, self.supervisor_url)

    def supervisor_post(self, path: str, payload: Dict[str, Any]) -> Any:
        return ha_client.supervisor_post(path, payload, self.http, self.supervisor_url)

    def config_entry_hosts(self, domain: str, allowed_entry_ids: set[str]) -> Dict[str, str]:
        return ha_client.config_entry_hosts_from_storage(
            domain, allowed_entry_ids, self.config_entries_path, self.log,
        )

    def push_status(self, kuma_url, monitor, up, message, verify_ssl):
        return push_state.push_status(
            kuma_url, monitor, up, message, verify_ssl, self.http,
            kuma_monitor.kuma_operation,
        )

    def push_status_if_needed(
        self, kuma_url, monitor, up, message, verify_ssl, state,
        heartbeat_interval, sync_interval,
    ) -> bool:
        # The same sender is used by every Push-based integration. An operator-
        # paused monitor or one failed heartbeat must never prevent later devices
        # within the current integration from being synchronized.
        if monitor_is_inactive(monitor):
            self.log.info("Skipping inactive Uptime Kuma monitor: %s", monitor.get("name"))
            return False
        try:
            return push_state.push_status_if_needed(
                kuma_url, monitor, up, message, verify_ssl, state,
                heartbeat_interval, sync_interval,
                sender=self.push_status, now=self.clock,
            )
        except Exception as exc:
            # Exception strings can contain Push URLs / tokens; log only class and
            # HTTP status, never response content or the exception message.
            response = getattr(exc, "response", None)
            status_code = getattr(response, "status_code", None)
            self.log.warning(
                "Push heartbeat failed for %s (%s, HTTP status=%s); continuing",
                monitor.get("name") or monitor.get("id"),
                type(exc).__name__,
                status_code if isinstance(status_code, int) else "unknown",
            )
            return False

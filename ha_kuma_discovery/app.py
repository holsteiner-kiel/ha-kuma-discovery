#!/usr/bin/env python3
"""HA Kuma Discovery: mirror Home Assistant infrastructure into Uptime Kuma."""

import gc
import logging
import os
import time
from pathlib import Path
from typing import Any, Dict

from kuma_monitor import KumaApi, get_default_notification_ids, is_kuma_connection_error, kuma_call, normalize_items
import option_loader
import options_migration
import registry
import state_store
from runtime import LOG, Runtime


OPTIONS = Path("/data/options.json")
STATE = Path("/data/state.json")
# Injected at image build time from config.yaml (BUILD_VERSION); single source of truth.
APP_VERSION = os.environ.get("APP_VERSION", "dev")
MIGRATION_RESTART_GRACE = 120
FAILED_SYNC_RETRY = 60


def read_options() -> Dict[str, Any]:
    return option_loader.load_options(OPTIONS)


def load_state() -> Dict[str, Any]:
    return state_store.load_state(STATE, LOG)


def save_state(state: Dict[str, Any]) -> None:
    state_store.save_state(state, STATE, LOG)


def sync_once(opts, rt: Runtime, integrations=None, api_factory=None):
    # Resolved at call time so tests can patch the module attributes.
    integrations = registry.INTEGRATIONS if integrations is None else integrations
    api_factory = api_factory or KumaApi
    state = load_state()
    try:
        api = rt.kuma.acquire(opts, api_factory=api_factory)
        kuma_failed = False
        try:
            monitors = normalize_items(kuma_call(
                "fetching monitors", api.get_monitors, _log_duration=True,
            ))
            default_notification_ids = get_default_notification_ids(api)
            failed = []
            completed = 0
            timings = []
            rt.ha_websocket.begin_cycle()
            try:
                for integration in integrations:
                    if not integration.enabled(opts):
                        continue
                    started = time.monotonic()
                    try:
                        integration.sync(rt, opts, api, monitors, default_notification_ids, state)
                        completed += 1
                    except Exception as exc:
                        failed.append(integration.name)
                        kuma_failed = kuma_failed or is_kuma_connection_error(exc)
                        # Request exceptions can contain secret Push URLs.
                        LOG.error("Integration %s failed (%s); continuing with remaining integrations",
                                  integration.name, type(exc).__name__)
                    finally:
                        timings.append((integration.name, time.monotonic() - started))
            finally:
                rt.ha_websocket.end_cycle()
        except BaseException:
            # The session may be broken or half-updated; log in afresh next cycle.
            rt.kuma.invalidate()
            raise
        if kuma_failed:
            rt.kuma.invalidate()
        if timings:
            LOG.info("Integration timings: %s", ", ".join(
                f"{name}={duration:.1f}s" for name, duration in timings
            ))
        if failed:
            LOG.warning("Sync partially completed: %d succeeded, %d failed: %s",
                        completed, len(failed), ", ".join(failed))
        else:
            LOG.info("Sync completed: %d integration(s) succeeded", completed)
    finally:
        # Preserve successful Push timestamps and debounce counters on partial failure.
        save_state(state)


def _run(rt: Runtime):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    )
    LOG.info("Starting HA Kuma Discovery %s", APP_VERSION)
    try:
        if options_migration.migrate(rt, OPTIONS, LOG):
            # The Supervisor stops this container for the requested restart. If
            # that does not happen, carry on: options are re-read every cycle.
            time.sleep(MIGRATION_RESTART_GRACE)
    except Exception as exc:
        # Monitoring continues with the current options; the snapshot stays for a retry.
        LOG.warning("Options migration failed (%s); continuing with current options",
                    type(exc).__name__)

    while True:
        started = time.monotonic()
        try:
            opts = read_options()
            LOG.setLevel(getattr(logging, opts["log_level"].upper()))
            sync_once(opts, rt)
            sync_interval = opts["sync_interval"]
        except KeyboardInterrupt:
            return
        except Exception as exc:
            LOG.error("Sync failed (%s)", type(exc).__name__)
            # Retry soon: waiting a full long interval after e.g. one login
            # timeout would let every Push monitor expire in Kuma.
            try:
                sync_interval = min(read_options()["sync_interval"], FAILED_SYNC_RETRY)
            except Exception:
                sync_interval = FAILED_SYNC_RETRY

        # Each cycle leaves reference cycles behind (Socket.IO client, its
        # threads and bound handlers) next to large parsed HA/Kuma payloads.
        # Collect them now, before the idle period, instead of letting them
        # pile up until the next generation-2 collection.
        gc.collect()

        elapsed = time.monotonic() - started
        sleep_for = max(1, sync_interval - elapsed)
        LOG.info("Sync cycle took %.1fs; next cycle in %.1fs", elapsed, sleep_for)
        time.sleep(sleep_for)


def main():
    rt = Runtime()
    try:
        _run(rt)
    finally:
        rt.close()


if __name__ == "__main__":
    main()

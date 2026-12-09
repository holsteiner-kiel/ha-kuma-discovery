"""One-time migration of 2.x per-integration tuning options to the 3.0 layout.

2.5.x writes ``/data/options_snapshot.json`` with the old per-integration
``*_ping_interval``, ``*_max_retries`` and ``*_monitor_prefix`` values. On the
first 3.x start this module turns customized values into the new global
``ping_interval`` / ``max_retries`` plus ``integration_overrides``, stores them
through the Supervisor and restarts the app so the new options take effect.
"""

import json
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import option_loader

SNAPSHOT = Path("/data/options_snapshot.json")
MIGRATED = Path("/data/options_snapshot.migrated.json")

_OLD_PREFIX_KEYS = {key: name for name, (key, _) in option_loader.MONITOR_PREFIXES.items()}


def _global_value(values: List[int], default: int) -> int:
    """Most common value wins; on a tie the previous default is kept."""
    if not values:
        return default
    counts = Counter(values).most_common()
    best = counts[0][1]
    winners = {value for value, count in counts if count == best}
    return default if default in winners or len(winners) > 1 else counts[0][0]


def plan(snapshot: Dict[str, Any]) -> Dict[str, Any]:
    """Return the new option fragment equivalent to the old snapshot values."""
    intervals = {
        name: int(snapshot[f"{name}_ping_interval"])
        for name in option_loader.PING_INTEGRATIONS
        if f"{name}_ping_interval" in snapshot
    }
    retries = {
        name: int(snapshot[f"{name}_max_retries"])
        for name in option_loader.PING_INTEGRATIONS
        if f"{name}_max_retries" in snapshot
    }
    ping_interval = _global_value(list(intervals.values()), option_loader.DEFAULT_PING_INTERVAL)
    max_retries = _global_value(list(retries.values()), option_loader.DEFAULT_MAX_RETRIES)

    overrides: Dict[str, Dict[str, Any]] = {}
    for name, value in intervals.items():
        if value != ping_interval:
            overrides.setdefault(name, {})["ping_interval"] = value
    for name, value in retries.items():
        if value != max_retries:
            overrides.setdefault(name, {})["max_retries"] = value
    for key, name in _OLD_PREFIX_KEYS.items():
        default = option_loader.MONITOR_PREFIXES[name][1]
        if key in snapshot and str(snapshot[key]) != default:
            overrides.setdefault(name, {})["monitor_prefix"] = str(snapshot[key])

    return {
        "ping_interval": ping_interval,
        "max_retries": max_retries,
        "integration_overrides": [
            {"integration": name, **overrides[name]} for name in sorted(overrides)
        ],
    }


def _is_default(fragment: Dict[str, Any]) -> bool:
    return (
        fragment["ping_interval"] == option_loader.DEFAULT_PING_INTERVAL
        and fragment["max_retries"] == option_loader.DEFAULT_MAX_RETRIES
        and not fragment["integration_overrides"]
    )


def migrate(rt, options_path: Path, log, snapshot_path: Path = SNAPSHOT,
            migrated_path: Path = MIGRATED) -> bool:
    """Migrate once. Returns True when the app was asked to restart."""
    if not snapshot_path.exists():
        return False

    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    current = json.loads(options_path.read_text(encoding="utf-8"))
    fragment = plan(snapshot)

    already_configured = (
        current.get("integration_overrides")
        or current.get("ping_interval", option_loader.DEFAULT_PING_INTERVAL)
        != option_loader.DEFAULT_PING_INTERVAL
        or current.get("max_retries", option_loader.DEFAULT_MAX_RETRIES)
        != option_loader.DEFAULT_MAX_RETRIES
    )

    if already_configured:
        log.info("Options migration skipped: the 3.x options were already changed manually")
    elif _is_default(fragment):
        log.info("Options migration: no customized ping, retry or prefix values found")
    else:
        rt.supervisor_post("/addons/self/options", {"options": {**current, **fragment}})
        log.warning(
            "Options migrated to 3.x: ping_interval=%s, max_retries=%s, %d integration override(s). "
            "Restarting to apply them.",
            fragment["ping_interval"], fragment["max_retries"],
            len(fragment["integration_overrides"]),
        )
        snapshot_path.replace(migrated_path)
        rt.supervisor_post("/addons/self/restart", {})
        return True

    snapshot_path.replace(migrated_path)
    return False

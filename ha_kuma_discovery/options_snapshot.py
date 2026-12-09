"""Persist per-integration tuning options for the 3.0.0 option migration.

3.0.0 replaces the ~60 per-integration ``*_ping_interval``, ``*_max_retries``
and ``*_monitor_prefix`` options with global defaults plus overrides. The
Supervisor drops options that are no longer in the schema before the app can
read them, so 2.5.x records the effective values here while they still exist.
Credentials are never written.
"""

import json
from pathlib import Path
from typing import Any, Dict

import state_store

SNAPSHOT = Path("/data/options_snapshot.json")
_SUFFIXES = ("_ping_interval", "_max_retries", "_monitor_prefix")


def tuning_options(opts: Dict[str, Any]) -> Dict[str, Any]:
    return {
        key: value for key, value in opts.items()
        if key == "monitor_prefix" or key.endswith(_SUFFIXES)
    }


def save_snapshot(opts: Dict[str, Any], log, path: Path = SNAPSHOT) -> None:
    content = json.dumps(tuning_options(opts), indent=2, sort_keys=True)
    try:
        if path.exists() and path.read_text(encoding="utf-8") == content:
            return
        state_store._atomic_write(path, content)
    except OSError as exc:
        # Never let migration bookkeeping break monitoring.
        log.warning("Could not save options snapshot (%s)", type(exc).__name__)

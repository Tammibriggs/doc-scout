"""The daily timer that versions before 13 Dec 2026 could install (stage M3), and its removal.

DocScout no longer runs by itself: you start each run (docs/PLAN.md, section 14). Earlier
versions could install a systemd user timer that ran ``docscout run --if-due`` every 15 minutes.
For one release, ``docscout schedule uninstall`` removes it and ``docscout status`` says when it's
still there. Then this module goes.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Callable
from pathlib import Path

SERVICE = "docscout.service"
TIMER = "docscout.timer"


def unit_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "systemd" / "user"


def installed(directory: Path | None = None) -> list[Path]:
    """The timer's unit files that are still there."""
    folder = directory or unit_dir()
    return [p for p in (folder / TIMER, folder / SERVICE) if p.exists()]


def _systemctl(args: list[str]) -> None:
    try:
        subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        pass  # no systemd user session: then the timer can't run either, so deleting its files is enough


def uninstall(*, dry_run: bool = False, directory: Path | None = None, systemctl: Callable[[list[str]], None] = _systemctl) -> list[str]:
    files = installed(directory)
    if not files:
        return ["No daily timer is installed; there's nothing to remove."]
    if dry_run:
        return [f"Would run: systemctl --user disable --now {TIMER}", *(f"Would delete {p}" for p in files), "Would run: systemctl --user daemon-reload"]
    systemctl(["disable", "--now", TIMER])
    for path in files:
        path.unlink()
    systemctl(["daemon-reload"])
    return [f"Removed {' and '.join(p.name for p in files)}. Your reports and history are kept."]

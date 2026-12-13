"""``docscout status``: a run in progress, the projects waiting for the model, and the recent runs."""

from __future__ import annotations

from datetime import datetime, tzinfo

from docscout.llm.review import model_label
from docscout.run.db import Store
from docscout.settings.config import Config


def _when(value: str | datetime) -> datetime:
    return datetime.fromisoformat(value) if isinstance(value, str) else value


def status_report(store: Store, cfg: Config, now: datetime, *, running: bool, tz: tzinfo | None = None, runs: int = 7) -> str:
    """In plain words. A run still marked running while no run holds the lock was cut off: the
    next ``docscout run`` marks it as stopped and reports what it found."""
    lines = []
    if running:
        lines.append("A run is in progress right now.")
    waiting = store.count_waiting(now, float(cfg["report"]["min_score"]))
    if waiting:
        label = model_label(str(cfg["llm"]["model"]))
        lines.append(f"Waiting for {label}'s review: {waiting} project{'s' if waiting != 1 else ''}. `docscout run --limit 0` reviews them.")
    recent = store.recent_runs(runs)
    if not recent:
        return "\n".join([*lines, "No runs yet."])
    lines += ["", "Recent runs:"] if lines else ["Recent runs:"]
    for r in recent:
        when = _when(r["started"]).astimezone(tz).strftime("%d %b %H:%M")
        status = "cut off" if r["status"] == "running" and not running else r["status"]
        detail = r["report_path"] or r["error"] or ""
        lines.append(f"  {when}  {r['started_by']:<8}  {status:<8} {r['analyzed'] or 0:>3} repos  {r['new_items'] or 0:>2} new  {detail}".rstrip())
    return "\n".join(lines)

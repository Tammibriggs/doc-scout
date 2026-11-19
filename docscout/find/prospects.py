"""A pick's prospects beyond its health (M8 step 8b, docs/PLAN.md section 23).

Whether the project is slowing down is part of its health (:func:`docscout.find.health.slowed`).
This module checks the other thing a writer should know before investing in a project: a much
bigger project with the same name, which hides the pick and the writer's work from anyone who
searches for it. In the contribution skill's trial (16-19 Nov), regnull/openbot shared its name with
CopilotKit/OpenBot (about 12,500 stars) and nightly-labs/openbot (about 8,000).

Shown on the card, never scored. One repository search per pick, again after ``RECHECK_DAYS``.
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta
from typing import Any

from docscout.find.github import GitHub, GitHubError
from docscout.find.health import parse_time

log = logging.getLogger(__name__)

RECHECK_DAYS = 90  # names rarely change, and bigger projects rarely appear overnight
MIN_STARS = 1000  # a clash is a project people would find first
TIMES_BIGGER = 5
MAX_SHOWN = 2


def name_clashes(gh: GitHub, full_name: str, stars: int) -> list[dict[str, Any]] | None:
    """Other repos with the same name, at least ``TIMES_BIGGER`` times the stars and at least
    ``MIN_STARS``, biggest first; None when GitHub couldn't answer (asked again next time)."""
    name = full_name.split("/", 1)[1]
    try:
        _total, items = gh.search_repos(f"{name} in:name", per_page=20, sort="stars")
    except GitHubError as exc:
        log.info("couldn't search for repos named like %s: %s", full_name, exc)
        return None
    floor = max(MIN_STARS, TIMES_BIGGER * max(0, stars))
    found = [
        {"full_name": str(item.get("full_name")), "stars": int(item.get("stargazers_count") or 0)}
        for item in items
        if str(item.get("name", "")).lower() == name.lower() and str(item.get("full_name", "")).lower() != full_name.lower()
        and not item.get("fork") and int(item.get("stargazers_count") or 0) >= floor
    ]  # fmt: skip
    return sorted(found, key=lambda r: -r["stars"])[:MAX_SHOWN]


def clash_due(details: dict[str, Any], now: datetime) -> bool:
    """True if the pick's name hasn't been checked, or not for ``RECHECK_DAYS``."""
    checked = parse_time((details.get("name_clash") or {}).get("checked"))
    return checked is None or now - checked >= timedelta(days=RECHECK_DAYS)

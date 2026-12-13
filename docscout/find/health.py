"""Repo health: is the project alive, and does it merge PRs from outsiders?

Everything here is code-only, so README text (or an LLM reading it) can't influence it.
"""

from __future__ import annotations

import statistics
from collections import Counter
from dataclasses import asdict, dataclass
import re
from datetime import datetime, timedelta, timezone
from typing import Any

OUTSIDERS = {"CONTRIBUTOR", "FIRST_TIME_CONTRIBUTOR", "FIRST_TIMER", "NONE"}
BOT_NAMES = {"dependabot", "renovate", "github-actions", "pre-commit-ci", "snyk-bot", "greenkeeper", "imgbot"}
# Bots that run as ordinary user accounts: zowe/api-layer's "zowe-robot" opened 40 of the PRs
# that counted as outside contributions (17 Oct).
_BOT_LIKE = re.compile(r"(^|[-_])(ro)?bots?$")


def parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def is_bot_login(login: str | None) -> bool:
    if not login:
        return False
    login = login.lower()
    return login.endswith("[bot]") or login in BOT_NAMES or bool(_BOT_LIKE.search(login))


_is_bot_login = is_bot_login


def maintainers(closed_pulls: list[dict[str, Any]]) -> set[str]:
    """Whoever merged a PR here, lowercase: a maintainer, whatever GitHub's association says.
    GitHub shows maintainers whose org membership is private as CONTRIBUTOR (zowe, 17 Oct)."""
    return {str((pr.get("merged_by") or {}).get("login") or "").lower() for pr in closed_pulls} - {""}


def star_range_reason(stars: int, ranges: list) -> str | None:
    """Why ``stars`` is outside the profile's project sizes, or None if it's inside."""
    if any(low <= stars and (high is None or stars <= high) for low, high in ranges):
        return None
    lowest = min(low for low, _ in ranges)
    if stars < lowest:
        return f"fewer than {lowest} stars"
    return f"{stars} stars is outside your project sizes"


def gate_metadata(repo: dict[str, Any], cfg: dict[str, Any], now: datetime) -> str | None:
    """Reason the repo fails the cheap metadata checks, or None if it passes."""
    if repo.get("archived"):
        return "archived"
    if repo.get("fork"):
        return "fork"
    if not repo.get("license"):
        return "no license"
    reason = star_range_reason(repo.get("stargazers_count") or 0, cfg["star_ranges"])
    if reason:
        return reason
    pushed = parse_time(repo.get("pushed_at"))
    if pushed is None or now - pushed > timedelta(days=cfg["pushed_within_days"]):
        return f"no push in {cfg['pushed_within_days']} days"
    return None


@dataclass
class PRStats:
    outsider_merged_180d: int = 0
    outsider_closed_unmerged_180d: int = 0
    median_ttm_days: float | None = None
    docs_prs_merged: int = 0
    human_committers_90d: int = 0
    commits_90d: int = 0
    # Is the project slowing down? (M8, docs/PLAN.md section 23.) Commits on the default branch in
    # the last 4 and 26 weeks (None when unknown), the share of the human commits among the last 100
    # of 90 days made by one person, and why it looks slowed (:func:`slowed`; None if it doesn't).
    commits_4w: int | None = None
    commits_26w: int | None = None
    top_committer_share: float | None = None
    slowed: str | None = None

    @property
    def outsider_merge_rate(self) -> float:
        total = self.outsider_merged_180d + self.outsider_closed_unmerged_180d
        return self.outsider_merged_180d / total if total else 0.0

    def as_dict(self) -> dict[str, Any]:
        return asdict(self) | {"outsider_merge_rate": round(self.outsider_merge_rate, 2)}


def pr_stats(closed_pulls: list[dict[str, Any]], commits: list[dict[str, Any]], now: datetime) -> PRStats:
    stats = PRStats()
    since = now - timedelta(days=180)
    ttm: list[float] = []
    # GitHub shows maintainers whose org membership is private as CONTRIBUTOR: zowe/api-layer's
    # "63 outside PRs" (17 Oct) were nearly all by the 7 people who merge its PRs. Whoever merged
    # a PR here is a maintainer, whatever the association says. (REST lists lack merged_by.)
    mergers = maintainers(closed_pulls)
    for pr in closed_pulls:
        user = pr.get("user") or {}
        if user.get("type") != "User" or _is_bot_login(user.get("login")):
            continue
        if pr.get("author_association") not in OUTSIDERS or str(user.get("login") or "").lower() in mergers:
            continue
        closed = parse_time(pr.get("closed_at"))
        if closed is None or closed < since:
            continue
        merged = parse_time(pr.get("merged_at"))
        if merged is None:
            stats.outsider_closed_unmerged_180d += 1
            continue
        stats.outsider_merged_180d += 1
        created = parse_time(pr.get("created_at"))
        if created:
            ttm.append((merged - created).total_seconds() / 86400)
        text = f"{pr.get('title', '')} {(pr.get('head') or {}).get('ref', '')}".lower()
        if "doc" in text or "readme" in text or "openapi" in text or "swagger" in text:
            stats.docs_prs_merged += 1
    if ttm:
        stats.median_ttm_days = round(statistics.median(ttm), 1)

    authors: Counter[str] = Counter()
    for commit in commits:
        login = (commit.get("author") or {}).get("login")
        if _is_bot_login(login):
            continue
        identity = login or ((commit.get("commit") or {}).get("author") or {}).get("email")
        if identity and "[bot]" not in identity:
            authors[identity.lower()] += 1
            stats.commits_90d += 1
    stats.human_committers_90d = len(authors)
    if authors:
        stats.top_committer_share = round(max(authors.values()) / stats.commits_90d, 2)
    stats.commits_4w = getattr(commits, "weeks4", None)  # GitHub.list_commits counts them with a token
    stats.commits_26w = getattr(commits, "weeks26", None)
    return stats


def slowed(stats: PRStats, cfg: dict[str, Any]) -> str | None:
    """Why the project looks like it's slowing down (M8), or None: at most ``slowed_commits_4w``
    commits in the last 4 weeks, or the last 4 weeks at most ``slowed_pace_share`` of its pace in
    the 22 weeks before. On the 310 picks of 19 Nov, 65 had slowed, 7 of them in the top 30: openbot
    was 5th with 8 commits in 4 weeks, against about 57 every 4 weeks before. None when unknown."""
    if stats.commits_4w is None or stats.commits_26w is None:
        return None
    recent = stats.commits_4w
    before = max(0, stats.commits_26w - recent) * 4 / 22  # commits every 4 weeks, in the 22 weeks before
    share = float(cfg.get("slowed_pace_share", 0.25))
    if recent > int(cfg.get("slowed_commits_4w", 5)) and recent > share * before:
        return None
    what = "Slowing down" if recent <= share * before or recent < before / 2 else "Little activity"
    return f"{what}: {recent} commit{'' if recent == 1 else 's'} in the last 4 weeks, about {round(before)} every 4 weeks in the 22 weeks before"


def gate_activity(stats: PRStats, cfg: dict[str, Any]) -> str | None:
    if stats.human_committers_90d < cfg["min_human_committers_90d"]:
        return f"fewer than {cfg['min_human_committers_90d']} human committers in 90 days"
    if stats.outsider_merged_180d < cfg["min_outsider_merged_prs_180d"]:
        return "no merged PRs from outside contributors in 180 days"
    return None


def health_score(stats: PRStats, has_contributing: bool, cfg: dict[str, Any] | None = None) -> float:
    """0-1. With the ``[health]`` settings, a project that has slowed (``stats.slowed``) has its
    score multiplied by ``slowed_health_factor`` (M8): at 0.5, on the picks of 19 Nov, no slowed
    project stayed in the top 10 and 2 of the 7 in the top 30 did (openbot went from 5th to 16th)."""
    if stats.median_ttm_days is None:
        ttm_score = 0.0
    else:
        ttm_score = min(1.0, max(0.0, (60 - stats.median_ttm_days) / (60 - 7)))
    score = (
        0.35 * min(1.0, stats.outsider_merged_180d / 5)
        + 0.20 * stats.outsider_merge_rate
        + 0.15 * ttm_score
        + 0.20 * min(1.0, stats.human_committers_90d / 5)
        + 0.10 * (1.0 if has_contributing else 0.0)
    )
    if cfg is not None and stats.slowed:
        score *= float(cfg.get("slowed_health_factor", 0.5))
    return round(score, 3)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
